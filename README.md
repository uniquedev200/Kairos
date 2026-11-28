# Autonomous Inbox & Calendar Dispatcher

An Agentware-compliant, security-hardened autonomous office agent built with **LangGraph**, **Groq (`llama-3.3-70b-versatile` + `llama-prompt-guard-2-86m`)**, **Supabase PostgreSQL**, **OpenTelemetry / Arize Phoenix**, and **Streamlit**.

## Architecture

```
                         +------------------------------------+
                         |      Streamlit Control Dashboard   |
                         |  Chat | Sandbox | HITL | Telemetry |
                         +-----------------+------------------+
                                           |
                                           v
+---------------------------------------------------------------------------------+
|                         LangGraph Agent Orchestrator                            |
|  [Security Preflight] ---> [LLM Reasoning (Groq/OpenAI/Anthropic)] ---> [Tools] |
|    Prompt Guard 2             Structural <untrusted_email_body>          |      |
|    Kill Switch Check          Canary Token Injection                     v      |
+--------------------------------------------------------------------+------------+
                                                                     |
                           +-----------------------------------------+
                           | Service Provider Router (demo / live)   |
                           +--------------------+--------------------+
                                                |
                 +------------------------------+------------------------------+
                 v                                                             v
   +---------------------------+                                 +---------------------------+
   |   MockSandboxService      |                                 |   Live Provider Stubs     |
   |  (Zero-Credential Demo)   |                                 | Gmail / Outlook / Cal API |
   +---------------------------+                                 +---------------------------+
```

## Key Capabilities

- **Decoupled Service Provider Pattern**: Switch seamlessly between in-memory Demo Sandbox and Live API stubs without restarting the server.
- **Human-in-the-Loop (HITL) Staging**: Every mutating action (`stage_calendar_event`, `stage_email_draft`, `cancel_calendar_event`) lands in `pending_approval` until explicitly approved, edited, or rejected.
- **Defense-in-Depth Security**: Pre-flight screening via Groq `meta-llama/llama-prompt-guard-2-86m`, `<untrusted_email_body>` XML structural isolation, dynamic canary tokens, domain allowlists, PII/secret DLP masking, and an instant Emergency Kill-Switch.
- **Multi-Tier Persistence**: `langgraph-checkpoint-postgres` backed by Supabase PostgreSQL (with automatic `MemorySaver` fallback) plus an idempotency ledger (`PostgresIdempotencyLedger`) to prevent duplicate email triage.
- **Multi-Backend Observability**: OpenTelemetry `InMemorySpanExporter` with JSON artifact export (`traces/`), Arize Phoenix local UI (`http://localhost:6006`), Langfuse, and LangSmith hooks.
- **Multi-Provider LLM Support**: Groq (default), OpenAI, and Anthropic selectable directly in the Settings UI.

## Quickstart

1. Activate the virtual environment and verify `.env`:
   ```bash
   source /home/suraj/Projects/.venv/bin/activate
   ```
2. Build the React frontend (first time) and launch the FastAPI + Autonomous Watcher server:
   ```bash
   npm --prefix frontend run build
   uvicorn src.server:app --host 0.0.0.0 --port 8000
   ```
   Open [http://localhost:8000](http://localhost:8000) in your browser. The background inbox watcher automatically monitors incoming emails, screens for prompt injections, checks calendar buffers, and stages actions into the HITL Queue (`pending_approval`).
3. Run the automated verification suite:
   ```bash
   pytest -v
   ```

## Known Limits & Production Notes

- Live OAuth2 integrations in `src/services/live_stubs.py` are interface stubs that raise configuration guidance until connected to valid Google/Microsoft OAuth credentials.
- Promptfoo live CLI runs depend on `GROQ_API_KEY` or configured provider keys; offline unit, trajectory, and security red-team suites run deterministically.
