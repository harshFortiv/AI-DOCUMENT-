from pathlib import Path


MIGRATION = (
    Path(__file__).resolve().parents[2]
    / "supabase"
    / "migrations"
    / "005_phase4_review_deviations.sql"
).read_text(encoding="utf-8").lower()


def test_phase4_migration_adds_required_entities():
    for table in (
        "validation_results",
        "contractual_deviations",
        "review_comments",
        "approval_history",
    ):
        assert f"create table if not exists public.{table}" in MIGRATION


def test_phase4_migration_uses_forward_only_views():
    assert "create or replace view public.document_templates" in MIGRATION
    assert "create or replace view public.template_versions" in MIGRATION
    assert "create or replace view public.template_validation_rules" in MIGRATION


def test_phase4_migration_preserves_foreign_keys_and_rls():
    assert "references public.documents(id)" in MIGRATION
    assert "references public.profiles(id)" in MIGRATION
    assert "alter table public.contractual_deviations enable row level security" in MIGRATION
    assert "alter table public.review_comments enable row level security" in MIGRATION
    assert "alter table public.approval_history enable row level security" in MIGRATION
    assert "drop table" not in MIGRATION


def test_contractual_deviation_repair_migration_has_backend_schema():
    migration = (
        Path(__file__).resolve().parents[2]
        / "supabase"
        / "migrations"
        / "006_contractual_deviations.sql"
    ).read_text(encoding="utf-8").lower()

    required_columns = (
        "id uuid primary key",
        "document_id uuid not null references public.documents(id)",
        "original_clause text",
        "actual_clause text",
        "difference_description text",
        "deviation_category text",
        "severity text",
        "confidence_score numeric(4,3)",
        "source_page integer",
        "review_status text",
        "created_at timestamptz",
        "updated_at timestamptz",
    )
    for column in required_columns:
        assert column in migration

    assert "create table if not exists public.contractual_deviations" in migration
    assert "add column if not exists review_status" in migration
    assert "add column if not exists updated_at" in migration
    assert "contractual deviations owner read" in migration
    assert "contractual deviations reviewer read" in migration
    assert "create table if not exists public.review_comments" in migration
    assert "create table if not exists public.approval_history" in migration
    assert "add column if not exists assigned_to" in migration
    assert "add column if not exists updated_at" in migration
    assert "drop table" not in migration
