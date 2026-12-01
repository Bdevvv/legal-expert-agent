#!/usr/bin/env python3
# /// script
# requires-python = ">=3.12"
# dependencies = []
# ///
"""
drafting_engine.py
Statutory Contract & Compliance Agreement Generator for Indian & Kerala Legal Frameworks.
Renders auditable Markdown templates from templates/drafts/ with variable substitution.
"""

import argparse
import json
import os
import sys
from datetime import datetime
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
TEMPLATES_DIR = BASE_DIR / "templates" / "drafts"

TEMPLATES = {
    "night-shift-consent": "night_shift_consent.md",
    "posh-order": "posh_committee_order.md",
    "non-compete": "non_compete_covenant.md",
    "non-compete-covenant": "non_compete_covenant.md",
}


def list_available_templates():
    return sorted(list(set(TEMPLATES.keys())))


def render_template(template_name, variables=None):
    normalized_name = template_name.lower().strip()
    if normalized_name not in TEMPLATES:
        available = ", ".join(list_available_templates())
        raise ValueError(f"Unknown template '{template_name}'. Available: {available}")

    filename = TEMPLATES[normalized_name]
    template_path = TEMPLATES_DIR / filename
    if not template_path.exists():
        raise FileNotFoundError(f"Template file '{filename}' not found in {TEMPLATES_DIR}")

    raw_text = template_path.read_text(encoding="utf-8")

    vars_dict = {
        "COMPANY_NAME": "Acme Infotech (Kerala) Private Limited",
        "REGISTRATION_NO": "KL/EKM/2026/COMM/88412",
        "ESTABLISHMENT_ADDRESS": "Infopark Phase II, Kakkanad, Kochi, Kerala - 682042",
        "EMPLOYEE_NAME": "Ananya Nair",
        "EMPLOYEE_ID": "EMP-8041",
        "DESIGNATION": "Senior Software Engineer",
        "RESIDENTIAL_ADDRESS": "Plot 14, Green Valley Enclave, Edappally, Kochi - 682024",
        "EMERGENCY_CONTACT": "+91 98460 12345",
        "HELPLINE_PHONE": "1800-425-8888",
        "AUTHORIZED_SIGNATORY": "Radhika Menon",
        "ORDER_REF": f"ICC/ORD/{datetime.now().year}/01",
        "PRESIDING_OFFICER": "Radhika Menon",
        "PO_DESIGNATION": "VP of Operations",
        "PO_EMAIL": "radhika.menon@company.com",
        "MEMBER_1_NAME": "Deepa Krishnan",
        "MEMBER_1_DESIGNATION": "Senior HR Manager",
        "MEMBER_2_NAME": "Sanjay Varma",
        "MEMBER_2_DESIGNATION": "Lead Architect",
        "EXTERNAL_MEMBER": "Adv. Lakshmi Narayanan",
        "ICC_EMAIL": "posh.committee@company.com",
        "ICC_PHONE": "+91 484 290 8000",
        "DATE": datetime.now().strftime("%Y-%m-%d"),
        "LOCATION": "Kochi, Kerala",
    }

    if variables:
        for k, v in variables.items():
            if v is not None:
                vars_dict[k.upper()] = str(v)

    rendered = raw_text
    for placeholder, val in vars_dict.items():
        rendered = rendered.replace(f"{{{{{placeholder}}}}}", val)

    return rendered, vars_dict


def main():
    parser = argparse.ArgumentParser(description="Statutory Legal Drafting Engine")
    parser.add_argument("template", nargs="?", choices=list_available_templates(), help="Drafting template name")
    parser.add_argument("--list", action="store_true", help="List available templates")
    parser.add_argument("--company", help="Company/Establishment Name")
    parser.add_argument("--employee", help="Employee Name")
    parser.add_argument("--address", help="Establishment Address")
    parser.add_argument("--date", help="Effective Date (YYYY-MM-DD)")
    parser.add_argument("--presiding-officer", help="POSH ICC Presiding Officer Name")
    parser.add_argument("--json", action="store_true", help="Output machine-readable JSON")
    args = parser.parse_args()

    if args.list or not args.template:
        available = list_available_templates()
        if args.json:
            print(json.dumps({"available_templates": available}, indent=2))
        else:
            print("Available Drafting Templates:")
            for t in available:
                print(f"  * {t}")
        return

    custom_vars = {
        "COMPANY_NAME": args.company,
        "EMPLOYEE_NAME": args.employee,
        "ESTABLISHMENT_ADDRESS": args.address,
        "DATE": args.date,
        "PRESIDING_OFFICER": args.presiding_officer,
    }

    try:
        draft, vars_used = render_template(args.template, custom_vars)
        if args.json:
            output = {
                "template": args.template,
                "status": "SUCCESS",
                "rendered_text": draft,
                "variables": vars_used,
            }
            print(json.dumps(output, indent=2))
        else:
            print(draft)
    except Exception as e:
        if args.json:
            print(json.dumps({"error": str(e)}, indent=2))
            sys.exit(1)
        else:
            print(f"[DRAFTING-ERROR] {e}", file=sys.stderr)
            sys.exit(1)


if __name__ == "__main__":
    main()
