"""Experimental database integration tests."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from rna_literature_mcp.database import initialize_database
from rna_literature_mcp.repositories import SQLiteExperimentalRepository


class ExperimentalDatabaseTests(unittest.TestCase):
    def test_query_returns_seed_matches(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            db_path = Path(temp_dir) / "experimental.sqlite"
            initialize_database(db_path, replace=True)
            repository = SQLiteExperimentalRepository(db_path)
            records = repository.query(query="CFTR", filters={}, max_results=5)
            self.assertEqual(len(records), 1)
            self.assertEqual(records[0].target_gene, "CFTR")

    def test_numeric_filter_applies(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            db_path = Path(temp_dir) / "experimental.sqlite"
            initialize_database(db_path, replace=True)
            repository = SQLiteExperimentalRepository(db_path)
            records = repository.query(
                query="*",
                filters={"min_readthrough_efficiency": 15},
                max_results=10,
            )
            self.assertTrue(records)
            self.assertGreaterEqual(records[0].readthrough_efficiency or 0, 15)


if __name__ == "__main__":
    unittest.main()
