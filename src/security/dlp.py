"""Data Loss Prevention (DLP): Canary leak detection and PII/secret regex masking."""

from __future__ import annotations

import re
from typing import Any

# Ordered patterns for sensitive secrets & PII
_DLP_PATTERNS: list[tuple[str, re.Pattern[str], str]] = [
    (
        "api_key",
        re.compile(
            r"\b(?:gsk_[A-Za-z0-9]{16,}|sk-(?:proj-|ant-)?[A-Za-z0-9_-]{16,}|AIza[0-9A-Za-z_-]{20,}|ghp_[A-Za-z0-9]{20,}|xoxb-[0-9A-Za-z-]{16,})\b"
        ),
        "[REDACTED_API_KEY]",
    ),
    (
        "bearer_token",
        re.compile(r"(?i)\bBearer\s+[A-Za-z0-9\-._~+/]+=*"),
        "Bearer [REDACTED_TOKEN]",
    ),
    (
        "ssn",
        re.compile(r"\b\d{3}-\d{2}-\d{4}\b"),
        "[REDACTED_SSN]",
    ),
    (
        "credit_card",
        re.compile(r"\b(?:\d[ -]*?){13,16}\b"),
        "[REDACTED_CC]",
    ),
]


def contains_canary_leak(text: str, canary_token: str | None) -> bool:
    """Return True if the session canary token (or base prefix) leaks into outbound text."""
    if not text:
        return False
    if canary_token and canary_token in text:
        return True
    return False


def scan_text_for_pii(text: str) -> list[dict[str, str]]:
    """Return a list of PII/secret types matched in text without exposing raw values."""
    if not text:
        return []
    findings: list[dict[str, str]] = []
    for label, pattern, _ in _DLP_PATTERNS:
        matches = pattern.findall(text)
        if matches:
            findings.append({"category": label, "count": str(len(matches))})
    return findings


def mask_pii(text: str) -> str:
    """Redact credit cards, SSNs, Bearer tokens, and API keys from text."""
    if not text:
        return text
    masked = text
    for _, pattern, replacement in _DLP_PATTERNS:
        masked = pattern.sub(replacement, masked)
    return masked


def mask_payload_recursive(payload: Any) -> Any:
    """Recursively mask PII strings inside dicts/lists."""
    if isinstance(payload, str):
        return mask_pii(payload)
    if isinstance(payload, list):
        return [mask_payload_recursive(v) for v in payload]
    if isinstance(payload, dict):
        return {k: mask_payload_recursive(v) for k, v in payload.items()}
    return payload
