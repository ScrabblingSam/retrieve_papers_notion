"""Minimal stdio MCP server for RNA literature workflows."""

from __future__ import annotations

import argparse
import json
import logging
import sys
import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable

from .backends.arxiv import ArxivBackend
from .backends.crossref import CrossrefBackend
from .backends.pubmed import PubMedBackend
from .config import Settings
from .database import initialize_database
from .errors import MCPToolError
from .http_client import HttpClient
from .logging_utils import configure_logging
from .models import PaperRecord
from .repositories import SQLiteExperimentalRepository
from .schemas import (
    QUERY_EXPERIMENTAL_DATABASE_SCHEMA,
    RETRIEVE_PAPER_PDF_SCHEMA,
    SEARCH_PAPERS_SCHEMA,
    validate_query_experimental_database_input,
    validate_retrieve_paper_input,
    validate_search_papers_input,
)
from .services.experimental_db import ExperimentalDatabaseService
from .services.paper_search import PaperSearchService
from .services.pdf_retrieval import PaperRetrievalService
from .utils import json_dumps

LOGGER = logging.getLogger(__name__)


JSONRPC_VERSION = "2.0"
MCP_PROTOCOL_VERSION = "2025-03-26"


@dataclass(slots=True)
class ToolDefinition:
    """MCP tool definition."""

    name: str
    description: str
    input_schema: dict[str, Any]
    handler: Callable[[dict[str, Any]], dict[str, Any]]

    def to_mcp(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "description": self.description,
            "inputSchema": self.input_schema,
        }


class LiteratureMCPApplication:
    """Tool registry and JSON-RPC request handler."""

    def __init__(
        self,
        settings: Settings,
        search_service: PaperSearchService,
        retrieval_service: PaperRetrievalService,
        experimental_service: ExperimentalDatabaseService,
    ) -> None:
        self.settings = settings
        self.search_service = search_service
        self.retrieval_service = retrieval_service
        self.experimental_service = experimental_service
        self.tools = {
            "search_papers": ToolDefinition(
                name="search_papers",
                description="Search recent literature for RNA therapeutics, suppressor tRNA design, nonsense suppression, RNA structure, and related bioinformatics topics.",
                input_schema=SEARCH_PAPERS_SCHEMA,
                handler=self._search_papers,
            ),
            "retrieve_paper_pdf": ToolDefinition(
                name="retrieve_paper_pdf",
                description="Resolve a DOI, PMID, PMCID, arXiv ID, or URL to the best legal/open full-text PDF or landing-page metadata.",
                input_schema=RETRIEVE_PAPER_PDF_SCHEMA,
                handler=self._retrieve_paper_pdf,
            ),
            "query_experimental_database": ToolDefinition(
                name="query_experimental_database",
                description="Search the local experimental results database for suppressor tRNA and RNA therapeutics findings.",
                input_schema=QUERY_EXPERIMENTAL_DATABASE_SCHEMA,
                handler=self._query_experimental_database,
            ),
        }

    def handle_request(self, request: dict[str, Any]) -> dict[str, Any] | None:
        """Handle a single JSON-RPC request."""

        method = request.get("method")
        request_id = request.get("id")
        params = request.get("params", {})

        if method == "notifications/initialized":
            return None
        if method == "initialize":
            return self._success(
                request_id,
                {
                    "protocolVersion": MCP_PROTOCOL_VERSION,
                    "capabilities": {"tools": {"listChanged": False}},
                    "serverInfo": {"name": "rna-literature-mcp", "version": "0.1.0"},
                },
            )
        if method == "ping":
            return self._success(request_id, {})
        if method == "tools/list":
            return self._success(request_id, {"tools": [tool.to_mcp() for tool in self.tools.values()]})
        if method == "tools/call":
            return self._handle_tool_call(request_id, params)
        if method == "shutdown":
            return self._success(request_id, {})

        return self._error(request_id, -32601, f"Method not found: {method}")

    def serve_stdio(self) -> int:
        """Run the stdio event loop."""

        while True:
            message = self._read_message()
            if message is None:
                return 0
            response = self.handle_request(message)
            if response is not None:
                self._write_message(response)

    def _handle_tool_call(self, request_id: Any, params: dict[str, Any]) -> dict[str, Any]:
        name = params.get("name")
        arguments = params.get("arguments", {})
        tool = self.tools.get(name)
        if tool is None:
            return self._error(request_id, -32602, f"Unknown tool: {name}")
        try:
            result = tool.handler(arguments)
            return self._success(
                request_id,
                {
                    "content": [{"type": "text", "text": json_dumps(result)}],
                    "structuredContent": result,
                    "isError": False,
                },
            )
        except MCPToolError as exc:
            result = exc.to_result()
            return self._success(
                request_id,
                {
                    "content": [{"type": "text", "text": json_dumps(result)}],
                    "structuredContent": result,
                    "isError": True,
                },
            )
        except Exception as exc:  # pragma: no cover - final safety net
            LOGGER.exception("Unhandled tool error")
            result = {
                "error": {
                    "type": "internal_error",
                    "message": str(exc),
                    "details": {},
                    "retryable": False,
                }
            }
            return self._success(
                request_id,
                {
                    "content": [{"type": "text", "text": json_dumps(result)}],
                    "structuredContent": result,
                    "isError": True,
                },
            )

    def _search_papers(self, arguments: dict[str, Any]) -> dict[str, Any]:
        validated = validate_search_papers_input(
            arguments,
            default_max_results=self.settings.max_results_default,
            default_sources=self.settings.default_sources,
        )
        return self.search_service.search(
            query=validated.query,
            date_from=validated.date_from,
            date_to=validated.date_to,
            max_results=validated.max_results,
            sources=validated.sources,
        )

    def _retrieve_paper_pdf(self, arguments: dict[str, Any]) -> dict[str, Any]:
        validated = validate_retrieve_paper_input(arguments)
        return self.retrieval_service.retrieve(validated.identifier)

    def _query_experimental_database(self, arguments: dict[str, Any]) -> dict[str, Any]:
        validated = validate_query_experimental_database_input(
            arguments,
            default_max_results=self.settings.max_results_default,
        )
        return self.experimental_service.query(
            query=validated.query,
            filters=validated.filters,
            max_results=validated.max_results,
        )

    @staticmethod
    def _success(request_id: Any, result: dict[str, Any]) -> dict[str, Any]:
        return {"jsonrpc": JSONRPC_VERSION, "id": request_id, "result": result}

    @staticmethod
    def _error(request_id: Any, code: int, message: str) -> dict[str, Any]:
        return {
            "jsonrpc": JSONRPC_VERSION,
            "id": request_id,
            "error": {"code": code, "message": message},
        }

    @staticmethod
    def _read_message() -> dict[str, Any] | None:
        headers: dict[str, str] = {}
        while True:
            line = sys.stdin.buffer.readline()
            if not line:
                return None
            if line in (b"\r\n", b"\n"):
                break
            key, value = line.decode("utf-8").split(":", 1)
            headers[key.strip().lower()] = value.strip()
        content_length = int(headers.get("content-length", "0"))
        if content_length <= 0:
            return None
        payload = sys.stdin.buffer.read(content_length)
        return json.loads(payload.decode("utf-8"))

    @staticmethod
    def _write_message(message: dict[str, Any]) -> None:
        payload = json.dumps(message, ensure_ascii=False).encode("utf-8")
        sys.stdout.buffer.write(f"Content-Length: {len(payload)}\r\n\r\n".encode("utf-8"))
        sys.stdout.buffer.write(payload)
        sys.stdout.buffer.flush()


def build_application(settings: Settings) -> LiteratureMCPApplication:
    """Construct the production application graph."""

    http_client = HttpClient(settings)
    search_service = PaperSearchService(
        backends={
            "pubmed": PubMedBackend(http_client=http_client, settings=settings),
            "crossref": CrossrefBackend(http_client=http_client, settings=settings),
            "arxiv": ArxivBackend(http_client=http_client),
        }
    )
    retrieval_service = PaperRetrievalService(http_client=http_client, settings=settings)
    experimental_repository = SQLiteExperimentalRepository(settings.db_path)
    experimental_service = ExperimentalDatabaseService(
        repository=experimental_repository,
        repository_name="sqlite",
    )
    return LiteratureMCPApplication(
        settings=settings,
        search_service=search_service,
        retrieval_service=retrieval_service,
        experimental_service=experimental_service,
    )


def run_smoke_test(settings: Settings) -> int:
    """Exercise the MCP dispatcher without live network calls."""

    class StubSearchService:
        def search(self, query: str, date_from: object, date_to: object, max_results: int, sources: list[str]) -> dict[str, object]:
            paper = PaperRecord(
                title="Example suppressor tRNA paper",
                authors=["A. Researcher", "B. Scientist"],
                summary="Synthetic smoke-test summary.",
                journal="Nature Biotechnology",
                publication_date="2026-03-01",
                doi="10.1000/example",
                identifier="12345678",
                url="https://pubmed.ncbi.nlm.nih.gov/12345678/",
                source="pubmed",
                rank_hints={"smoke_test": True},
            )
            return {
                "query": query,
                "date_from": getattr(date_from, "isoformat", lambda: None)() if date_from else None,
                "date_to": getattr(date_to, "isoformat", lambda: None)() if date_to else None,
                "max_results": max_results,
                "sources": sources,
                "results": [paper.to_dict()],
                "provenance": {"sources_queried": sources},
                "warnings": [],
            }

    class StubRetrievalService:
        def retrieve(self, identifier: str) -> dict[str, object]:
            return {
                "input_identifier": identifier,
                "resolved_identifier": {
                    "kind": "doi",
                    "value": identifier,
                    "confidence": "high",
                    "notes": ["Smoke test stub."],
                },
                "pdf_url": "https://example.org/paper.pdf",
                "local_saved_path": None,
                "open_access": True,
                "fallback_landing_page_url": "https://example.org/paper",
                "status": "pdf_available",
                "reason": None,
                "warnings": [],
            }

    with tempfile.TemporaryDirectory(prefix="rna-lit-mcp-smoke-") as temp_dir:
        db_path = Path(temp_dir) / "experimental_results.sqlite"
        initialize_database(db_path, replace=True)
        experimental_service = ExperimentalDatabaseService(
            repository=SQLiteExperimentalRepository(db_path),
            repository_name="sqlite",
        )
        smoke_settings = Settings(
            project_root=settings.project_root,
            db_path=db_path,
            download_dir=Path(temp_dir) / "downloads",
            log_level=settings.log_level,
            http_timeout_seconds=settings.http_timeout_seconds,
            max_results_default=settings.max_results_default,
            default_sources=settings.default_sources,
            download_pdfs=False,
            ncbi_email=settings.ncbi_email,
            ncbi_api_key=settings.ncbi_api_key,
            unpaywall_email=settings.unpaywall_email,
            crossref_mailto=settings.crossref_mailto,
        )
        app = LiteratureMCPApplication(
            settings=smoke_settings,
            search_service=StubSearchService(),
            retrieval_service=StubRetrievalService(),
            experimental_service=experimental_service,
        )

        requests = [
            {"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {}},
            {"jsonrpc": "2.0", "id": 2, "method": "tools/list", "params": {}},
            {
                "jsonrpc": "2.0",
                "id": 3,
                "method": "tools/call",
                "params": {
                    "name": "search_papers",
                    "arguments": {"query": "suppressor tRNA design", "max_results": 3},
                },
            },
            {
                "jsonrpc": "2.0",
                "id": 4,
                "method": "tools/call",
                "params": {
                    "name": "retrieve_paper_pdf",
                    "arguments": {"identifier": "10.1000/example"},
                },
            },
            {
                "jsonrpc": "2.0",
                "id": 5,
                "method": "tools/call",
                "params": {
                    "name": "query_experimental_database",
                    "arguments": {"query": "CFTR", "max_results": 2},
                },
            },
        ]

        for request in requests:
            response = app.handle_request(request)
            if response is None:
                continue
            print(json.dumps(response, indent=2, ensure_ascii=False))

    return 0


def main(argv: list[str] | None = None) -> int:
    """CLI entrypoint for the MCP server."""

    parser = argparse.ArgumentParser(description="RNA literature MCP server")
    parser.add_argument("--smoke-test", action="store_true", help="Run a local smoke test instead of serving MCP")
    args = parser.parse_args(argv)

    settings = Settings.from_env()
    configure_logging(settings.log_level)

    if args.smoke_test:
        return run_smoke_test(settings)

    initialize_database(settings.db_path, replace=False)
    app = build_application(settings)
    return app.serve_stdio()


if __name__ == "__main__":
    raise SystemExit(main())
