from __future__ import annotations

import json

import numpy as np
from rank_bm25 import BM25Okapi

from app.config import (
    CANDIDATES,
    EMBED_MODEL,
    EMBEDDING_IDS_PATH,
    EMBEDDINGS_PATH,
    HIGH_SIMILARITY,
    INDEX_META_PATH,
    MESSAGE_MIN_SIMILARITY,
    RRF_K,
    SUBJECT_BOOST,
    TOP_K,
)
from app.evidence import agreement, answer_signature, case_specific
from app.ollama_client import embed_query
from app.store import load_searchable
from app.textutil import embed_document, error_codes, normalize, tokenize

_INDEX: TicketIndex | None = None


class TicketIndex:
    def __init__(self, tickets: list[dict], embeddings: np.ndarray):
        self.tickets = tickets
        # float64 avoids a bad float32 matmul on this Mac's BLAS.
        self.embeddings = np.ascontiguousarray(embeddings, dtype=np.float64)
        self.row_by_id = {int(ticket["id"]): row for row, ticket in enumerate(tickets)}
        documents = []
        for ticket in tickets:
            tokens = tokenize(embed_document(ticket["subject"], ticket["customer_text"]))
            documents.append(tokens or ["خالی"])
        self.bm25 = BM25Okapi(documents)

    @classmethod
    def load(cls) -> TicketIndex:
        global _INDEX
        if _INDEX is None:
            _INDEX = cls._read()
        return _INDEX

    @classmethod
    def _read(cls) -> TicketIndex:
        if not EMBEDDINGS_PATH.exists() or not EMBEDDING_IDS_PATH.exists():
            raise FileNotFoundError(
                "Search index not built. Run: python -m app.ingest"
            )
        meta = json.loads(INDEX_META_PATH.read_text(encoding="utf-8"))
        if meta.get("embed_model") != EMBED_MODEL:
            raise RuntimeError(
                f"Index was built with {meta.get('embed_model')}, not {EMBED_MODEL}. "
                "Run python -m app.ingest again."
            )
        ids = np.load(EMBEDDING_IDS_PATH)
        embeddings = np.load(EMBEDDINGS_PATH)
        by_id = load_searchable()
        tickets = []
        for raw_id in ids.tolist():
            ticket = by_id.get(int(raw_id))
            if ticket is None:
                raise RuntimeError(
                    "Embedding ids do not match the ticket database. Run python -m app.ingest again."
                )
            tickets.append(ticket)
        if len(tickets) != embeddings.shape[0]:
            raise RuntimeError("Embedding count does not match the tickets. Run ingest again.")
        return cls(tickets, embeddings)

    def search(
        self,
        subject: str,
        customer_message: str,
        k: int = TOP_K,
        exclude_id: int | None = None,
    ) -> list[dict]:
        if not self.tickets:
            return []
        query_text = embed_document(subject, customer_message)
        query_tokens = tokenize(query_text)
        if query_tokens:
            bm25_scores = np.asarray(self.bm25.get_scores(query_tokens), dtype=np.float64)
        else:
            bm25_scores = np.zeros(len(self.tickets), dtype=np.float64)
        cosine = cosine_to_all(self.embeddings, embed_query(query_text))
        excluded = self.row_by_id.get(exclude_id) if exclude_id is not None else None
        if excluded is not None:
            bm25_scores[excluded] = -1e9
            cosine = cosine.copy()
            cosine[excluded] = -1.0

        bm25_rows = _top_indices(bm25_scores, min(CANDIDATES, len(self.tickets)))
        embed_rows = _top_indices(cosine, min(CANDIDATES, len(self.tickets)))
        fused = _fuse(bm25_rows, embed_rows)
        _apply_subject_boost(fused, subject, self.tickets)
        fused.pop(excluded, None)
        ranked = sorted(fused, key=fused.get, reverse=True)
        ordered = self._rerank(ranked, cosine, error_codes(query_text), k)
        results = []
        for row in ordered:
            ticket = self.tickets[row]
            results.append(
                {
                    "id": int(ticket["id"]),
                    "subject": ticket["subject"],
                    "customer_text": ticket["customer_text"],
                    "expert_text": ticket["expert_text"],
                    "score": round(float(np.clip(cosine[row], -1.0, 1.0)), 4),
                }
            )
        return results

    def _rerank(
        self, ranked: list[int], cosine: np.ndarray, codes: set[str], k: int
    ) -> list[int]:
        # Repeated copies of a question must not supply independent votes.
        seen = set()
        pool = []
        for row in ranked:
            ticket = self.tickets[row]
            question = normalize(ticket["customer_text"])
            if question in seen:
                continue
            if codes:
                found = error_codes(ticket["subject"] + " " + ticket["customer_text"])
                if not codes.intersection(found):
                    continue
            seen.add(question)
            pool.append(row)
            if len(pool) >= max(10, k):
                break

        if not pool:
            return []
        # A clear match need not be padded with loosely related cases.
        best = max(cosine[row] for row in pool)
        if best >= HIGH_SIMILARITY:
            minimum = min(HIGH_SIMILARITY, best - 0.10)
            pool = [row for row in pool if cosine[row] >= minimum]

        # An account update can answer a similar question, but must not vote
        # for a procedure or contact to recommend to another customer.
        signatures = {}
        for row in pool:
            reply = self.tickets[row]["expert_text"]
            if not case_specific(reply):
                signatures[row] = answer_signature(reply)
        scores = {}
        for rank, row in enumerate(pool):
            support = 0.0
            if row in signatures:
                support = sum(
                    agreement(signatures[row], signature)
                    for peer, signature in signatures.items()
                    if peer != row and cosine[peer] >= MESSAGE_MIN_SIMILARITY
                )
            scores[row] = 0.15 * cosine[row] - 0.006 * rank + 0.10 * support / len(pool)
        return sorted(pool, key=scores.get, reverse=True)[:k]

    def message_similarity(self, customer_message: str, exclude_id: int | None = None) -> float:
        text = embed_document("", customer_message)
        if not text or not self.tickets:
            return 0.0
        cosine = cosine_to_all(self.embeddings, embed_query(text))
        if exclude_id in self.row_by_id:
            cosine[self.row_by_id[exclude_id]] = -1.0
        return float(np.max(cosine))


def cosine_to_all(embeddings: np.ndarray, vector: np.ndarray) -> np.ndarray:
    # A plain sum avoids a spurious BLAS overflow warning from matrix multiply.
    vector = np.asarray(vector, dtype=np.float64)
    return np.sum(embeddings * vector, axis=1)


def _top_indices(scores: np.ndarray, count: int) -> list[int]:
    if count <= 0:
        return []
    if count >= scores.size:
        return np.argsort(scores)[::-1].tolist()
    picked = np.argpartition(scores, -count)[-count:]
    return picked[np.argsort(scores[picked])[::-1]].tolist()


def _fuse(bm25_rows: list[int], embed_rows: list[int]) -> dict[int, float]:
    # Reciprocal rank fusion keeps the two score scales from drowning each other.
    fused: dict[int, float] = {}
    for rank, row in enumerate(bm25_rows, start=1):
        fused[row] = fused.get(row, 0.0) + 1.0 / (RRF_K + rank)
    for rank, row in enumerate(embed_rows, start=1):
        fused[row] = fused.get(row, 0.0) + 1.0 / (RRF_K + rank)
    return fused


def _apply_subject_boost(fused: dict[int, float], subject: str, tickets: list[dict]) -> None:
    query_subject = set(tokenize(subject))
    if not query_subject:
        return
    for row, score in list(fused.items()):
        ticket_subject = set(tokenize(tickets[row]["subject"]))
        if not ticket_subject:
            continue
        overlap = len(query_subject & ticket_subject) / len(query_subject | ticket_subject)
        fused[row] = score * (1.0 + SUBJECT_BOOST * overlap)
