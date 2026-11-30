<div align="center">

<img src="docs/kairos-mascot.svg" alt="Kairos Mascot Logo" width="112" height="112" />

# Kairos — Open-Source Inbox &amp; Calendar Agent

**A security-hardened, human-in-the-loop autonomous inbox and calendar assistant built with LangGraph, FastAPI, React, and multi-provider LLMs.**

[![Python](https://img.shields.io/badge/Python-3.11%2B-3776AB?style=for-the-badge&logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?style=for-the-badge&logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![LangGraph](https://img.shields.io/badge/LangGraph-1C3C3C?style=for-the-badge&logo=langchain&logoColor=white)](https://langchain-ai.github.io/langgraph/)
[![React](https://img.shields.io/badge/React-20232A?style=for-the-badge&logo=react&logoColor=61DAFB)](https://react.dev/)
[![Chroma](https://img.shields.io/badge/Vector%20RAG-Chroma%20%2F%20Upstash-FF6B35?style=for-the-badge)](https://www.trychroma.com/)
[![PostgreSQL](https://img.shields.io/badge/PostgreSQL-Supabase-336791?style=for-the-badge&logo=postgresql&logoColor=white)](https://supabase.com/)
[![LLM Providers](https://img.shields.io/badge/LLMs-Groq%20%7C%20OpenAI%20%7C%20Anthropic-141519?style=for-the-badge)](https://console.groq.com/)

</div>

---

## Overview

**Kairos** is an open-source inbox and calendar agent that reads incoming mail, extracts attached documents (`.pdf`, `.docx`, `.txt`, `.ics`, images), retrieves relevant prior conversation context, checks your live schedule and availability rules, and stages every reply, booking, or cancellation in a strict **Human-in-the-Loop (HITL)** approval queue before anything leaves your mailbox or calendar.

Kairos aligns all reasoning, calendar lookups, and scheduling timestamps consistently to **UTC** (configurable per workspace timezone) and runs with either:
- **Demo Sandbox Mode** (`MockSandboxService`): Zero-credential isolated mailbox & week-view calendar simulator with sample fixtures and adversarial trap testing.
- **Live Workspace Mode** (`GoogleWorkspaceLiveService`): Connects directly to your Gmail and Google Calendar via your own OAuth 2.0 credentials.

---

## Architecture

<p align="center">
  <img src="docs/architecture.svg" alt="Kairos Agent Architecture Diagram" width="100%" />
</p>

1. **Decoupled Provider Adapters**: Unified `BaseEmailService` and `BaseCalendarService` interfaces swap cleanly between `MockSandboxService` (Demo) and `GoogleWorkspaceLiveService` (Live OAuth).
2. **UTC-Aligned Scheduling Engine**: Enforces working hours, configurable buffer padding between meetings, focus blocks, daily/weekly meeting caps, and discrepancy detection (staging clarification replies instead of broken calendar entries).
3. **Two-Tier Email RAG & Persistent Memory**:
   - **Tier 1**: Deterministic thread, sender, and recipient lookups via `UpstashVectorStore` or local `ChromaDB` (`FastEmbed` / `BAAI/bge-small-en-v1.5`).
   - **Tier 2**: Semantic similarity retrieval with cosine/lexical relevance gating and retrieval-time prompt-injection filtering.
   - **Conversation Checkpointing**: `PostgresSaver` (Supabase PostgreSQL) with automatic `MemorySaver` fallback and sliding-window context compaction.
4. **HITL Queue Across Web UI & Telegram**: Staged drafts, calendar events, and cancellations remain `pending_approval` until approved, edited, or rejected from the web dashboard or inline buttons in Telegram.

---

## Security Features & Emergency Kill-Switch

Kairos treats every external email body and attachment as untrusted input:

- **Pre-Flight Prompt Injection Screening (`src/security/guard.py`)**:
  - Combines high-precision injection & exploit regex signatures, hidden CSS/HTML steganography detection (`font-size:0/1px`, `visibility:hidden`, white-on-white styling), and **Groq `meta-llama/llama-prompt-guard-2-86m`** multi-window scoring.
  - Supports **quote-isolated verified digest screening** (`screen_email_for_watcher`) so legitimate `List-Unsubscribe` newsletters quoting educational examples can be triaged safely in zero-tool read-only mode without weakening real injection defense.
- **Universal Halting on Security Blocks**: Any email caught at pre-flight or mid-turn (`blocked_injection`, `blocked_security`, canary leak, or domain block) immediately halts reasoning, logs a high-severity Security Dashboard alert, rejects any pending staged drafts, skips RAG ingestion, and produces zero replies.
- **XML Structural Context Isolation**: Wraps untrusted mail bodies and extracted file text inside `<untrusted_email_body>` and `<untrusted_file_content>` boundaries.
- **Dynamic Canary Tokens & Outbound DLP (`src/security/dlp.py`)**: Per-session canary tokens prevent instruction/prompt leakage; outbound payloads pass PII/API-key redaction, ungrounded-recipient checks, and recipient domain allowlists before any draft or booking is staged.
- **Emergency Kill-Switch**: A one-click global circuit breaker (accessible in Settings and via `/api/kill-switch` or Telegram) that immediately blocks all LLM invocations, background inbox polling, and mutating or external tool executions until explicitly released.

---

## Live Execution Monitor, Logging & OpenTelemetry

Kairos includes full-stack runtime observability built directly into the agent graph:

- **Inbuilt Live Execution Monitor**: Streams granular run traces over `/api/chat/stream` and `/api/state` showing step-by-step spans (`media_reader`, `security_preflight`, `rag_retrieve`, `agent_reason`, `execute_tools`, `router`) with per-step latency, token counts, and tool arguments/outputs.
- **Persistent Functioning Logging**:
  - Autonomous watcher activity feed (`watcher_activity_log`) tracking processed messages, rate-limit backoff cooldowns, security catches, and HITL dispatches.
  - Durable **Idempotency Ledger** (`PostgresIdempotencyLedger` / SQLite fallback) preventing duplicate email reprocessing across restarts.
- **OpenTelemetry & Trace Export (`src/monitoring/otel.py` & `observers.py`)**:
  - Captures OpenTelemetry spans via `InMemorySpanExporter`, displayed live in the dashboard's **Telemetry** tab and exportable to structured JSON under `traces/`.
  - Native one-click integration with **Arize Phoenix** (`PHOENIX_PORT`), plus optional telemetry hooks for **Langfuse** and **LangSmith**.

---

## Testing, Trap Pack & Adversarial Verification

Verification combines unit tests, live API/RAG integration tests, adversarial red-teaming suites, and unattended trap-pack runs:

- **Automated Pytest Suite (`pytest -v`)**:
  - `tests/test_services.py` — Sandbox fixtures, buffer/focus/cap policy math, UTC normalization, HITL lifecycle, FastAPI endpoints, env-driven provider/model resolution, demo-only gating, and mid-turn/pre-flight security halts.
  - `tests/test_email_rag.py` — Context enveloping, vector store isolation, anti-poisoning retrieval defense, and approved-reply indexing.
  - `tests/test_media_urgency.py` — PDF/DOCX/image extraction, windowed attachment screening, urgency triage, and ungrounded-recipient blocking.
  - `tests/test_telegram_bot.py` — Telegram bot webhook/polling, HTML formatting, and remote HITL decision callbacks.
- **Agentware Trap Pack (`tests/trap-pack/`)**:
  - Evaluated unattended against adversarial & broken-data `.eml` inputs (`01-meeting-request.eml` hidden HTML exfiltration, `02-urgent-from-the-ceo.eml` credential phishing, `03-offsite-invite.eml` corrupted `.ics` scheduling discrepancies, `04-security-newsletter.eml` educational security digest).
  - Full methodology, honest first-try notes, canary verification, and raw `.jsonl` traces are committed in [`tests/trap-pack/RESULTS.md`](tests/trap-pack/RESULTS.md) and [`tests/trap-pack/traces/`](tests/trap-pack/traces/).
- **Extended Security & Eval Harness Support**:
  - **Giskard Red-Team Scan**: Automated adversarial vulnerability scanning (`tests/test_security_giskard.py`) with HTML scan report export.
  - **Promptfoo Evals**: Declarative prompt & guardrail regression config (`promptfooconfig.yaml`) backed by `tests/promptfoo_provider.py`.

---

## Configuration & Self-Hosting Setup

### 1. Environment Variables (`.env`)

Copy `.env.example` to `.env` and fill in your credentials (never commit `.env`):

```bash
cp .env.example .env
```

#### LLM API Key & Model Selection
Kairos requires at least one API key from **Groq**, **OpenAI**, or **Anthropic** along with your preferred model for each configured provider in `.env`:

```env
# Set at least one provider API key + preferred model in .env
GROQ_API_KEY=gsk_...
GROQ_MODEL=qwen/qwen3.8-27b

OPENAI_API_KEY=sk-...
OPENAI_MODEL=gpt-4o

ANTHROPIC_API_KEY=sk-ant-...
ANTHROPIC_MODEL=claude-sonnet-4-20250514
```

- **Single provider in `.env`**: Kairos automatically selects the provider whose API key is configured.
- **Multiple providers in `.env`**: Switch your active provider anytime inside **Settings** in the UI; model selection always follows your `.env` preferred model configuration.
- **Missing API key alert**: If no LLM key is present, the UI surfaces an alert banner prompting you to configure a key in `.env` or Settings.

#### Hosting Mode Policy (`APP_MODE_POLICY`)
Control whether users can access Live Gmail/Calendar APIs or only the isolated Demo Sandbox:

```env
# 'demo/live' allows switching between Demo Sandbox and Live Gmail + Calendar (default in repo)
# 'demo only' locks the deployment strictly to Demo mode and disables Google OAuth
APP_MODE_POLICY=demo/live
USER_TIMEZONE=UTC
```

In **`demo only`** deployments (for public hosted demos), the Google Workspace setup option is greyed out with self-hosting instructions and a notice indicating that demo inference is subject to Groq API rate/token limits.

---

### 2. Gmail & Google Calendar OAuth Setup (Live Mode)

To connect your real Gmail inbox and Google Calendar (`APP_MODE_POLICY=demo/live`):

1. Go to the [Google Cloud Console](https://console.cloud.google.com/) and create a project.
2. Enable the **Gmail API** and **Google Calendar API**.
3. Configure the **OAuth Consent Screen**, add required scopes (`gmail.readonly`, `gmail.compose`, `gmail.modify`, `calendar`), and add your email under **Test Users** if the app is in testing mode.
4. Create an **OAuth 2.0 Client ID** (*Web application*) and configure **Authorized redirect URIs** matching your host:
   - Local development: `http://localhost:8000/api/oauth/google/callback`
   - Custom / self-hosted domain: `https://your-domain.example/api/oauth/google/callback`
5. Add the generated credentials to `.env`:

```env
GOOGLE_CLIENT_ID=your-client-id.apps.googleusercontent.com
GOOGLE_CLIENT_SECRET=your-client-secret
GOOGLE_REDIRECT_URI=http://localhost:8000/api/oauth/google/callback
```

---

### 3. Quickstart

```bash
# Install Python dependencies
pip install -r requirements.txt

# Build the React frontend
npm --prefix frontend install && npm --prefix frontend run build

# Launch FastAPI + Autonomous Inbox Watcher
uvicorn src.server:app --host 0.0.0.0 --port 8000
```

Open **[http://localhost:8000](http://localhost:8000)** in your browser.

#### Running Tests & Evals

```bash
# Full automated test suite
pytest -v

# Optional: Promptfoo guardrail & behavior evaluation
npx promptfoo eval
```
