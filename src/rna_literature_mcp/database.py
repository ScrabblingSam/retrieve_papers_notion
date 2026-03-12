"""Database schema creation and seed data."""

from __future__ import annotations

import sqlite3
from pathlib import Path
from typing import Any


SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS experimental_results (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    target_gene TEXT,
    transcript TEXT,
    mutation TEXT,
    stop_codon TEXT,
    ptc_context TEXT,
    suppressor_trna_design TEXT,
    readthrough_efficiency REAL,
    assay_type TEXT,
    cell_line TEXT,
    system TEXT,
    notes TEXT,
    provenance TEXT,
    source_paper_doi TEXT,
    source_paper_pmid TEXT
);

CREATE INDEX IF NOT EXISTS idx_experimental_target_gene ON experimental_results(target_gene);
CREATE INDEX IF NOT EXISTS idx_experimental_mutation ON experimental_results(mutation);
CREATE INDEX IF NOT EXISTS idx_experimental_stop_codon ON experimental_results(stop_codon);
"""


SEED_RECORDS: list[dict[str, Any]] = [
    {
        "target_gene": "CFTR",
        "transcript": "NM_000492.4",
        "mutation": "W1282X",
        "stop_codon": "UGA",
        "ptc_context": "UCA UGA GAA",
        "suppressor_trna_design": "Ser-anticodon UCA variant with acceptor-stem stabilization",
        "readthrough_efficiency": 18.4,
        "assay_type": "Dual-luciferase reporter",
        "cell_line": "HEK293T",
        "system": "mammalian cell culture",
        "notes": "Synthetic seed example for workflow testing. Illustrates a moderate readthrough case.",
        "provenance": "synthetic_seed_example",
        "source_paper_doi": None,
        "source_paper_pmid": None,
    },
    {
        "target_gene": "TP53",
        "transcript": "NM_000546.6",
        "mutation": "R213X",
        "stop_codon": "UGA",
        "ptc_context": "CAG UGA GAG",
        "suppressor_trna_design": "Engineered sup-tRNASer with discriminator-base variant",
        "readthrough_efficiency": 11.2,
        "assay_type": "Flow cytometry reporter",
        "cell_line": "H1299",
        "system": "mammalian cell culture",
        "notes": "Synthetic seed example for workflow testing. Models a p53 nonsense-rescue screen.",
        "provenance": "synthetic_seed_example",
        "source_paper_doi": None,
        "source_paper_pmid": None,
    },
    {
        "target_gene": "DMD",
        "transcript": "NM_004006.3",
        "mutation": "E2035X",
        "stop_codon": "UAG",
        "ptc_context": "GGC UAG CUA",
        "suppressor_trna_design": "Leu-derived suppressor tRNA with orthogonal expression cassette",
        "readthrough_efficiency": 7.6,
        "assay_type": "Western blot",
        "cell_line": "C2C12",
        "system": "myoblast differentiation assay",
        "notes": "Synthetic seed example for workflow testing. Useful for stop-codon specific filtering.",
        "provenance": "synthetic_seed_example",
        "source_paper_doi": None,
        "source_paper_pmid": None,
    },
    {
        "target_gene": "SCN2A",
        "transcript": "NM_021007.3",
        "mutation": "R102X",
        "stop_codon": "UAA",
        "ptc_context": "AAC UAA GCU",
        "suppressor_trna_design": "sup-tRNASer library hit with variable T-arm",
        "readthrough_efficiency": 5.9,
        "assay_type": "Electrophysiology proxy reporter",
        "cell_line": "iPSC-derived neurons",
        "system": "neuronal differentiation model",
        "notes": "Synthetic seed example for workflow testing. Low but non-zero readthrough.",
        "provenance": "synthetic_seed_example",
        "source_paper_doi": None,
        "source_paper_pmid": None,
    },
    {
        "target_gene": "OTC",
        "transcript": "NM_000531.6",
        "mutation": "R40X",
        "stop_codon": "UGA",
        "ptc_context": "CUG UGA CCA",
        "suppressor_trna_design": "Suppressor tRNA with promoter tuning and 3' trailer optimization",
        "readthrough_efficiency": 14.7,
        "assay_type": "qPCR plus reporter",
        "cell_line": "HepG2",
        "system": "hepatocyte-like model",
        "notes": "Synthetic seed example for workflow testing. Captures a liver-relevant RNA therapeutics use case.",
        "provenance": "synthetic_seed_example",
        "source_paper_doi": None,
        "source_paper_pmid": None,
    },
]


def initialize_database(db_path: Path, replace: bool = False) -> Path:
    """Create the SQLite schema and seed records."""

    db_path.parent.mkdir(parents=True, exist_ok=True)
    if replace and db_path.exists():
        db_path.unlink()

    connection = sqlite3.connect(db_path)
    try:
        connection.executescript(SCHEMA_SQL)
        existing_count = connection.execute("SELECT COUNT(*) FROM experimental_results").fetchone()[0]
        if existing_count == 0:
            connection.executemany(
                """
                INSERT INTO experimental_results (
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
                ) VALUES (
                    :target_gene,
                    :transcript,
                    :mutation,
                    :stop_codon,
                    :ptc_context,
                    :suppressor_trna_design,
                    :readthrough_efficiency,
                    :assay_type,
                    :cell_line,
                    :system,
                    :notes,
                    :provenance,
                    :source_paper_doi,
                    :source_paper_pmid
                )
                """,
                SEED_RECORDS,
            )
        connection.commit()
    finally:
        connection.close()
    return db_path
