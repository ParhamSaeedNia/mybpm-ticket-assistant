from __future__ import annotations

import os

import httpx
import numpy as np

from app.config import EMBED_MODEL, GENERATE_MODEL, GENERATE_NUM_THREADS, OLLAMA_HOST

_KEEP_ALIVE_OVERRIDE = os.environ.get("MYBPM_OLLAMA_KEEP_ALIVE")
_checked_models: set[str] = set()


class OllamaError(RuntimeError):
    pass


def _client() -> httpx.Client:
    return httpx.Client(
        base_url=OLLAMA_HOST,
        timeout=httpx.Timeout(180.0, connect=10.0),
    )


def require_model(name: str) -> None:
    if name in _checked_models:
        return
    try:
        with _client() as client:
            response = client.get("/api/tags")
            response.raise_for_status()
            names = [item["name"] for item in response.json().get("models", [])]
    except httpx.HTTPError as exc:
        raise OllamaError(
            f"Cannot reach Ollama at {OLLAMA_HOST}. Start it with `ollama serve`."
        ) from exc
    if name not in names:
        raise OllamaError(f"Ollama model {name} is not installed. Run: ollama pull {name}")
    _checked_models.add(name)


def embed_texts(texts: list[str], batch_size: int = 32) -> np.ndarray:
    require_model(EMBED_MODEL)
    if not texts:
        raise OllamaError("No ticket text to embed.")
    array = None
    with _client() as client:
        for start in range(0, len(texts), batch_size):
            batch = texts[start : start + batch_size]
            vectors = np.asarray(_embed_batch_resilient(client, batch), dtype=np.float32)
            if array is None:
                array = np.empty((len(texts), vectors.shape[1]), dtype=np.float32)
            array[start : start + len(batch)] = vectors
            done = min(start + batch_size, len(texts))
            print(f"embedded {done}/{len(texts)}", flush=True)
    if array is None or array.shape[0] != len(texts):
        raise OllamaError("Unexpected embedding response shape.")
    return _normalize_rows(array)


def embed_query(text: str) -> np.ndarray:
    require_model(EMBED_MODEL)
    with _client() as client:
        vector = _embed_batch(client, [text])[0]
    array = np.asarray(vector, dtype=np.float32)
    norm = float(np.linalg.norm(array))
    if norm < 1e-12:
        return array
    return array / norm


def generate_reply(system: str, user: str) -> str:
    require_model(GENERATE_MODEL)
    payload = {
        "model": GENERATE_MODEL,
        "messages": [
            {"role": "system", "content": system},
            {"role": "user", "content": user},
        ],
        "stream": False,
        "keep_alive": _KEEP_ALIVE_OVERRIDE or "10m",
        "options": {
            "temperature": 0.2,
            "num_predict": 280,
            "num_thread": GENERATE_NUM_THREADS,
        },
    }
    try:
        with _client() as client:
            response = client.post("/api/chat", json=payload)
            response.raise_for_status()
    except httpx.HTTPError as exc:
        raise OllamaError(f"Generation request failed: {exc}") from exc
    content = response.json().get("message", {}).get("content", "")
    text = (content or "").strip()
    if not text:
        raise OllamaError("Gemma returned an empty reply.")
    return text


def _embed_batch_resilient(client: httpx.Client, texts: list[str], depth: int = 0) -> list[list[float]]:
    last_error: OllamaError | None = None
    for _ in range(2):
        try:
            return _embed_batch(client, texts)
        except OllamaError as exc:
            last_error = exc
    if len(texts) == 1 or depth >= 4:
        raise last_error or OllamaError("Embedding request failed.")
    middle = max(1, len(texts) // 2)
    return _embed_batch_resilient(client, texts[:middle], depth + 1) + _embed_batch_resilient(
        client, texts[middle:], depth + 1
    )


def _embed_batch(client: httpx.Client, texts: list[str]) -> list[list[float]]:
    try:
        response = client.post(
            "/api/embed",
            json={"model": EMBED_MODEL, "input": texts, "keep_alive": _KEEP_ALIVE_OVERRIDE or "30m"},
        )
        response.raise_for_status()
    except httpx.HTTPError as exc:
        raise OllamaError(f"Embedding request failed: {exc}") from exc
    embeddings = response.json().get("embeddings")
    if not embeddings or len(embeddings) != len(texts):
        raise OllamaError("Ollama returned no embeddings for this batch.")
    return embeddings


def _normalize_rows(array: np.ndarray) -> np.ndarray:
    norms = np.linalg.norm(array, axis=1, keepdims=True)
    return array / np.maximum(norms, 1e-12)
