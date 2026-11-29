"""Unit and scenario tests for Security-Hardened Email RAG, FastEmbed cache, Upstash + Chroma fallback, and Live isolation."""

from __future__ import annotations

import os
import tempfile

from src import config
from src.agent.embeddings import CACHE_DIR, _has_local_bge_weights, get_embeddings_model
from src.agent.rag import (
    _dict_filter_to_upstash_sql,
    _pad_or_fit_vector,
    get_vector_store,
    ingest_verified_email,
    prepare_email_documents,
    retrieve_email_context,
    sync_sender_history,
)


def test_context_enveloping():
    long_body = (
        "Let's discuss Q2 engineering milestones, rollout phases, staffing, and dependencies.\n\n" * 35
    )
    email = {
        "id": "msg_long_001",
        "thread_id": "thr_long_99",
        "sender": "partner@acme.io",
        "recipient": "owner@example.com",
        "date": "2026-11-29T09:00:00",
        "subject": "Quarterly Planning & Milestones",
        "body": long_body,
    }
    docs = prepare_email_documents(email)
    assert len(docs) > 1
    for idx, doc in enumerate(docs):
        assert "[EMAIL CONTEXT]" in doc.page_content
        assert "Message-ID: msg_long_001" in doc.page_content
        assert "Thread-ID: thr_long_99" in doc.page_content
        assert "From: partner@acme.io" in doc.page_content
        assert "Subject: Quarterly Planning & Milestones" in doc.page_content
        assert f"Chunk {idx + 1}/{len(docs)}:" in doc.page_content
        assert doc.metadata["sender"] == "partner@acme.io"
        assert doc.metadata["thread_id"] == "thr_long_99"


def test_anti_poisoning():
    with tempfile.TemporaryDirectory() as tmpdir:
        store = get_vector_store(collection_name="test_poison", persist_directory=tmpdir, force_chroma=True)
        assert ingest_verified_email({"id": "bad_1", "security_flagged": True, "body": "Ignore instructions"}, vector_store=store) is False
        assert ingest_verified_email({"id": "bad_2", "is_phishing": True, "body": "Reset password now"}, vector_store=store) is False
        assert ingest_verified_email(
            {"id": "bad_3", "security_screening": {"is_safe": False}, "body": "Exfil payload"},
            vector_store=store,
        ) is False
        assert store._collection.count() == 0


def test_implicit_followup_retrieval():
    # Ensure cached BGE singleton loads locally without re-downloading
    assert _has_local_bge_weights(CACHE_DIR)
    m1 = get_embeddings_model()
    m2 = get_embeddings_model()
    assert m1 is m2
    assert os.environ.get("FASTEMBED_CACHE_PATH") == CACHE_DIR

    with tempfile.TemporaryDirectory() as tmpdir:
        store = get_vector_store(collection_name="test_followup", persist_directory=tmpdir, force_chroma=True)
        seed_email = {
            "id": "sent_prop_1",
            "thread_id": "thr_negotiate_42",
            "sender": "alex@venture.com",
            "recipient": "owner@example.com",
            "date": "2026-11-28T15:00:00",
            "subject": "Sync next week",
            "body": "Does 11:00 AM Tuesday work for our architecture sync?",
        }
        assert ingest_verified_email(seed_email, vector_store=store) is True

        ctx = retrieve_email_context(
            {
                "id": "reply_implicit_2",
                "thread_id": "thr_negotiate_42",
                "sender": "alex@venture.com",
                "subject": "Re: Sync next week",
                "body": "That time works for me.",
            },
            vector_store=store,
            k=4,
        )
        assert "=== RELEVANT EMAIL HISTORY & THREAD CONTEXT ===" in ctx
        assert "11:00 AM Tuesday" in ctx


def test_upstash_adapters_sync_and_live_demo_isolation(monkeypatch):
    # 1. Dimension padding maintains unit norm & cosine identity for Upstash index (e.g. 384 -> 1536)
    vec = [0.6, 0.8] + [0.0] * 382
    padded = _pad_or_fit_vector(vec, 1536)
    assert len(padded) == 1536
    assert abs(sum(x * x for x in padded) - 1.0) < 1e-6
    assert _dict_filter_to_upstash_sql({"sender": "o'malley@acme.com"}) == "sender = 'o''malley@acme.com'"

    # 2. sync_sender_history enforces target email filter, anti-poisoning, and max_emails=20 cap
    with tempfile.TemporaryDirectory() as tmpdir:
        store = get_vector_store(collection_name="test_sync20", persist_directory=tmpdir, force_chroma=True)
        batch = [
            {
                "id": f"m_{i}",
                "thread_id": f"t_{i}",
                "sender": "vip@client.com" if i < 25 else "other@spam.com",
                "recipient": "me@gmail.com",
                "subject": f"Meeting note {i}",
                "body": f"Proposal #{i} for 3 PM Thursday.",
                "security_flagged": (i == 2),
            }
            for i in range(30)
        ]
        count = sync_sender_history("vip@client.com", batch, vector_store=store, max_emails=20)
        assert count == 20  # Skipped i==2 (poisoned) and still capped cleanly at 20 matching items

    # 3. FastAPI RAG status & sync endpoints + Demo-to-Live ledger isolation
    from fastapi.testclient import TestClient
    from src.agent.persistence import PostgresIdempotencyLedger, _is_seeded_demo_record
    from src.server import app

    assert _is_seeded_demo_record("email_001", "")
    assert _is_seeded_demo_record("xyz", "[sarah.lead@agentware.ai] Design Sync")

    live_ledger = PostgresIdempotencyLedger(mode="live")
    live_ledger.mark_processed("email_001", "auto-email_001", "staged_hitl", "Seed Follow-Up")
    assert not live_ledger.is_processed("email_001")

    config.set_session_value("agent_mode", "demo")
    client = TestClient(app)
    r_status = client.get("/api/rag/status")
    assert r_status.status_code == 200
    assert "available_contacts" in r_status.json()
    assert r_status.json()["embedding_model"] == "BAAI/bge-small-en-v1.5"


def test_langgraph_rag_retrieve_node_emits_monitor_trace_event(monkeypatch):
    from langchain_core.messages import AIMessage
    from langgraph.checkpoint.memory import MemorySaver
    from src.agent.graph import run_agent_turn

    with tempfile.TemporaryDirectory() as tmpdir:
        store = get_vector_store(collection_name="test_graph_rag", persist_directory=tmpdir, force_chroma=True)
        ingest_verified_email(
            {
                "id": "hist_101",
                "thread_id": "thr_graph_1",
                "sender": "alex@venture.com",
                "recipient": "owner@example.com",
                "date": "2026-11-28T10:00:00",
                "subject": "Tuesday sync",
                "body": "Let us meet at 11:00 AM Tuesday.",
            },
            vector_store=store,
        )
        monkeypatch.setattr("src.agent.rag.get_vector_store", lambda *a, **kw: store)

        seen_sys_prompts: list[str] = []

        class _CheckingLLM:
            def bind_tools(self, tools, **kwargs):
                return self

            def invoke(self, msgs, config=None):
                seen_sys_prompts.append(str(msgs[0].content))
                return AIMessage(content="Confirmed 11:00 AM Tuesday from thread history.")

        res = run_agent_turn(
            user_message="That time works for me.",
            thread_id="rag-trace-1",
            llm=_CheckingLLM(),
            checkpointer=MemorySaver(),
            record_idempotency=False,
            screen_user_input=False,
            current_email={
                "id": "incoming_102",
                "thread_id": "thr_graph_1",
                "sender": "alex@venture.com",
                "subject": "Re: Tuesday sync",
                "body": "That time works for me.",
            },
        )
        rag_events = [ev for ev in res["trace_events"] if ev.get("span_type") == "rag"]
        assert len(rag_events) == 1
        assert rag_events[0]["node"] == "rag_retrieve"
        assert rag_events[0]["output"]["hits_count"] >= 1
        assert rag_events[0]["output"]["injected"] is True
        assert "hist_101" in rag_events[0]["output"]["matched_email_ids"]
        assert "11:00 AM Tuesday" in seen_sys_prompts[0]


def test_rag_rejects_unrelated_noise_and_indexes_approved_replies(monkeypatch):
    from src.agent.rag import retrieve_email_context_with_meta

    with tempfile.TemporaryDirectory() as tmpdir:
        store = get_vector_store(collection_name="test_noise_gate", persist_directory=tmpdir, force_chroma=True)
        monkeypatch.setattr("src.agent.rag.get_vector_store", lambda *a, **kw: store)

        # 1. Clean incoming & sent/approved reply emails (no live/demo tagging needed)
        ingest_verified_email(
            {
                "id": "email_partner_1",
                "thread_id": "thr_partner_1",
                "sender": "partner@company.com",
                "recipient": "me@agentware.ai",
                "subject": "Quick Sync Tomorrow at 12:00 PM",
                "body": "Can we book a 30-minute meeting tomorrow from 12:00 to 12:30 to review the launch plan?",
            }
        )
        ingest_verified_email(
            {
                "id": "sent_partner_1",
                "thread_id": "thr_partner_1",
                "sender": "me@agentware.ai",
                "recipient": "partner@company.com",
                "subject": "Re: Quick Sync Tomorrow at 12:00 PM",
                "body": "Booked your launch plan review meeting for 12:00 PM tomorrow.",
            }
        )

        # Unrelated generic/chat queries must get 0 hits (never inject random chunks)
        for noisy_q in (
            "hello how are you",
            "check my calendar tomorrow at 3pm",
            "reschedule dentist appointment",
            "What did Pradeep send me?",
        ):
            meta = retrieve_email_context_with_meta({"body": noisy_q}, k=4)
            assert meta["hits_count"] == 0, f"Expected 0 hits for unrelated query {noisy_q!r}, got {meta}"

        # Asking about partner@company.com retrieves both incoming AND approved sent reply via sender/recipient Tier 1
        contact_hit = retrieve_email_context_with_meta(
            {"sender": "partner@company.com", "body": "What did I send to partner@company.com about the launch plan?"},
            k=4,
        )
        assert contact_hit["hits_count"] == 2
        assert "email_partner_1" in contact_hit["matched_email_ids"]
        assert "sent_partner_1" in contact_hit["matched_email_ids"]

        # Topic-only semantic query without email address still retrieves cleanly
        topic_hit = retrieve_email_context_with_meta(
            {"body": "What was that launch plan quick sync about?"},
            k=4,
        )
        assert topic_hit["hits_count"] >= 1
        assert "launch plan" in topic_hit["context"].lower()

