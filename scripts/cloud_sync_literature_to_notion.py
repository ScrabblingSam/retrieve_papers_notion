#!/usr/bin/env python3
"""Run a cloud-compatible literature sync directly against APIs and Notion."""

from __future__ import annotations

import os
import sys
from datetime import date, timedelta
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[1]
SRC_DIR = PROJECT_ROOT / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from rna_literature_mcp.backends.arxiv import ArxivBackend  # noqa: E402
from rna_literature_mcp.backends.crossref import CrossrefBackend  # noqa: E402
from rna_literature_mcp.backends.pubmed import PubMedBackend  # noqa: E402
from rna_literature_mcp.config import Settings  # noqa: E402
from rna_literature_mcp.errors import ValidationError  # noqa: E402
from rna_literature_mcp.http_client import HttpClient  # noqa: E402
from rna_literature_mcp.logging_utils import configure_logging  # noqa: E402
from rna_literature_mcp.notion import NotionClient, NotionPaper, normalize_notion_page_id  # noqa: E402
from rna_literature_mcp.services.paper_search import PaperSearchService  # noqa: E402
from rna_literature_mcp.utils import parse_iso_date  # noqa: E402


DEFAULT_QUERY = (
    "RNA therapeutics OR suppressor tRNA design OR nonsense suppression "
    "OR RNA 3D structure prediction OR engineered RNAs OR RNA bioinformatics"
)


def main() -> int:
    """CLI entrypoint."""

    settings = Settings.from_env()
    configure_logging(settings.log_level)

    notion_token = os.environ.get("NOTION_API_TOKEN")
    notion_target = os.environ.get("NOTION_TARGET_PAGE")
    if not notion_token or not notion_target:
        raise ValidationError(
            "NOTION_API_TOKEN and NOTION_TARGET_PAGE are required for cloud sync.",
            details={"NOTION_API_TOKEN": bool(notion_token), "NOTION_TARGET_PAGE": bool(notion_target)},
        )

    query = os.environ.get("RNA_LITERATURE_QUERY", DEFAULT_QUERY).strip()
    max_results = int(os.environ.get("RNA_LITERATURE_MAX_RESULTS", str(settings.max_results_default)))
    sources = [
        item.strip().lower()
        for item in os.environ.get("RNA_LITERATURE_SOURCES", "pubmed,crossref").split(",")
        if item.strip()
    ]

    default_date_from = date.today() - timedelta(days=7)
    date_from = parse_iso_date(os.environ.get("RNA_LITERATURE_DATE_FROM"), "RNA_LITERATURE_DATE_FROM")
    date_to = parse_iso_date(os.environ.get("RNA_LITERATURE_DATE_TO"), "RNA_LITERATURE_DATE_TO")
    if date_from is None:
        date_from = default_date_from

    http_client = HttpClient(settings)
    search_service = PaperSearchService(
        backends={
            "pubmed": PubMedBackend(http_client=http_client, settings=settings),
            "crossref": CrossrefBackend(http_client=http_client, settings=settings),
            "arxiv": ArxivBackend(http_client=http_client),
        }
    )
    notion_client = NotionClient(http_client=http_client, token=notion_token)

    result = search_service.search(
        query=query,
        date_from=date_from,
        date_to=date_to,
        max_results=max_results,
        sources=sources,
    )

    page_id = normalize_notion_page_id(notion_target)
    existing_urls = notion_client.collect_page_urls(page_id)
    new_papers = [
        NotionPaper(
            title=paper["title"],
            url=paper["url"],
            date=paper.get("date"),
            abstract=paper.get("abstract"),
            journal=paper.get("journal"),
            doi=paper.get("doi"),
        )
        for paper in result["results"]
        if paper.get("url") and paper["url"] not in existing_urls
    ]

    section_title = f"Literature update - {date.today().isoformat()}"
    notion_client.append_literature_section(
        page_id=page_id,
        section_title=section_title,
        papers=new_papers,
        query=query,
        sources=sources,
        date_from=date_from.isoformat() if date_from else None,
        date_to=date_to.isoformat() if date_to else None,
    )

    print(
        {
            "query": query,
            "sources": sources,
            "date_from": date_from.isoformat() if date_from else None,
            "date_to": date_to.isoformat() if date_to else None,
            "retrieved_results": len(result["results"]),
            "new_papers_appended": len(new_papers),
            "notion_target_configured": True,
        }
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
