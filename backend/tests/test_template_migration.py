from pathlib import Path


MIGRATION = (
    Path(__file__).resolve().parents[2]
    / "supabase"
    / "migrations"
    / "007_template_lifecycle.sql"
).read_text(encoding="utf-8").lower()


def test_template_lifecycle_migration_adds_required_columns():
    for column in (
        "lifecycle_status",
        "submitted_by",
        "submitted_at",
        "approved_by",
        "approved_at",
        "rejection_reason",
        "source_document_path",
        "source_filename",
        "extracted_fields",
        "extracted_clauses",
        "baseline_text",
        "updated_at",
    ):
        assert f"add column if not exists {column}" in MIGRATION


def test_template_lifecycle_migration_replaces_compatibility_views():
    assert "drop view if exists public.template_validation_rules" in MIGRATION
    assert "drop view if exists public.template_versions" in MIGRATION
    assert "drop view if exists public.document_templates" in MIGRATION
    assert "create view public.document_templates" in MIGRATION
    assert "create view public.template_versions" in MIGRATION
    assert "create view public.template_validation_rules" in MIGRATION
    assert "create or replace view" not in MIGRATION


def test_template_view_columns_preserve_existing_order():
    document_templates = MIGRATION.index("create view public.document_templates")
    template_versions = MIGRATION.index("create view public.template_versions")
    template_rules = MIGRATION.index("create view public.template_validation_rules")

    assert MIGRATION[document_templates:template_versions].index("id,") < MIGRATION[
        document_templates:template_versions
    ].index("created_by")
    assert MIGRATION[template_versions:template_rules].index("template_id") < MIGRATION[
        template_versions:template_rules
    ].index("created_by")
    assert MIGRATION[template_rules:].index("template_id") < MIGRATION[
        template_rules:
    ].index("is_active")


def test_template_view_grants_are_restored():
    assert "grant select on public.document_templates" in MIGRATION
    assert "grant select on public.template_versions" in MIGRATION
    assert "grant select on public.template_validation_rules" in MIGRATION


def test_template_lifecycle_migration_is_forward_only():
    assert "drop table" not in MIGRATION
