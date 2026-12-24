-- Forward-only repair for the Phase 4 contractual deviation schema.
-- Safe to execute more than once.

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
  review_status text not null default 'PENDING'
    check (
      review_status in (
        'PENDING',
        'IN_REVIEW',
        'APPROVED',
        'REJECTED',
        'CHANGES_REQUESTED'
      )
    ),
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);

alter table public.contractual_deviations
  add column if not exists field_or_clause_name text,
  add column if not exists original_clause text,
  add column if not exists actual_clause text,
  add column if not exists difference_description text,
  add column if not exists deviation_category text,
  add column if not exists severity text,
  add column if not exists confidence_score numeric(4,3),
  add column if not exists source_page integer,
  add column if not exists recommended_review_action text,
  add column if not exists review_status text not null default 'PENDING',
  add column if not exists created_at timestamptz not null default now(),
  add column if not exists updated_at timestamptz not null default now();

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

alter table public.contractual_deviations
  drop constraint if exists contractual_deviations_review_status_check;

alter table public.contractual_deviations
  add constraint contractual_deviations_review_status_check
  check (
    review_status in (
      'PENDING',
      'IN_REVIEW',
      'APPROVED',
      'REJECTED',
      'CHANGES_REQUESTED'
    )
  );

create index if not exists idx_contractual_deviations_document
  on public.contractual_deviations(document_id, severity, created_at desc);

create index if not exists idx_contractual_deviations_review_status
  on public.contractual_deviations(review_status, updated_at desc);

create index if not exists idx_review_tasks_assigned
  on public.review_tasks(assigned_to, status, created_at);

create index if not exists idx_review_comments_task
  on public.review_comments(review_task_id, created_at);

create index if not exists idx_approval_history_task
  on public.approval_history(review_task_id, created_at desc);

alter table public.contractual_deviations enable row level security;
alter table public.review_comments enable row level security;
alter table public.approval_history enable row level security;

drop policy if exists "contractual deviations owner read"
  on public.contractual_deviations;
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

drop policy if exists "contractual deviations reviewer read"
  on public.contractual_deviations;
create policy "contractual deviations reviewer read"
on public.contractual_deviations
for select
using (
  exists (
    select 1
    from public.profiles p
    where p.id = auth.uid()
      and p.role in ('admin', 'legal', 'documentation')
  )
);

drop policy if exists "review comments reviewer read"
  on public.review_comments;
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

drop policy if exists "approval history reviewer read"
  on public.approval_history;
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

create or replace function public.set_contractual_deviation_updated_at()
returns trigger
language plpgsql
as $$
begin
  new.updated_at = now();
  return new;
end;
$$;

drop trigger if exists set_contractual_deviation_updated_at
  on public.contractual_deviations;

create trigger set_contractual_deviation_updated_at
before update on public.contractual_deviations
for each row
execute procedure public.set_contractual_deviation_updated_at();
