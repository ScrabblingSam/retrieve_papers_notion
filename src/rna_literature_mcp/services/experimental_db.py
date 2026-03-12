"""Experimental database query service."""

from __future__ import annotations

from ..repositories import ExperimentalRepository


class ExperimentalDatabaseService:
    """Query wrapper that adds tool-friendly provenance."""

    def __init__(self, repository: ExperimentalRepository, repository_name: str) -> None:
        self.repository = repository
        self.repository_name = repository_name

    def query(self, query: str, filters: dict[str, object], max_results: int) -> dict[str, object]:
        """Return experimental records plus provenance."""

        records = self.repository.query(query=query, filters=filters, max_results=max_results)
        return {
            "query": query,
            "filters": filters,
            "max_results": max_results,
            "records": [record.to_dict() for record in records],
            "provenance": {
                "backend": self.repository_name,
            },
            "warnings": [],
        }
