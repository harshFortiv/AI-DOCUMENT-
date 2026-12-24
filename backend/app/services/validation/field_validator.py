import re
from datetime import datetime

from app.core.config import settings
from .rules import ValidationTemplate


DATE_FORMATS = (
    "%d/%m/%Y",
    "%d-%m-%Y",
    "%Y-%m-%d",
    "%d %b %Y",
    "%d %B %Y",
)

FIELD_ALIASES = {
    "tenant_name": ("tenant_name", "tenant"),
    "landlord_name": ("landlord_name", "landlord"),
    "property_address": ("property_address", "property"),
    "lease_start_date": (
        "lease_start_date",
        "lease_commencement_date",
        "tenancy_start_date",
    ),
    "lease_end_date": (
        "lease_end_date",
        "lease_termination_date",
        "tenancy_end_date",
    ),
    "monthly_rent": ("monthly_rent", "rent"),
    "security_deposit": ("security_deposit", "deposit"),
}


def normalize_fields(fields: dict) -> dict:
    normalized = dict(fields)
    for canonical, aliases in FIELD_ALIASES.items():
        if canonical in normalized:
            continue
        for alias in aliases:
            if alias in fields:
                value = fields[alias]
                normalized[canonical] = (
                    value
                    if isinstance(value, dict)
                    else {"value": value}
                )
                break
    return normalized


def parse_date(value: object) -> datetime | None:
    if not isinstance(value, str):
        return None
    for date_format in DATE_FORMATS:
        try:
            return datetime.strptime(value.strip(), date_format)
        except ValueError:
            continue
    return None


def parse_monetary(value: object) -> float | None:
    if isinstance(value, (int, float)):
        return float(value)
    if not isinstance(value, str):
        return None
    normalized = re.sub(r"(?:₹|INR|Rs\.?|,)", "", value, flags=re.IGNORECASE)
    normalized = normalized.strip()
    try:
        return float(normalized)
    except ValueError:
        return None


def _finding(
    field_name: str,
    expected: str,
    actual: object,
    status: str,
    severity: str,
    source_page: int | None,
    explanation: str,
    code: str,
    confidence: float | None = None,
) -> dict:
    return {
        "field_name": field_name,
        "field_key": field_name,
        "expected_requirement": expected,
        "actual_value": actual,
        "validation_status": status,
        "severity": severity,
        "source_page": source_page,
        "explanation": explanation,
        "code": code,
        "message": explanation,
        "confidence": confidence,
    }


def validate_fields(
    fields: dict,
    template: ValidationTemplate,
    classification_confidence: float,
) -> list[dict]:
    findings = []
    fields = normalize_fields(fields)
    rules = template.rules
    mandatory = rules.get("mandatory_fields", [])
    field_rules = rules.get("field_rules", {})

    for field_name in mandatory:
        item = fields.get(field_name, {})
        actual = item.get("value")
        source_page = item.get("source_page")
        if actual in (None, "", [], {}):
            findings.append(_finding(
                field_name,
                "Required information must be present.",
                actual,
                "INCOMPLETE",
                "high",
                source_page,
                f"Required information was not detected for {field_name.replace('_', ' ')}.",
                "MISSING_REQUIRED_DATA",
            ))
            continue

        confidence = float(item.get("confidence", 0))
        if confidence < settings.low_confidence_threshold:
            findings.append(_finding(
                field_name,
                "Extracted value must have sufficient confidence.",
                actual,
                "NEEDS_REVIEW",
                "warning",
                source_page,
                f"Extracted {field_name.replace('_', ' ')} needs human verification.",
                "LOW_FIELD_CONFIDENCE",
                confidence,
            ))
        elif field_name not in field_rules:
            findings.append(_finding(
                field_name,
                "Required information must be present.",
                actual,
                "PASSED",
                "info",
                source_page,
                f"{field_name.replace('_', ' ')} passed template validation.",
                "FIELD_VALIDATED",
                confidence,
            ))

    for field_name, rule in field_rules.items():
        item = fields.get(field_name)
        if not item or item.get("value") in (None, "", [], {}):
            continue

        actual = item.get("value")
        source_page = item.get("source_page")
        rule_type = rule.get("type")
        valid = True
        expected = rule.get("expected", "")

        if rule_type == "date":
            valid = parse_date(actual) is not None
            expected = "A supported date format: DD/MM/YYYY, YYYY-MM-DD or DD MMM YYYY."
        elif rule_type == "property_identifier":
            valid = isinstance(actual, str) and bool(
                re.match(rule.get("pattern", r"^[A-Z0-9][A-Z0-9 /_-]{3,}$"), actual.strip(), re.IGNORECASE)
            )
            expected = "A valid property or document identifier."
        elif rule_type == "monetary":
            valid = parse_monetary(actual) is not None
            expected = "A numeric monetary value."

        if not valid:
            findings.append(_finding(
                field_name,
                expected,
                actual,
                "FAILED",
                "high",
                source_page,
                f"{field_name.replace('_', ' ')} does not match the required format.",
                "INVALID_FIELD_FORMAT",
                float(item.get("confidence", 0)),
            ))
        elif not any(
            finding["field_key"] == field_name
            and finding["validation_status"] == "NEEDS_REVIEW"
            for finding in findings
        ):
            findings.append(_finding(
                field_name,
                expected or "Extracted value must match the template.",
                actual,
                "PASSED",
                "info",
                source_page,
                f"{field_name.replace('_', ' ')} passed template validation.",
                "FIELD_VALIDATED",
                float(item.get("confidence", 0)),
            ))

    if classification_confidence < settings.low_confidence_threshold:
        findings.append(_finding(
            "classification",
            "Classification confidence must meet the configured threshold.",
            classification_confidence,
            "NEEDS_REVIEW",
            "warning",
            1,
            "Document classification requires human review.",
            "LOW_CLASSIFICATION_CONFIDENCE",
        ))

    start = parse_date(fields.get("lease_start_date", {}).get("value"))
    end = parse_date(fields.get("lease_end_date", {}).get("value"))
    if start and end and end < start:
        findings.append(_finding(
            "lease_dates",
            "Lease end date must be on or after lease start date.",
            {
                "lease_start_date": fields.get("lease_start_date", {}).get("value"),
                "lease_end_date": fields.get("lease_end_date", {}).get("value"),
            },
            "FAILED",
            "high",
            fields.get("lease_end_date", {}).get("source_page"),
            "Lease end date occurs before lease start date.",
            "INCONSISTENT_DATES",
        ))

    buyer = fields.get("buyer_name", {}).get("value")
    seller = fields.get("seller_name", {}).get("value")
    if (
        isinstance(buyer, str)
        and isinstance(seller, str)
        and buyer.strip().lower() == seller.strip().lower()
    ):
        findings.append(_finding(
            "buyer_seller",
            "Buyer and seller must be distinct parties.",
            {"buyer": buyer, "seller": seller},
            "FAILED",
            "high",
            fields.get("seller_name", {}).get("source_page"),
            "Buyer and seller names are identical.",
            "INCONSISTENT_PARTIES",
        ))

    return findings
