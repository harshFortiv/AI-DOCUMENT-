def score_field(
    value: str,
    base_confidence: float,
    category: str,
) -> float:
    if not isinstance(value, str) or not value.strip():
        return 0.0

    confidence = float(base_confidence)
    if len(value.strip()) >= 4:
        confidence += 0.04
    if category in {"sale_agreement", "lease_agreement", "rental_agreement"}:
        confidence += 0.02
    return round(min(0.98, max(0.0, confidence)), 3)
