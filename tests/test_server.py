"""MCP dispatcher tests."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from rna_literature_mcp.config import Settings
from rna_literature_mcp.database import initialize_database
from rna_literature_mcp.repositories import SQLiteExperimentalRepository
from rna_literature_mcp.server import LiteratureMCPApplication
from rna_literature_mcp.services.experimental_db import ExperimentalDatabaseService


class StubSearchService:
    def search(self, query: str, date_from: object, date_to: object, max_results: int, sources: list[str]) -> dict[str, object]:
        return {
            "query": query,
            "date_from": None,
            "date_to": None,
            "max_results": max_results,
            "sources": sources,
            "results": [],
            "provenance": {"sources_queried": sources},
            "warnings": [],
        }


class StubRetrievalService:
    def retrieve(self, identifier: str) -> dict[str, object]:
        return {
            "input_identifier": identifier,
            "resolved_identifier": {"kind": "doi", "value": identifier, "confidence": "high", "notes": []},
            "pdf_url": None,
            "local_saved_path": None,
            "open_access": False,
            "fallback_landing_page_url": f"https://doi.org/{identifier}",
            "status": "metadata_only",
            "reason": "No PDF.",
            "warnings": [],
        }


class ServerTests(unittest.TestCase):
    def test_tools_list_includes_expected_tools(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            db_path = Path(temp_dir) / "experimental.sqlite"
            initialize_database(db_path, replace=True)
            settings = Settings(
                project_root=Path(temp_dir),
                db_path=db_path,
                download_dir=Path(temp_dir) / "downloads",
                log_level="INFO",
                http_timeout_seconds=5,
                max_results_default=10,
                default_sources=["pubmed"],
                download_pdfs=False,
                ncbi_email=None,
                ncbi_api_key=None,
                unpaywall_email=None,
                crossref_mailto=None,
            )
            app = LiteratureMCPApplication(
                settings=settings,
                search_service=StubSearchService(),
                retrieval_service=StubRetrievalService(),
                experimental_service=ExperimentalDatabaseService(
                    repository=SQLiteExperimentalRepository(db_path),
                    repository_name="sqlite",
                ),
            )
            response = app.handle_request({"jsonrpc": "2.0", "id": 1, "method": "tools/list", "params": {}})
            self.assertIsNotNone(response)
            tools = response["result"]["tools"]
            self.assertEqual({tool["name"] for tool in tools}, {
                "search_papers",
                "retrieve_paper_pdf",
                "query_experimental_database",
            })


if __name__ == "__main__":
    unittest.main()
