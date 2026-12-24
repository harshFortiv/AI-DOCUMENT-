-- Forward-only Phase 3 template validation metadata.
-- Existing records remain valid and receive safe defaults.

create table if not exists public.validation_templates (
  id uuid primary key default gen_random_uuid(),
  category text not null check (
    category in (
      'sale_agreement',
      'allotment_letter',
      'lease_agreement',
      'kyc',
      'rental_agreement',
      'identity_document',
      'other'
    )
  ),
  name text not null,
  version integer not null default 1 check (version > 0),
  rules jsonb not null default '{}'::jsonb,
  is_active boolean not null default false,
  created_by uuid references public.profiles(id),
  created_at timestamptz not null default now(),
  unique (category, version)
);

alter table public.validation_templates enable row level security;

drop policy if exists "validation templates active read" on public.validation_templates;
create policy "validation templates active read"
on public.validation_templates
for select
using (is_active = true);

drop policy if exists "validation templates admin manage" on public.validation_templates;
create policy "validation templates admin manage"
on public.validation_templates
for all
using (
  exists (
    select 1
    from public.profiles p
    where p.id = auth.uid()
      and p.role = 'admin'
  )
)
with check (
  exists (
    select 1
    from public.profiles p
    where p.id = auth.uid()
      and p.role = 'admin'
  )
);

alter table public.validation_findings
  add column if not exists expected_requirement text,
  add column if not exists actual_value jsonb,
  add column if not exists validation_status text not null default 'NEEDS_REVIEW'
    check (
      validation_status in (
        'PASSED',
        'FAILED',
        'NEEDS_REVIEW',
        'INCOMPLETE'
      )
    ),
  add column if not exists source_page integer,
  add column if not exists explanation text,
  add column if not exists template_id uuid references public.validation_templates(id),
  add column if not exists template_version integer,
  add column if not exists clause_name text,
  add column if not exists expected_clause text,
  add column if not exists actual_clause text;

alter table public.documents
  add column if not exists validation_status text not null default 'INCOMPLETE'
    check (
      validation_status in (
        'PASSED',
        'FAILED',
        'NEEDS_REVIEW',
        'INCOMPLETE'
      )
    ),
  add column if not exists validation_summary jsonb not null default '{}'::jsonb,
  add column if not exists template_id uuid references public.validation_templates(id),
  add column if not exists template_version integer;

create index if not exists idx_validation_templates_active
  on public.validation_templates(category, is_active, version desc);

create index if not exists idx_validation_findings_status
  on public.validation_findings(document_id, validation_status);
