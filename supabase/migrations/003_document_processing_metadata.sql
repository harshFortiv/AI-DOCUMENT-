-- Forward-only Phase 2 processing metadata.
-- Existing records receive safe defaults and retain their current values.

alter table public.documents
  add column if not exists classification_method text not null default 'legacy',
  add column if not exists processing_progress integer not null default 100
    check (processing_progress >= 0 and processing_progress <= 100),
  add column if not exists processing_error text;

alter table public.documents
  drop constraint if exists documents_status_check;

alter table public.documents
  add constraint documents_status_check
  check (
    status in (
      'uploaded',
      'processing',
      'processed',
      'needs_review',
      'approved',
      'rejected',
      'needs_changes',
      'failed'
    )
  );

alter table public.document_fields
  add column if not exists source_page integer,
  add column if not exists verification_status text not null default 'unverified'
    check (
      verification_status in (
        'unverified',
        'needs_verification',
        'verified',
        'rejected'
      )
    );
