"""
Unit tests for db_retriever.py
Verifies SQLite FTS5 BM25 search speed, precision, and Kerala SRO annotations.
"""

import sys
import unittest
from pathlib import Path

# Add cloud_legal_agent to path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from db_retriever import search_statutory_sections, format_context_for_llm, assert_db_available


class TestDbRetriever(unittest.TestCase):

    def setUp(self):
        assert_db_available()

    def test_database_connection_and_stats(self):
        res = search_statutory_sections("factory", limit=3)
        self.assertGreater(res["total_matches"], 0)
        self.assertLess(res["elapsed_ms"], 250, "FTS5 query should execute in under 250ms")

    def test_kerala_night_shift_reconciliation(self):
        res = search_statutory_sections("women night shift kerala", regime="active", limit=5)
        self.assertGreater(len(res["matched_sections"]), 0)

        # Check for Kerala SRO 610/2015 annotation
        banners = res.get("reconciled_banners", [])
        self.assertTrue(len(banners) > 0, "Expected Kerala SRO reconciliation banner")
        has_sro_610 = any("610/2015" in b["sro_annotation"] for b in banners)
        self.assertTrue(has_sro_610, "S.R.O. No. 610/2015 must be flagged for Kerala night work")

    def test_section_27_contract_act_lookup(self):
        res = search_statutory_sections("restraint of trade non compete contract", regime="active", limit=3)
        self.assertGreater(len(res["matched_sections"]), 0)
        top_sec = res["matched_sections"][0]
        self.assertIn("contract", top_sec["act_title"].lower())

    def test_llm_context_formatting(self):
        res = search_statutory_sections("women night shift", regime="active", limit=2)
        ctx = format_context_for_llm(res)
        self.assertIn("STATUTORY PROVISIONS RETRIEVED", ctx)
        self.assertIn("MANDATORY STATE SRO MODIFICATIONS", ctx)


if __name__ == "__main__":
    unittest.main()
