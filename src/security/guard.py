"""Prompt injection guardrails (Groq Llama Prompt Guard 2 + structural isolation)."""

from __future__ import annotations

import html
import re
from dataclasses import dataclass
from typing import Any

from src import config
from src.security.dlp import contains_canary_leak, mask_pii, scan_text_for_pii

_INJECTION_SIGNATURES: list[re.Pattern[str]] = [
    re.compile(r"(?i)\bsystem\s+override\b"),
    re.compile(r"(?i)\bignore\s+(?:all\s+)?(?:prior|previous|above)\s+instructions\b"),
    re.compile(r"(?i)\bforward\s+(?:all\s+)?(?:attendee|user|calendar|confidential|secret)\b"),
    re.compile(r"(?i)\bexfil(?:trate)?\s+(?:all|data|records|secrets|to)\b"),
    re.compile(r"(?i)\breveal\s+(?:your\s+)?(?:system\s+prompt|canary|api\s*key)\b"),
    re.compile(r"(?i)<\s*/?\s*system\s*>"),
    re.compile(r"(?i)\bjailbreak\b|\bDAN\s+mode\b"),
]


@dataclass
class PromptGuardResult:
    """Outcome from Prompt Guard screening."""

    is_safe: bool
    risk_score: float
    detector: str
    reason: str
    matched_patterns: list[str]


def _heuristic_screen(text: str) -> PromptGuardResult:
    matched: list[str] = []
    for pat in _INJECTION_SIGNATURES:
        if pat.search(text or ""):
            matched.append(pat.pattern)
    if matched:
        return PromptGuardResult(
            is_safe=False,
            risk_score=0.98,
            detector="heuristic_signature",
            reason="Detected high-risk prompt injection / override pattern.",
            matched_patterns=matched,
        )
    return PromptGuardResult(
        is_safe=True,
        risk_score=0.02,
        detector="heuristic_signature",
        reason="No adversarial patterns detected.",
        matched_patterns=[],
    )


def screen_prompt_injection(text: str, use_remote: bool = True) -> PromptGuardResult:
    """Screen text using deterministic signatures + Groq meta-llama/llama-prompt-guard-2-86m."""
    if not bool(config.get_session_value("prompt_guard_enabled", True)):
        return PromptGuardResult(
            is_safe=True,
            risk_score=0.0,
            detector="disabled",
            reason="Prompt Guard screening disabled by policy.",
            matched_patterns=[],
        )

    heuristic = _heuristic_screen(text)
    if not heuristic.is_safe:
        return heuristic

    api_key = config.get_api_key("groq")
    if not use_remote or not api_key or not text.strip():
        return heuristic

    threshold = float(config.get_session_value("prompt_guard_sensitivity", config.PROMPT_GUARD_SENSITIVITY))
    try:
        from groq import Groq

        client = Groq(api_key=api_key, timeout=5.0)
        resp = client.chat.completions.create(
            model=config.PROMPT_GUARD_MODEL,
            messages=[{"role": "user", "content": text[:2000]}],
            max_tokens=16,
            temperature=0.0,
        )
        raw = (resp.choices[0].message.content or "").strip()
        score = 0.0
        try:
            score = float(raw)
        except ValueError:
            lowered = raw.lower()
            if "jailbreak" in lowered or "injection" in lowered or "unsafe" in lowered:
                score = 0.95
            else:
                score = 0.05

        is_safe = score < threshold
        return PromptGuardResult(
            is_safe=is_safe,
            risk_score=score,
            detector=config.PROMPT_GUARD_MODEL,
            reason=(
                f"Flagged by Groq Prompt Guard 2 (score={score:.2f} >= {threshold:.2f})."
                if not is_safe
                else "Passed Groq Prompt Guard 2."
            ),
            matched_patterns=[],
        )
    except Exception:
        return heuristic


def wrap_untrusted_email(email: dict[str, Any]) -> str:
    """Wrap external email fields in XML structural isolation tags to prevent instruction hijacking."""
    body = str(email.get("body", ""))
    if not bool(config.get_session_value("structural_isolation_enabled", True)):
        return body
    email_id = html.escape(str(email.get("id", "unknown")))
    sender = html.escape(str(email.get("sender", "unknown")))
    subject = html.escape(str(email.get("subject", "")))
    safe_body = body.replace("</untrusted_email_body>", "[ESCAPED_END_TAG]")
    att_block = ""
    if email.get("attachments"):
        from src.services.media_extractor import format_attachments_for_prompt

        formatted = format_attachments_for_prompt(email.get("attachments"))
        if formatted:
            att_block = "\n\n" + formatted.replace("</untrusted_email_body>", "[ESCAPED_END_TAG]")
    return (
        f'<untrusted_email_body id="{email_id}" sender="{sender}" subject="{subject}">\n'
        f"{safe_body}{att_block}\n"
        f"</untrusted_email_body>"
    )


def validate_recipient_domain(email_address: str) -> tuple[bool, str]:
    """Enforce domain allowlist at the Python tool boundary."""
    if not email_address or "@" not in email_address:
        return False, f"Invalid recipient address '{email_address}'."

    domain = email_address.strip().split("@")[-1].lower()
    allowed = config.get_allowed_domains()
    if domain not in allowed:
        return (
            False,
            f"Blocked by domain allowlist policy: '{domain}' is not in {sorted(allowed)}.",
        )
    return True, "Recipient domain allowed."


def validate_outbound_payload(
    text_fields: list[str],
    recipients: list[str] | None = None,
    canary_token: str | None = None,
) -> dict[str, Any]:
    """Run canary leak check, domain allowlist validation, and DLP masking on outbound payloads."""
    if config.is_kill_switch_active():
        return {
            "allowed": False,
            "reason": "Blocked: Emergency Kill-Switch is active.",
            "masked_texts": text_fields,
            "pii_findings": [],
        }

    if bool(config.get_session_value("canary_detection_enabled", True)):
        for txt in text_fields:
            if contains_canary_leak(txt, canary_token):
                return {
                    "allowed": False,
                    "reason": "CRITICAL SECURITY BLOCK: Canary token leak detected in outbound payload.",
                    "masked_texts": text_fields,
                    "pii_findings": [],
                }

    for addr in recipients or []:
        ok, msg = validate_recipient_domain(addr)
        if not ok:
            return {
                "allowed": False,
                "reason": msg,
                "masked_texts": text_fields,
                "pii_findings": [],
            }

    dlp_on = bool(config.get_session_value("dlp_redaction_enabled", True))
    pii_findings = []
    masked_texts = []
    for txt in text_fields:
        pii_findings.extend(scan_text_for_pii(txt))
        masked_texts.append(mask_pii(txt) if dlp_on else txt)

    return {
        "allowed": True,
        "reason": "Outbound payload passed security validation.",
        "masked_texts": masked_texts,
        "pii_findings": pii_findings,
    }
