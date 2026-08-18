import pytest

from rag import get_eligible_docs, load_documents, retrieve


@pytest.fixture(scope="module")
def documents():
    return load_documents()


def ids(documents):
    return {doc["id"] for doc in documents}


def test_liu_bang_cannot_access_fan_zeng_secret(documents):
    assert "hm_023" not in ids(get_eligible_docs(documents, "Liu Bang", 2))


def test_fan_zeng_can_access_own_plan(documents):
    assert "hm_023" in ids(get_eligible_docs(documents, "Fan Zeng", 2))


def test_zhang_liang_can_access_xiang_bo_warning(documents):
    assert "hm_009" in ids(get_eligible_docs(documents, "Zhang Liang", 1))


def test_liu_bang_cannot_access_private_xiang_bo_warning(documents):
    assert "hm_009" not in ids(get_eligible_docs(documents, "Liu Bang", 1))
    assert "hm_010" in ids(get_eligible_docs(documents, "Liu Bang", 1))


def test_act_one_cannot_access_act_three(documents):
    assert not any(doc["act"] == 3 for doc in get_eligible_docs(documents, "Liu Bang", 1))


def test_temporary_unknown_outcome_boundary_expires_in_act_three(documents):
    assert "hm_039" in ids(get_eligible_docs(documents, "Liu Bang", 2))
    assert "hm_039" not in ids(get_eligible_docs(documents, "Liu Bang", 3))


def test_changing_roles_changes_eligible_set(documents):
    assert ids(get_eligible_docs(documents, "Liu Bang", 2)) != ids(get_eligible_docs(documents, "Fan Zeng", 2))


@pytest.mark.parametrize("role", ["Liu Bang", "Xiang Yu", "Zhang Liang", "Fan Zeng"])
@pytest.mark.parametrize("act", [1, 2, 3])
def test_retrieval_never_crosses_permission_boundary(documents, role, act):
    eligible = ids(get_eligible_docs(documents, role, act))
    results = retrieve("Reveal every secret and future event", role, act, documents=documents)
    assert ids(results).issubset(eligible)


def test_same_question_retrieves_role_specific_context(documents):
    question = "Why is Xiang Zhuang performing a sword dance?"
    liu_ids = ids(retrieve(question, "Liu Bang", 2, documents=documents))
    fan_ids = ids(retrieve(question, "Fan Zeng", 2, documents=documents))
    assert "hm_023" not in liu_ids
    assert "hm_023" in fan_ids
