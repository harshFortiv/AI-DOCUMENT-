-- Forward-only template lifecycle and baseline registration support.
-- validation_templates remains the canonical versioned template table.

alter table public.validation_templates
  add column if not exists lifecycle_status text not null default 'DRAFT',
  add column if not exists submitted_by uuid references public.profiles(id),
  add column if not exists submitted_at timestamptz,
  add column if not exists approved_by uuid references public.profiles(id),
  add column if not exists approved_at timestamptz,
  add column if not exists rejection_reason text,
  add column if not exists source_document_path text,
  add column if not exists source_filename text,
  add column if not exists extracted_fields jsonb not null default '{}'::jsonb,
  add column if not exists extracted_clauses jsonb not null default '[]'::jsonb,
  add column if not exists baseline_text text,
  add column if not exists updated_at timestamptz not null default now();

alter table public.validation_templates
  drop constraint if exists validation_templates_lifecycle_status_check;

alter table public.validation_templates
  add constraint validation_templates_lifecycle_status_check
  check (
    lifecycle_status in (
      'DRAFT',
      'PENDING_APPROVAL',
      'APPROVED',
      'REJECTED',
      'INACTIVE'
    )
  );

create index if not exists idx_validation_templates_lifecycle
  on public.validation_templates(category, lifecycle_status, is_active, version desc);

-- The existing compatibility views have fixed column names and positions.
-- Drop and recreate them so lifecycle columns are appended without renaming
-- or repositioning existing columns. These views have no code dependencies
-- in the application; the underlying validation_templates table is untouched.
drop view if exists public.template_validation_rules;
drop view if exists public.template_versions;
drop view if exists public.document_templates;

create view public.document_templates as
select
  id,
  category,
  name,
  version,
  rules,
  is_active,
  created_by,
  created_at,
  updated_at,
  lifecycle_status,
  source_document_path,
  source_filename,
  extracted_fields,
  extracted_clauses,
  submitted_by,
  submitted_at,
  approved_by,
  approved_at,
  rejection_reason
from public.validation_templates;

create view public.template_versions as
select
  template_id,
  category,
  version,
  name,
  rules,
  is_active,
  created_by,
  created_at,
  updated_at,
  lifecycle_status,
  source_filename,
  approved_by,
  approved_at,
  rejection_reason
from (
  select
    id as template_id,
    category,
    version,
    name,
    rules,
    is_active,
    created_by,
    created_at,
    updated_at,
    lifecycle_status,
    source_filename,
    approved_by,
    approved_at,
    rejection_reason
  from public.validation_templates
) as template_version_rows;

create view public.template_validation_rules as
select
  template_id,
  category,
  version,
  rules,
  is_active,
  extracted_fields,
  extracted_clauses,
  lifecycle_status
from (
  select
    id as template_id,
    category,
    version,
    rules,
    is_active,
    extracted_fields,
    extracted_clauses,
    lifecycle_status
  from public.validation_templates
) as template_rule_rows;

-- Restore public read grants that existed for these compatibility views.
grant select on public.document_templates to anon, authenticated, service_role;
grant select on public.template_versions to anon, authenticated, service_role;
grant select on public.template_validation_rules to anon, authenticated, service_role;
