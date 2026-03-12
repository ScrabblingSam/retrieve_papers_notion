"""Typed data structures used by services and backends."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass(slots=True)
class PaperRecord:
    """Normalized literature record."""

    title: str
    authors: list[str]
    summary: str | None
    journal: str | None
    publication_date: str | None
    doi: str | None
    identifier: str | None
    url: str
    source: str
    rank_hints: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        """Return a JSON-ready representation."""

        return {
            "title": self.title,
            "authors": self.authors,
            "abstract": self.summary,
            "summary": self.summary,
            "date": self.publication_date,
            "journal": self.journal,
            "publication_date": self.publication_date,
            "doi": self.doi,
            "identifier": self.identifier,
            "url": self.url,
            "source": self.source,
            "rank_hints": self.rank_hints,
        }


@dataclass(slots=True)
class ExperimentalRecord:
    """Normalized experimental result row."""

    record_id: int
    target_gene: str | None
    transcript: str | None
    mutation: str | None
    stop_codon: str | None
    ptc_context: str | None
    suppressor_trna_design: str | None
    readthrough_efficiency: float | None
    assay_type: str | None
    cell_line: str | None
    system: str | None
    notes: str | None
    provenance: str | None
    source_paper_doi: str | None
    source_paper_pmid: str | None

    def to_dict(self) -> dict[str, Any]:
        """Return a JSON-ready representation."""

        return {
            "record_id": self.record_id,
            "target_gene": self.target_gene,
            "transcript": self.transcript,
            "mutation": self.mutation,
            "stop_codon": self.stop_codon,
            "ptc_context": self.ptc_context,
            "suppressor_trna_design": self.suppressor_trna_design,
            "readthrough_efficiency": self.readthrough_efficiency,
            "assay_type": self.assay_type,
            "cell_line": self.cell_line,
            "system": self.system,
            "notes": self.notes,
            "provenance": self.provenance,
            "source_paper_doi": self.source_paper_doi,
            "source_paper_pmid": self.source_paper_pmid,
        }
