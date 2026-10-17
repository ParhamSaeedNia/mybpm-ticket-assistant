from __future__ import annotations

import argparse

import numpy as np

from app.index import TicketIndex, cosine_to_all
from app.recommend import recommend


def evaluate(sample_size: int = 100, seed: int = 17, close_cosine: float = 0.80) -> dict:
    index = TicketIndex.load()
    count = len(index.tickets)
    rng = np.random.default_rng(seed)
    chosen = rng.choice(count, size=min(sample_size, count), replace=False)

    neighbor_cosines = []
    hybrid_top = []
    with_close = 0
    hits = 0
    for step, row in enumerate(chosen, start=1):
        cosine = cosine_to_all(index.embeddings, index.embeddings[row])
        cosine = cosine.copy()
        cosine[row] = -1.0
        neighbor = float(np.max(cosine))
        neighbor_cosines.append(neighbor)
        ticket = index.tickets[int(row)]
        results = index.search(
            ticket["subject"],
            ticket["customer_text"],
            exclude_id=int(ticket["id"]),
        )
        if results:
            hybrid_top.append(results[0]["score"])
        close_ids = {
            int(index.tickets[int(other)]["id"])
            for other in np.flatnonzero(cosine >= close_cosine)
        }
        if close_ids:
            with_close += 1
            if close_ids & {item["id"] for item in results}:
                hits += 1
        if step % 25 == 0 or step == chosen.size:
            print(f"checked {step}/{chosen.size}", flush=True)

    neighbors = np.asarray(neighbor_cosines)
    return {
        "sample_size": int(chosen.size),
        "close_cosine": close_cosine,
        "neighbor_mean": float(neighbors.mean()),
        "neighbor_p25": float(np.percentile(neighbors, 25)),
        "neighbor_p50": float(np.percentile(neighbors, 50)),
        "neighbor_p75": float(np.percentile(neighbors, 75)),
        "with_close_case": with_close,
        "close_case_recall_at_5": (hits / with_close) if with_close else None,
        "hybrid_top1_mean": float(np.mean(hybrid_top)) if hybrid_top else None,
        "demo_ticket": _demo_ticket(index, chosen, neighbors),
    }


def _demo_ticket(index: TicketIndex, chosen: np.ndarray, neighbors: np.ndarray) -> dict | None:
    order = np.argsort(neighbors)
    # A fairly close historical case, not an exact duplicate.
    target = order[min(len(order) - 1, int(len(order) * 0.8))]
    row = int(chosen[int(target)])
    ticket = index.tickets[row]
    if len(ticket["customer_text"]) < 40:
        for candidate in order[::-1]:
            row = int(chosen[int(candidate)])
            ticket = index.tickets[row]
            if len(ticket["customer_text"]) >= 40:
                break
    return ticket


def main() -> None:
    parser = argparse.ArgumentParser(description="Check retrieval and draft one held-out reply.")
    parser.add_argument("--sample", type=int, default=100)
    parser.add_argument("--seed", type=int, default=17)
    parser.add_argument("--close", type=float, default=0.80)
    args = parser.parse_args()
    report = evaluate(args.sample, args.seed, args.close)
    ticket = report.pop("demo_ticket")
    print(f"sample: {report['sample_size']}")
    print(
        "nearest-neighbor cosine "
        f"mean={report['neighbor_mean']:.3f} "
        f"p25={report['neighbor_p25']:.3f} "
        f"p50={report['neighbor_p50']:.3f} "
        f"p75={report['neighbor_p75']:.3f}"
    )
    print(f"hybrid top-1 cosine mean: {report['hybrid_top1_mean']:.3f}")
    recall = report["close_case_recall_at_5"]
    recall_text = "n/a" if recall is None else f"{recall:.1%}"
    print(
        f"tickets with a case >= {report['close_cosine']:.2f}: {report['with_close_case']}"
    )
    print(f"recall@5 for those cases: {recall_text}")

    if ticket is None:
        return
    print("\ndrafting one held-out reply...", flush=True)
    result = recommend(ticket["subject"], ticket["customer_text"], exclude_id=int(ticket["id"]))
    print("\nheld-out ticket")
    print(f"id: {ticket['id']}")
    print(f"subject: {ticket['subject']}")
    print(f"customer: {ticket['customer_text']}")
    print(f"actual expert reply: {ticket['expert_text']}")
    print(f"\nsuggested ({result['confidence']}):")
    print(result["suggested_response"])
    print("\nsimilar:")
    for item in result["similar_tickets"]:
        print(f"- #{item['id']} ({item['score']:.2f}) {item['subject']}")


if __name__ == "__main__":
    main()
