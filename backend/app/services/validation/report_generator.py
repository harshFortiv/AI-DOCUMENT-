from dataclasses import dataclass


@dataclass(frozen=True)
class ValidationReport:
    overall_status: str
    passed_checks: list
    failed_checks: list
    missing_fields: list
    clause_deviations: list
    review_required: bool
    findings: list
    template_id: str | None
    template_version: int
    completeness_score: float

    def to_dict(self) -> dict:
        return {
            "overall_status": self.overall_status,
            "passed_checks": self.passed_checks,
            "failed_checks": self.failed_checks,
            "missing_fields": self.missing_fields,
            "clause_deviations": self.clause_deviations,
            "review_required": self.review_required,
            "findings": self.findings,
            "template_id": self.template_id,
            "template_version": self.template_version,
            "completeness_score": self.completeness_score,
        }


def generate_report(
    findings: list,
    template_id,
    template_version: int,
    mandatory_field_count: int,
) -> ValidationReport:
    statuses = {finding["validation_status"] for finding in findings}

    if "FAILED" in statuses:
        overall_status = "FAILED"
    elif "INCOMPLETE" in statuses:
        overall_status = "INCOMPLETE"
    elif "NEEDS_REVIEW" in statuses:
        overall_status = "NEEDS_REVIEW"
    else:
        overall_status = "PASSED"

    passed_checks = [
        finding for finding in findings
        if finding["validation_status"] == "PASSED"
    ]
    failed_checks = [
        finding for finding in findings
        if finding["validation_status"] == "FAILED"
    ]
    missing_fields = [
        finding for finding in findings
        if finding["validation_status"] == "INCOMPLETE"
    ]
    clause_deviations = [
        finding for finding in findings
        if finding.get("clause_name")
        and finding["validation_status"] != "PASSED"
    ]
    missing_count = len(missing_fields)
    completeness_score = (
        round(
            max(
                0.0,
                100.0
                - (
                    missing_count
                    / max(mandatory_field_count, 1)
                    * 100.0
                ),
            ),
            2,
        )
        if mandatory_field_count
        else 100.0
    )

    return ValidationReport(
        overall_status=overall_status,
        passed_checks=passed_checks,
        failed_checks=failed_checks,
        missing_fields=missing_fields,
        clause_deviations=clause_deviations,
        review_required=overall_status != "PASSED",
        findings=findings,
        template_id=template_id,
        template_version=template_version,
        completeness_score=completeness_score,
    )
