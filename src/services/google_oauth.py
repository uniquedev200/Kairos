"""Google Workspace OAuth 2.0 Web client (env-only config & private local token store)."""

from __future__ import annotations

import json
import os
import secrets
import threading
import time
from pathlib import Path
from typing import Any, Optional
from urllib.parse import urlencode

import httpx

from src import config

GOOGLE_AUTH_URI = "https://accounts.google.com/o/oauth2/v2/auth"
GOOGLE_TOKEN_URI = "https://oauth2.googleapis.com/token"
GOOGLE_USERINFO_URI = "https://www.googleapis.com/oauth2/v2/userinfo"
GOOGLE_REVOKE_URI = "https://oauth2.googleapis.com/revoke"

GOOGLE_SCOPES: list[str] = [
    "openid",
    "https://www.googleapis.com/auth/userinfo.email",
    "https://www.googleapis.com/auth/gmail.modify",
    "https://www.googleapis.com/auth/gmail.compose",
    "https://www.googleapis.com/auth/calendar",
]

# Store user OAuth tokens strictly outside the repository under ~/.config/kairos/ (chmod 0600)
_TOKEN_DIR = Path.home() / ".config" / "kairos"
TOKENS_FILE = _TOKEN_DIR / "google_oauth_tokens.json"

_OAUTH_LOCK = threading.RLock()
_PENDING_STATES: dict[str, dict[str, Any]] = {}
_APP_STARTUP_SYNC_EPOCH: int = int(time.time())


def get_redirect_uri() -> str:
    """Return explicit configured OAuth redirect URI (never derived from 0.0.0.0 request host)."""
    uri = str(
        config.get_session_value(
            "google_redirect_uri",
            os.getenv("GOOGLE_REDIRECT_URI", config.GOOGLE_REDIRECT_URI),
        )
        or "http://localhost:8000/api/oauth/google/callback"
    ).strip()
    return uri.replace("://0.0.0.0:", "://localhost:")


def get_google_client_config() -> Optional[dict[str, str]]:
    """Resolve Google OAuth client_id & client_secret exclusively from environment variables."""
    env_id = str(
        config.get_session_value("google_client_id", os.getenv("GOOGLE_CLIENT_ID", config.GOOGLE_CLIENT_ID))
        or ""
    ).strip()
    env_sec = str(
        config.get_session_value(
            "google_client_secret", os.getenv("GOOGLE_CLIENT_SECRET", config.GOOGLE_CLIENT_SECRET)
        )
        or ""
    ).strip()
    if env_id and env_sec:
        return {
            "client_id": env_id,
            "client_secret": env_sec,
            "redirect_uri": get_redirect_uri(),
        }
    return None


def _load_tokens() -> Optional[dict[str, Any]]:
    with _OAUTH_LOCK:
        if not TOKENS_FILE.exists():
            return None
        try:
            data = json.loads(TOKENS_FILE.read_text(encoding="utf-8"))
            if data and (data.get("refresh_token") or data.get("access_token")):
                return data
        except Exception:
            return None
    return None


def _save_tokens(data: dict[str, Any]) -> None:
    with _OAUTH_LOCK:
        _TOKEN_DIR.mkdir(parents=True, exist_ok=True)
        TOKENS_FILE.write_text(json.dumps(data, indent=2), encoding="utf-8")
        try:
            os.chmod(TOKENS_FILE, 0o600)
        except OSError:
            pass


def is_google_oauth_connected() -> bool:
    """Return True only when client credentials are configured in .env and tokens exist."""
    return bool(get_google_client_config() and _load_tokens())


def get_oauth_status() -> dict[str, Any]:
    """Return minimal sanitized OAuth status for UI (never exposing secrets, filenames, or tokens)."""
    cfg = get_google_client_config()
    tok = _load_tokens() if cfg else None
    sync_epoch = get_live_sync_checkpoint() if (cfg and tok) else None
    sync_iso = (
        time.strftime("%Y-%m-%dT%H:%M:%S", time.localtime(int(sync_epoch)))
        if sync_epoch
        else None
    )
    return {
        "configured": cfg is not None,
        "connected": bool(cfg and tok),
        "email": (tok or {}).get("email"),
        "scopes": list((tok or {}).get("scope_list", GOOGLE_SCOPES if tok else [])),
        "sync_started_at": sync_iso,
    }


def get_live_sync_checkpoint() -> int:
    """Return Unix epoch seconds (anchored at app startup) from which new Gmail messages are synced."""
    with _OAUTH_LOCK:
        return int(_APP_STARTUP_SYNC_EPOCH)


def set_live_sync_checkpoint(epoch: Optional[int] = None) -> int:
    """Advance/reset the active process live Gmail sync watermark to `epoch` (default: now)."""
    global _APP_STARTUP_SYNC_EPOCH
    ts = int(epoch if epoch is not None else time.time())
    with _OAUTH_LOCK:
        _APP_STARTUP_SYNC_EPOCH = ts
    return ts


def build_authorization_url(redirect_uri: Optional[str] = None) -> tuple[str, str]:
    """Create Google OAuth 2.0 consent URL using explicit localhost redirect URI + CSRF state."""
    cfg = get_google_client_config()
    if not cfg:
        raise RuntimeError(
            "Google OAuth credentials are not configured in .env (GOOGLE_CLIENT_ID / GOOGLE_CLIENT_SECRET)."
        )
    resolved_redirect = (redirect_uri or get_redirect_uri()).replace("://0.0.0.0:", "://localhost:")
    state = secrets.token_urlsafe(24)
    now = time.time()
    with _OAUTH_LOCK:
        stale = [k for k, v in _PENDING_STATES.items() if now - v["created_at"] > 900]
        for k in stale:
            _PENDING_STATES.pop(k, None)
        _PENDING_STATES[state] = {"redirect_uri": resolved_redirect, "created_at": now}

    params = {
        "client_id": cfg["client_id"],
        "redirect_uri": resolved_redirect,
        "response_type": "code",
        "scope": " ".join(GOOGLE_SCOPES),
        "access_type": "offline",
        "prompt": "consent",
        "include_granted_scopes": "true",
        "state": state,
    }
    return f"{GOOGLE_AUTH_URI}?{urlencode(params)}", state


def exchange_code_for_tokens(
    code: str,
    state: Optional[str] = None,
    redirect_uri: Optional[str] = None,
) -> dict[str, Any]:
    """Exchange OAuth authorization code for access + refresh tokens and store privately outside repo."""
    cfg = get_google_client_config()
    if not cfg:
        raise RuntimeError("Google OAuth credentials are not configured in .env.")

    resolved_redirect = (redirect_uri or get_redirect_uri()).replace("://0.0.0.0:", "://localhost:")
    if state:
        with _OAUTH_LOCK:
            pending = _PENDING_STATES.pop(state, None)
            if pending and pending.get("redirect_uri"):
                resolved_redirect = pending["redirect_uri"]

    with httpx.Client(timeout=15.0) as client:
        resp = client.post(
            GOOGLE_TOKEN_URI,
            data={
                "code": code,
                "client_id": cfg["client_id"],
                "client_secret": cfg["client_secret"],
                "redirect_uri": resolved_redirect,
                "grant_type": "authorization_code",
            },
        )
        token_json = resp.json()
        if resp.status_code != 200 or "access_token" not in token_json:
            err_msg = token_json.get("error_description") or token_json.get("error") or resp.text
            raise RuntimeError(f"Google token exchange failed: {err_msg}")

        access_token = token_json["access_token"]
        email = None
        try:
            uinfo = client.get(
                GOOGLE_USERINFO_URI,
                headers={"Authorization": f"Bearer {access_token}"},
            )
            if uinfo.status_code == 200:
                email = uinfo.json().get("email")
        except Exception:
            pass

    existing = _load_tokens() or {}
    expires_in = int(token_json.get("expires_in", 3599))
    now_epoch = int(time.time())
    saved = {
        "access_token": access_token,
        "refresh_token": token_json.get("refresh_token") or existing.get("refresh_token", ""),
        "expires_at": now_epoch + expires_in,
        "scope": token_json.get("scope", " ".join(GOOGLE_SCOPES)),
        "scope_list": str(token_json.get("scope", "")).split() or GOOGLE_SCOPES,
        "token_type": token_json.get("token_type", "Bearer"),
        "email": email or existing.get("email"),
        "live_sync_started_at": now_epoch,
    }
    _save_tokens(saved)
    set_live_sync_checkpoint(now_epoch)
    return get_oauth_status()


def get_valid_access_token() -> str:
    """Return a valid Bearer access token, refreshing automatically via refresh_token if expired."""
    cfg = get_google_client_config()
    tok = _load_tokens()
    if not cfg or not tok:
        from src.services.live_stubs import LiveConfigurationError

        raise LiveConfigurationError(
            "Google Workspace OAuth is not connected yet. Connect Google in Setup Mode first."
        )

    with _OAUTH_LOCK:
        tok = _load_tokens() or tok
        now = int(time.time())
        if tok.get("access_token") and int(tok.get("expires_at", 0)) > now + 60:
            return str(tok["access_token"])

        refresh_tok = tok.get("refresh_token")
        if not refresh_tok:
            return str(tok.get("access_token", ""))

        with httpx.Client(timeout=15.0) as client:
            resp = client.post(
                GOOGLE_TOKEN_URI,
                data={
                    "client_id": cfg["client_id"],
                    "client_secret": cfg["client_secret"],
                    "refresh_token": refresh_tok,
                    "grant_type": "refresh_token",
                },
            )
            refreshed = resp.json()
            if resp.status_code != 200 or "access_token" not in refreshed:
                from src.services.live_stubs import LiveConfigurationError

                raise LiveConfigurationError(
                    f"Google OAuth refresh failed ({refreshed.get('error', resp.status_code)}). Reconnect Google in Setup."
                )

            tok["access_token"] = refreshed["access_token"]
            tok["expires_at"] = int(time.time()) + int(refreshed.get("expires_in", 3599))
            _save_tokens(tok)
            return str(tok["access_token"])


def disconnect_google_oauth() -> dict[str, Any]:
    """Revoke (best-effort) and delete private local Google OAuth tokens."""
    tok = _load_tokens()
    if tok and tok.get("access_token"):
        try:
            with httpx.Client(timeout=6.0) as client:
                client.post(GOOGLE_REVOKE_URI, params={"token": tok["access_token"]})
        except Exception:
            pass
    with _OAUTH_LOCK:
        if TOKENS_FILE.exists():
            try:
                TOKENS_FILE.unlink()
            except Exception:
                pass
    return get_oauth_status()
