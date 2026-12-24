from fastapi import HTTPException

from app.core.supabase import supabase
from .template_loader import TemplateUnavailableError, load_active_template
from .deviation_detector import detect_deviations


STATUS_BY_CODE = {
    "FIELD_VALIDATED": "PASSED",
    "CLAUSE_VALIDATED": "PASSED",
    "INVALID_FIELD_FORMAT": "FAILED",
    "MISSING_REQUIRED_DATA": "INCOMPLETE",
    "LOW_FIELD_CONFIDENCE": "NEEDS_REVIEW",
    "LOW_CLASSIFICATION_CONFIDENCE": "NEEDS_REVIEW",
    "MISSING_CLAUSE": "FAILED",
    "MODIFIED_CLAUSE": "NEEDS_REVIEW",
    "RISKY_CLAUSE_WORDING": "NEEDS_REVIEW",
    "INCONSISTENT_DATES": "FAILED",
    "INCONSISTENT_PARTIES": "FAILED",
    "UNCLASSIFIED_DOCUMENT": "NEEDS_REVIEW",
}


def _enrich_findings(findings: list, fields: list) -> list:
    field_map = {
        row["field_key"]: row
        for row in fields
    }
    enriched = []
    for finding in findings:
        item = dict(finding)
        field = field_map.get(item.get("field_key"))
        if field:
            if item.get("actual_value") is None:
                item["actual_value"] = field.get("field_value")
            item["confidence"] = field.get("confidence")
            item["source_page"] = (
                item.get("source_page")
                or field.get("source_page")
            )

        normalized_status = STATUS_BY_CODE.get(item.get("code"))
        if normalized_status:
            item["validation_status"] = normalized_status
        enriched.append(item)
    return enriched


def _build_summary(findings: list, fallback: dict) -> dict:
    passed = [
        finding for finding in findings
        if finding["validation_status"] == "PASSED"
    ]
    failed = [
        finding for finding in findings
        if finding["validation_status"] == "FAILED"
    ]
    missing = [
        finding for finding in findings
        if finding["validation_status"] == "INCOMPLETE"
    ]
    review = [
        finding for finding in findings
        if finding["validation_status"] == "NEEDS_REVIEW"
    ]
    clauses = [
        finding for finding in findings
        if finding.get("clause_name")
        and finding["validation_status"] != "PASSED"
    ]

    if failed:
        overall_status = "FAILED"
    elif missing:
        overall_status = "INCOMPLETE"
    elif review:
        overall_status = "NEEDS_REVIEW"
    else:
        overall_status = "PASSED"

    required_findings = [
        finding for finding in findings
        if finding.get("code") in {
            "FIELD_VALIDATED",
            "INVALID_FIELD_FORMAT",
            "MISSING_REQUIRED_DATA",
            "LOW_FIELD_CONFIDENCE",
        }
    ]
    passed_required = [
        finding for finding in passed
        if finding.get("code") in {
            "FIELD_VALIDATED",
            "INVALID_FIELD_FORMAT",
            "MISSING_REQUIRED_DATA",
            "LOW_FIELD_CONFIDENCE",
        }
    ]
    completeness = (
        round(
            len(passed_required)
            / max(len(required_findings), 1)
            * 100,
            2,
        )
        if required_findings
        else fallback.get("completeness_score", 0)
    )

    return {
        "overall_status": overall_status,
        "passed_checks": passed,
        "failed_checks": failed,
        "missing_fields": missing,
        "needs_review": review,
        "clause_deviations": clauses,
        "review_required": overall_status != "PASSED",
        "findings": findings,
        "completeness_score": completeness,
    }

def _ownership(document: dict, user: dict) -> None:
    if user["role"] == "viewer" and document["owner_id"] != user["id"]:
        raise HTTPException(status_code=403, detail="Not allowed")


def get_validation_report(document_id: str, user: dict) -> dict:
    document = (
        supabase.table("documents")
        .select("*")
        .eq("id", document_id)
        .maybe_single()
        .execute()
        .data
    )
    if not document:
        raise HTTPException(status_code=404, detail="Document not found")
    _ownership(document, user)

    try:
        result = (
            supabase.table("validation_results")
            .select("*")
            .eq("document_id", document_id)
            .order("created_at", desc=True)
            .limit(1)
            .execute()
            .data
        )
    except Exception as exc:
        if getattr(exc, "code", None) != "PGRST205":
            raise
        result = []

    findings = get_validation_findings(document_id, user)
    summary = _build_summary(findings, document.get("validation_summary", {}))

    return {
        "document_id": document_id,
        "overall_status": summary["overall_status"],
        "completeness_score": summary["completeness_score"],
        "summary": summary,
        "template_id": document.get("template_id"),
        "template_version": document.get("template_version"),
    }


def get_validation_findings(document_id: str, user: dict) -> list:
    document = (
        supabase.table("documents")
        .select("owner_id,document_type,extracted_text")
        .eq("id", document_id)
        .maybe_single()
        .execute()
        .data
    )
    if not document:
        raise HTTPException(status_code=404, detail="Document not found")
    _ownership(document, user)
    findings = (
        supabase.table("validation_findings")
        .select("*")
        .eq("document_id", document_id)
        .execute()
        .data
        or []
    )
    fields = (
        supabase.table("document_fields")
        .select("field_key,field_value,confidence,source_page")
        .eq("document_id", document_id)
        .execute()
        .data
        or []
    )
    return _enrich_findings(findings, fields)


def get_contractual_deviations(document_id: str, user: dict) -> list:
    document = (
        supabase.table("documents")
        .select("owner_id")
        .eq("id", document_id)
        .maybe_single()
        .execute()
        .data
    )
    if not document:
        raise HTTPException(status_code=404, detail="Document not found")
    _ownership(document, user)
    try:
        persisted = (
            supabase.table("contractual_deviations")
            .select("*")
            .eq("document_id", document_id)
            .order("created_at")
            .execute()
            .data
            or []
        )
        if persisted:
            return persisted

        if not document.get("extracted_text"):
            raise HTTPException(
                status_code=422,
                detail="Document extraction text is unavailable.",
            )

        template = load_active_template(document["document_type"])
        deviations = detect_deviations(
            document["extracted_text"],
            (),
            template,
        )
        rows = []
        for deviation in deviations:
            row = {
                "document_id": document_id,
                "field_or_clause_name": deviation["field_or_clause_name"],
                "original_clause": deviation.get("original_clause"),
                "actual_clause": deviation.get("actual_clause"),
                "difference_description": deviation["difference_description"],
                "deviation_category": deviation["deviation_category"],
                "severity": deviation["severity"],
                "confidence_score": deviation["confidence_score"],
                "source_page": deviation.get("source_page"),
                "recommended_review_action": deviation[
                    "recommended_review_action"
                ],
                "review_status": "PENDING",
            }
            rows.append(row)
        if rows:
            supabase.table("contractual_deviations").insert(rows).execute()
            (
                supabase.table("documents")
                .update({"status": "needs_review"})
                .eq("id", document_id)
                .execute()
            )
        return rows
    except Exception as exc:
        if isinstance(exc, TemplateUnavailableError):
            raise HTTPException(
                status_code=409,
                detail=str(exc),
            ) from None
        if getattr(exc, "code", None) == "PGRST205":
            raise HTTPException(
                status_code=503,
                detail=(
                    "Contractual deviation schema is not installed. "
                    "Apply supabase/migrations/006_contractual_deviations.sql "
                    "and reload the Supabase schema cache."
                ),
            ) from None
        raise
