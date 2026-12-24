from datetime import datetime, timezone

from fastapi import HTTPException

from app.core.config import settings
from app.core.supabase import supabase
from app.services.audit import log_event
from app.services.classification import classify_document
from app.services.extraction import extract_document
from app.services.extraction.structured import extract_structured


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _validate_rules(rules: dict) -> None:
    if not isinstance(rules.get("mandatory_fields", []), list):
        raise HTTPException(status_code=422, detail="mandatory_fields must be a list")
    if not isinstance(rules.get("field_rules", {}), dict):
        raise HTTPException(status_code=422, detail="field_rules must be an object")
    if not isinstance(rules.get("clauses", []), list):
        raise HTTPException(status_code=422, detail="clauses must be a list")
    if not all(
        isinstance(field, str) and field.strip()
        for field in rules.get("mandatory_fields", [])
    ):
        raise HTTPException(status_code=422, detail="mandatory_fields contains invalid values")
    if not all(
        isinstance(rule, dict)
        for rule in rules.get("field_rules", {}).values()
    ):
        raise HTTPException(status_code=422, detail="field_rules contains invalid values")
    if not all(
        isinstance(clause, dict)
        and isinstance(clause.get("name"), str)
        and isinstance(clause.get("expected_text"), str)
        for clause in rules.get("clauses", [])
    ):
        raise HTTPException(status_code=422, detail="clauses require name and expected_text")


def _next_version(category: str) -> int:
    rows = (
        supabase.table("validation_templates")
        .select("version")
        .eq("category", category)
        .order("version", desc=True)
        .limit(1)
        .execute()
        .data
        or []
    )
    return (rows[0]["version"] + 1) if rows else 1


def _field_rules(fields: dict) -> dict:
    rules = {}
    for field_name in fields:
        if "date" in field_name:
            rules[field_name] = {"type": "date"}
        elif "rent" in field_name or "deposit" in field_name or "value" in field_name:
            rules[field_name] = {"type": "monetary"}
        elif "id" in field_name or "identifier" in field_name:
            rules[field_name] = {
                "type": "property_identifier",
                "pattern": r"^[A-Z0-9][A-Z0-9 /_-]{3,}$",
            }
    return rules


def _clause_category(label: str) -> str:
    normalized = label.lower()
    if any(term in normalized for term in ("rent", "deposit", "payment", "value")):
        return "financial_condition"
    if "termination" in normalized:
        return "termination_condition"
    if "inspection" in normalized:
        return "inspection_notice"
    if "refund" in normalized:
        return "refund_period"
    if "subletting" in normalized:
        return "subletting_terms"
    return "contractual_clause"


def _clause_severity(label: str) -> str:
    normalized = label.lower()
    if "subletting" in normalized:
        return "CRITICAL"
    if any(term in normalized for term in ("rent", "deposit", "termination")):
        return "HIGH"
    if any(term in normalized for term in ("inspection", "refund", "notice")):
        return "MEDIUM"
    return "LOW"


def _derive_clauses(text: str) -> list:
    clauses = []
    for line in text.splitlines():
        line = line.strip()
        if ":" not in line:
            continue
        label, value = line.split(":", 1)
        label = label.strip()
        value = value.strip()
        if not label or not value:
            continue
        clauses.append({
            "name": label.lower().replace(" ", "_"),
            "expected_text": line,
            "aliases": [label],
            "category": _clause_category(label),
            "severity": _clause_severity(label),
            "confidence": 0.96,
        })
    return clauses


def _template_rules(text: str, fields: dict) -> dict:
    return {
        "mandatory_fields": list(fields.keys()),
        "field_rules": _field_rules(fields),
        "clauses": _derive_clauses(text),
    }


def _insert_template(row: dict) -> dict:
    response = (
        supabase.table("validation_templates")
        .insert(row)
        .execute()
    )
    if not response.data:
        raise HTTPException(status_code=503, detail="Unable to create template")
    return response.data[0]


def list_templates(user: dict) -> list:
    if user["role"] not in {"admin", "legal"}:
        raise HTTPException(status_code=403, detail="Insufficient permissions")
    return (
        supabase.table("validation_templates")
        .select(
            "id,category,name,version,rules,is_active,lifecycle_status,"
            "source_filename,submitted_at,approved_at,rejection_reason,"
            "created_at,updated_at"
        )
        .order("category")
        .order("version", desc=True)
        .execute()
        .data
        or []
    )


def register_template_baseline(
    name: str,
    category: str,
    filename: str,
    content: bytes,
    user: dict,
) -> dict:
    if user["role"] not in {"admin", "legal"}:
        raise HTTPException(status_code=403, detail="Insufficient permissions")

    extracted = extract_document(filename, content)
    classification = classify_document(extracted.text)
    if classification.category != category:
        raise HTTPException(
            status_code=422,
            detail=(
                f"Uploaded document classified as {classification.category}, "
                f"not {category}."
            ),
        )

    fields = extract_structured(
        extracted.text,
        classification.category,
        extracted.pages,
    )
    rules = _template_rules(extracted.text, fields)
    _validate_rules(rules)

    version = _next_version(category)
    storage_path = f"templates/{category}/{version}/{filename}"
    try:
        supabase.storage.from_(settings.storage_bucket).upload(
            storage_path,
            content,
            {
                "content-type": "application/octet-stream",
                "upsert": "false",
            },
        )
    except Exception as exc:
        raise HTTPException(
            status_code=502,
            detail="Unable to store the baseline template document.",
        ) from exc

    row = {
        "category": category,
        "name": name,
        "version": version,
        "rules": rules,
        "is_active": False,
        "lifecycle_status": "DRAFT",
        "source_document_path": storage_path,
        "source_filename": filename,
        "extracted_fields": fields,
        "extracted_clauses": rules["clauses"],
        "baseline_text": extracted.text[:50000],
        "created_by": user["id"],
    }
    try:
        template = _insert_template(row)
    except Exception as exc:
        try:
            supabase.storage.from_(settings.storage_bucket).remove([storage_path])
        except Exception:
            pass
        raise exc

    log_event(
        user["id"],
        "template_registered",
        "validation_template",
        template["id"],
        {"category": category, "version": version},
    )
    return template


def create_template(payload, user: dict) -> dict:
    if user["role"] not in {"admin", "legal"}:
        raise HTTPException(status_code=403, detail="Insufficient permissions")
    _validate_rules(payload.rules)
    template = _insert_template({
        "category": payload.category,
        "name": payload.name,
        "version": _next_version(payload.category),
        "rules": payload.rules,
        "is_active": False,
        "lifecycle_status": "DRAFT",
        "created_by": user["id"],
    })
    log_event(
        user["id"],
        "validation_template_created",
        "validation_template",
        template["id"],
        {"category": payload.category, "version": template["version"]},
    )
    return template


def update_template(template_id: str, payload, user: dict) -> dict:
    if user["role"] not in {"admin", "legal"}:
        raise HTTPException(status_code=403, detail="Insufficient permissions")
    current = (
        supabase.table("validation_templates")
        .select("category")
        .eq("id", template_id)
        .maybe_single()
        .execute()
        .data
    )
    if not current:
        raise HTTPException(status_code=404, detail="Template not found")
    _validate_rules(payload.rules)
    template = _insert_template({
        "category": current["category"],
        "name": payload.name,
        "version": _next_version(current["category"]),
        "rules": payload.rules,
        "is_active": False,
        "lifecycle_status": "DRAFT",
        "created_by": user["id"],
    })
    log_event(
        user["id"],
        "validation_template_updated",
        "validation_template",
        template["id"],
        {"category": current["category"], "version": template["version"]},
    )
    return template


def update_template_metadata(template_id: str, name: str, user: dict) -> dict:
    if user["role"] not in {"admin", "legal"}:
        raise HTTPException(status_code=403, detail="Insufficient permissions")
    template = (
        supabase.table("validation_templates")
        .select("lifecycle_status")
        .eq("id", template_id)
        .maybe_single()
        .execute()
        .data
    )
    if not template:
        raise HTTPException(status_code=404, detail="Template not found")
    if template["lifecycle_status"] != "DRAFT":
        raise HTTPException(status_code=409, detail="Only draft templates can be edited")
    response = (
        supabase.table("validation_templates")
        .update({"name": name, "updated_at": _now()})
        .eq("id", template_id)
        .execute()
    )
    if not response.data:
        raise HTTPException(status_code=503, detail="Unable to update template")
    return response.data[0]


def submit_template(template_id: str, user: dict) -> dict:
    if user["role"] not in {"admin", "legal"}:
        raise HTTPException(status_code=403, detail="Insufficient permissions")
    template = (
        supabase.table("validation_templates")
        .select("lifecycle_status")
        .eq("id", template_id)
        .maybe_single()
        .execute()
        .data
    )
    if not template:
        raise HTTPException(status_code=404, detail="Template not found")
    if template["lifecycle_status"] not in {"DRAFT", "REJECTED"}:
        raise HTTPException(status_code=409, detail="Template cannot be submitted")
    response = (
        supabase.table("validation_templates")
        .update({
            "lifecycle_status": "PENDING_APPROVAL",
            "submitted_by": user["id"],
            "submitted_at": _now(),
            "rejection_reason": None,
            "updated_at": _now(),
        })
        .eq("id", template_id)
        .execute()
    )
    if not response.data:
        raise HTTPException(status_code=503, detail="Unable to submit template")
    log_event(
        user["id"],
        "template_submitted",
        "validation_template",
        template_id,
        {},
    )
    return response.data[0]


def approve_template(template_id: str, user: dict) -> dict:
    if user["role"] not in {"admin", "legal"}:
        raise HTTPException(status_code=403, detail="Insufficient permissions")
    template = (
        supabase.table("validation_templates")
        .select("lifecycle_status")
        .eq("id", template_id)
        .maybe_single()
        .execute()
        .data
    )
    if not template:
        raise HTTPException(status_code=404, detail="Template not found")
    if template["lifecycle_status"] != "PENDING_APPROVAL":
        raise HTTPException(status_code=409, detail="Template is not pending approval")
    response = (
        supabase.table("validation_templates")
        .update({
            "lifecycle_status": "APPROVED",
            "approved_by": user["id"],
            "approved_at": _now(),
            "rejection_reason": None,
            "updated_at": _now(),
        })
        .eq("id", template_id)
        .execute()
    )
    if not response.data:
        raise HTTPException(status_code=503, detail="Unable to approve template")
    log_event(
        user["id"],
        "template_approved",
        "validation_template",
        template_id,
        {},
    )
    return response.data[0]


def reject_template(template_id: str, reason: str, user: dict) -> dict:
    if user["role"] not in {"admin", "legal"}:
        raise HTTPException(status_code=403, detail="Insufficient permissions")
    template = (
        supabase.table("validation_templates")
        .select("lifecycle_status")
        .eq("id", template_id)
        .maybe_single()
        .execute()
        .data
    )
    if not template:
        raise HTTPException(status_code=404, detail="Template not found")
    if template["lifecycle_status"] != "PENDING_APPROVAL":
        raise HTTPException(status_code=409, detail="Template is not pending approval")
    response = (
        supabase.table("validation_templates")
        .update({
            "lifecycle_status": "REJECTED",
            "rejection_reason": reason,
            "updated_at": _now(),
        })
        .eq("id", template_id)
        .execute()
    )
    if not response.data:
        raise HTTPException(status_code=503, detail="Unable to reject template")
    log_event(
        user["id"],
        "template_rejected",
        "validation_template",
        template_id,
        {"reason": reason},
    )
    return response.data[0]


def activate_template(template_id: str, user: dict) -> dict:
    if user["role"] not in {"admin", "legal"}:
        raise HTTPException(status_code=403, detail="Insufficient permissions")
    template = (
        supabase.table("validation_templates")
        .select("category,lifecycle_status")
        .eq("id", template_id)
        .maybe_single()
        .execute()
        .data
    )
    if not template:
        raise HTTPException(status_code=404, detail="Template not found")
    if template["lifecycle_status"] != "APPROVED":
        raise HTTPException(status_code=409, detail="Only approved templates can be activated")
    (
        supabase.table("validation_templates")
        .update({"is_active": False, "lifecycle_status": "INACTIVE", "updated_at": _now()})
        .eq("category", template["category"])
        .execute()
    )
    response = (
        supabase.table("validation_templates")
        .update({
            "is_active": True,
            "lifecycle_status": "APPROVED",
            "updated_at": _now(),
        })
        .eq("id", template_id)
        .execute()
    )
    if not response.data:
        raise HTTPException(status_code=503, detail="Unable to activate template")
    log_event(
        user["id"],
        "validation_template_activated",
        "validation_template",
        template_id,
        {"category": template["category"]},
    )
    return response.data[0]


def deactivate_template(template_id: str, user: dict) -> dict:
    if user["role"] not in {"admin", "legal"}:
        raise HTTPException(status_code=403, detail="Insufficient permissions")
    response = (
        supabase.table("validation_templates")
        .update({
            "is_active": False,
            "lifecycle_status": "INACTIVE",
            "updated_at": _now(),
        })
        .eq("id", template_id)
        .execute()
    )
    if not response.data:
        raise HTTPException(status_code=404, detail="Template not found")
    log_event(
        user["id"],
        "validation_template_deactivated",
        "validation_template",
        template_id,
        {},
    )
    return response.data[0]
