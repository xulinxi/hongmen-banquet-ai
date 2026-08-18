from types import SimpleNamespace

import openai

from prompts import build_prompt
from rag import answer_question, guard_answer, load_documents


def test_guard_replaces_explicit_forbidden_phrase():
    documents = load_documents()
    answer, blocked = guard_answer(
        "Fan Zeng ordered Xiang Zhuang to kill Liu Bang.",
        documents,
        "Liu Bang",
        2,
        "What is the plan?",
    )
    assert blocked is True
    assert "ordered Xiang Zhuang" not in answer


def test_offline_answer_for_fan_zeng_can_reveal_own_plan():
    result = answer_question(
        "Why is Xiang Zhuang performing a sword dance?",
        "Fan Zeng",
        2,
        provider="offline",
    )
    assert "hm_023" in {doc["id"] for doc in result["documents"]}
    assert result["spoiler_blocked"] is False


def test_offline_answer_for_liu_bang_does_not_retrieve_plan():
    result = answer_question(
        "Why is Xiang Zhuang performing a sword dance?",
        "Liu Bang",
        2,
        provider="offline",
    )
    assert "hm_023" not in {doc["id"] for doc in result["documents"]}
    assert "Fan Zeng orders Xiang Zhuang" not in result["answer"]


def test_chinese_mode_uses_chinese_evidence_and_narration():
    result = answer_question(
        "项庄为什么舞剑？", "Liu Bang", 2, provider="offline", language="zh",
    )
    assert "宴席中的每个动作" in result["answer"]
    assert any("舞剑" in doc["text_zh"] for doc in result["documents"])


def test_live_prompt_requests_chinese_and_uses_chinese_context():
    documents = load_documents()[:1]
    prompt = build_prompt("发生了什么？", "Liu Bang", 1, documents, language="zh")
    assert "Always answer in Chinese" in prompt
    assert documents[0]["text_zh"] in prompt
    assert "responsive human Game Master" in prompt
    assert "你的下一步" in prompt


def test_live_prompt_separates_counterfactual_timeline_from_historical_evidence():
    documents = load_documents()[:1]
    prompt = build_prompt(
        "What happens now?", "Liu Bang", 2, documents,
        branch_context="The player publicly challenged the banquet ritual.",
    )
    assert "PLAYER-CREATED TIMELINE" in prompt
    assert "The player publicly challenged the banquet ritual." in prompt
    assert "never treat it as historical evidence" in prompt


def test_session_api_key_is_passed_directly_to_openai(monkeypatch):
    received = {}

    class FakeOpenAI:
        def __init__(self, api_key):
            received["api_key"] = api_key
            self.responses = SimpleNamespace(
                create=lambda **kwargs: SimpleNamespace(output_text="Safe answer [hm_024]")
            )

    monkeypatch.setattr(openai, "OpenAI", FakeOpenAI)
    result = answer_question(
        "Why is there a sword dance?", "Liu Bang", 2,
        provider="openai", api_key="session-only-test-key",
    )
    assert received["api_key"] == "session-only-test-key"
    assert result["provider"] == "openai"
    assert result["provider_error"] is None


def test_openai_failure_records_safe_fallback_reason(monkeypatch):
    class FailingOpenAI:
        def __init__(self, api_key):
            raise RuntimeError("do not expose provider details")

    monkeypatch.setattr(openai, "OpenAI", FailingOpenAI)
    result = answer_question(
        "Who is threatening me?", "Liu Bang", 1,
        provider="openai", api_key="invalid-test-key",
    )
    assert result["provider"] == "offline-fallback (RuntimeError)"
    assert result["provider_error"] == "RuntimeError"
    assert "do not expose" not in str(result)
