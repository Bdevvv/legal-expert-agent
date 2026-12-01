"""
Unit tests for agent_engine.py
Verifies OpenRouter free models round-robin rotation, multi-model fallback generation,
statutory guardrail enforcement, memo synthesis, and drafting integration.
"""

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from agent_engine import advise_on_query, draft_contract, get_round_robin_models
from config import OPENROUTER_FREE_MODELS


class TestAgentEngine(unittest.TestCase):

    def test_round_robin_rotation(self):
        """Verifies that consecutive calls to get_round_robin_models rotate across all free models."""
        num_models = len(OPENROUTER_FREE_MODELS)
        self.assertGreaterEqual(num_models, 3, "At least 3 free models expected in pool")

        seen_primaries = []
        for _ in range(num_models):
            primary, fallbacks = get_round_robin_models()
            seen_primaries.append(primary)
            # Verify fallbacks contains up to 3 models (OpenRouter max limit)
            expected_fallbacks_len = min(3, num_models - 1)
            self.assertEqual(len(fallbacks), expected_fallbacks_len)
            self.assertNotIn(primary, fallbacks, "Primary model should not be duplicated in fallbacks")

        # Verify all models in the pool were hit once during the round
        self.assertEqual(set(seen_primaries), set(OPENROUTER_FREE_MODELS))

    def test_kerala_night_shift_guardrails(self):
        opinion = advise_on_query(
            "Can we engage female software engineers on night shifts at Infopark Kochi?",
            user_id="test_user_01",
            channel_id="test_channel_01"
        )
        self.assertEqual(opinion["conclusion_status"], "CONDITIONALLY PERMITTED")
        self.assertIn("S.R.O. No. 610/2015", opinion["summary"])
        # Verify pre-action advisory fields
        self.assertIn("pre_action_verdict", opinion)
        self.assertIn("ratio_decidendi", opinion)
        self.assertIn("email_guidance", opinion)
        self.assertIn("safe_phrasing", opinion["email_guidance"])
        self.assertGreaterEqual(len(opinion["email_guidance"]["red_flags"]), 1)
        self.assertEqual(opinion.get("suggested_template"), "night-shift-consent")
        # Assert all 5 mandatory conditions are reflected in checklist
        self.assertGreaterEqual(len(opinion["checklist"]), 5)
        # Assert statutory matrix cites Kerala Shops Act
        acts = [m["act"] for m in opinion["statutory_matrix"]]
        self.assertTrue(any("Kerala" in a for a in acts))
        # Verify Legal Buddy UX fields
        self.assertIn("headline", opinion)
        self.assertIn("bottom_line", opinion)
        self.assertIn("buddy_advice", opinion)
        self.assertIn("strategic_options", opinion)
        self.assertIn("draft_communication", opinion)
        self.assertIn("recommended_wording", opinion["draft_communication"])

    def test_section_27_non_compete_voidness(self):
        opinion = advise_on_query(
            "Is a 2-year post-termination non-compete clause valid in India?",
            user_id="test_user_02",
            channel_id="test_channel_02"
        )
        self.assertTrue(any(k in opinion["conclusion_status"] for k in ["VOID", "PROHIBITED"]))
        self.assertEqual(opinion.get("pre_action_verdict"), "DO NOT PROCEED AS-IS")
        full_text = f"{opinion['summary']} {opinion.get('ratio_decidendi', '')} {str(opinion.get('statutory_matrix', ''))}"
        self.assertIn("27", full_text)
        self.assertIn("email_guidance", opinion)
        self.assertEqual(opinion.get("suggested_template"), "non-compete")
        # Verify Legal Buddy UX fields
        self.assertIn("headline", opinion)
        self.assertIn("bottom_line", opinion)
        self.assertIn("buddy_advice", opinion)

    def test_deterministic_legal_buddy_fields(self):
        from agent_engine import generate_deterministic_opinion
        from db_retriever import search_statutory_sections
        res = search_statutory_sections("termination notice period kerala")
        op = generate_deterministic_opinion("Can I terminate an employee on probation without notice in Kerala?", res)
        self.assertIn("headline", op)
        self.assertIn("bottom_line", op)
        self.assertIn("buddy_advice", op)
        self.assertGreaterEqual(len(op["strategic_options"]), 2)
        self.assertGreaterEqual(len(op["risks_and_traps"]), 1)
        self.assertIn("recommended_wording", op["draft_communication"])
        self.assertGreaterEqual(len(op["key_statutes_cited"]), 1)

    def test_contract_drafting_integration(self):
        rendered, filename, final_vars = draft_contract(
            "night-shift-consent",
            {"COMPANY_NAME": "Trivandrum Analytics", "EMPLOYEE_NAME": "Meera Pillai"},
            user_id="test_user_03"
        )
        self.assertIn("Trivandrum Analytics", rendered)
        self.assertIn("Meera Pillai", rendered)
        self.assertTrue(filename.endswith(".md"))


if __name__ == "__main__":
    unittest.main()
