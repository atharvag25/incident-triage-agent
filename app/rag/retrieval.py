"""Deterministic lexical retrieval for the small synthetic runbook corpus."""

import json
import re
from pathlib import Path

from pydantic import ValidationError

from app.schemas.runbook import RetrievedRunbook, RunbookDocument

_CORPUS_PATH = (
    Path(__file__).resolve().parents[2] / "data" / "runbooks" / "runbooks.json"
)
_STOP_WORDS = {
    "a",
    "an",
    "and",
    "at",
    "by",
    "for",
    "from",
    "in",
    "is",
    "of",
    "on",
    "or",
    "the",
    "to",
    "with",
}


class RunbookRetrievalError(RuntimeError):
    """The runbook corpus could not be loaded or validated."""


def load_runbooks(path: Path = _CORPUS_PATH) -> list[RunbookDocument]:
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise RunbookRetrievalError("runbook_corpus_unavailable") from exc
    if not isinstance(payload, list):
        raise RunbookRetrievalError("runbook_corpus_invalid")
    try:
        documents = [RunbookDocument.model_validate(item) for item in payload]
    except ValidationError as exc:
        raise RunbookRetrievalError("runbook_corpus_invalid") from exc
    identifiers = [document.source_id for document in documents]
    if not documents or len(set(identifiers)) != len(identifiers):
        raise RunbookRetrievalError("runbook_corpus_invalid")
    return documents


def _terms(text: str) -> set[str]:
    return {
        term
        for term in re.findall(r"[a-z0-9]+", text.casefold())
        if term not in _STOP_WORDS
    }


def retrieve_runbooks(
    query: str, *, limit: int = 3, documents: list[RunbookDocument] | None = None
) -> list[RetrievedRunbook]:
    """Return positively matching documents, ranked by query-term overlap."""
    if not isinstance(query, str) or not query.strip():
        raise ValueError("query must not be empty")
    if type(limit) is not int or limit < 1:
        raise ValueError("limit must be a positive integer")

    corpus = load_runbooks() if documents is None else documents
    query_terms = _terms(query)
    if not query_terms:
        return []

    matches = []
    for document in corpus:
        document_terms = _terms(f"{document.title} {document.content}")
        overlap = query_terms & document_terms
        if overlap:
            matches.append(
                RetrievedRunbook(
                    **document.model_dump(),
                    score=len(overlap) / len(query_terms),
                )
            )
    return sorted(matches, key=lambda item: (-item.score, item.source_id))[:limit]
