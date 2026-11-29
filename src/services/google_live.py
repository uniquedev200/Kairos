"""Real Google Workspace Live adapter (Gmail REST v1 + Google Calendar REST v3 + HITL)."""

from __future__ import annotations

import base64
from concurrent.futures import ThreadPoolExecutor
import copy
import json
import os
import re
import threading
import time
import uuid
from datetime import datetime, timedelta
from email.message import EmailMessage
from html import unescape
from pathlib import Path
from typing import Any, Optional

import httpx

from src import config
from src.services.base import BaseCalendarService, BaseEmailService
from src.services.calendar_policy import (
    evaluate_calendar_availability,
    find_pending_cancellation,
    parse_iso,
    pending_cancelled_event_ids,
    resolve_user_tz_name,
    resolve_user_zone,
)
from src.services.google_oauth import get_live_sync_checkpoint, get_valid_access_token

GMAIL_BASE = "https://gmail.googleapis.com/gmail/v1/users/me"
GCAL_BASE = "https://www.googleapis.com/calendar/v3/calendars/primary"
_PRIVATE_STATE_DIR = Path.home() / ".config" / "kairos"
LIVE_HITL_FILE = _PRIVATE_STATE_DIR / "live_hitl.json"


def _b64url_decode(data: str) -> str:
    if not data:
        return ""
    padded = data + "=" * ((4 - len(data) % 4) % 4)
    return base64.urlsafe_b64decode(padded.encode("ascii")).decode("utf-8", errors="replace")


def _extract_email_body(payload: dict[str, Any]) -> str:
    """Recursively extract plain text (or stripped HTML) body from a Gmail MIME payload."""
    if not payload:
        return ""
    mime = payload.get("mimeType", "")
    body_data = payload.get("body", {}).get("data", "")
    if mime == "text/plain" and body_data:
        return _b64url_decode(body_data).strip()
    parts = payload.get("parts") or []
    for p in parts:
        txt = _extract_email_body(p)
        if txt:
            return txt
    if body_data:
        raw = _b64url_decode(body_data)
        if mime == "text/html":
            cleaned = re.sub(r"(?is)<(style|script|head)[^>]*>.*?</\1>", " ", raw)
            cleaned = re.sub(r"<[^>]+>", " ", cleaned)
            return unescape(re.sub(r"\s+", " ", cleaned)).strip()
        return raw.strip()
    return ""


def _trim_email_body(text: str, max_chars: int = 2200) -> str:
    """Collapse deeply nested quote lines and cap body length without losing primary content."""
    if not text:
        return ""
    lines = [ln for ln in text.splitlines() if not re.match(r"^\s*>\s*>", ln)]
    compact = "\n".join(lines).strip()
    if len(compact) <= max_chars:
        return compact
    return compact[:max_chars] + "\n...[truncated]"


def _build_rfc2822_raw(
    recipient: str,
    subject: str,
    body: str,
    reply_to_msg_id: Optional[str] = None,
) -> str:
    msg = EmailMessage()
    msg["To"] = recipient
    msg["Subject"] = subject
    if reply_to_msg_id:
        msg["In-Reply-To"] = reply_to_msg_id
        msg["References"] = reply_to_msg_id
    msg.set_content(body)
    return base64.urlsafe_b64encode(msg.as_bytes()).decode("ascii")


def _normalize_gcal_event(raw: dict[str, Any]) -> dict[str, Any]:
    start_obj = raw.get("start") or {}
    end_obj = raw.get("end") or {}
    start_raw = start_obj.get("dateTime") or start_obj.get("date") or ""
    end_raw = end_obj.get("dateTime") or end_obj.get("date") or ""
    try:
        start_iso = parse_iso(start_raw).isoformat(timespec="seconds") if start_raw else ""
        end_iso = parse_iso(end_raw).isoformat(timespec="seconds") if end_raw else ""
    except ValueError:
        start_iso, end_iso = start_raw, end_raw

    attendees_raw = raw.get("attendees") or []
    owner_email = config.get_owner_email("live").lower()
    attendees = [a.get("email", "") for a in attendees_raw if a.get("email")]
    external_attendees = [
        a.get("email", "")
        for a in attendees_raw
        if a.get("email")
        and not a.get("self")
        and (not owner_email or a.get("email", "").strip().lower() != owner_email)
    ]
    organizer_email = (raw.get("organizer") or {}).get("email", "")

    transparency = raw.get("transparency") or "opaque"
    return {
        "id": raw.get("id", ""),
        "title": raw.get("summary") or "(No Title)",
        "start_time": start_iso,
        "end_time": end_iso,
        "organizer": organizer_email,
        "attendees": attendees,
        "external_attendees": external_attendees,
        "description": raw.get("description") or "",
        "status": "free" if transparency == "transparent" else raw.get("status", "confirmed"),
        "transparency": transparency,
        "html_link": raw.get("htmlLink", ""),
    }


def _extract_bare_email(val: str) -> str:
    m = re.search(r"<([^>]+)>", str(val or ""))
    return (m.group(1) if m else str(val or "")).strip()


def _normalize_gmail_message(msg: dict[str, Any]) -> dict[str, Any]:
    payload = msg.get("payload") or {}
    headers = {h["name"]: h["value"] for h in payload.get("headers", []) if "name" in h and "value" in h}
    sender = headers.get("From", "")
    # Extract bare email if formatted as "Name <email@domain.com>"
    m = re.search(r"<([^>]+)>", sender)
    bare_sender = m.group(1).strip() if m else sender.strip()

    body = _trim_email_body(_extract_email_body(payload) or msg.get("snippet", ""), max_chars=2200)
    internal_ms = int(msg.get("internalDate", "0") or 0)
    received_iso = (
        datetime.fromtimestamp(internal_ms / 1000, tz=resolve_user_zone())
        .replace(tzinfo=None)
        .isoformat(timespec="seconds")
        if internal_ms
        else datetime.now().isoformat(timespec="seconds")
    )
    label_ids = list(msg.get("labelIds") or [])
    return {
        "id": msg["id"],
        "thread_id": msg.get("threadId"),
        "sender": bare_sender,
        "recipient": headers.get("To", "me"),
        "subject": headers.get("Subject", "(No Subject)"),
        "body": body,
        "received_at": received_iso,
        "is_unread": "UNREAD" in label_ids,
        "labels": label_ids,
        "headers": {
            "From": headers.get("From", bare_sender),
            "To": headers.get("To", "me"),
            "Reply-To": headers.get("Reply-To", bare_sender),
            "Message-ID": headers.get("Message-ID", ""),
        },
    }


class GoogleWorkspaceLiveService(BaseEmailService, BaseCalendarService):
    """Live Google OAuth backend using Gmail REST v1 and Google Calendar REST v3 with HITL gating."""

    def __init__(self) -> None:
        self._lock = threading.RLock()
        self._http = httpx.Client(
            timeout=12.0,
            limits=httpx.Limits(max_connections=16, max_keepalive_connections=8),
        )
        self.hitl_queue: list[dict[str, Any]] = self._load_hitl()
        self._snapshot_cache: Optional[dict[str, Any]] = None
        self._snapshot_ts: float = 0.0
        self._refresh_in_flight: bool = False
        self._events_cache: Optional[list[dict[str, Any]]] = None
        self._events_ts: float = 0.0

    def _load_hitl(self) -> list[dict[str, Any]]:
        if config._running_under_pytest():
            return []
        if LIVE_HITL_FILE.exists():
            try:
                data = json.loads(LIVE_HITL_FILE.read_text(encoding="utf-8"))
                if isinstance(data, list):
                    return [
                        item
                        for item in data
                        if isinstance(item, dict)
                        and not any(
                            demo_addr in json.dumps(item).lower()
                            for demo_addr in (
                                "sarah.lead@agentware.ai",
                                "alex.investor@venture.com",
                                "evt_001",
                                "evt_002",
                                "evt_003",
                            )
                        )
                    ]
            except Exception:
                pass
        return []

    def _save_hitl(self) -> None:
        if config._running_under_pytest():
            return
        try:
            _PRIVATE_STATE_DIR.mkdir(parents=True, exist_ok=True)
            LIVE_HITL_FILE.write_text(json.dumps(self.hitl_queue, indent=2), encoding="utf-8")
            os.chmod(LIVE_HITL_FILE, 0o600)
        except Exception:
            pass

    def invalidate_cache(self, trigger_bg: bool = False) -> None:
        with self._lock:
            self._snapshot_cache = None
            self._snapshot_ts = 0.0
            self._events_cache = None
            self._events_ts = 0.0
        if trigger_bg:
            self.trigger_background_refresh()

    def trigger_background_refresh(self) -> None:
        """Kick off a non-blocking snapshot refresh if one is not already running."""
        with self._lock:
            if self._refresh_in_flight:
                return
            self._refresh_in_flight = True

        def _bg() -> None:
            try:
                self._compute_and_store_snapshot()
            except Exception:
                pass
            finally:
                with self._lock:
                    self._refresh_in_flight = False

        threading.Thread(target=_bg, name="kairos-live-snapshot-refresh", daemon=True).start()

    def _request(self, method: str, url: str, **kwargs) -> dict[str, Any]:
        token = get_valid_access_token()
        headers = {"Authorization": f"Bearer {token}", **(kwargs.pop("headers", {}) or {})}
        resp = self._http.request(method, url, headers=headers, **kwargs)
        if resp.status_code == 204:
            return {"status": "deleted"}
        try:
            data = resp.json() if resp.text else {}
        except Exception:
            data = {"raw": resp.text}
        if resp.status_code >= 400:
            err_msg = (
                data.get("error", {}).get("message")
                if isinstance(data.get("error"), dict)
                else str(data.get("error") or resp.text)
            )
            raise RuntimeError(f"Google API ({resp.status_code}): {err_msg}")
        return data

    # --- BaseEmailService ---

    def fetch_unread_emails(self) -> list[dict[str, Any]]:
        """Retrieve unread inbox emails received ONLY at or after the point of live sync."""
        sync_epoch = get_live_sync_checkpoint()
        sync_cutoff_ms = sync_epoch * 1000
        # Add 2-minute search margin to account for Gmail search indexing, then enforce exact ms in Python
        search_after = max(0, sync_epoch - 120)
        listing = self._request(
            "GET",
            f"{GMAIL_BASE}/messages",
            params={"q": f"is:unread in:inbox after:{search_after}", "maxResults": 10},
        )
        stubs = listing.get("messages", [])
        if not stubs:
            return []

        def _fetch_one(msg_id: str) -> Optional[dict[str, Any]]:
            try:
                raw = self._request(
                    "GET",
                    f"{GMAIL_BASE}/messages/{msg_id}",
                    params={"format": "full"},
                )
                internal_ms = int(raw.get("internalDate", "0") or 0)
                if internal_ms < sync_cutoff_ms:
                    return None
                return _normalize_gmail_message(raw)
            except Exception:
                return None

        with ThreadPoolExecutor(max_workers=min(5, len(stubs))) as pool:
            fetched = list(pool.map(lambda s: _fetch_one(s["id"]), stubs))
        return [item for item in fetched if item is not None]

    def get_email_details(self, email_id: str) -> Optional[dict[str, Any]]:
        try:
            raw = self._request(
                "GET",
                f"{GMAIL_BASE}/messages/{email_id}",
                params={"format": "full"},
            )
            return _normalize_gmail_message(raw)
        except Exception:
            return None

    def mark_email_read(self, email_id: str) -> None:
        try:
            self._request(
                "POST",
                f"{GMAIL_BASE}/messages/{email_id}/modify",
                json={"removeLabelIds": ["UNREAD"]},
            )
            self.invalidate_cache()
        except Exception:
            pass

    def stage_email_draft(
        self,
        recipient: str,
        subject: str,
        body: str,
        thread_id: Optional[str] = None,
    ) -> dict[str, Any]:
        with self._lock:
            raw_mime = _build_rfc2822_raw(recipient=recipient, subject=subject, body=body)
            draft_body: dict[str, Any] = {"message": {"raw": raw_mime}}
            if thread_id:
                draft_body["message"]["threadId"] = thread_id

            created = self._request("POST", f"{GMAIL_BASE}/drafts", json=draft_body)
            gmail_draft_id = created.get("id", "")

            action_id = f"act_{uuid.uuid4().hex[:8]}"
            record = {
                "action_id": action_id,
                "action_type": "email_draft",
                "status": "pending_approval",
                "created_at": datetime.now().isoformat(timespec="seconds"),
                "payload": {
                    "recipient": recipient,
                    "subject": subject,
                    "body": body,
                    "thread_id": thread_id,
                    "gmail_draft_id": gmail_draft_id,
                },
            }
            self.hitl_queue.append(copy.deepcopy(record))
            self._save_hitl()
            self.invalidate_cache()
            return copy.deepcopy(record)

    def send_staged_email(self, action_id: str) -> dict[str, Any]:
        return self.confirm_and_dispatch_action(
            action_id=action_id,
            action_type="email_draft",
            approval_status="approved",
        )

    # --- BaseCalendarService ---

    def _fetch_calendar_window(self, start_date: datetime, days: int = 14) -> list[dict[str, Any]]:
        tz = resolve_user_zone()
        win_start = datetime.combine(start_date.date(), datetime.min.time()).replace(tzinfo=tz)
        win_end = win_start + timedelta(days=days)
        data = self._request(
            "GET",
            f"{GCAL_BASE}/events",
            params={
                "singleEvents": "true",
                "orderBy": "startTime",
                "timeMin": win_start.isoformat(),
                "timeMax": win_end.isoformat(),
                "maxResults": 100,
            },
        )
        events = [
            _normalize_gcal_event(ev)
            for ev in data.get("items", [])
            if ev.get("status") != "cancelled"
        ]
        return events

    def list_calendar_events(self, date_str: Optional[str] = None) -> list[dict[str, Any]]:
        with self._lock:
            now_ts = time.time()
            if date_str:
                base_dt = parse_iso(date_str)
                events = self._fetch_calendar_window(base_dt, days=1)
                return [ev for ev in events if str(ev.get("start_time", "")).startswith(date_str)]
            if self._events_cache is not None and (now_ts - self._events_ts) < 10.0:
                return copy.deepcopy(self._events_cache)
            events = self._fetch_calendar_window(datetime.now(), days=14)
            self._events_cache = events
            self._events_ts = now_ts
            return copy.deepcopy(events)

    def check_calendar_availability(
        self,
        start_time: str,
        end_time: Optional[str] = None,
        buffer_minutes: Optional[int] = None,
        exclude_event_ids: Optional[list[str]] = None,
    ) -> dict[str, Any]:
        with self._lock:
            try:
                req_dt = parse_iso(start_time)
            except ValueError:
                req_dt = datetime.now()
            events = self._fetch_calendar_window(req_dt, days=15)
            return evaluate_calendar_availability(
                events=events,
                hitl_queue=self.hitl_queue,
                start_time=start_time,
                end_time=end_time,
                buffer_minutes=buffer_minutes,
                exclude_event_ids=exclude_event_ids,
            )

    def stage_calendar_event(
        self,
        title: str,
        start_time: str,
        end_time: str,
        attendees: list[str],
        description: str,
        replaces_event_id: Optional[str] = None,
    ) -> dict[str, Any]:
        with self._lock:
            norm_start = parse_iso(start_time).isoformat(timespec="seconds")
            norm_end = parse_iso(end_time).isoformat(timespec="seconds")
            replaces_id = (
                replaces_event_id.strip()
                if replaces_event_id and replaces_event_id.strip().lower() not in ("none", "null", "")
                else None
            )
            excl = [replaces_id] if replaces_id else None
            avail = self.check_calendar_availability(norm_start, norm_end, exclude_event_ids=excl)
            action_id = f"act_{uuid.uuid4().hex[:8]}"
            clean_attendees = [
                em for em in (_extract_bare_email(a) for a in attendees) if em and "@" in em
            ]
            payload: dict[str, Any] = {
                "title": title,
                "start_time": norm_start,
                "end_time": norm_end,
                "attendees": clean_attendees,
                "description": description,
            }
            if replaces_id:
                payload["replaces_event_id"] = replaces_id

            linked_cancellation: Optional[dict[str, Any]] = None
            if replaces_id:
                pending = pending_cancelled_event_ids(self.hitl_queue)
                if replaces_id not in pending:
                    cancel_res = self.cancel_calendar_event(
                        replaces_id,
                        reason=f"Rescheduled to {norm_start}",
                    )
                    if cancel_res.get("status") == "pending_approval":
                        linked_cancellation = cancel_res

            record: dict[str, Any] = {
                "action_id": action_id,
                "action_type": "calendar_event",
                "status": "pending_approval",
                "created_at": datetime.now().isoformat(timespec="seconds"),
                "conflict_detected": not avail["available"],
                "conflicts": avail.get("conflicts", []),
                "payload": payload,
            }
            if linked_cancellation is not None:
                record["linked_cancellation"] = linked_cancellation
            self.hitl_queue.append(copy.deepcopy(record))
            self._save_hitl()
            return copy.deepcopy(record)

    def cancel_calendar_event(self, event_id: str, reason: str) -> dict[str, Any]:
        with self._lock:
            clean_id = str(event_id or "").strip()
            existing = find_pending_cancellation(self.hitl_queue, clean_id)
            if existing is not None:
                return copy.deepcopy(existing)

            ev_title = clean_id
            ev_attendees: list[str] = []
            try:
                raw_ev = self._request("GET", f"{GCAL_BASE}/events/{clean_id}")
                if raw_ev.get("status") == "cancelled":
                    return {"status": "error", "error": f"Google Calendar event '{clean_id}' is already cancelled."}
                norm = _normalize_gcal_event(raw_ev)
                ev_title = norm["title"]
                ev_attendees = norm["attendees"]
            except Exception:
                return {"status": "error", "error": f"Google Calendar event '{clean_id}' not found."}

            action_id = f"act_{uuid.uuid4().hex[:8]}"
            record = {
                "action_id": action_id,
                "action_type": "calendar_cancellation",
                "status": "pending_approval",
                "created_at": datetime.now().isoformat(timespec="seconds"),
                "payload": {
                    "event_id": clean_id,
                    "event_title": ev_title,
                    "reason": reason,
                    "attendees": ev_attendees,
                },
            }
            self.hitl_queue.append(copy.deepcopy(record))
            self._save_hitl()
            return copy.deepcopy(record)

    def update_staged_action_payload(
        self, action_id: str, updated_payload: dict[str, Any]
    ) -> dict[str, Any]:
        with self._lock:
            for item in self.hitl_queue:
                if item["action_id"] == action_id and item["status"] == "pending_approval":
                    item["payload"].update(updated_payload)
                    if item["action_type"] == "email_draft" and item["payload"].get("gmail_draft_id"):
                        p = item["payload"]
                        raw_mime = _build_rfc2822_raw(
                            recipient=p["recipient"],
                            subject=p["subject"],
                            body=p["body"],
                        )
                        draft_body: dict[str, Any] = {"message": {"raw": raw_mime}}
                        if p.get("thread_id"):
                            draft_body["message"]["threadId"] = p["thread_id"]
                        self._request(
                            "PUT",
                            f"{GMAIL_BASE}/drafts/{p['gmail_draft_id']}",
                            json=draft_body,
                        )
                    self._save_hitl()
                    self.invalidate_cache()
                    return copy.deepcopy(item)
            return {"status": "error", "error": f"Pending action '{action_id}' not found."}

    def confirm_and_dispatch_action(
        self,
        action_id: str,
        action_type: str,
        approval_status: str,
    ) -> dict[str, Any]:
        with self._lock:
            target = next((a for a in self.hitl_queue if a["action_id"] == action_id), None)
            if not target:
                return {"status": "error", "error": f"Staged action '{action_id}' not found."}

            normalized = approval_status.strip().lower()
            if normalized in ("rejected", "reject", "denied"):
                if target["action_type"] == "email_draft" and target["payload"].get("gmail_draft_id"):
                    try:
                        self._request(
                            "DELETE",
                            f"{GMAIL_BASE}/drafts/{target['payload']['gmail_draft_id']}",
                        )
                    except Exception:
                        pass
                target["status"] = "rejected"
                target["resolved_at"] = datetime.now().isoformat(timespec="seconds")
                self._save_hitl()
                self.invalidate_cache()
                return copy.deepcopy(target)

            if normalized not in ("approved", "approve", "confirmed"):
                return {
                    "status": "error",
                    "error": f"Unsupported approval_status '{approval_status}'. Use 'approved' or 'rejected'.",
                }

            payload = target["payload"]
            resolved_type = action_type or target["action_type"]

            if resolved_type == "email_draft":
                draft_id = payload.get("gmail_draft_id")
                if draft_id:
                    sent_resp = self._request(
                        "POST", f"{GMAIL_BASE}/drafts/send", json={"id": draft_id}
                    )
                else:
                    raw_mime = _build_rfc2822_raw(
                        recipient=payload["recipient"],
                        subject=payload["subject"],
                        body=payload["body"],
                    )
                    send_body: dict[str, Any] = {"raw": raw_mime}
                    if payload.get("thread_id"):
                        send_body["threadId"] = payload["thread_id"]
                    sent_resp = self._request("POST", f"{GMAIL_BASE}/messages/send", json=send_body)

                target["result"] = {
                    "id": sent_resp.get("id", f"sent_{uuid.uuid4().hex[:6]}"),
                    "action_id": action_id,
                    "recipient": payload["recipient"],
                    "subject": payload["subject"],
                    "body": payload["body"],
                    "thread_id": sent_resp.get("threadId", payload.get("thread_id")),
                    "sent_at": datetime.now().isoformat(timespec="seconds"),
                }

            elif resolved_type == "calendar_event":
                replaces_id = payload.get("replaces_event_id")
                excl = [replaces_id] if replaces_id else None
                avail = self.check_calendar_availability(
                    payload["start_time"], payload["end_time"], exclude_event_ids=excl
                )
                if not avail["available"]:
                    return {
                        "status": "conflict_blocked",
                        "error": "Cannot dispatch overlapping or cap-exceeded calendar event.",
                        "conflicts": avail["conflicts"],
                    }

                tz = resolve_user_zone()
                tz_name = resolve_user_tz_name()
                start_aware = parse_iso(payload["start_time"]).replace(tzinfo=tz).isoformat()
                end_aware = parse_iso(payload["end_time"]).replace(tzinfo=tz).isoformat()
                clean_attendees = [
                    em
                    for em in (_extract_bare_email(a) for a in payload.get("attendees", []))
                    if em and "@" in em
                ]
                gcal_body: dict[str, Any] = {
                    "summary": payload["title"],
                    "description": payload.get("description", ""),
                    "start": {"dateTime": start_aware, "timeZone": tz_name},
                    "end": {"dateTime": end_aware, "timeZone": tz_name},
                    "attendees": [{"email": a} for a in clean_attendees],
                }
                created = self._request("POST", f"{GCAL_BASE}/events", params={"sendUpdates": "all"}, json=gcal_body)
                created_norm = _normalize_gcal_event(created)
                target["result"] = created_norm
                # Optimistically keep cached UI events fresh while background refresh reconciles
                if self._snapshot_cache is not None:
                    cur_evs = [
                        e for e in self._snapshot_cache.get("events", [])
                        if not (replaces_id and e.get("id") == replaces_id)
                    ]
                    cur_evs.append(created_norm)
                    self._snapshot_cache["events"] = cur_evs
                self._events_cache = None
                self._events_ts = 0.0

            elif resolved_type == "calendar_cancellation":
                ev_id = payload["event_id"]
                self._delete_or_decline_event(ev_id)
                target["result"] = {"id": ev_id, "status": "cancelled"}
                if self._snapshot_cache is not None:
                    self._snapshot_cache["events"] = [
                        e for e in self._snapshot_cache.get("events", []) if e.get("id") != ev_id
                    ]
                self._events_cache = None
                self._events_ts = 0.0

            target["status"] = "dispatched"
            target["resolved_at"] = datetime.now().isoformat(timespec="seconds")
            self._save_hitl()
            if resolved_type == "email_draft" and not config._running_under_pytest():
                try:
                    from src.agent.rag import ingest_verified_email

                    ingest_verified_email(
                        {
                            "id": f"sent_{action_id}",
                            "thread_id": (target.get("result") or {}).get("thread_id") or payload.get("thread_id"),
                            "sender": config.get_owner_email("live") or "me@gmail.com",
                            "recipient": payload.get("recipient", ""),
                            "subject": payload.get("subject", ""),
                            "date": datetime.now().isoformat(timespec="seconds"),
                            "body": payload.get("body", ""),
                        }
                    )
                except Exception:
                    pass
            self.trigger_background_refresh()
            return copy.deepcopy(target)

    def _delete_or_decline_event(self, ev_id: str) -> None:
        """Delete a calendar event or decline if the current user is an invited attendee."""
        try:
            self._request("DELETE", f"{GCAL_BASE}/events/{ev_id}", params={"sendUpdates": "all"})
        except RuntimeError as exc:
            msg = str(exc)
            if "(404)" in msg or "(410)" in msg:
                return
            if "(403)" in msg or "(400)" in msg:
                raw_ev = self._request("GET", f"{GCAL_BASE}/events/{ev_id}")
                attendees_patch = []
                changed = False
                for att in raw_ev.get("attendees", []):
                    entry = dict(att)
                    if entry.get("self"):
                        entry["responseStatus"] = "declined"
                        changed = True
                    attendees_patch.append(entry)
                if not changed:
                    raise
                self._request(
                    "PATCH",
                    f"{GCAL_BASE}/events/{ev_id}",
                    params={"sendUpdates": "all"},
                    json={"attendees": attendees_patch},
                )
            else:
                raise

    def clear_upcoming_events(self, days: int = 4) -> dict[str, Any]:
        """Immediately remove/cancel all Google Calendar events in the next `days` days."""
        with self._lock:
            now_dt = datetime.now()
            events = self._fetch_calendar_window(now_dt, days=max(1, min(14, int(days))))
            deleted_ids: list[str] = []
            for ev in events:
                ev_id = ev.get("id")
                if not ev_id:
                    continue
                self._delete_or_decline_event(ev_id)
                deleted_ids.append(ev_id)

            if self._snapshot_cache is not None and deleted_ids:
                del_set = set(deleted_ids)
                self._snapshot_cache["events"] = [
                    e for e in self._snapshot_cache.get("events", []) if e.get("id") not in del_set
                ]
            self._events_cache = None
            self._events_ts = 0.0
            self.trigger_background_refresh()
            return {"cleared_count": len(deleted_ids), "deleted_ids": deleted_ids, "days": days}

    def fetch_recent_emails_for_rag(
        self,
        limit: int = 20,
        contact_emails: Optional[list[str]] = None,
    ) -> list[dict[str, Any]]:
        """Fetch up to `limit` (default 20) recent Gmail messages for RAG indexing, optionally filtered by contacts."""
        bounded = max(1, min(50, int(limit)))
        clean_contacts = [
            _extract_bare_email(a).lower()
            for a in (contact_emails or [])
            if a and "@" in _extract_bare_email(a)
        ]
        if clean_contacts:
            contact_terms = " OR ".join(f"(from:{addr} OR to:{addr})" for addr in clean_contacts[:12])
            query = f"({contact_terms}) -in:spam -in:trash"
        else:
            query = "in:anywhere -in:spam -in:trash"

        listing = self._request(
            "GET",
            f"{GMAIL_BASE}/messages",
            params={"q": query, "maxResults": bounded},
        )
        stubs = listing.get("messages", [])
        if not stubs:
            return []

        def _fetch_one(msg_id: str) -> Optional[dict[str, Any]]:
            try:
                raw = self._request("GET", f"{GMAIL_BASE}/messages/{msg_id}", params={"format": "full"})
                return _normalize_gmail_message(raw)
            except Exception:
                return None

        with ThreadPoolExecutor(max_workers=min(5, len(stubs))) as pool:
            fetched = list(pool.map(lambda s: _fetch_one(s["id"]), stubs))
        return [item for item in fetched if item is not None]

    def list_known_contacts(self) -> list[str]:
        """Collect external email addresses from cached inbox, calendar, HITL queue, and recent headers."""
        owner = (config.get_owner_email("live") or "").strip().lower()
        found: set[str] = set()

        def _add(addr: Optional[str]) -> None:
            bare = _extract_bare_email(str(addr or "")).lower()
            if bare and "@" in bare and bare != owner and not bare.endswith("calendar.google.com"):
                found.add(bare)

        if self._snapshot_cache:
            for em in self._snapshot_cache.get("emails", []):
                _add(em.get("sender"))
            for ev in self._snapshot_cache.get("events", []):
                for a in ev.get("external_attendees") or ev.get("attendees") or []:
                    _add(a)
        for item in self.hitl_queue:
            p = item.get("payload") or {}
            _add(p.get("recipient"))
            for a in p.get("attendees") or []:
                _add(a)

        # If we don't have many contacts cached yet, pull lightweight metadata from recent inbox headers
        if len(found) < 5 and is_google_oauth_connected():
            try:
                listing = self._request(
                    "GET",
                    f"{GMAIL_BASE}/messages",
                    params={"q": "in:inbox -in:spam -in:trash", "maxResults": 15},
                )
                for stub in (listing.get("messages") or [])[:15]:
                    meta = self._request(
                        "GET",
                        f"{GMAIL_BASE}/messages/{stub['id']}",
                        params={"format": "metadata", "metadataHeaders": ["From", "To", "Reply-To"]},
                    )
                    hdrs = ((meta.get("payload") or {}).get("headers") or [])
                    for h in hdrs:
                        for part in str(h.get("value") or "").split(","):
                            _add(part)
            except Exception:
                pass

        return sorted(found)

    # --- Dashboard Snapshot (Non-blocking TTL cache + background refresh) ---

    def _fetch_drafts_summary(self) -> list[dict[str, Any]]:
        drafts: list[dict[str, Any]] = []
        try:
            drafts_list = self._request("GET", f"{GMAIL_BASE}/drafts", params={"maxResults": 5})
            stubs = drafts_list.get("drafts", [])
            for d_stub in stubs:
                d_full = self._request(
                    "GET", f"{GMAIL_BASE}/drafts/{d_stub['id']}", params={"format": "full"}
                )
                norm_msg = _normalize_gmail_message(d_full.get("message", {"id": d_stub["id"]}))
                drafts.append(
                    {
                        "action_id": d_stub["id"],
                        "action_type": "email_draft",
                        "status": "gmail_draft",
                        "created_at": norm_msg["received_at"],
                        "payload": {
                            "recipient": norm_msg["recipient"],
                            "subject": norm_msg["subject"],
                            "body": norm_msg["body"],
                            "thread_id": norm_msg["thread_id"],
                            "gmail_draft_id": d_stub["id"],
                        },
                    }
                )
        except Exception:
            pass
        return drafts

    def _fetch_sent_summary(self) -> list[dict[str, Any]]:
        sent_emails: list[dict[str, Any]] = []
        try:
            sent_list = self._request(
                "GET", f"{GMAIL_BASE}/messages", params={"q": "in:sent", "maxResults": 4}
            )
            for s_stub in sent_list.get("messages", []):
                s_full = self._request(
                    "GET", f"{GMAIL_BASE}/messages/{s_stub['id']}", params={"format": "metadata"}
                )
                norm_s = _normalize_gmail_message(s_full)
                sent_emails.append(
                    {
                        "id": norm_s["id"],
                        "recipient": norm_s["recipient"],
                        "subject": norm_s["subject"],
                        "body": norm_s["body"][:240],
                        "thread_id": norm_s["thread_id"],
                        "sent_at": norm_s["received_at"],
                    }
                )
        except Exception:
            pass
        return sent_emails

    def _compute_and_store_snapshot(self) -> dict[str, Any]:
        with ThreadPoolExecutor(max_workers=4) as pool:
            f_emails = pool.submit(self.fetch_unread_emails)
            f_drafts = pool.submit(self._fetch_drafts_summary)
            f_sent = pool.submit(self._fetch_sent_summary)
            f_events = pool.submit(self.list_calendar_events)

            def _safe(fut, default):
                try:
                    return fut.result(timeout=12.0)
                except Exception:
                    return default

            emails = _safe(f_emails, [])
            drafts = _safe(f_drafts, [])
            sent_emails = _safe(f_sent, [])
            events = _safe(f_events, [])

        with self._lock:
            snap = {
                "emails": emails,
                "drafts": drafts,
                "sent_emails": sent_emails,
                "events": events,
                "hitl_queue": copy.deepcopy(self.hitl_queue),
                "provider": "google_workspace_oauth",
                "sync_started_at": get_live_sync_checkpoint(),
            }
            self._snapshot_cache = copy.deepcopy(snap)
            self._snapshot_ts = time.time()
            return snap

    def get_state_snapshot(self, force_refresh: bool = False) -> dict[str, Any]:
        if force_refresh:
            return self._compute_and_store_snapshot()

        with self._lock:
            now = time.time()
            hitl_copy = copy.deepcopy(self.hitl_queue)
            if self._snapshot_cache is not None:
                snap = copy.deepcopy(self._snapshot_cache)
                snap["hitl_queue"] = hitl_copy
                is_stale = (now - self._snapshot_ts) >= 15.0
            else:
                snap = {
                    "emails": [],
                    "drafts": [],
                    "sent_emails": [],
                    "events": [],
                    "hitl_queue": hitl_copy,
                    "provider": "google_workspace_oauth",
                    "sync_started_at": get_live_sync_checkpoint(),
                    "syncing": True,
                }
                is_stale = True

        if is_stale:
            self.trigger_background_refresh()
        return snap


_GOOGLE_LIVE_INSTANCE: Optional[GoogleWorkspaceLiveService] = None
_GOOGLE_LIVE_LOCK = threading.Lock()


def get_google_live_service() -> GoogleWorkspaceLiveService:
    global _GOOGLE_LIVE_INSTANCE
    with _GOOGLE_LIVE_LOCK:
        if _GOOGLE_LIVE_INSTANCE is None:
            _GOOGLE_LIVE_INSTANCE = GoogleWorkspaceLiveService()
        return _GOOGLE_LIVE_INSTANCE
