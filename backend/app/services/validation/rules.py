from dataclasses import dataclass


@dataclass(frozen=True)
class ValidationTemplate:
    category: str
    name: str
    version: int
    rules: dict
    template_id: str | None = None


DEFAULT_TEMPLATES = {
    "agreement": {
        "name": "Legacy Sale Agreement",
        "mandatory_fields": ["date_candidates", "amount_candidates"],
        "field_rules": {},
        "clauses": [],
    },
    "sale_agreement": {
        "name": "Standard Sale Agreement",
        "mandatory_fields": [
            "buyer_name",
            "seller_name",
            "property_id",
            "agreement_date",
            "property_value",
        ],
        "field_rules": {
            "agreement_date": {"type": "date"},
            "property_id": {
                "type": "property_identifier",
                "pattern": r"^[A-Z0-9][A-Z0-9 /_-]{3,}$",
            },
            "property_value": {"type": "monetary"},
            "registration_number": {"type": "text"},
        },
        "clauses": [
            {
                "name": "payment_terms",
                "expected_text": "payment terms",
                "aliases": ["payment terms", "payment schedule"],
                "risky_terms": ["payment at sole discretion", "non-refundable"],
            },
            {
                "name": "possession",
                "expected_text": "possession",
                "aliases": ["possession", "handover"],
                "risky_terms": ["possession at seller discretion"],
            },
            {
                "name": "termination",
                "expected_text": "termination",
                "aliases": ["termination", "cancellation"],
                "risky_terms": ["terminate without notice"],
            },
        ],
    },
    "allotment_letter": {
        "name": "Standard Allotment Letter",
        "mandatory_fields": [
            "property_id",
            "agreement_date",
            "property_value",
        ],
        "field_rules": {
            "agreement_date": {"type": "date"},
            "property_id": {
                "type": "property_identifier",
                "pattern": r"^[A-Z0-9][A-Z0-9 /_-]{3,}$",
            },
            "property_value": {"type": "monetary"},
        },
        "clauses": [
            {
                "name": "allotment",
                "expected_text": "allotment",
                "aliases": ["allotment", "allotted"],
                "risky_terms": ["subject to management discretion"],
            },
            {
                "name": "payment",
                "expected_text": "payment",
                "aliases": ["payment", "booking amount"],
                "risky_terms": ["non-refundable"],
            },
        ],
    },
    "lease_agreement": {
        "name": "Standard Lease Agreement",
        "mandatory_fields": [
            "tenant_name",
            "landlord_name",
            "property_address",
            "lease_start_date",
            "lease_end_date",
            "monthly_rent",
        ],
        "field_rules": {
            "lease_start_date": {"type": "date"},
            "lease_end_date": {"type": "date"},
            "monthly_rent": {"type": "monetary"},
            "security_deposit": {"type": "monetary"},
        },
        "clauses": [
            {
                "name": "rent",
                "expected_text": "monthly rent",
                "aliases": ["monthly rent", "rent"],
                "risky_terms": ["rent may change without notice"],
            },
            {
                "name": "security_deposit",
                "expected_text": "security deposit",
                "aliases": ["security deposit", "deposit"],
                "risky_terms": ["deposit is non-refundable"],
            },
            {
                "name": "term",
                "expected_text": "lease term",
                "aliases": ["lease term", "term of lease"],
                "risky_terms": ["term may change unilaterally"],
            },
            {
                "name": "termination",
                "expected_text": "termination",
                "aliases": ["termination", "cancellation"],
                "risky_terms": ["terminate without notice"],
            },
        ],
    },
    "kyc": {
        "name": "Standard KYC Document",
        "mandatory_fields": [
            "person_name",
            "document_type",
            "document_number",
        ],
        "field_rules": {
            "date_of_birth": {"type": "date"},
            "document_number": {
                "type": "property_identifier",
                "pattern": r"^[A-Z0-9][A-Z0-9 -]{4,}$",
            },
        },
        "clauses": [],
    },
}


def default_template(category: str) -> ValidationTemplate:
    rules = DEFAULT_TEMPLATES.get(category)
    if rules is None:
        return ValidationTemplate(
            category=category,
            name="Generic Document",
            version=1,
            rules={
                "mandatory_fields": [],
                "field_rules": {},
                "clauses": [],
            },
        )
    return ValidationTemplate(
        category=category,
        name=rules["name"],
        version=1,
        rules=rules,
    )
