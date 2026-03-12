"""Tool schemas and input validation."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from typing import Any

from .errors import ValidationError
from .utils import ensure_int, ensure_object, ensure_string, ensure_string_list, parse_iso_date


SUPPORTED_SOURCES = {"pubmed", "crossref", "arxiv"}
EXPERIMENTAL_FILTERS = {
    "target_gene",
    "transcript",
    "mutation",
    "stop_codon",
    "assay_type",
    "cell_line",
    "system",
    "source_paper_doi",
    "source_paper_pmid",
    "min_readthrough_efficiency",
    "max_readthrough_efficiency",
}

SEARCH_PAPERS_SCHEMA = {
    "type": "object",
    "properties": {
        "query": {"type": "string", "description": "Scientific paper query string."},
        "date_from": {
            "type": "string",
            "format": "date",
            "description": "Inclusive lower publication date bound in YYYY-MM-DD format.",
        },
        "date_to": {
            "type": "string",
            "format": "date",
            "description": "Inclusive upper publication date bound in YYYY-MM-DD format.",
        },
        "max_results": {
            "type": "integer",
            "minimum": 1,
            "maximum": 50,
            "description": "Maximum number of merged results to return.",
        },
        "sources": {
            "type": "array",
            "items": {"type": "string", "enum": sorted(SUPPORTED_SOURCES)},
            "description": "Optional source list. Defaults to PubMed only.",
        },
    },
    "required": ["query"],
    "additionalProperties": False,
}

RETRIEVE_PAPER_PDF_SCHEMA = {
    "type": "object",
    "properties": {
        "identifier": {
            "type": "string",
            "description": "DOI, PMID, PMCID, arXiv ID, or direct paper URL.",
        }
    },
    "required": ["identifier"],
    "additionalProperties": False,
}

QUERY_EXPERIMENTAL_DATABASE_SCHEMA = {
    "type": "object",
    "properties": {
        "query": {
            "type": "string",
            "description": "Free-text database query. Use '*' for a filter-only lookup.",
        },
        "filters": {
            "type": "object",
            "description": "Optional exact-match or numeric range filters.",
        },
        "max_results": {
            "type": "integer",
            "minimum": 1,
            "maximum": 100,
            "description": "Maximum number of records to return.",
        },
    },
    "required": ["query"],
    "additionalProperties": False,
}


@dataclass(slots=True)
class SearchPapersInput:
    """Validated input for `search_papers`."""

    query: str
    date_from: date | None
    date_to: date | None
    max_results: int
    sources: list[str]


@dataclass(slots=True)
class RetrievePaperInput:
    """Validated input for `retrieve_paper_pdf`."""

    identifier: str


@dataclass(slots=True)
class QueryExperimentalDatabaseInput:
    """Validated input for `query_experimental_database`."""

    query: str
    filters: dict[str, Any]
    max_results: int


def validate_search_papers_input(raw: dict[str, Any], default_max_results: int, default_sources: list[str]) -> SearchPapersInput:
    """Validate `search_papers` arguments."""

    query = ensure_string(raw.get("query"), "query")
    date_from = parse_iso_date(raw.get("date_from"), "date_from")
    date_to = parse_iso_date(raw.get("date_to"), "date_to")
    if date_from and date_to and date_from > date_to:
        raise ValidationError(
            "date_from must be on or before date_to.",
            details={"date_from": str(date_from), "date_to": str(date_to)},
        )
    max_results = ensure_int(raw.get("max_results"), "max_results", default_max_results, 1, 50)
    sources = ensure_string_list(raw.get("sources"), "sources", SUPPORTED_SOURCES) or list(default_sources)
    return SearchPapersInput(
        query=query,
        date_from=date_from,
        date_to=date_to,
        max_results=max_results,
        sources=sources,
    )


def validate_retrieve_paper_input(raw: dict[str, Any]) -> RetrievePaperInput:
    """Validate `retrieve_paper_pdf` arguments."""

    return RetrievePaperInput(identifier=ensure_string(raw.get("identifier"), "identifier"))


def validate_query_experimental_database_input(
    raw: dict[str, Any],
    default_max_results: int,
) -> QueryExperimentalDatabaseInput:
    """Validate `query_experimental_database` arguments."""

    query = ensure_string(raw.get("query"), "query")
    filters = ensure_object(raw.get("filters"), "filters")
    for key in filters:
        if key not in EXPERIMENTAL_FILTERS:
            raise ValidationError(
                "filters contains an unsupported key.",
                details={"unsupported_key": key, "allowed": sorted(EXPERIMENTAL_FILTERS)},
            )
        if key in {"min_readthrough_efficiency", "max_readthrough_efficiency"}:
            try:
                float(filters[key])
            except (TypeError, ValueError) as exc:
                raise ValidationError(
                    f"{key} must be numeric.",
                    details={"field": key, "value": filters[key]},
                ) from exc
    max_results = ensure_int(raw.get("max_results"), "max_results", default_max_results, 1, 100)
    return QueryExperimentalDatabaseInput(query=query, filters=filters, max_results=max_results)
