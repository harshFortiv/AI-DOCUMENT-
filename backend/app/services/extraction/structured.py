import re

from .types import PageText


FIELD_PATTERNS = {
    "sale_agreement": {
        "buyer_name": [
            r"\b(?:buyer|purchaser)(?:'s)?\s*(?:name)?\s*[:\-]\s*(.+)",
        ],
        "seller_name": [
            r"\b(?:seller|vendor)(?:'s)?\s*(?:name)?\s*[:\-]\s*(.+)",
        ],
        "property_id": [
            r"\bproperty\s*(?:id|reference|ref)\s*[:\-]\s*(.+)",
        ],
        "agreement_date": [
            r"\bagreement\s*date\s*[:\-]\s*(.+)",
            r"\bdated\s*[:\-]?\s*(\d{1,2}[/-]\d{1,2}[/-]\d{2,4})",
        ],
        "property_value": [
            r"\b(?:property|sale|consideration)\s*(?:value|price|amount)?\s*[:\-]\s*((?:₹|INR|Rs\.?\s*)?\s*[\d,]+(?:\.\d{1,2})?)",
        ],
        "registration_number": [
            r"\bregistration\s*(?:no\.?|number)\s*[:\-]\s*(.+)",
        ],
        "payment_terms": [
            r"\bpayment\s*terms\s*[:\-]\s*(.+)",
        ],
        "important_contractual_clauses": [
            r"\b(?:important\s+)?(?:contractual\s+)?clauses?\s*[:\-]\s*(.+)",
        ],
    },
    "kyc": {
        "person_name": [r"\b(?:person|customer|applicant)(?:'s)?\s*name\s*[:\-]\s*(.+)"],
        "document_type": [r"\b(?:identity|document)\s*type\s*[:\-]\s*(.+)"],
        "document_number": [r"\b(?:document|id|identity)\s*(?:no\.?|number)\s*[:\-]\s*(.+)"],
        "date_of_birth": [r"\b(?:date\s+of\s+birth|dob)\s*[:\-]\s*(.+)"],
        "address": [r"\b(?:address|residential\s+address)\s*[:\-]\s*(.+)"],
    },
    "lease_agreement": {
        "tenant_name": [r"\b(?:tenant|lessee)(?:'s)?\s*(?:name)?\s*[:\-]\s*(.+)"],
        "landlord_name": [r"\b(?:landlord|lessor)(?:'s)?\s*(?:name)?\s*[:\-]\s*(.+)"],
        "property_address": [r"\bproperty\s*address\s*[:\-]\s*(.+)"],
        "lease_start_date": [r"\b(?:lease|tenancy)\s*(?:start|commencement)\s*date\s*[:\-]\s*(.+)"],
        "lease_end_date": [r"\b(?:lease|tenancy)\s*(?:end|termination)\s*date\s*[:\-]\s*(.+)"],
        "monthly_rent": [r"\bmonthly\s*rent\s*[:\-]\s*(.+)"],
        "security_deposit": [r"\bsecurity\s*deposit\s*[:\-]\s*(.+)"],
    },
    "rental_agreement": {
        "tenant_name": [r"\b(?:tenant|renter)(?:'s)?\s*(?:name)?\s*[:\-]\s*(.+)"],
        "landlord_name": [r"\b(?:landlord|owner)(?:'s)?\s*(?:name)?\s*[:\-]\s*(.+)"],
        "property_address": [r"\bproperty\s*address\s*[:\-]\s*(.+)"],
        "lease_start_date": [r"\b(?:rental|tenancy)\s*(?:start|commencement)\s*date\s*[:\-]\s*(.+)"],
        "lease_end_date": [r"\b(?:rental|tenancy)\s*(?:end|termination)\s*date\s*[:\-]\s*(.+)"],
        "monthly_rent": [r"\bmonthly\s*rent\s*[:\-]\s*(.+)"],
        "security_deposit": [r"\bsecurity\s*deposit\s*[:\-]\s*(.+)"],
    },
    "identity_document": {
        "person_name": [r"\b(?:name|holder(?:'s)? name)\s*[:\-]\s*(.+)"],
        "document_type": [r"\b(?:document|identity)\s*type\s*[:\-]\s*(.+)"],
        "document_number": [r"\b(?:document|id|identity)\s*(?:no\.?|number)\s*[:\-]\s*(.+)"],
        "date_of_birth": [r"\b(?:date\s+of\s+birth|dob)\s*[:\-]\s*(.+)"],
        "address": [r"\b(?:address|residential\s+address)\s*[:\-]\s*(.+)"],
    },
}


def _source_page(pages: tuple[PageText, ...], value: str) -> int:
    normalized = value.lower()
    for page in pages:
        if normalized in page.text.lower():
            return page.page_number
    return 1


def extract_structured(
    text: str,
    category: str,
    pages: tuple[PageText, ...],
) -> dict:
    fields = {}
    for field_name, patterns in FIELD_PATTERNS.get(category, {}).items():
        match = None
        for pattern in patterns:
            match = re.search(pattern, text, flags=re.IGNORECASE | re.MULTILINE)
            if match:
                break
        if not match:
            continue

        value = match.group(1).strip()
        value = re.split(r"\n", value, maxsplit=1)[0].strip()
        if not value:
            continue

        fields[field_name] = {
            "field_name": field_name,
            "value": value,
            "confidence": 0.82,
            "source_page": _source_page(pages, value),
            "verification_status": "unverified",
        }

    return fields
