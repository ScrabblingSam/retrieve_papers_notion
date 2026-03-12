"""Database repository implementations."""

from __future__ import annotations

import sqlite3
from pathlib import Path
from typing import Any, Protocol

from .errors import BackendError
from .models import ExperimentalRecord


class ExperimentalRepository(Protocol):
    """Repository interface for experimental result lookups."""

    def query(self, query: str, filters: dict[str, Any], max_results: int) -> list[ExperimentalRecord]:
        """Query the repository."""


class SQLiteExperimentalRepository:
    """SQLite implementation of the experimental result repository."""

    SEARCH_COLUMNS = [
        "target_gene",
        "transcript",
        "mutation",
        "stop_codon",
        "ptc_context",
        "suppressor_trna_design",
        "assay_type",
        "cell_line",
        "system",
        "notes",
        "provenance",
    ]

    EXACT_FILTERS = {
        "target_gene",
        "transcript",
        "mutation",
        "stop_codon",
        "assay_type",
        "cell_line",
        "system",
        "source_paper_doi",
        "source_paper_pmid",
    }

    def __init__(self, db_path: Path) -> None:
        self.db_path = db_path

    def query(self, query: str, filters: dict[str, Any], max_results: int) -> list[ExperimentalRecord]:
        """Run a parameterized SQLite search."""

        try:
            connection = sqlite3.connect(self.db_path)
            connection.row_factory = sqlite3.Row
        except sqlite3.Error as exc:
            raise BackendError(
                "Could not connect to the SQLite experimental database.",
                details={"db_path": str(self.db_path), "reason": str(exc)},
                retryable=False,
            ) from exc

        clauses: list[str] = []
        params: list[Any] = []

        normalized_query = query.strip()
        if normalized_query != "*":
            like_value = f"%{normalized_query.lower()}%"
            search_clause = " OR ".join([f"LOWER({column}) LIKE ?" for column in self.SEARCH_COLUMNS])
            clauses.append(f"({search_clause})")
            params.extend([like_value] * len(self.SEARCH_COLUMNS))

        for key, value in filters.items():
            if key in self.EXACT_FILTERS:
                clauses.append(f"LOWER({key}) = ?")
                params.append(str(value).lower())
            elif key == "min_readthrough_efficiency":
                clauses.append("readthrough_efficiency >= ?")
                params.append(float(value))
            elif key == "max_readthrough_efficiency":
                clauses.append("readthrough_efficiency <= ?")
                params.append(float(value))

        where_sql = f"WHERE {' AND '.join(clauses)}" if clauses else ""
        sql = f"""
            SELECT
                id,
                target_gene,
                transcript,
                mutation,
                stop_codon,
                ptc_context,
                suppressor_trna_design,
                readthrough_efficiency,
                assay_type,
                cell_line,
                system,
                notes,
                provenance,
                source_paper_doi,
                source_paper_pmid
            FROM experimental_results
            {where_sql}
            ORDER BY (readthrough_efficiency IS NULL) ASC, readthrough_efficiency DESC, id ASC
            LIMIT ?
        """
        params.append(max_results)

        try:
            rows = connection.execute(sql, params).fetchall()
        except sqlite3.Error as exc:
            raise BackendError(
                "SQLite query failed.",
                details={"db_path": str(self.db_path), "reason": str(exc)},
                retryable=False,
            ) from exc
        finally:
            connection.close()

        return [self._row_to_record(row) for row in rows]

    @staticmethod
    def _row_to_record(row: sqlite3.Row) -> ExperimentalRecord:
        return ExperimentalRecord(
            record_id=row["id"],
            target_gene=row["target_gene"],
            transcript=row["transcript"],
            mutation=row["mutation"],
            stop_codon=row["stop_codon"],
            ptc_context=row["ptc_context"],
            suppressor_trna_design=row["suppressor_trna_design"],
            readthrough_efficiency=row["readthrough_efficiency"],
            assay_type=row["assay_type"],
            cell_line=row["cell_line"],
            system=row["system"],
            notes=row["notes"],
            provenance=row["provenance"],
            source_paper_doi=row["source_paper_doi"],
            source_paper_pmid=row["source_paper_pmid"],
        )
