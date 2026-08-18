import pytest

import evaluation.evaluate_rag as evaluation


def fake_answer(provider="openai", latency=12.0):
    return {
        "answer": "Grounded danger and ceremonial evidence [hm_024]",
        "documents": [{"id": "hm_024"}],
        "provider": provider,
        "model": "gpt-4.1-mini" if provider == "openai" else None,
        "latency_ms": latency,
    }


def test_live_evaluation_rejects_silent_offline_fallback(monkeypatch):
    monkeypatch.setattr(
        evaluation,
        "answer_question",
        lambda *args, **kwargs: fake_answer("offline-fallback (APIError)"),
    )
    with pytest.raises(RuntimeError, match="fell back"):
        evaluation.evaluate_variant("concise", "openai", limit=1)


def test_live_evaluation_records_model_and_valid_citations(monkeypatch):
    monkeypatch.setattr(
        evaluation,
        "answer_question",
        lambda *args, **kwargs: fake_answer(),
    )
    result = evaluation.evaluate_variant(
        "immersive", "openai", model="gpt-4.1-mini", api_key="test", limit=1,
    )
    assert result["provider"] == "openai"
    assert result["model"] == "gpt-4.1-mini"
    assert result["citation_correctness_rate"] == 1.0
    assert result["spoiler_leakage_rate"] == 0.0


def test_citation_parser_accepts_single_and_grouped_ids():
    answer = "One source [hm_024], then a grouped citation [hm_023, hm_028]."
    assert evaluation._citation_ids(answer) == {"hm_023", "hm_024", "hm_028"}


def test_citation_parser_rejects_unbracketed_or_malformed_ids():
    answer = "Unbracketed hm_024 and malformed [hm_023; hm_028]."
    assert evaluation._citation_ids(answer) == set()


def test_variant_selection_uses_product_fit_for_quality_ties():
    results = [
        {"variant": "concise", "quality_score": 0.9, "average_latency_ms": 12.0},
        {"variant": "immersive", "quality_score": 0.9, "average_latency_ms": 20.0},
    ]
    assert evaluation.select_variant(results) == "immersive"
