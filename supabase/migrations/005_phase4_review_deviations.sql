-- Forward-only Phase 4 schema.
-- Existing validation_templates remains the versioned template table.

alter table public.validation_templates
  add column if not exists updated_at timestamptz not null default now();

create or replace view public.document_templates as
select
  id,
  category,
  name,
  version,
  rules,
  is_active,
  created_by,
  created_at,
  updated_at
from public.validation_templates;

create or replace view public.template_versions as
select
  id as template_id,
  category,
  version,
  name,
  rules,
  is_active,
  created_by,
  created_at,
  updated_at
from public.validation_templates;

create or replace view public.template_validation_rules as
select
  id as template_id,
  category,
  version,
  rules,
  is_active
from public.validation_templates;

create table if not exists public.validation_results (
  id uuid primary key default gen_random_uuid(),
  document_id uuid not null references public.documents(id) on delete cascade,
  template_id uuid references public.validation_templates(id),
  template_version integer,
  overall_status text not null check (
    overall_status in ('PASSED', 'FAILED', 'NEEDS_REVIEW', 'INCOMPLETE')
  ),
  completeness_score numeric(5,2) not null default 0
    check (completeness_score >= 0 and completeness_score <= 100),
  summary jsonb not null default '{}'::jsonb,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);

create table if not exists public.contractual_deviations (
  id uuid primary key default gen_random_uuid(),
  document_id uuid not null references public.documents(id) on delete cascade,
  field_or_clause_name text not null,
  original_clause text,
  actual_clause text,
  difference_description text not null,
  deviation_category text not null,
  severity text not null check (
    severity in ('LOW', 'MEDIUM', 'HIGH', 'CRITICAL')
  ),
  confidence_score numeric(4,3) not null default 0
    check (confidence_score >= 0 and confidence_score <= 1),
  source_page integer,
  recommended_review_action text not null,
  created_at timestamptz not null default now()
);

alter table public.review_tasks
  add column if not exists assigned_to uuid references public.profiles(id),
  add column if not exists assigned_at timestamptz,
  add column if not exists updated_at timestamptz not null default now();

alter table public.review_tasks
  drop constraint if exists review_tasks_status_check;

alter table public.review_tasks
  add constraint review_tasks_status_check
  check (
    status in (
      'pending',
      'in_review',
      'approved',
      'rejected',
      'changes_requested',
      'needs_changes'
    )
  );

create table if not exists public.review_comments (
  id uuid primary key default gen_random_uuid(),
  review_task_id uuid not null references public.review_tasks(id) on delete cascade,
  reviewer_id uuid not null references public.profiles(id),
  comment text not null,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);

create table if not exists public.approval_history (
  id uuid primary key default gen_random_uuid(),
  review_task_id uuid not null references public.review_tasks(id) on delete cascade,
  reviewer_id uuid not null references public.profiles(id),
  previous_status text not null,
  new_status text not null,
  reviewer_comments text,
  created_at timestamptz not null default now()
);

create index if not exists idx_validation_results_document
  on public.validation_results(document_id, created_at desc);

create index if not exists idx_contractual_deviations_document
  on public.contractual_deviations(document_id, severity, created_at desc);

create index if not exists idx_review_tasks_assigned
  on public.review_tasks(assigned_to, status, created_at);

create index if not exists idx_review_comments_task
  on public.review_comments(review_task_id, created_at);

create index if not exists idx_approval_history_task
  on public.approval_history(review_task_id, created_at desc);

alter table public.validation_results enable row level security;
alter table public.contractual_deviations enable row level security;
alter table public.review_comments enable row level security;
alter table public.approval_history enable row level security;

drop policy if exists "validation results owner read" on public.validation_results;
create policy "validation results owner read"
on public.validation_results
for select
using (
  exists (
    select 1
    from public.documents d
    where d.id = document_id
      and d.owner_id = auth.uid()
  )
);

drop policy if exists "contractual deviations owner read" on public.contractual_deviations;
create policy "contractual deviations owner read"
on public.contractual_deviations
for select
using (
  exists (
    select 1
    from public.documents d
    where d.id = document_id
      and d.owner_id = auth.uid()
  )
);

drop policy if exists "review comments reviewer read" on public.review_comments;
create policy "review comments reviewer read"
on public.review_comments
for select
using (
  exists (
    select 1
    from public.review_tasks rt
    join public.profiles p on p.id = auth.uid()
    where rt.id = review_task_id
      and (
        rt.assigned_to = auth.uid()
        or p.role in ('admin', 'legal', 'documentation')
      )
  )
);

drop policy if exists "approval history reviewer read" on public.approval_history;
create policy "approval history reviewer read"
on public.approval_history
for select
using (
  exists (
    select 1
    from public.profiles p
    where p.id = auth.uid()
      and p.role in ('admin', 'legal')
  )
);
