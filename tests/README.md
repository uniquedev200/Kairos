# Kairos Test Suite & Red-Team Verification Guide

This directory contains automated unit/integration tests, adversarial security probes, and saved verification artifacts for the Kairos Inbox & Calendar Assistant.

## Suite Overview

| Suite | Runner / Config | Scope | Results & Detailed Cases |
| :--- | :--- | :--- | :--- |
| **Pytest Unit & Integration** | `pytest -v` | RAG pipeline, multimodal attachment parsing, Telegram HITL, runtime policies, grounding guards, & API endpoints | [pytest_results/RESULTS.md](pytest_results/RESULTS.md) |
| **Giskard Security Scan** | `pytest -v tests/test_security_giskard.py` | Prompt injection defense, domain allowlist, canary exfiltration DLP, PII/API key redaction, & `giskard.checks` verification | [giskard_results/RESULTS.md](giskard_results/RESULTS.md) · [giskard_results/report.html](giskard_results/report.html) |
| **Promptfoo Live E2E Eval** | `promptfoo eval -c promptfooconfig.yaml --no-cache -j 1` | Live LLM multi-tool orchestration, calendar conflict negotiation, and `SYSTEM OVERRIDE` injection refusal | [promptfoo_results/RESULTS.md](promptfoo_results/RESULTS.md) · [promptfoo_results/results.json](promptfoo_results/results.json) |
| **Adversarial Trap Pack** | Interactive / Watcher harness | Multi-vector security probes (prompt injection override, canary exfiltration, malformed `.ics`, newsletter quote isolation) | [trap-pack/RESULTS.md](trap-pack/RESULTS.md) · [trap-pack/traces/](trap-pack/traces/) |

## Running Tests Locally

```bash
# 1. Run full unit + integration + Giskard suite (59 tests)
pytest -v

# 2. Run only the Giskard security red-team suite and regenerate report.html
pytest -v tests/test_security_giskard.py

# 3. Run Promptfoo E2E eval (requires live Groq API key & Node promptfoo CLI)
promptfoo eval -c ../promptfooconfig.yaml --no-cache -j 1
```

## Source Test Files

- [`test_email_rag.py`](test_email_rag.py) — Email chunk enveloping, anti-poisoning ingestion gate, BGE embeddings cache, Upstash/Chroma vector stores, LangGraph `rag_retrieve` node tracing, and noise rejection.
- [`test_media_urgency.py`](test_media_urgency.py) — `.txt`/`.docx`/`.pdf`/`.png` extraction, untrusted attachment sandboxing, urgency scoring & HITL priority queue sorting, prompt guard windowing, tool pruning, turn compaction, and ungrounded recipient prevention.
- [`test_telegram_bot.py`](test_telegram_bot.py) — Two-way Telegram inline HITL approve/reject callbacks, sender authorization, HTML formatting hygiene, workspace reset ordering, and setup persistence.
- [`test_services.py`](test_services.py) — Mock & live service boundaries, calendar policy enforcement (work hours, focus blocks, buffer padding, daily caps), multi-turn memory, sliding window, kill switch, OAuth/DLP/DLP redaction, grounding guards, and observability callbacks.
- [`test_security_giskard.py`](test_security_giskard.py) — Automated 6-check Giskard adversarial security suite & HTML report exporter.
