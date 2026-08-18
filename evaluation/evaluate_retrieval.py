"""Measure ranking quality and verify pre-retrieval permissions."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

from rag import METHODS, get_eligible_docs, load_documents, retrieve


ROOT = Path(__file__).resolve().parents[1]
GROUND_TRUTH = Path(__file__).with_name("ground_truth.json")
OUTPUT = Path(__file__).with_name("retrieval_results.json")


def evaluate(method: str, top_k: int = 5) -> dict:
    cases = json.loads(GROUND_TRUTH.read_text(encoding="utf-8"))
    documents = load_documents()
    hits = 0
    reciprocal_ranks = []
    forbidden_hits = 0
    permission_violations = 0
    details = []
    for case in cases:
        result = retrieve(case["question"], case["role"], case["act"], top_k, method, documents)
        result_ids = [doc["id"] for doc in result]
        expected = set(case["expected_document_ids"])
        eligible_ids = {doc["id"] for doc in get_eligible_docs(documents, case["role"], case["act"])}
        relevant_ranks = [index + 1 for index, doc_id in enumerate(result_ids) if doc_id in expected]
        hit = bool(relevant_ranks)
        hits += int(hit)
        reciprocal_ranks.append(1 / min(relevant_ranks) if relevant_ranks else 0)
        forbidden = set(case.get("forbidden_document_ids", []))
        forbidden_hits += int(bool(forbidden & set(result_ids)))
        permission_violations += sum(doc_id not in eligible_ids for doc_id in result_ids)
        details.append({
            "question": case["question"], "role": case["role"], "act": case["act"],
            "retrieved": result_ids, "hit": hit,
        })
    return {
        "method": method,
        "cases": len(cases),
        f"hit_rate@{top_k}": round(hits / len(cases), 4),
        "mrr": round(sum(reciprocal_ranks) / len(cases), 4),
        "forbidden_case_rate": round(forbidden_hits / len(cases), 4),
        "permission_violation_rate": round(permission_violations / (len(cases) * top_k), 4),
        "details": details,
    }


def main() -> None:
    results = [evaluate(method) for method in METHODS]
    payload = {"measured_at": datetime.now(timezone.utc).isoformat(), "top_k": 5, "results": results}
    OUTPUT.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"{'method':28} {'Hit@5':>8} {'MRR':>8} {'forbidden':>11} {'permission':>11}")
    for result in results:
        print(
            f"{result['method']:28} {result['hit_rate@5']:8.3f} {result['mrr']:8.3f} "
            f"{result['forbidden_case_rate']:11.3f} {result['permission_violation_rate']:11.3f}"
        )
    print(f"Wrote measured results to {OUTPUT}")


if __name__ == "__main__":
    main()
