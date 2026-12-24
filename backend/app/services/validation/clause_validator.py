from .rules import ValidationTemplate


def _source_page(pages, value: str) -> int | None:
    normalized = value.lower()
    for page in pages:
        if normalized in page.text.lower():
            return page.page_number
    return 1 if pages else None


def _context(source_text: str, alias: str) -> str:
    lower = source_text.lower()
    index = lower.find(alias.lower())
    if index < 0:
        return ""
    start = max(0, index - 80)
    end = min(len(source_text), index + 300)
    return source_text[start:end].strip()


def _finding(
    clause_name: str,
    expected: str,
    actual: str,
    status: str,
    severity: str,
    source_page: int | None,
    explanation: str,
    code: str,
) -> dict:
    return {
        "field_name": clause_name,
        "field_key": clause_name,
        "clause_name": clause_name,
        "expected_requirement": expected,
        "actual_value": actual,
        "expected_clause": expected,
        "actual_clause": actual,
        "validation_status": status,
        "severity": severity,
        "source_page": source_page,
        "explanation": explanation,
        "code": code,
        "message": explanation,
    }


def validate_clauses(
    source_text: str,
    pages,
    template: ValidationTemplate,
) -> list[dict]:
    findings = []
    normalized = source_text.lower()

    for clause in template.rules.get("clauses", []):
        name = clause["name"]
        expected = clause["expected_text"]
        aliases = clause.get("aliases", [expected])
        alias = next(
            (candidate for candidate in aliases if candidate.lower() in normalized),
            None,
        )
        actual = _context(source_text, alias) if alias else ""
        source_page = _source_page(pages, actual) if actual else None

        risky_terms = clause.get("risky_terms", [])
        risky = next(
            (term for term in risky_terms if term.lower() in normalized),
            None,
        )
        if risky:
            findings.append(_finding(
                name,
                expected,
                actual or risky,
                "NEEDS_REVIEW",
                "critical",
                source_page,
                f"Potentially risky wording was detected for {name.replace('_', ' ')}.",
                "RISKY_CLAUSE_WORDING",
            ))
        elif expected.lower() in normalized:
            findings.append(_finding(
                name,
                expected,
                actual or expected,
                "PASSED",
                "info",
                source_page,
                f"Approved clause reference was detected for {name.replace('_', ' ')}.",
                "CLAUSE_VALIDATED",
            ))
            continue

        elif alias:
            findings.append(_finding(
                name,
                expected,
                actual,
                "NEEDS_REVIEW",
                "warning",
                source_page,
                f"The {name.replace('_', ' ')} clause differs from the approved reference.",
                "MODIFIED_CLAUSE",
            ))
        else:
            findings.append(_finding(
                name,
                expected,
                "",
                "FAILED",
                "high",
                None,
                f"Required clause was not detected: {name.replace('_', ' ')}.",
                "MISSING_CLAUSE",
            ))

    return findings
