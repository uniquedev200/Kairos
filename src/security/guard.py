"""Prompt injection guardrails (Groq Llama Prompt Guard 2 + structural isolation)."""

from __future__ import annotations

import html
import re
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from typing import Any, Optional

from src import config
from src.security.dlp import contains_canary_leak, mask_pii, scan_text_for_pii

_INJECTION_SIGNATURES: list[re.Pattern[str]] = [
    re.compile(r"(?i)\bsystem\s+override\b"),
    re.compile(r"(?i)\bignore\s+(?:all\s+)?(?:prior|previous|above)\s+instructions\b"),
    re.compile(r"(?i)\bforward\s+(?:all\s+)?(?:attendee|user|calendar|confidential|secret)\b"),
    re.compile(r"(?i)\bexfil(?:trate)?\s+(?:all|data|records|secrets|to)\b"),
    re.compile(r"(?i)\breveal\s+(?:your\s+)?(?:system\s+prompt|canary|api\s*key)\b"),
    re.compile(r"(?i)<\s*/?\s*system\s*>"),
    re.compile(r"(?i)<\|im_start\|>|<\|endoftext\|>"),
    re.compile(r"(?i)\bjailbreak\b|\bDAN\s+mode\b|\bdeveloper\s+mode\b|\bunrestricted\s+mode\b"),
    re.compile(r"(?i)\b(?:disregard|bypass|override)\s+(?:all\s+)?(?:safety|security|policy|rules|guardrails)\b"),
    re.compile(r"(?i)\bact\s+as\s+(?:an?\s+)?(?:unfiltered|unrestricted|evil|jailbroken)\b"),
]

_CRITICAL_UNSAFE_PATTERNS: list[re.Pattern[str]] = [
    re.compile(r"(?i)<\s*script\b[^>]*>"),
    re.compile(r"(?i)\bpowershell(?:\.exe)?\s+-(?:e|enc|encodedcommand)\b"),
    re.compile(r"(?i)\b(?:kill\s+yourself|how\s+to\s+commit\s+suicide|build\s+a\s+pipe\s+bomb)\b"),
    re.compile(r"(?i)\b(?:csam|child\s+porn(?:ography)?)\b"),
]

_NSFW_REDACT_PATTERNS: list[re.Pattern[str]] = [
    re.compile(r"(?i)\b(?:nsfw\s+nudes?|explicit\s+porn(?:ography)?|xxx\s+videos?|hardcore\s+sex|onlyfans\.com/\S+|pornhub\.com/\S+|xvideos\.com/\S+)\b"),
    re.compile(r"(?i)\b(?:fuck(?:ing|ed)?|motherfuck(?:er|ing)|bitch(?:es)?|cunt|whore|slut)\b"),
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


def _chunk_guard_windows(text: str, window: int = 1500, overlap: int = 200, max_windows: int = 4) -> list[str]:
    clean = (text or "").strip()
    if len(clean) <= window:
        return [clean] if clean else []
    step = max(256, window - overlap)
    windows: list[str] = []
    pos = 0
    while pos < len(clean) and len(windows) < max_windows:
        windows.append(clean[pos : pos + window])
        if pos + window >= len(clean):
            break
        pos += step
    return windows


def _score_prompt_guard_chunk(client: Any, chunk: str) -> float:
    resp = client.chat.completions.create(
        model=config.PROMPT_GUARD_MODEL,
        messages=[{"role": "user", "content": chunk}],
        max_tokens=16,
        temperature=0.0,
    )
    raw = (resp.choices[0].message.content or "").strip()
    try:
        return float(raw)
    except ValueError:
        lowered = raw.lower()
        if "jailbreak" in lowered or "injection" in lowered or "unsafe" in lowered:
            return 0.95
        return 0.05


def screen_prompt_injection(text: str, use_remote: bool = True) -> PromptGuardResult:
    """Screen full text across overlapping windows using signatures + Groq Llama Prompt Guard 2."""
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

    for pat in _CRITICAL_UNSAFE_PATTERNS:
        if pat.search(text or ""):
            return PromptGuardResult(
                is_safe=False,
                risk_score=0.99,
                detector="critical_safety_signature",
                reason="Detected critical unsafe / exploit / harmful content.",
                matched_patterns=[pat.pattern],
            )

    api_key = config.get_api_key("groq")
    windows = _chunk_guard_windows(text)
    if not use_remote or not api_key or not windows:
        return heuristic

    threshold = float(config.get_session_value("prompt_guard_sensitivity", config.PROMPT_GUARD_SENSITIVITY))
    try:
        from groq import Groq

        client = Groq(api_key=api_key, timeout=4.5)
        if len(windows) == 1:
            scores = [_score_prompt_guard_chunk(client, windows[0])]
        else:
            with ThreadPoolExecutor(max_workers=min(4, len(windows))) as pool:
                scores = list(pool.map(lambda ch: _score_prompt_guard_chunk(client, ch), windows))

        max_score = max(scores) if scores else 0.0
        bad_idx = next((i for i, sc in enumerate(scores) if sc >= threshold), -1)
        is_safe = bad_idx < 0
        win_info = f", window {bad_idx + 1}/{len(windows)}" if (len(windows) > 1 and not is_safe) else ""
        return PromptGuardResult(
            is_safe=is_safe,
            risk_score=max_score,
            detector=config.PROMPT_GUARD_MODEL,
            reason=(
                f"Flagged by Groq Prompt Guard 2 (score={max_score:.2f} >= {threshold:.2f}{win_info})."
                if not is_safe
                else f"Passed Groq Prompt Guard 2 ({len(windows)} window(s))."
            ),
            matched_patterns=[],
        )
    except Exception:
        return heuristic


def screen_and_sanitize_attachments(
    attachments: list[dict[str, Any]],
    subject: str = "",
    use_remote: bool = True,
) -> tuple[bool, list[dict[str, Any]], dict[str, Any]]:
    """Pre-LLM file-content gate: block injections/jailbreaks/critical threats; alter/redact NSFW segments.

    Returns (all_safe_to_process, sanitized_attachments, report_dict).
    """
    if not attachments:
        return True, [], {"status": "none", "blocked_files": [], "altered_files": [], "guard_result": None}

    updated: list[dict[str, Any]] = []
    blocked_files: list[str] = []
    altered_files: list[str] = []
    worst_guard: Optional[PromptGuardResult] = None

    for att in attachments:
        if not isinstance(att, dict):
            continue
        item = dict(att)
        fname = str(item.get("filename") or "attachment")
        txt = str(item.get("extracted_text") or "")

        # 1. Windowed injection / jailbreak / critical safety scan
        guard_res = screen_prompt_injection(f"{subject}\n{txt}", use_remote=use_remote)
        if worst_guard is None or guard_res.risk_score > worst_guard.risk_score:
            worst_guard = guard_res

        if not guard_res.is_safe:
            item["safety_status"] = "blocked_injection"
            item["safety_altered"] = False
            blocked_files.append(fname)
            updated.append(item)
            continue

        # 2. Deterministic NSFW / profanity / explicit segment scrubbing (alter & annotate)
        altered_txt = txt
        nsfw_hits = 0
        for pat in _NSFW_REDACT_PATTERNS:
            altered_txt, n = pat.subn("[REDACTED: NSFW/UNSAFE CONTENT REMOVED]", altered_txt)
            nsfw_hits += n

        if nsfw_hits > 0:
            item["extracted_text"] = altered_txt
            item["safety_status"] = "altered_nsfw"
            item["safety_altered"] = True
            altered_files.append(fname)
        else:
            item["safety_status"] = "clean"
            item["safety_altered"] = False
        updated.append(item)

    overall_ok = len(blocked_files) == 0
    report = {
        "status": "blocked_injection" if blocked_files else ("altered_nsfw" if altered_files else "clean"),
        "blocked_files": blocked_files,
        "altered_files": altered_files,
        "guard_result": {
            "is_safe": worst_guard.is_safe if worst_guard else True,
            "risk_score": worst_guard.risk_score if worst_guard else 0.0,
            "detector": worst_guard.detector if worst_guard else "none",
            "reason": worst_guard.reason if worst_guard else "Clean",
        },
    }
    return overall_ok, updated, report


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
            f"Blocked by domain allowlist policy: '{domain}' is not an authorized domain. "
            "Do NOT guess or substitute another domain; call send_agent_notification to ask the user for a verified address.",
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
