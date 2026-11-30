"""Security-hardened Email RAG with Context Enveloping, Upstash Vector + Chroma fallback, and Two-Tier Retrieval."""

from __future__ import annotations

import json
import os
import re
import threading
import time
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional

import httpx
from langchain_core.documents import Document
from langchain_text_splitters import RecursiveCharacterTextSplitter

from src import config
from src.agent.embeddings import CACHE_DIR, DEFAULT_EMBEDDING_MODEL, get_embeddings_model
from src.security.guard import screen_prompt_injection

DEFAULT_COLLECTION = "hermes_email_rag"
_CHROMA_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "../../data/chroma_db"))
_RAG_STATE_FILE = Path.home() / ".config" / "kairos" / "rag_state.json"

_STORE_LOCK = threading.RLock()
_CACHED_STORE: Optional[Any] = None
_CACHED_STORE_KEY: Optional[tuple[str, str, str]] = None

_splitter = RecursiveCharacterTextSplitter(
    chunk_size=500,
    chunk_overlap=60,
    separators=["\n\n", "\n", " ", ""],
)


_RAG_STOPWORDS: set[str] = {
    "the", "and", "for", "with", "from", "that", "this", "have", "has", "had",
    "was", "were", "are", "you", "your", "our", "not", "but", "can", "could",
    "would", "will", "should", "what", "when", "where", "who", "how", "why",
    "did", "does", "all", "any", "some", "about", "into", "onto", "over",
    "please", "hello", "hey", "hi", "thanks", "thank", "check", "read",
    "find", "show", "list", "get", "tell", "give", "email", "emails", "mail",
    "mails", "inbox", "message", "messages", "today", "tomorrow", "yesterday",
}


def _semantic_text_for_embedding(text: str, metadata: Optional[dict[str, Any]] = None) -> str:
    """Strip repetitive '[EMAIL CONTEXT]' boilerplate so BGE vectors reflect real content, not headers."""
    stripped = re.sub(
        r"^\[EMAIL CONTEXT\][\s\S]*?^-{6,}\n*",
        "",
        str(text or ""),
        flags=re.MULTILINE,
    ).strip()
    meta = metadata or {}
    subj = str(meta.get("subject") or "").strip()
    sender = str(meta.get("sender") or "").strip()
    parts = [p for p in (f"Subject: {subj}" if subj else "", f"From: {sender}" if sender else "", stripped) if p]
    return "\n".join(parts) if parts else str(text or "")


def _extract_meaningful_tokens(text: str) -> set[str]:
    tokens = set()
    for tok in re.findall(r"[a-z0-9]{3,}", str(text or "").lower()):
        if tok not in _RAG_STOPWORDS:
            tokens.add(tok)
    return tokens


def _extract_named_entities(text: str) -> set[str]:
    """Detect capitalized non-sentence-start names or explicit email local parts mentioned by user."""
    entities: set[str] = set()
    for m in re.finditer(r"([\w.+-]+)@[\w.-]+\.\w+", str(text or "").lower()):
        local = m.group(1).strip()
        if len(local) >= 3 and local not in _RAG_STOPWORDS:
            entities.add(local)
    words = re.findall(r"\b[A-Z][a-z]{2,}\b", str(text or ""))
    for w in words[1:]:
        wl = w.lower()
        if wl not in _RAG_STOPWORDS:
            entities.add(wl)
    return entities


def _is_relevant_tier2_match(query_text: str, doc: Document, cos_sim: Optional[float]) -> bool:
    """Reject unrelated top-K vector noise by checking normalized cosine similarity + lexical/entity signal."""
    doc_blob = (
        f"{doc.metadata.get('subject', '')} "
        f"{doc.metadata.get('sender', '')} "
        f"{doc.metadata.get('recipient', '')} "
        f"{doc.page_content or ''}"
    ).lower()
    q_tokens = _extract_meaningful_tokens(query_text)
    entities = _extract_named_entities(query_text)

    if not q_tokens:
        # Pure generic/greeting queries with zero topic/entity tokens should not pull random chunks
        return bool(cos_sim is not None and cos_sim >= 0.78)

    overlap = sum(1 for tok in q_tokens if tok in doc_blob)
    if entities and not any(ent in doc_blob for ent in entities):
        if cos_sim is None or cos_sim < 0.74:
            return False

    if cos_sim is None:
        return overlap >= 1
    if overlap >= 1:
        return cos_sim >= 0.58
    return cos_sim >= 0.73


def _pad_or_fit_vector(vec: list[float], target_dim: int) -> list[float]:
    """Right-zero-pad normalized BGE vectors to match a larger Upstash cosine index dimension.

    Zero-padding preserves L2 norm and exact cosine similarity: cos(u_pad, v_pad) == cos(u, v).
    """
    cur = len(vec)
    if target_dim <= 0 or cur == target_dim:
        return [float(x) for x in vec]
    if cur < target_dim:
        return [float(x) for x in vec] + [0.0] * (target_dim - cur)
    sliced = [float(x) for x in vec[:target_dim]]
    norm = sum(x * x for x in sliced) ** 0.5
    return [x / norm for x in sliced] if norm > 0 else sliced


def _dict_filter_to_upstash_sql(filter_dict: Optional[dict[str, Any]]) -> Optional[str]:
    """Translate flat metadata Equality dict {'sender': '...'} into Upstash Vector SQL filter."""
    if not filter_dict:
        return None
    clauses: list[str] = []
    for key, val in filter_dict.items():
        if val is None or val == "":
            continue
        safe_key = re.sub(r"[^a-zA-Z0-9_]", "", str(key))
        if not safe_key:
            continue
        if isinstance(val, bool):
            clauses.append(f"{safe_key} = {'true' if val else 'false'}")
        elif isinstance(val, (int, float)):
            clauses.append(f"{safe_key} = {val}")
        else:
            escaped = str(val).replace("'", "''")
            clauses.append(f"{safe_key} = '{escaped}'")
    return " AND ".join(clauses) if clauses else None


class UpstashVectorStore:
    """LangChain-compatible REST adapter for Upstash Vector using local FastEmbed BGE embeddings."""

    backend_name = "upstash_vector"

    def __init__(
        self,
        rest_url: str,
        rest_token: str,
        embedding_function: Any,
        collection_name: str = DEFAULT_COLLECTION,
    ) -> None:
        self.rest_url = rest_url.rstrip("/")
        self.rest_token = rest_token
        self.embedding_function = embedding_function
        self.collection_name = collection_name
        self._client = httpx.Client(
            timeout=10.0,
            headers={
                "Authorization": f"Bearer {self.rest_token}",
                "Content-Type": "application/json",
            },
        )
        info = self.get_info()
        self.dimension = int(info.get("dimension") or 0)

    def get_info(self) -> dict[str, Any]:
        resp = self._client.get(f"{self.rest_url}/info")
        resp.raise_for_status()
        body = resp.json()
        return body.get("result") or {}

    def _fit(self, vec: list[float]) -> list[float]:
        return _pad_or_fit_vector(vec, self.dimension)

    def add_documents(self, documents: list[Document], ids: Optional[list[str]] = None) -> list[str]:
        if not documents:
            return []
        texts = [_semantic_text_for_embedding(d.page_content, d.metadata) for d in documents]
        raw_vecs = self.embedding_function.embed_documents(texts)
        assigned_ids: list[str] = []
        payload: list[dict[str, Any]] = []
        for idx, (doc, raw_v) in enumerate(zip(documents, raw_vecs)):
            meta = dict(doc.metadata or {})
            doc_id = (
                ids[idx]
                if ids and idx < len(ids)
                else f"{meta.get('email_id', 'doc')}::chunk_{meta.get('chunk_index', idx)}"
            )
            assigned_ids.append(doc_id)
            payload.append(
                {
                    "id": doc_id,
                    "vector": self._fit(raw_v),
                    "metadata": meta,
                    "data": doc.page_content,
                }
            )
        # Upsert in batches of 50 to respect REST payload limits
        for start in range(0, len(payload), 50):
            chunk_payload = payload[start : start + 50]
            resp = self._client.post(f"{self.rest_url}/upsert", json=chunk_payload)
            resp.raise_for_status()
        return assigned_ids

    def similarity_search(
        self,
        query: str,
        k: int = 4,
        filter: Optional[dict[str, Any]] = None,
    ) -> list[Document]:
        q_vec = self._fit(self.embedding_function.embed_query(query))
        body: dict[str, Any] = {
            "vector": q_vec,
            "topK": max(1, int(k)),
            "includeMetadata": True,
            "includeData": True,
        }
        sql_filter = _dict_filter_to_upstash_sql(filter)
        if sql_filter:
            body["filter"] = sql_filter

        resp = self._client.post(f"{self.rest_url}/query", json=body)
        resp.raise_for_status()
        matches = (resp.json().get("result") or []) if resp.content else []
        docs: list[Document] = []
        for m in matches:
            content = m.get("data") or ""
            meta = dict(m.get("metadata") or {})
            if m.get("score") is not None:
                meta["score"] = m["score"]
            if content:
                docs.append(Document(page_content=content, metadata=meta))
        return docs

    def delete_ids(self, ids: list[str]) -> None:
        if not ids:
            return
        resp = self._client.post(f"{self.rest_url}/delete", json=ids)
        resp.raise_for_status()

    def reset_index(self) -> bool:
        """Delete all vectors in the Upstash Vector index."""
        try:
            resp = self._client.post(f"{self.rest_url}/reset")
            if resp.is_success:
                return True
        except Exception:
            pass
        return False


def build_envelope_header(email: Dict[str, Any]) -> str:
    """Build a deterministic context envelope prepended to every vector chunk."""
    return (
        f"[EMAIL CONTEXT]\n"
        f"Message-ID: {email.get('id', 'unknown')}\n"
        f"Thread-ID: {email.get('thread_id', 'unknown')}\n"
        f"From: {email.get('sender', 'unknown')}\n"
        f"To: {email.get('recipient', 'unknown')}\n"
        f"Date: {email.get('date') or email.get('received_at') or 'unknown'}\n"
        f"Subject: {email.get('subject', '(No Subject)')}\n"
        f"------------------------\n"
    )


def prepare_email_documents(email: Dict[str, Any]) -> List[Document]:
    """Chunk email content with context envelope preservation.

    Compact emails (<= 1200 chars) remain a single unified chunk.
    Long emails prepend the full envelope header to every sub-chunk.
    """
    header = build_envelope_header(email)
    body = str(email.get("body", "") or "").strip()

    metadata = {
        "email_id": str(email.get("id", "")),
        "thread_id": str(email.get("thread_id", "")),
        "sender": str(email.get("sender", "")).strip().lower(),
        "recipient": str(email.get("recipient", "")).strip().lower(),
        "subject": str(email.get("subject", "")),
        "date": str(email.get("date") or email.get("received_at") or ""),
    }

    if len(body) <= 1200:
        return [
            Document(
                page_content=f"{header}{body}",
                metadata={**metadata, "chunk_index": 0, "total_chunks": 1},
            )
        ]

    chunks = _splitter.split_text(body)
    documents: list[Document] = []
    for idx, chunk in enumerate(chunks):
        content = f"{header}Chunk {idx + 1}/{len(chunks)}:\n{chunk}"
        documents.append(
            Document(
                page_content=content,
                metadata={**metadata, "chunk_index": idx, "total_chunks": len(chunks)},
            )
        )
    return documents


def _build_chroma_store(collection_name: str, persist_directory: Optional[str] = None) -> Any:
    embeddings = get_embeddings_model()
    target_dir = persist_directory or _CHROMA_DIR
    os.makedirs(target_dir, exist_ok=True)
    try:
        from langchain_chroma import Chroma

        return Chroma(
            collection_name=collection_name,
            embedding_function=embeddings,
            persist_directory=target_dir,
        )
    except Exception:
        from langchain_community.vectorstores import Chroma

        return Chroma(
            collection_name=collection_name,
            embedding_function=embeddings,
            persist_directory=target_dir,
        )


def get_vector_store(
    collection_name: str = DEFAULT_COLLECTION,
    persist_directory: Optional[str] = None,
    force_chroma: bool = False,
) -> Any:
    """Connect to Upstash Vector when configured and reachable; otherwise fall back to local ChromaDB."""
    global _CACHED_STORE, _CACHED_STORE_KEY

    upstash_url = os.getenv("UPSTASH_VECTOR_REST_URL", config.UPSTASH_VECTOR_REST_URL).strip()
    upstash_token = os.getenv("UPSTASH_VECTOR_REST_TOKEN", config.UPSTASH_VECTOR_REST_TOKEN).strip()
    use_upstash = bool(upstash_url and upstash_token) and not force_chroma and persist_directory is None
    if config._running_under_pytest() and not force_chroma and persist_directory is None:
        # Keep pytest offline/isolated by default unless Upstash is explicitly exercised in an isolated test
        use_upstash = False

    cache_key = (
        "upstash" if use_upstash else "chroma",
        upstash_url if use_upstash else (persist_directory or _CHROMA_DIR),
        collection_name,
    )
    with _STORE_LOCK:
        if _CACHED_STORE is not None and _CACHED_STORE_KEY == cache_key:
            return _CACHED_STORE

        store: Any = None
        if use_upstash:
            try:
                embeddings = get_embeddings_model()
                store = UpstashVectorStore(
                    rest_url=upstash_url,
                    rest_token=upstash_token,
                    embedding_function=embeddings,
                    collection_name=collection_name,
                )
            except Exception:
                store = None

        if store is None:
            store = _build_chroma_store(collection_name=collection_name, persist_directory=persist_directory)

        if persist_directory is None:
            _CACHED_STORE = store
            _CACHED_STORE_KEY = cache_key
        return store


def _doc_ids_for(docs: list[Document]) -> list[str]:
    return [
        f"{d.metadata.get('email_id', 'doc')}::chunk_{d.metadata.get('chunk_index', i)}"
        for i, d in enumerate(docs)
    ]


def _load_rag_state() -> dict[str, Any]:
    if config._running_under_pytest():
        return {"last_sync_at": None, "selected_addresses": [], "indexed_emails": []}
    if _RAG_STATE_FILE.exists():
        try:
            data = json.loads(_RAG_STATE_FILE.read_text(encoding="utf-8"))
            if isinstance(data, dict):
                return data
        except Exception:
            pass
    return {"last_sync_at": None, "selected_addresses": [], "indexed_emails": []}


def _save_rag_state(state: dict[str, Any]) -> None:
    if config._running_under_pytest():
        return
    try:
        _RAG_STATE_FILE.parent.mkdir(parents=True, exist_ok=True)
        _RAG_STATE_FILE.write_text(json.dumps(state, indent=2), encoding="utf-8")
        os.chmod(_RAG_STATE_FILE, 0o600)
    except Exception:
        pass


def ingest_verified_email(email: Dict[str, Any], vector_store: Optional[Any] = None) -> bool:
    """Anti-Poisoning Ingestion Barrier: index only verified clean emails with deterministic chunk IDs."""
    scr = email.get("security_screening") or {}
    if (
        email.get("security_flagged", False)
        or email.get("is_phishing", False)
        or scr.get("is_safe") is False
    ):
        return False

    store = vector_store or get_vector_store()
    docs = prepare_email_documents(email)
    if not docs:
        return False

    ids = _doc_ids_for(docs)
    try:
        store.add_documents(docs, ids=ids)
    except TypeError:
        store.add_documents(docs)

    if hasattr(store, "persist"):
        try:
            store.persist()
        except Exception:
            pass

    if vector_store is None and not config._running_under_pytest():
        state = _load_rag_state()
        rec = {
            "id": str(email.get("id", "")),
            "sender": str(email.get("sender", "")),
            "subject": str(email.get("subject", ""))[:120],
            "date": str(email.get("date") or email.get("received_at") or ""),
            "chunks": len(docs),
        }
        existing = [x for x in (state.get("indexed_emails") or []) if x.get("id") != rec["id"]]
        existing.insert(0, rec)
        state["indexed_emails"] = existing[:40]
        _save_rag_state(state)
    return True


def _extract_bare_addr(val: str) -> str:
    m = re.search(r"<([^>]+)>", str(val or ""))
    return (m.group(1) if m else str(val or "")).strip().lower()


def sync_sender_history(
    sender_email: str | list[str],
    raw_emails: List[Dict[str, Any]],
    vector_store: Optional[Any] = None,
    max_emails: int = 20,
    screen_with_guard: bool = False,
) -> int:
    """Index up to `max_emails` (default 20) verified clean emails matching target address(es)."""
    store = vector_store or get_vector_store()
    targets = (
        [_extract_bare_addr(sender_email)]
        if isinstance(sender_email, str)
        else [_extract_bare_addr(a) for a in sender_email if a and _extract_bare_addr(a)]
    )
    targets = [t for t in targets if t]

    indexed_count = 0
    for mail in raw_emails:
        if indexed_count >= max_emails:
            break
        mail_sender = str(mail.get("sender", "")).lower()
        mail_recipient = str(mail.get("recipient", "")).lower()

        if targets and not any(t in mail_sender or t in mail_recipient for t in targets):
            continue

        candidate = dict(mail)
        if screen_with_guard and not candidate.get("security_flagged") and not candidate.get("is_phishing"):
            g = screen_prompt_injection(
                f"{candidate.get('subject', '')}\n{candidate.get('body', '')}",
                use_remote=bool(config.get_api_key("groq")),
            )
            if not g.is_safe:
                candidate["security_flagged"] = True
                candidate["security_screening"] = {"is_safe": False, "reason": g.reason}

        if ingest_verified_email(candidate, vector_store=store):
            indexed_count += 1

    return indexed_count


def _search_with_cos_scores(
    store: Any,
    query: str,
    k: int,
    filter_dict: Optional[dict[str, Any]] = None,
) -> list[tuple[Document, Optional[float]]]:
    """Run vector search and normalize similarity to true cosine [-1, 1] across Upstash & Chroma."""
    if isinstance(store, UpstashVectorStore):
        docs = store.similarity_search(query=query, k=k, filter=filter_dict)
        out: list[tuple[Document, Optional[float]]] = []
        for d in docs:
            sc = d.metadata.get("score")
            cos_sim = (2.0 * float(sc) - 1.0) if sc is not None else None
            if cos_sim is not None:
                d.metadata["cos_sim"] = round(cos_sim, 4)
            out.append((d, cos_sim))
        return out

    if hasattr(store, "similarity_search_with_score"):
        try:
            pairs = (
                store.similarity_search_with_score(query, k=k, filter=filter_dict)
                if filter_dict
                else store.similarity_search_with_score(query, k=k)
            )
            out = []
            for doc, dist in pairs:
                cos_sim = 1.0 - float(dist) / 2.0
                doc.metadata["cos_sim"] = round(cos_sim, 4)
                out.append((doc, cos_sim))
            return out
        except Exception:
            pass

    docs = store.similarity_search(query=query, k=k, filter=filter_dict) if filter_dict else store.similarity_search(query=query, k=k)
    return [(d, None) for d in docs]


def retrieve_email_context_with_meta(
    incoming_email: Dict[str, Any],
    vector_store: Optional[Any] = None,
    k: int = 4,
) -> dict[str, Any]:
    """Two-Tier Retrieval Strategy with thread/sender/recipient lookup and cosine/lexical gating."""
    store = vector_store or get_vector_store()
    backend = "upstash_vector" if isinstance(store, UpstashVectorStore) else "chroma_local"
    incoming_id = str(incoming_email.get("id", "") or "").strip()
    sender = _extract_bare_addr(str(incoming_email.get("sender", "")))
    thread_id = str(incoming_email.get("thread_id", "") or "").strip()
    body = str(incoming_email.get("body", "") or "").strip()
    subject = str(incoming_email.get("subject", "") or "").strip()

    collected_docs: list[Document] = []
    seen_chunk_keys: set[tuple[Any, Any]] = set()
    tier1_hits = 0
    tier2_hits = 0

    def _add_matches(
        matches: list[tuple[Document, Optional[float]]],
        is_tier2: bool = False,
        query_text: str = "",
    ) -> int:
        from src.agent.persistence import _is_seeded_demo_record

        is_live_global = vector_store is None and config.get_agent_mode() == "live"
        added = 0
        for doc, cos_sim in matches:
            eid = str(doc.metadata.get("email_id") or "")
            if incoming_id and eid == incoming_id:
                continue
            if is_live_global and _is_seeded_demo_record(
                eid,
                f"{doc.metadata.get('sender', '')} {doc.metadata.get('recipient', '')}",
            ):
                continue

            if is_tier2 and not _is_relevant_tier2_match(query_text, doc, cos_sim):
                continue
            if not screen_prompt_injection(doc.page_content or "", use_remote=False).is_safe:
                continue

            key = (eid, doc.metadata.get("chunk_index"))
            if key not in seen_chunk_keys:
                seen_chunk_keys.add(key)
                collected_docs.append(doc)
                added += 1
        return added

    # --- TIER 1: Deterministic Thread / Sender / Recipient Lookup ---
    query_intent = f"{subject} {body[:200]}".strip() or "meeting schedule time negotiation context"
    for filter_dict in (
        {"thread_id": thread_id} if thread_id else None,
        {"sender": sender} if sender else None,
        {"recipient": sender} if sender else None,
    ):
        if not filter_dict or len(collected_docs) >= k:
            continue
        try:
            hits = _search_with_cos_scores(store, query=query_intent, k=k, filter_dict=filter_dict)
            tier1_hits += _add_matches(hits, is_tier2=False, query_text=query_intent)
        except Exception:
            pass

    # --- TIER 2: Semantic Vector Similarity Search with Cosine & Lexical Relevance Gate ---
    if body or subject:
        search_query = f"{subject} {body[:350]}".strip()
        try:
            hits = _search_with_cos_scores(store, query=search_query, k=max(k * 2, 6))
            tier2_hits += _add_matches(hits, is_tier2=True, query_text=search_query)
        except Exception:
            pass

    selected = collected_docs[:k]
    if not selected:
        context = "No prior email thread or contact context found in memory."
    else:
        context_chunks = [d.page_content for d in selected]
        context = (
            "=== RELEVANT EMAIL HISTORY & THREAD CONTEXT ===\n"
            + "\n\n".join(context_chunks)
            + "\n=============================================="
        )

    matched_ids: list[str] = []
    matched_senders: list[str] = []
    for d in selected:
        eid = str(d.metadata.get("email_id") or "")
        if eid and eid not in matched_ids:
            matched_ids.append(eid)
        for key in ("sender", "recipient"):
            addr = str(d.metadata.get(key) or "").strip().lower()
            if addr and "@" in addr and addr not in matched_senders:
                matched_senders.append(addr)

    return {
        "context": context,
        "hits_count": len(selected),
        "tier1_hits": tier1_hits,
        "tier2_hits": tier2_hits,
        "injected": bool(selected),
        "backend": backend,
        "matched_email_ids": matched_ids,
        "matched_senders": matched_senders,
        "query_preview": (f"{subject} {body}".strip() or query_intent)[:180],
    }


def retrieve_email_context(
    incoming_email: Dict[str, Any],
    vector_store: Optional[Any] = None,
    k: int = 4,
) -> str:
    """Two-Tier Retrieval Strategy returning formatted history context for the LLM prompt."""
    return str(retrieve_email_context_with_meta(incoming_email, vector_store=vector_store, k=k)["context"])


def get_rag_status(include_count: bool = True) -> dict[str, Any]:
    """Return current RAG vector store backend, cache info, vector count, and selected sync contacts."""
    store = get_vector_store()
    state = _load_rag_state()
    backend = "upstash_vector" if isinstance(store, UpstashVectorStore) else "chroma_local"
    vector_count = int(state.get("last_vector_count") or 0)
    if include_count:
        try:
            if isinstance(store, UpstashVectorStore):
                info = store.get_info()
                vector_count = int(info.get("vectorCount") or 0)
            elif hasattr(store, "_collection") and store._collection is not None:
                vector_count = int(store._collection.count())
        except Exception:
            pass

    return {
        "backend": backend,
        "embedding_model": DEFAULT_EMBEDDING_MODEL,
        "cache_dir": CACHE_DIR,
        "vector_count": vector_count,
        "last_sync_at": state.get("last_sync_at"),
        "last_synced_count": int(state.get("last_synced_count") or 0),
        "selected_addresses": list(
            config.get_session_value("rag_sync_contacts", state.get("selected_addresses") or [])
        ),
        "indexed_emails": list(state.get("indexed_emails") or [])[:20],
    }


def record_rag_sync(selected_addresses: list[str], indexed_count: int) -> None:
    """Update persistent RAG sync metadata and selected contact list."""
    cleaned = []
    seen = set()
    for a in selected_addresses:
        addr = _extract_bare_addr(a)
        if addr and "@" in addr and addr not in seen:
            seen.add(addr)
            cleaned.append(addr)
    config.set_session_value("rag_sync_contacts", cleaned)
    config.save_persistent_settings()
    if config._running_under_pytest():
        return
    state = _load_rag_state()
    state["last_sync_at"] = datetime.now().isoformat(timespec="seconds")
    state["selected_addresses"] = cleaned
    state["last_synced_count"] = indexed_count
    try:
        store = get_vector_store()
        if isinstance(store, UpstashVectorStore):
            state["last_vector_count"] = int(store.get_info().get("vectorCount") or 0)
        elif hasattr(store, "_collection") and store._collection is not None:
            state["last_vector_count"] = int(store._collection.count())
    except Exception:
        pass
    _save_rag_state(state)


def clear_rag_data(vector_store: Optional[Any] = None) -> dict[str, Any]:
    """Erase all indexed RAG vectors (Upstash + local ChromaDB), sync metadata, and selected contacts."""
    global _CACHED_STORE, _CACHED_STORE_KEY
    upstash_cleared = False
    chroma_cleared = False

    store = vector_store or get_vector_store()
    if isinstance(store, UpstashVectorStore):
        if vector_store is not None or not config._running_under_pytest():
            upstash_cleared = store.reset_index()
        # Also clear fallback ChromaDB on disk cleanly
        try:
            chroma = _build_chroma_store(DEFAULT_COLLECTION, _CHROMA_DIR)
            if hasattr(chroma, "delete_collection"):
                chroma.delete_collection()
                chroma_cleared = True
        except Exception:
            pass
    else:
        try:
            if hasattr(store, "delete_collection"):
                store.delete_collection()
                chroma_cleared = True
        except Exception:
            pass

    if not config._running_under_pytest():
        import shutil

        try:
            if os.path.isdir(_CHROMA_DIR):
                shutil.rmtree(_CHROMA_DIR, ignore_errors=True)
                os.makedirs(_CHROMA_DIR, exist_ok=True)
                chroma_cleared = True
        except Exception:
            pass
        try:
            _save_rag_state(
                {
                    "last_sync_at": None,
                    "selected_addresses": [],
                    "indexed_emails": [],
                    "last_synced_count": 0,
                    "last_vector_count": 0,
                }
            )
        except Exception:
            pass

    with _STORE_LOCK:
        _CACHED_STORE = None
        _CACHED_STORE_KEY = None

    config.set_session_value("rag_sync_contacts", [])
    config.save_persistent_settings()
    return {
        "cleared": True,
        "upstash_cleared": upstash_cleared,
        "chroma_cleared": chroma_cleared,
    }
