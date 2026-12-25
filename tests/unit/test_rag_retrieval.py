import pytest

from app.rag.retrieval import load_runbooks, retrieve_runbooks
from app.schemas.runbook import RunbookDocument


def test_retrieval_ranks_matching_runbook_and_excludes_unrelated_documents():
    documents = [
        RunbookDocument(
            source_id="runbook-database-v1",
            title="Database connectivity",
            content="Inspect database timeouts and connection pool utilization.",
            recommendations=["Inspect database timeouts."],
        ),
        RunbookDocument(
            source_id="runbook-cpu-v1",
            title="CPU utilization",
            content="Compare CPU utilization with process metrics and workload.",
            recommendations=["Compare CPU utilization and workload."],
        ),
    ]

    results = retrieve_runbooks("CPU process metrics workload", documents=documents)

    assert [item.source_id for item in results] == ["runbook-cpu-v1"]
    assert results[0].score == 1


def test_retrieval_uses_stable_source_id_tiebreaker():
    documents = [
        RunbookDocument(
            source_id=source_id,
            title="Service investigation",
            content="Inspect service health and application logs.",
            recommendations=["Inspect service health."],
        )
        for source_id in ("runbook-z-v1", "runbook-a-v1")
    ]

    results = retrieve_runbooks("service health", documents=documents)

    assert [item.source_id for item in results] == [
        "runbook-a-v1",
        "runbook-z-v1",
    ]


def test_repository_corpus_is_valid_and_has_unique_sources():
    documents = load_runbooks()

    assert len(documents) == 5
    assert len({document.source_id for document in documents}) == len(documents)


@pytest.mark.parametrize("query,limit", [("", 1), ("cpu", 0), ("cpu", True)])
def test_retrieval_rejects_invalid_query_or_limit(query, limit):
    with pytest.raises(ValueError):
        retrieve_runbooks(query, limit=limit)


def test_no_overlapping_terms_returns_no_runbook():
    assert retrieve_runbooks("volcanic ash", documents=[]) == []
