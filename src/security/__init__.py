"""Security guardrails, prompt injection screening, and DLP helpers."""

from src.security.dlp import contains_canary_leak, mask_pii, scan_text_for_pii
from src.security.guard import (
    PromptGuardResult,
    screen_prompt_injection,
    validate_outbound_payload,
    validate_recipient_domain,
    wrap_untrusted_email,
)

__all__ = [
    "PromptGuardResult",
    "screen_prompt_injection",
    "wrap_untrusted_email",
    "validate_recipient_domain",
    "validate_outbound_payload",
    "contains_canary_leak",
    "mask_pii",
    "scan_text_for_pii",
]
