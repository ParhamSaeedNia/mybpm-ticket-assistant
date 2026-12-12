from __future__ import annotations

import json
from collections import Counter

import numpy as np

from app.config import (
    EMBED_MODEL,
    EMBEDDING_IDS_PATH,
    EMBEDDINGS_PATH,
    INDEX_META_PATH,
    JSON_PATH,
)
from app.ollama_client import embed_texts
from app.store import replace_tickets
from app.textutil import embed_document, exclusion_reason, parse_description


def load_records() -> list[dict]:
    with JSON_PATH.open(encoding="utf-8") as handle:
        records = json.load(handle)
    if not isinstance(records, list):
        raise TypeError("Ticket file must be a JSON list.")
    return records


def build_rows(records: list[dict]) -> list[dict]:
    rows = []
    for record in records:
        customer, expert = parse_description(record.get("DESCRIPTION"))
        if not expert:
            continue
        subject = (record.get("SUBJECT_NAME") or "").strip()
        reason = exclusion_reason(subject, customer, expert)
        rows.append(
            {
                "id": int(record["TICKETING_ID"]),
                "subject": subject,
                "customer_text": customer,
                "expert_text": expert,
                "searchable": 0 if reason else 1,
                "exclude_reason": reason,
            }
        )
    return rows


def main() -> None:
    records = load_records()
    rows = build_rows(records)
    reasons = Counter(row["exclude_reason"] for row in rows if row["exclude_reason"])
    searchable = [row for row in rows if row["searchable"]]
    print(f"exported tickets: {len(records)}")
    print(f"skipped without an expert response: {len(records) - len(rows)}")
    print(f"stored tickets: {len(rows)}")
    print(f"searchable: {len(searchable)}")
    print(f"excluded: {sum(reasons.values())}")
    for reason, count in sorted(reasons.items()):
        print(f"  {reason}: {count}")
    if not searchable:
        raise RuntimeError("No searchable tickets left after cleaning.")

    texts = [embed_document(row["subject"], row["customer_text"]) for row in searchable]
    vectors = embed_texts(texts)
    ids = np.asarray([row["id"] for row in searchable], dtype=np.int64)
    replace_tickets(rows)
    np.save(EMBEDDINGS_PATH, vectors)
    np.save(EMBEDDING_IDS_PATH, ids)
    INDEX_META_PATH.write_text(
        json.dumps(
            {"embed_model": EMBED_MODEL, "count": int(ids.size), "dim": int(vectors.shape[1])},
            indent=2,
        ),
        encoding="utf-8",
    )
    print(f"embeddings: {vectors.shape[0]} x {vectors.shape[1]}")


if __name__ == "__main__":
    main()
