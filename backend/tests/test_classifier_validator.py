from app.services.classifier import classify
from app.services.validator import validate

def test_classifies_lease():
    kind, confidence = classify("LEASE AGREEMENT between lessor and lessee with monthly rent")
    assert kind == "lease_agreement"
    assert confidence > 0.5

def test_missing_amount_is_flagged():
    findings = validate("agreement", {"date_candidates": {"value": ["1/1/2025"], "confidence": .9}, "amount_candidates": {"value": [], "confidence": .2}}, .9)
    assert any(f["code"] == "MISSING_REQUIRED_DATA" for f in findings)
