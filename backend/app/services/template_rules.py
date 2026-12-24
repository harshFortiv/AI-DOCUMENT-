"""Baseline clause/checklist rules. Replace these with client-approved templates per project."""
TEMPLATE_RULES = {
    "agreement": {
        "required_clauses": ["payment", "possession", "termination"],
        "description": "Baseline sale agreement checklist; not legal advice.",
    },
    "sale_agreement": {
        "required_clauses": ["payment", "possession", "termination"],
        "description": "Baseline sale agreement checklist; not legal advice.",
    },
    "lease_agreement": {
        "required_clauses": ["rent", "security deposit", "term", "termination"],
        "description": "Baseline lease checklist; not legal advice.",
    },
    "allotment_letter": {
        "required_clauses": ["unit", "allotment", "payment"],
        "description": "Baseline allotment checklist; not legal advice.",
    },
    "rental_agreement": {
        "required_clauses": ["rent", "security deposit", "term", "termination"],
        "description": "Baseline rental agreement checklist; not legal advice.",
    },
}
