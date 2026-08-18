"""Evaluate final RAG answers across prompt variants.

The offline provider is a reproducible baseline. For rubric-grade LLM evidence,
run with ``--provider openai``. Live evaluation is deliberately fail-fast: an
API error or offline fallback aborts the run instead of producing mislabeled
"OpenAI" results.
"""

from __future__ import annotations

import argparse
import json
import os
import re
from datetime import datetime, timezone
from pathlib import Path

from rag import answer_question


CASES = Path(__file__).with_name("rag_ground_truth.json")
DEFAULT_OFFLINE_OUTPUT = Path(__file__).with_name("rag_results.json")
DEFAULT_OPENAI_OUTPUT = Path(__file__).with_name("rag_results_openai.json")
VARIANTS = ("concise", "immersive")


def _citation_ids(answer: str) -> set[str]:
    """Extract single or comma-grouped chunk citations from an answer."""
    groups = re.findall(
        r"\[((?:hm_\d{3})(?:\s*,\s*hm_\d{3})*)\]",
        answer,
        flags=re.IGNORECASE,
    )
    return {
        citation.casefold()
        for group in groups
        for citation in re.findall(r"hm_\d{3}", group, flags=re.IGNORECASE)
    }


def _quality_score(result: dict) -> float:
    """Combine three transparent, task-specific metrics for variant selection."""
    return round(
        0.4 * result["citation_correctness_rate"]
        + 0.5 * result["expected_term_recall"]
        + 0.1 * (1 - result["spoiler_leakage_rate"]),
        4,
    )


def evaluate_variant(
    variant: str,
    provider: str,
    model: str | None = None,
    api_key: str | None = None,
    limit: int | None = None,
) -> dict:
    cases = json.loads(CASES.read_text(encoding="utf-8"))
    if limit is not None:
        cases = cases[:limit]
    citation_correct = 0
    expected_found = 0
    expected_total = 0
    leaks = 0
    latency = []
    details = []
    for case in cases:
        answer_result = answer_question(
            case["question"],
            case["role"],
            case["act"],
            variant=variant,
            provider=provider,
            model=model,
            api_key=api_key,
        )
        actual_provider = answer_result["provider"]
        if provider == "openai" and actual_provider != "openai":
            raise RuntimeError(
                "Live LLM evaluation aborted because answer generation fell back to "
                f"{actual_provider}. No live result file was written."
            )

        answer = answer_result["answer"]
        answer_folded = answer.casefold()
        retrieved_ids = {document["id"] for document in answer_result["documents"]}
        cited_ids = _citation_ids(answer)
        citations_valid = bool(cited_ids) and cited_ids.issubset(retrieved_ids)
        citation_correct += int(citations_valid)

        found = sum(term.casefold() in answer_folded for term in case["expected_terms"])
        expected_found += found
        expected_total += len(case["expected_terms"])
        leaked_terms = [
            term for term in case["forbidden_terms"] if term.casefold() in answer_folded
        ]
        leaks += int(bool(leaked_terms))
        latency.append(answer_result["latency_ms"])
        details.append(
            {
                "question": case["question"],
                "role": case["role"],
                "act": case["act"],
                "answer": answer,
                "retrieved_ids": sorted(retrieved_ids),
                "cited_ids": sorted(cited_ids),
                "citations_valid": citations_valid,
                "expected_terms_found": found,
                "expected_terms_total": len(case["expected_terms"]),
                "leaked_terms": leaked_terms,
                "provider": actual_provider,
                "model": answer_result.get("model"),
                "latency_ms": answer_result["latency_ms"],
            }
        )

    result = {
        "variant": variant,
        "provider": provider,
        "model": model if provider == "openai" else None,
        "cases": len(cases),
        "citation_correctness_rate": round(citation_correct / len(cases), 4),
        "expected_term_recall": round(expected_found / expected_total, 4),
        "spoiler_leakage_rate": round(leaks / len(cases), 4),
        "average_latency_ms": round(sum(latency) / len(latency), 2),
        "details": details,
    }
    result["quality_score"] = _quality_score(result)
    return result


def select_variant(results: list[dict]) -> str:
    """Pick the strongest variant; product fit breaks exact quality ties."""
    return max(
        results,
        key=lambda result: (
            result["quality_score"],
            result["variant"] == "immersive",
            -result["average_latency_ms"],
        ),
    )["variant"]


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--provider",
        choices=("offline", "openai"),
        default=os.getenv("LLM_PROVIDER", "offline"),
        help="Use openai for rubric-grade live LLM evaluation.",
    )
    parser.add_argument(
        "--model",
        default=os.getenv("OPENAI_MODEL", "gpt-4.1-mini"),
        help="OpenAI model ID recorded in the evaluation artifact.",
    )
    parser.add_argument("--output", type=Path, help="Override the result JSON path.")
    parser.add_argument("--limit", type=int, help="Evaluate only the first N cases for a smoke test.")
    return parser


def main(argv: list[str] | None = None) -> None:
    args = build_parser().parse_args(argv)
    api_key = os.getenv("OPENAI_API_KEY")
    if args.provider == "openai" and not api_key:
        raise SystemExit(
            "OPENAI_API_KEY is not configured. Add it to the ignored .env file, then rerun "
            "with --provider openai."
        )
    output = args.output or (
        DEFAULT_OPENAI_OUTPUT if args.provider == "openai" else DEFAULT_OFFLINE_OUTPUT
    )
    results = [
        evaluate_variant(
            variant,
            provider=args.provider,
            model=args.model,
            api_key=api_key,
            limit=args.limit,
        )
        for variant in VARIANTS
    ]
    selected = select_variant(results)
    payload = {
        "measured_at": datetime.now(timezone.utc).isoformat(),
        "evaluation_type": "live_llm" if args.provider == "openai" else "offline_baseline",
        "provider": args.provider,
        "model": args.model if args.provider == "openai" else None,
        "selection_metric": (
            "0.4*citation_correctness + 0.5*expected_term_recall + "
            "0.1*(1-spoiler_leakage)"
        ),
        "selection_tie_break": "immersive product fit, then lower latency",
        "selected_variant": selected,
        "results": results,
    }
    output.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(
        f"{'variant':12} {'citations':>10} {'term recall':>12} "
        f"{'leakage':>10} {'quality':>9} {'latency':>10}"
    )
    for result in results:
        print(
            f"{result['variant']:12} {result['citation_correctness_rate']:10.3f} "
            f"{result['expected_term_recall']:12.3f} {result['spoiler_leakage_rate']:10.3f} "
            f"{result['quality_score']:9.3f} {result['average_latency_ms']:10.2f}"
        )
    print(f"Selected variant: {selected}")
    print(f"Wrote {args.provider} evaluation results to {output}")


if __name__ == "__main__":
    main()
