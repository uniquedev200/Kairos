"""Persistent cached FastEmbed BGE embeddings singleton for Email RAG."""

from __future__ import annotations

import os
from functools import lru_cache
from pathlib import Path
from typing import Any

# Pin cache directory inside project root so BGE model weights download once and persist
CACHE_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "../../models_cache"))
os.makedirs(CACHE_DIR, exist_ok=True)
os.environ["FASTEMBED_CACHE_PATH"] = CACHE_DIR

DEFAULT_EMBEDDING_MODEL = "BAAI/bge-small-en-v1.5"


def _has_local_bge_weights(cache_dir: str = CACHE_DIR) -> bool:
    """Return True if BGE ONNX weights already exist inside models_cache."""
    root = Path(cache_dir)
    if not root.exists():
        return False
    return any(p.suffix == ".onnx" for p in root.rglob("*"))


@lru_cache(maxsize=1)
def get_embeddings_model() -> Any:
    """Return a cached singleton of FastEmbedEmbeddings (BAAI/bge-small-en-v1.5).

    Model weights persist in ./models_cache to prevent repeated downloads across
    requests, watcher cycles, and server restarts.
    """
    from langchain_community.embeddings.fastembed import FastEmbedEmbeddings

    os.makedirs(CACHE_DIR, exist_ok=True)
    os.environ["FASTEMBED_CACHE_PATH"] = CACHE_DIR
    if _has_local_bge_weights(CACHE_DIR):
        os.environ.setdefault("HF_HUB_OFFLINE", "1")

    # FastEmbed caches ONNX files under CACHE_DIR; instantiate once per process
    return FastEmbedEmbeddings(
        model_name=DEFAULT_EMBEDDING_MODEL,
        cache_dir=CACHE_DIR,
        threads=4,
    )
