from pathlib import Path


MIGRATION = (
    Path(__file__).resolve().parents[2]
    / "supabase"
    / "migrations"
    / "002_profile_sync.sql"
).read_text(encoding="utf-8").lower()


def test_migration_creates_idempotent_auth_user_trigger():
    assert "create trigger on_auth_user_created" in MIGRATION
    assert "after insert on auth.users" in MIGRATION
    assert "insert into public.profiles" in MIGRATION
    assert "on conflict (id) do nothing" in MIGRATION
    assert "new.id" in MIGRATION


def test_migration_backfills_existing_auth_users():
    assert "from auth.users u" in MIGRATION
    assert "select" in MIGRATION
    assert "u.id" in MIGRATION
    assert "on conflict (id) do nothing" in MIGRATION


def test_migration_preserves_profiles_foreign_key():
    assert "references auth.users(id)" not in MIGRATION
    assert "drop table" not in MIGRATION
    assert "drop constraint" not in MIGRATION


def test_initial_migration_keeps_rls_for_profiles_and_documents():
    initial_migration = (
        Path(__file__).resolve().parents[2]
        / "supabase"
        / "migrations"
        / "001_initial_schema.sql"
    ).read_text(encoding="utf-8").lower()

    assert "alter table public.profiles enable row level security" in initial_migration
    assert "alter table public.documents enable row level security" in initial_migration
    assert 'create policy "profile read self"' in initial_migration
    assert 'create policy "documents owner read"' in initial_migration


def test_processing_migration_adds_forward_only_metadata():
    migration = (
        Path(__file__).resolve().parents[2]
        / "supabase"
        / "migrations"
        / "003_document_processing_metadata.sql"
    ).read_text(encoding="utf-8").lower()

    assert "add column if not exists classification_method" in migration
    assert "add column if not exists processing_progress" in migration
    assert "add column if not exists processing_error" in migration
    assert "add column if not exists source_page" in migration
    assert "add column if not exists verification_status" in migration
    assert "'failed'" in migration
    assert "drop table" not in migration


def test_validation_migration_adds_template_and_result_metadata():
    migration = (
        Path(__file__).resolve().parents[2]
        / "supabase"
        / "migrations"
        / "004_validation_templates.sql"
    ).read_text(encoding="utf-8").lower()

    assert "create table if not exists public.validation_templates" in migration
    assert "unique (category, version)" in migration
    assert "validation templates admin manage" in migration
    assert "add column if not exists validation_status" in migration
    assert "add column if not exists expected_requirement" in migration
    assert "add column if not exists actual_value" in migration
    assert "add column if not exists source_page" in migration
    assert "add column if not exists clause_name" in migration
    assert "drop table" not in migration
