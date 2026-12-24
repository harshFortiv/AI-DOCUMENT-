from difflib import SequenceMatcher

from .rules import ValidationTemplate


def _source_page(pages, value: str) -> int | None:
    normalized = value.lower()
    for page in pages:
        if normalized in page.text.lower():
            return page.page_number
    return 1 if pages else None


def _extract_clause(source_text: str, aliases: list[str]) -> str:
    lines = [line.strip() for line in source_text.splitlines() if line.strip()]
    for alias in aliases:
        alias_normalized = alias.lower()
        for line in lines:
            if alias_normalized in line.lower():
                return line
    return ""


def _normalize_clause(value: str) -> str:
    return " ".join(value.lower().split())


def _category_for_clause(name: str) -> str:
    normalized = name.lower()
    if any(term in normalized for term in ("rent", "payment", "deposit", "value", "price")):
        return "financial_condition"
    if "possession" in normalized:
        return "possession_date"
    if "termination" in normalized:
        return "termination_condition"
    if "penalty" in normalized:
        return "penalty_condition"
    if "liability" in normalized:
        return "liability_provision"
    return "contractual_clause"


def _severity_for(category: str, risky: bool) -> str:
    if risky:
        return "CRITICAL"
    if category in {"financial_condition", "termination_condition", "liability_provision"}:
        return "HIGH"
    if category in {"possession_date", "penalty_condition"}:
        return "MEDIUM"
    return "LOW"


def detect_deviations(
    source_text: str,
    pages,
    template: ValidationTemplate,
) -> list[dict]:
    deviations = []
    normalized = source_text.lower()

    for clause in template.rules.get("clauses", []):
        name = clause["name"]
        expected = clause["expected_text"]
        aliases = clause.get("aliases", [expected])
        matched_alias = next(
            (
                alias
                for alias in aliases
                if alias.lower() in normalized
            ),
            None,
        )
        actual = _extract_clause(source_text, aliases)
        category = _category_for_clause(name)
        category = clause.get("category", category)
        configured_severity = clause.get("severity")
        risky_term = next(
            (
                term
                for term in clause.get("risky_terms", [])
                if term.lower() in normalized
            ),
            None,
        )

        if risky_term:
            deviations.append({
                "field_or_clause_name": name,
                "original_clause": expected,
                "actual_clause": actual or risky_term,
                "difference_description": (
                    f"Potentially risky wording was detected for {name.replace('_', ' ')}."
                ),
                "deviation_category": "unusual_wording",
                "severity": "CRITICAL",
                "confidence_score": float(clause.get("confidence", 0.91)),
                "source_page": _source_page(pages, actual or risky_term),
                "recommended_review_action": (
                    "Legal review is mandatory before approval."
                ),
            })
            continue

        expected_normalized = _normalize_clause(expected)
        actual_normalized = _normalize_clause(actual)

        if (
            expected_normalized
            and (
                expected_normalized == actual_normalized
                or (
                    ":" not in expected
                    and expected_normalized in actual_normalized
                )
            )
        ):
            continue

        if matched_alias and actual:
            similarity = SequenceMatcher(
                None,
                expected.lower(),
                matched_alias.lower(),
            ).ratio()
            deviations.append({
                "field_or_clause_name": name,
                "original_clause": expected,
                "actual_clause": actual,
                "difference_description": (
                    f"The extracted {name.replace('_', ' ')} wording differs "
                    "from the approved reference."
                ),
                "deviation_category": category,
                "severity": configured_severity or _severity_for(category, False),
                "confidence_score": round(
                    float(clause.get("confidence", 0.72 + (similarity * 0.18))),
                    3,
                ),
                "source_page": _source_page(pages, actual),
                "recommended_review_action": (
                    "Compare the actual clause with the approved template "
                    "and record a reviewer decision."
                ),
            })
            continue

        deviations.append({
            "field_or_clause_name": name,
            "original_clause": expected,
            "actual_clause": "",
            "difference_description": (
                f"Required clause was not detected: {name.replace('_', ' ')}."
            ),
            "deviation_category": "missing_clause",
            "severity": configured_severity or "HIGH",
            "confidence_score": float(clause.get("confidence", 0.95)),
            "source_page": None,
            "recommended_review_action": (
                "Request a corrected document or record a legal review decision."
            ),
        })

    return deviations
