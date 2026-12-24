import logging

from app.core.supabase import supabase
from .rules import ValidationTemplate, default_template

logger = logging.getLogger("propertydoc.validation")


class TemplateUnavailableError(Exception):
    pass


def load_default_template(category: str) -> ValidationTemplate:
    return default_template(category)


def load_active_template(category: str) -> ValidationTemplate:
    try:
        response = (
            supabase.table("validation_templates")
            .select("id,name,category,version,rules")
            .eq("category", category)
            .eq("is_active", True)
            .eq("lifecycle_status", "APPROVED")
            .maybe_single()
            .execute()
        )
    except Exception as exc:
        if getattr(exc, "code", None) in {"PGRST205", "PGRST204", "42703"}:
            raise TemplateUnavailableError(
                "Template lifecycle schema is not installed. "
                "Apply supabase/migrations/007_template_lifecycle.sql."
            ) from None
        raise
    data = getattr(response, "data", None) if response else None
    if not data:
        raise TemplateUnavailableError(
            f"No approved active template exists for category {category}."
        )

    return ValidationTemplate(
        category=data["category"],
        name=data["name"],
        version=data["version"],
        rules=data["rules"],
        template_id=data["id"],
    )


load_approved_template = load_active_template
