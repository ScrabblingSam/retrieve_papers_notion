"""Merged paper-search service."""

from __future__ import annotations

import logging
from datetime import date
from typing import Protocol

from ..errors import BackendError
from ..models import PaperRecord

LOGGER = logging.getLogger(__name__)


class SearchBackend(Protocol):
    """Protocol implemented by literature backends."""

    source_name: str

    def search(
        self,
        query: str,
        date_from: date | None,
        date_to: date | None,
        max_results: int,
    ) -> list[PaperRecord]:
        """Search for literature and return normalized records."""


class PaperSearchService:
    """Coordinate literature search across multiple backends."""

    SOURCE_PRIORITY = {"pubmed": 30, "crossref": 20, "arxiv": 10}
    JOURNAL_PRIORITY_TERMS = ("nature", "science", "cell")

    def __init__(self, backends: dict[str, SearchBackend]) -> None:
        self.backends = backends

    def search(
        self,
        query: str,
        date_from: date | None,
        date_to: date | None,
        max_results: int,
        sources: list[str],
    ) -> dict[str, object]:
        """Search across configured backends and return structured results."""

        papers: list[PaperRecord] = []
        warnings: list[str] = []
        queried_sources: list[str] = []

        for source in sources:
            backend = self.backends.get(source)
            if backend is None:
                warnings.append(f"Source '{source}' is not configured.")
                continue
            queried_sources.append(source)
            try:
                source_results = backend.search(query, date_from, date_to, max_results)
                papers.extend(source_results)
            except BackendError as exc:
                LOGGER.warning("Search backend %s failed: %s", source, exc)
                warnings.append(f"{source}: {exc.message}")

        if not papers and warnings:
            raise BackendError(
                "All requested paper-search backends failed.",
                details={"sources": sources, "warnings": warnings},
            )

        ranked = sorted(papers, key=self._ranking_key, reverse=True)
        deduplicated = self._deduplicate(ranked)

        return {
            "query": query,
            "date_from": date_from.isoformat() if date_from else None,
            "date_to": date_to.isoformat() if date_to else None,
            "max_results": max_results,
            "sources": sources,
            "results": [paper.to_dict() for paper in deduplicated[:max_results]],
            "provenance": {
                "sources_queried": queried_sources,
                "ranking_policy": "source-priority plus journal-family boost, then publication date",
            },
            "warnings": warnings,
        }

    def _ranking_key(self, paper: PaperRecord) -> tuple[int, str]:
        source_score = self.SOURCE_PRIORITY.get(paper.source, 0)
        journal = (paper.journal or "").lower()
        journal_score = 0
        if any(term in journal for term in self.JOURNAL_PRIORITY_TERMS):
            journal_score += 15
        publication_date = paper.publication_date or "0000-00-00"
        return (source_score + journal_score, publication_date)

    @staticmethod
    def _deduplicate(papers: list[PaperRecord]) -> list[PaperRecord]:
        seen: set[str] = set()
        unique: list[PaperRecord] = []
        for paper in papers:
            key = (paper.doi or paper.identifier or paper.url or paper.title).lower()
            if key in seen:
                continue
            seen.add(key)
            unique.append(paper)
        return unique
