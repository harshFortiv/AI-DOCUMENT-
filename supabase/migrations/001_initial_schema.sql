-- Enable UUID generation
create extension if not exists pgcrypto;

create table if not exists public.profiles (
  id uuid primary key references auth.users(id) on delete cascade,
  full_name text,
  role text not null default 'viewer' check (role in ('admin','legal','documentation','viewer')),
  created_at timestamptz not null default now()
);

create or replace function public.handle_new_user() returns trigger language plpgsql security definer set search_path = public as $$
begin
  insert into public.profiles(id, full_name) values (new.id, coalesce(new.raw_user_meta_data->>'full_name','')) on conflict (id) do nothing;
  return new;
end; $$;
drop trigger if exists on_auth_user_created on auth.users;
create trigger on_auth_user_created after insert on auth.users for each row execute procedure public.handle_new_user();

create table if not exists public.documents (
  id uuid primary key default gen_random_uuid(),
  owner_id uuid not null references public.profiles(id),
  filename text not null,
  storage_path text not null,
  mime_type text,
  size_bytes bigint,
  property_ref text,
  document_type text not null default 'other',
  classification_confidence numeric(4,3) default 0,
  status text not null default 'uploaded' check (status in ('uploaded','processing','processed','needs_review','approved','rejected','needs_changes')),
  extracted_text text,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);
create table if not exists public.document_fields (
  id uuid primary key default gen_random_uuid(),
  document_id uuid not null references public.documents(id) on delete cascade,
  field_key text not null,
  field_value jsonb,
  confidence numeric(4,3) not null default 0,
  reviewer_value jsonb,
  verified boolean not null default false,
  created_at timestamptz not null default now()
);
create table if not exists public.validation_findings (
  id uuid primary key default gen_random_uuid(),
  document_id uuid not null references public.documents(id) on delete cascade,
  severity text not null check (severity in ('info','warning','high','critical')),
  code text not null,
  message text not null,
  field_key text,
  resolved boolean not null default false,
  created_at timestamptz not null default now()
);
create table if not exists public.review_tasks (
  id uuid primary key default gen_random_uuid(),
  document_id uuid not null references public.documents(id) on delete cascade,
  assigned_role text not null default 'legal',
  status text not null default 'pending' check (status in ('pending','approved','rejected','needs_changes')),
  reason text,
  reviewer_id uuid references public.profiles(id),
  review_note text,
  created_at timestamptz not null default now(),
  reviewed_at timestamptz
);
create table if not exists public.audit_logs (
  id uuid primary key default gen_random_uuid(),
  actor_id uuid references public.profiles(id),
  action text not null,
  entity_type text not null,
  entity_id text not null,
  metadata jsonb not null default '{}'::jsonb,
  created_at timestamptz not null default now()
);
create index if not exists idx_documents_owner_created on public.documents(owner_id, created_at desc);
create index if not exists idx_review_tasks_status on public.review_tasks(status, created_at);
create index if not exists idx_findings_document on public.validation_findings(document_id);

-- RLS is enabled. The API uses the service role after validating the user's Supabase JWT.
alter table public.profiles enable row level security;
alter table public.documents enable row level security;
alter table public.document_fields enable row level security;
alter table public.validation_findings enable row level security;
alter table public.review_tasks enable row level security;
alter table public.audit_logs enable row level security;

create policy "profile read self" on public.profiles for select using (auth.uid() = id);
-- Role changes must be performed by a trusted administrator using the Supabase dashboard/service role.
create policy "documents owner read" on public.documents for select using (auth.uid() = owner_id);
create policy "fields owner read" on public.document_fields for select using (exists(select 1 from public.documents d where d.id = document_id and d.owner_id = auth.uid()));
create policy "findings owner read" on public.validation_findings for select using (exists(select 1 from public.documents d where d.id = document_id and d.owner_id = auth.uid()));
create policy "review tasks reviewer read" on public.review_tasks for select using (exists(select 1 from public.profiles p where p.id = auth.uid() and p.role in ('admin','legal','documentation')));
create policy "audit admin read" on public.audit_logs for select using (exists(select 1 from public.profiles p where p.id = auth.uid() and p.role in ('admin','legal')));

-- Create private Storage bucket. If this statement is unavailable in your SQL editor, create it manually in Storage UI.
insert into storage.buckets (id, name, public) values ('property-documents', 'property-documents', false) on conflict (id) do nothing;
