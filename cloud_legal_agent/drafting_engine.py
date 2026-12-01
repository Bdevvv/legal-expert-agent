"""
drafting_engine.py
Statutory Contract & Compliance Agreement Generator for Indian & Kerala Legal Frameworks.
Renders canonical Markdown agreements from templates/drafts/ with variable substitution.
"""

from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Tuple
from config import TEMPLATES_DIR


TEMPLATES = {
    "night-shift-consent": "night_shift_consent.md",
    "posh-order": "posh_committee_order.md",
    "non-compete": "non_compete_covenant.md",
    "non-compete-covenant": "non_compete_covenant.md",
}


def list_available_templates() -> List[str]:
    """Returns sorted list of distinct supported template names."""
    return sorted(list(set(TEMPLATES.keys())))


def render_statutory_template(
    template_name: str,
    custom_vars: Dict[str, Any] = None
) -> Tuple[str, Dict[str, str]]:
    """
    Renders an auditable statutory legal document from templates with variable substitution.

    Args:
        template_name: Identifier of the template (e.g., 'night-shift-consent').
        custom_vars: Optional dict of variables to override default values.

    Returns:
        Tuple of (rendered_document_text, final_variables_dict).
    """
    normalized_name = template_name.lower().strip()
    if normalized_name not in TEMPLATES:
        available = ", ".join(list_available_templates())
        raise ValueError(f"Unknown template '{template_name}'. Available templates: {available}")

    filename = TEMPLATES[normalized_name]
    template_path = TEMPLATES_DIR / filename
    if not template_path.exists():
        raise FileNotFoundError(f"Template file '{filename}' not found in {TEMPLATES_DIR}")

    raw_text = template_path.read_text(encoding="utf-8")

    vars_dict: Dict[str, str] = {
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

    if custom_vars:
        for k, v in custom_vars.items():
            if v is not None:
                vars_dict[k.upper()] = str(v)

    rendered = raw_text
    for placeholder, val in vars_dict.items():
        rendered = rendered.replace(f"{{{{{placeholder}}}}}", val)

    return rendered, vars_dict
