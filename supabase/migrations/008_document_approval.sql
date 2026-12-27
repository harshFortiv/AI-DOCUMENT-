-- Add document-level approval state and immutable review history.

alter table public.documents
  add column if not exists approval_status text not null default 'pending_review'
    check (approval_status in ('pending_review', 'approved', 'rejected')),
  add column if not exists approved_by uuid references public.profiles(id),
  add column if not exists approved_at timestamptz,
  add column if not exists rejection_reason text,
  add column if not exists reviewed_at timestamptz;

update public.documents
set approval_status = case
  when status = 'approved' then 'approved'
  when status = 'rejected' then 'rejected'
  else 'pending_review'
end
where approval_status is null
   or approval_status = 'pending_review';

alter table public.approval_history
  alter column review_task_id drop not null;

alter table public.approval_history
  add column if not exists document_id uuid references public.documents(id) on delete cascade,
  add column if not exists reviewer_name text,
  add column if not exists rejection_reason text;

update public.approval_history ah
set document_id = rt.document_id
from public.review_tasks rt
where ah.review_task_id = rt.id
  and ah.document_id is null;

create index if not exists idx_approval_history_document
  on public.approval_history(document_id, created_at desc);

create or replace function public.review_document_status(
  p_document_id uuid,
  p_new_status text,
  p_reviewer_id uuid,
  p_reviewer_name text,
  p_rejection_reason text default null
)
returns public.documents
language plpgsql
security definer
set search_path = public
as $$
declare
  v_document public.documents%rowtype;
  v_previous_status text;
  v_now timestamptz := now();
begin
  if p_new_status not in ('approved', 'rejected') then
    raise exception 'Unsupported document approval status';
  end if;

  if p_new_status = 'rejected'
     and nullif(btrim(coalesce(p_rejection_reason, '')), '') is null then
    raise exception 'Rejection reason is required';
  end if;

  select *
  into v_document
  from public.documents
  where id = p_document_id
  for update;

  if not found then
    raise exception 'Document not found';
  end if;

  if v_document.approval_status = p_new_status then
    raise exception 'Document already has this approval status';
  end if;

  v_previous_status := v_document.approval_status;

  update public.documents
  set approval_status = p_new_status,
      approved_by = p_reviewer_id,
      approved_at = case when p_new_status = 'approved' then v_now else null end,
      rejection_reason = case
        when p_new_status = 'rejected' then btrim(p_rejection_reason)
        else null
      end,
      reviewed_at = v_now,
      updated_at = v_now
  where id = p_document_id
  returning * into v_document;

  insert into public.approval_history (
    document_id,
    reviewer_id,
    reviewer_name,
    previous_status,
    new_status,
    rejection_reason,
    created_at
  )
  values (
    p_document_id,
    p_reviewer_id,
    p_reviewer_name,
    v_previous_status,
    p_new_status,
    case when p_new_status = 'rejected' then btrim(p_rejection_reason) else null end,
    v_now
  );

  return v_document;
end;
$$;

revoke execute on function public.review_document_status(
  uuid,
  text,
  uuid,
  text,
  text
) from public, anon, authenticated;

grant execute on function public.review_document_status(
  uuid,
  text,
  uuid,
  text,
  text
) to service_role;
