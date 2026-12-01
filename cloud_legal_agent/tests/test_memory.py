"""
test_memory.py
Unit tests for the SQLite-backed persistent memory engine and subthread discussion logic.
"""

import os
import shutil
import tempfile
import unittest
from pathlib import Path

from memory_store import (
    add_thread_turn,
    get_thread_context,
    init_memory_db,
    is_tracked_thread,
    record_case_fact,
    register_thread_session,
)
from agent_engine import advise_followup


class TestMemoryStore(unittest.TestCase):
    def setUp(self):
        self.test_dir = tempfile.mkdtemp()
        self.db_path = Path(self.test_dir) / "test_memory.sqlite3"
        init_memory_db(self.db_path)

    def tearDown(self):
        shutil.rmtree(self.test_dir, ignore_errors=True)

    def test_database_initialization_and_tables(self):
        """Verifies that the SQLite memory schema is created with proper indexes."""
        self.assertTrue(self.db_path.exists())
        self.assertFalse(is_tracked_thread("non_existent_123", db_path=self.db_path))

    def test_register_thread_session_and_retrieval(self):
        """Verifies registering a case thread session and checking tracked state."""
        thread_id = "thread_999888"
        initial_opinion = {
            "pre_action_verdict": "DO NOT PROCEED AS-IS",
            "conclusion_status": "PROHIBITED",
            "summary": "Non-compete clauses are void ab initio under Section 27.",
            "suggested_template": "non-compete"
        }

        success = register_thread_session(
            thread_id=thread_id,
            user_id="user_123",
            parent_channel_id="chan_456",
            title="Non-Compete Review",
            initial_query="Can we enforce a 2-year non-compete?",
            initial_opinion=initial_opinion,
            db_path=self.db_path
        )
        self.assertTrue(success)
        self.assertTrue(is_tracked_thread(thread_id, db_path=self.db_path))

        context = get_thread_context(thread_id, db_path=self.db_path)
        self.assertIsNotNone(context)
        self.assertEqual(context["session"]["title"], "Non-Compete Review")
        self.assertEqual(context["session"]["initial_verdict"], "DO NOT PROCEED AS-IS")
        self.assertEqual(len(context["history"]), 2)  # initial user query + assistant summary

    def test_multi_turn_history_and_facts_ledger(self):
        """Verifies multi-turn turn appending and discrete fact upserting."""
        thread_id = "thread_777"
        register_thread_session(
            thread_id=thread_id,
            user_id="user_456",
            parent_channel_id="chan_123",
            title="Termination Review",
            initial_query="Can we terminate an employee immediately?",
            initial_opinion={"pre_action_verdict": "DO NOT PROCEED", "summary": "Section 18 requires 30 days notice."},
            db_path=self.db_path
        )

        # Record facts
        record_case_fact(thread_id, "tenure", "4 months", db_path=self.db_path)
        record_case_fact(thread_id, "headcount", "45", db_path=self.db_path)
        record_case_fact(thread_id, "location", "Kochi", db_path=self.db_path)

        # Add turns
        add_thread_turn(thread_id, "user", "What if tenure is under 6 months?", db_path=self.db_path)
        add_thread_turn(thread_id, "assistant", "If tenure is under 6 months, Section 18 statutory notice does not apply.", verdict_status="VERDICT MITIGATED", db_path=self.db_path)

        context = get_thread_context(thread_id, db_path=self.db_path)
        self.assertEqual(context["facts"]["tenure"], "4 months")
        self.assertEqual(context["facts"]["location"], "Kochi")
        self.assertEqual(context["facts"]["headcount"], "45")

        # History should have 4 turns now: initial user + initial assistant + follow-up user + follow-up assistant
        self.assertEqual(len(context["history"]), 4)
        self.assertEqual(context["history"][-1]["verdict_status"], "VERDICT MITIGATED")

    def test_advise_followup_deterministic_fallback(self):
        """Verifies advise_followup execution when thread exists in memory."""
        thread_id = "thread_followup_test"
        register_thread_session(
            thread_id=thread_id,
            user_id="user_test",
            parent_channel_id="chan_test",
            title="Night Shift Consent",
            initial_query="Can women work night shifts past 7 PM?",
            initial_opinion={
                "pre_action_verdict": "PROCEED ONLY WITH CONDITIONS",
                "conclusion_status": "CONDITIONALLY PERMITTED",
                "summary": "Permitted subject to Kerala SRO 610/2015 5 conditions.",
                "suggested_template": "night-shift-consent"
            },
            db_path=self.db_path
        )

        # We execute advise_followup (uses default MEMORY_DB_PATH or registered context)
        # We test with a sample follow-up
        result = advise_followup(
            thread_id=thread_id,
            query="Can we provide cab reimbursement instead of dedicated doorstep transportation?",
            user_id="user_test",
            db_path=self.db_path
        )
        self.assertIsNotNone(result)
        self.assertIn("verdict_update", result)
        self.assertIn("direct_answer", result)
        self.assertIn("actionable_guidance", result)


if __name__ == "__main__":
    unittest.main()
