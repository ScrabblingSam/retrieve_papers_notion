"""Search service ranking tests."""

from __future__ import annotations

import unittest

from rna_literature_mcp.models import PaperRecord
from rna_literature_mcp.services.paper_search import PaperSearchService


class FakeBackend:
    def __init__(self, source_name: str, results: list[PaperRecord]) -> None:
        self.source_name = source_name
        self._results = results

    def search(self, query: str, date_from: object, date_to: object, max_results: int) -> list[PaperRecord]:
        return self._results[:max_results]


class SearchServiceTests(unittest.TestCase):
    def test_pubmed_nature_result_ranks_first(self) -> None:
        crossref_paper = PaperRecord(
            title="Broad metadata paper",
            authors=["A. Author"],
            summary=None,
            journal="Some Journal",
            publication_date="2026-03-05",
            doi="10.1000/crossref",
            identifier="10.1000/crossref",
            url="https://doi.org/10.1000/crossref",
            source="crossref",
            rank_hints={},
        )
        pubmed_paper = PaperRecord(
            title="High signal paper",
            authors=["B. Author"],
            summary=None,
            journal="Nature Medicine",
            publication_date="2026-03-01",
            doi="10.1000/pubmed",
            identifier="111",
            url="https://pubmed.ncbi.nlm.nih.gov/111/",
            source="pubmed",
            rank_hints={},
        )
        service = PaperSearchService(
            backends={
                "crossref": FakeBackend("crossref", [crossref_paper]),
                "pubmed": FakeBackend("pubmed", [pubmed_paper]),
            }
        )
        result = service.search(
            query="rna therapeutics",
            date_from=None,
            date_to=None,
            max_results=5,
            sources=["crossref", "pubmed"],
        )
        self.assertEqual(result["results"][0]["title"], "High signal paper")
        self.assertEqual(result["results"][0]["date"], "2026-03-01")
        self.assertIn("abstract", result["results"][0])


if __name__ == "__main__":
    unittest.main()
