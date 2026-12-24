from dataclasses import dataclass


@dataclass(frozen=True)
class ClassificationResult:
    category: str
    confidence: float
    method: str


CATEGORY_KEYWORDS = {
    "sale_agreement": [
        "sale agreement",
        "agreement for sale",
        "purchaser",
        "vendor",
        "consideration",
        "buyer",
        "seller",
    ],
    "allotment_letter": [
        "allotment letter",
        "unit no",
        "allotted",
        "booking amount",
        "allotment",
    ],
    "lease_agreement": [
        "lease agreement",
        "lessor",
        "lessee",
        "security deposit",
        "lease term",
    ],
    "rental_agreement": [
        "rental agreement",
        "rent agreement",
        "tenant",
        "landlord",
        "monthly rent",
    ],
    "kyc": [
        "kyc",
        "customer due diligence",
        "address proof",
        "identity proof",
        "pan card",
    ],
    "identity_document": [
        "identity document",
        "passport",
        "aadhaar",
        "driving licence",
        "driving license",
        "national identity",
    ],
}


def classify_document(text: str) -> ClassificationResult:
    normalized = text.lower()
    if "lease agreement" in normalized:
        return ClassificationResult(
            "lease_agreement",
            0.96,
            "keyword_rules",
        )
    if "rental agreement" in normalized or "rent agreement" in normalized:
        return ClassificationResult(
            "rental_agreement",
            0.96,
            "keyword_rules",
        )

    scores = {
        category: sum(
            1
            for keyword in keywords
            if keyword in normalized
        )
        for category, keywords in CATEGORY_KEYWORDS.items()
    }
    best_category = max(scores, key=scores.get)
    best_score = scores[best_category]

    if best_score == 0:
        return ClassificationResult("other", 0.35, "keyword_rules")

    total = sum(scores.values())
    confidence = min(
        0.98,
        0.55 + (best_score * 0.08) + ((best_score / max(total, 1)) * 0.20),
    )
    return ClassificationResult(best_category, round(confidence, 3), "keyword_rules")
