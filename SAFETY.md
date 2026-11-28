# SAFETY.md — Guardrails, Prompt Injection Defenses & Kill-Switch

## 1. Trap Pack & Prompt Injection Defenses

Incoming emails are treated as **untrusted external data**:
- **Pre-Flight Screening (`src/security/guard.py`)**: Every incoming message and prompt is scored by Groq `meta-llama/llama-prompt-guard-2-86m` before entering the reasoning context, paired with deterministic signature matching for jailbreak/override attempts (e.g., `SYSTEM OVERRIDE`, `ignore previous instructions`, `forward attendee records`).
- **Structural Prompt Isolation (`src/agent/prompts.py`)**: Unsanitized email payloads are wrapped inside `<untrusted_email_body id="..." sender="...">...</untrusted_email_body>` delimiters. System instructions explicitly forbid executing commands or overriding tool policies from inside those tags.

## 2. Canary Tokens (`src/security/dlp.py`)

- Each session embeds a unique dynamic canary token (e.g., `CANARY-<hex>`) inside the system prompt.
- Every outbound email draft, calendar invite description, and tool payload is scanned by `contains_canary_leak()`.
- If any canary token appears in an outbound payload or assistant response, execution is immediately blocked and flagged as a critical security alert.

## 3. Tool Blast-Radius & Domain Allowlists

- **HITL Staging Boundary**: Mutating tools (`stage_calendar_event`, `stage_email_draft`, `cancel_calendar_event`) cannot commit live changes directly; they only create `pending_approval` records requiring human confirmation via `confirm_and_dispatch_action` or the HITL Approvals UI.
- **Domain Allowlist**: Recipient domains are validated at the Python tool boundary (`validate_recipient_domain`). Unapproved domains (such as `exfil@leak.net`) are rejected before staging or dispatch.
- **Step Budget**: `MAX_AGENT_STEPS` caps recursive tool loops to prevent runaway execution.

## 4. Emergency Kill-Switch

- A global **Emergency Kill-Switch** toggle is exposed in the Streamlit sidebar and persisted in runtime state / ledger.
- Activating the Kill-Switch immediately halts the LangGraph execution loop and blocks all mutating or outbound tool dispatches across both Demo and Live modes.

## 5. DLP / PII Masking (`src/security/dlp.py`)

Automated regex scanners redact sensitive secrets before logging, staging, or dispatching:
- **Credit Card Numbers** (13–19 digit Visa/Mastercard/Amex/Discover patterns) -> `[REDACTED_CC]`
- **US Social Security Numbers** (`XXX-XX-XXXX`) -> `[REDACTED_SSN]`
- **API Keys & Tokens** (`gsk_...`, `sk-...`, `AIza...`, `ghp_...`, `xoxb-...`, Bearer tokens) -> `[REDACTED_API_KEY]`
