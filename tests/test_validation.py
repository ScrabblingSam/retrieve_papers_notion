"""Validation and identifier tests."""

from __future__ import annotations

import unittest

from rna_literature_mcp.identifier import resolve_identifier
from rna_literature_mcp.schemas import (
    validate_query_experimental_database_input,
    validate_search_papers_input,
)


class ValidationTests(unittest.TestCase):
    def test_search_input_defaults_sources(self) -> None:
        payload = validate_search_papers_input(
            {"query": "suppressor tRNA"},
            default_max_results=10,
            default_sources=["pubmed"],
        )
        self.assertEqual(payload.sources, ["pubmed"])
        self.assertEqual(payload.max_results, 10)

    def test_query_experimental_allows_filter_only_search(self) -> None:
        payload = validate_query_experimental_database_input(
            {"query": "*", "filters": {"target_gene": "CFTR"}},
            default_max_results=10,
        )
        self.assertEqual(payload.filters["target_gene"], "CFTR")

    def test_identifier_resolution_recognizes_doi(self) -> None:
        resolved = resolve_identifier("https://doi.org/10.1000/example")
        self.assertEqual(resolved.kind, "doi")
        self.assertEqual(resolved.value, "10.1000/example")

    def test_identifier_resolution_marks_unknown(self) -> None:
        resolved = resolve_identifier("not-an-identifier")
        self.assertEqual(resolved.kind, "unknown")


if __name__ == "__main__":
    unittest.main()
