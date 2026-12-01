"""
Unit tests for drafting_engine.py
Verifies template discovery, variable substitution, and statutory compliance clauses.
"""

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from drafting_engine import list_available_templates, render_statutory_template


class TestDraftingEngine(unittest.TestCase):

    def test_list_templates(self):
        templates = list_available_templates()
        self.assertIn("night-shift-consent", templates)
        self.assertIn("posh-order", templates)
        self.assertIn("non-compete", templates)

    def test_render_night_shift_consent(self):
        rendered, vars_dict = render_statutory_template(
            "night-shift-consent",
            {"COMPANY_NAME": "Kakkanad Tech Solutions", "EMPLOYEE_NAME": "Pooja Menon"}
        )
        self.assertIn("Kakkanad Tech Solutions", rendered)
        self.assertIn("Pooja Menon", rendered)
        # Verify mandatory statutory citations are present
        self.assertIn("S.R.O. No. 610/2015", rendered)
        self.assertIn("Kerala Shops and Commercial Establishments Act", rendered)
        self.assertNotIn("{{COMPANY_NAME}}", rendered, "All placeholders should be resolved")

    def test_render_posh_order(self):
        rendered, vars_dict = render_statutory_template(
            "posh-order",
            {"PRESIDING_OFFICER": "Adv. Deepa Nair", "COMPANY_NAME": "Cochin Labs"}
        )
        self.assertIn("Adv. Deepa Nair", rendered)
        self.assertIn("Cochin Labs", rendered)
        self.assertIn("Sexual Harassment of Women at Workplace (Prevention, Prohibition and Redressal) Act, 2013", rendered)

    def test_render_non_compete_statutory_guardrail(self):
        rendered, vars_dict = render_statutory_template(
            "non-compete",
            {"COMPANY_NAME": "Apex Cloud Systems", "EMPLOYEE_NAME": "Rahul Verma"}
        )
        self.assertIn("Apex Cloud Systems", rendered)
        self.assertIn("Rahul Verma", rendered)
        self.assertIn("Section 27", rendered)
        self.assertIn("Indian Contract Act, 1872", rendered)


if __name__ == "__main__":
    unittest.main()
