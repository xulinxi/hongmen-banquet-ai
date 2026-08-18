"""Permission-first retrieval and spoiler-safe answer generation."""

from __future__ import annotations

import json
import math
import os
import re
import time
from collections import Counter
from pathlib import Path
from typing import Iterable

import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer

from prompts import build_prompt

try:
    from dotenv import load_dotenv

    load_dotenv()
except ImportError:  # Keeps the core module usable before optional setup completes.
    pass


ROOT = Path(__file__).resolve().parent
DATA_PATH = ROOT / "data" / "hongmen.json"
METHODS = ("bm25", "tfidf", "hybrid", "hybrid_rerank", "hybrid_rerank_rewrite")


def load_documents(path: Path = DATA_PATH) -> list[dict]:
    if not path.exists():
        from ingestion.ingest import load_and_validate, write_snapshot

        write_snapshot(load_and_validate())
    return json.loads(path.read_text(encoding="utf-8"))


def get_eligible_docs(documents: Iterable[dict], role: str, act: int,
                      revealed_clues: set[str] | None = None) -> list[dict]:
    """Apply the security boundary before any relevance scoring."""
    clues = revealed_clues or set()
    eligible = []
    for doc in documents:
        required = set(doc.get("requires_clues", []))
        expires_after = doc.get("expires_after_act", 3)
        if (
            role in doc["allowed_roles"]
            and doc["act"] <= act <= expires_after
            and required.issubset(clues)
        ):
            eligible.append(doc)
    return eligible


def _tokenize(text: str) -> list[str]:
    # Keeping CJK characters as tokens makes the zero-download baseline bilingual.
    return re.findall(r"[a-z0-9]+|[\u4e00-\u9fff]", text.casefold())


def _search_text(doc: dict) -> str:
    return " ".join(
        [doc["title"], doc["title_zh"], doc["text"], doc["text_zh"], *doc.get("keywords", [])]
    )


REWRITE_RULES = {
    "he keep doing that": "Fan Zeng repeatedly signals Xiang Yu",
    "他一直这样做": "范增 repeatedly 举玦 示意 项羽",
    "sword dance": "sword dance Xiang Zhuang blade performance",
    "舞剑": "舞剑 项庄 剑锋 助兴",
    "get out": "escape leave Hongmen Bashang",
    "脱身": "脱身 逃走 离席 霸上",
}


def rewrite_query(question: str) -> str:
    additions = [expansion for phrase, expansion in REWRITE_RULES.items() if phrase in question.casefold()]
    return question if not additions else f"{question} {' '.join(additions)}"


def _bm25_scores(query: str, documents: list[dict], k1: float = 1.5, b: float = 0.75) -> np.ndarray:
    corpora = [_tokenize(_search_text(doc)) for doc in documents]
    if not corpora:
        return np.array([])
    query_terms = _tokenize(query)
    avg_len = sum(map(len, corpora)) / len(corpora)
    frequencies = [Counter(tokens) for tokens in corpora]
    document_frequency = Counter(term for term in set(query_terms) for tokens in corpora if term in tokens)
    scores = []
    for tokens, counts in zip(corpora, frequencies):
        score = 0.0
        for term in query_terms:
            tf = counts[term]
            if not tf:
                continue
            df = document_frequency[term]
            idf = math.log(1 + (len(corpora) - df + 0.5) / (df + 0.5))
            denom = tf + k1 * (1 - b + b * len(tokens) / max(avg_len, 1))
            score += idf * tf * (k1 + 1) / denom
        scores.append(score)
    return np.asarray(scores)


def _tfidf_scores(query: str, documents: list[dict]) -> np.ndarray:
    if not documents:
        return np.array([])
    vectorizer = TfidfVectorizer(tokenizer=_tokenize, token_pattern=None, ngram_range=(1, 2), sublinear_tf=True)
    matrix = vectorizer.fit_transform([_search_text(doc) for doc in documents])
    query_vector = vectorizer.transform([query])
    return (matrix @ query_vector.T).toarray().ravel()


def _normalise(scores: np.ndarray) -> np.ndarray:
    if not len(scores) or float(scores.max()) == float(scores.min()):
        return np.zeros_like(scores)
    return (scores - scores.min()) / (scores.max() - scores.min())


def _rerank_scores(query: str, documents: list[dict], base: np.ndarray) -> np.ndarray:
    query_tokens = set(_tokenize(query))
    result = base.copy()
    for index, doc in enumerate(documents):
        title_tokens = set(_tokenize(f"{doc['title']} {doc['title_zh']} {' '.join(doc['keywords'])}"))
        overlap = len(query_tokens & title_tokens) / max(len(query_tokens), 1)
        entity_bonus = sum(
            0.08 for keyword in doc["keywords"] if len(keyword) > 2 and keyword.casefold() in query.casefold()
        )
        result[index] = 0.78 * result[index] + 0.22 * overlap + min(entity_bonus, 0.24)
    return result


def retrieve(question: str, role: str, act: int, top_k: int = 5,
             method: str = "hybrid_rerank_rewrite", documents: list[dict] | None = None,
             revealed_clues: set[str] | None = None) -> list[dict]:
    if method not in METHODS:
        raise ValueError(f"Unknown retrieval method: {method}")
    all_documents = documents or load_documents()
    eligible = get_eligible_docs(all_documents, role, act, revealed_clues)
    query = rewrite_query(question) if method.endswith("rewrite") else question
    bm25 = _normalise(_bm25_scores(query, eligible))
    tfidf = _normalise(_tfidf_scores(query, eligible))
    if method == "bm25":
        scores = bm25
    elif method == "tfidf":
        scores = tfidf
    else:
        scores = 0.55 * bm25 + 0.45 * tfidf
    if "rerank" in method:
        scores = _rerank_scores(query, eligible, scores)
    ranking = sorted(range(len(eligible)), key=lambda index: (-scores[index], eligible[index]["id"]))
    results = []
    for index in ranking[:top_k]:
        result = dict(eligible[index])
        result["_score"] = round(float(scores[index]), 6)
        results.append(result)
    return results


def _offline_answer(question: str, role: str, act: int, documents: list[dict],
                    variant: str, language: str = "en") -> str:
    if not documents or documents[0]["_score"] <= 0:
        if language == "zh":
            return "你目前掌握的信息不足以回答这个问题。继续观察席间言行，或推进剧情后再问。"
        return "You do not yet have enough permitted information to answer that. Observe the room or advance the story."
    limit = 2 if variant == "concise" else 3
    selected = [doc for doc in documents[:limit] if doc["_score"] > 0]
    text_key = "text_zh" if language == "zh" else "text"
    evidence = " ".join(f"{doc[text_key]} [{doc['id']}]" for doc in selected)
    if language == "zh":
        prefix = "根据你当前角色掌握的信息：" if variant == "concise" else "宴席中的每个动作都可能有两层含义。你目前可以确认："
    else:
        prefix = "From what your character currently knows: " if variant == "concise" else "The room offers evidence, not certainty. What you can establish is this: "
    return prefix + evidence


def forbidden_leak_terms(documents: list[dict], role: str, act: int) -> list[str]:
    eligible_ids = {doc["id"] for doc in get_eligible_docs(documents, role, act)}
    return [term for doc in documents if doc["id"] not in eligible_ids for term in doc.get("leak_terms", [])]


def guard_answer(answer: str, documents: list[dict], role: str, act: int,
                 language_sample: str = "", language: str = "en") -> tuple[str, bool]:
    leaked = [term for term in forbidden_leak_terms(documents, role, act) if term.casefold() in answer.casefold()]
    if not leaked:
        return answer, False
    safe = (
        "这会泄露你的角色尚未获得的私密或未来信息。你只能确认眼前可见的危险，暂时无法确认幕后计划。"
        if language == "zh"
        else "That would reveal private or future knowledge your character has not obtained. You can observe danger, but cannot yet confirm the hidden plan."
    )
    return safe, True


def answer_question(question: str, role: str, act: int, top_k: int = 4,
                    method: str = "hybrid_rerank", variant: str = "immersive",
                    provider: str | None = None, documents: list[dict] | None = None,
                    language: str = "en", api_key: str | None = None,
                    model: str | None = None,
                    branch_context: str = "No player-created divergence yet.") -> dict:
    started = time.perf_counter()
    all_documents = documents or load_documents()
    retrieved = retrieve(question, role, act, top_k, method, all_documents)
    chosen_provider = provider or os.getenv("LLM_PROVIDER", "offline")
    chosen_model = model or os.getenv("OPENAI_MODEL", "gpt-4.1-mini")
    provider_error = None
    if chosen_provider == "openai":
        try:
            from openai import OpenAI

            client = OpenAI(api_key=api_key or os.getenv("OPENAI_API_KEY"))
            response = client.responses.create(
                model=chosen_model,
                input=build_prompt(
                    question, role, act, retrieved, variant, language, branch_context,
                ),
            )
            answer = response.output_text
        except Exception as exc:  # The reviewer still gets a usable demo without credentials/network.
            answer = _offline_answer(question, role, act, retrieved, variant, language)
            provider_error = type(exc).__name__
            chosen_provider = f"offline-fallback ({type(exc).__name__})"
    else:
        answer = _offline_answer(question, role, act, retrieved, variant, language)
        chosen_provider = "offline"
    answer, blocked = guard_answer(answer, all_documents, role, act, question, language)
    return {
        "answer": answer,
        "documents": retrieved,
        "provider": chosen_provider,
        "provider_error": provider_error,
        "model": chosen_model if chosen_provider == "openai" else None,
        "spoiler_blocked": blocked,
        "latency_ms": round((time.perf_counter() - started) * 1000, 2),
    }
