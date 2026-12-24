# PropertyDoc AI — Property & Document Workflow Automation

A modular starter application for real-estate developers to ingest property documents, classify them, extract structured information, validate required fields and standard clauses, and route exceptions to a human reviewer.

## Core capabilities
- Supabase Auth for user sign-in; role-aware API access (`admin`, `legal`, `documentation`, `viewer`).
- Supabase Postgres for document metadata, extracted fields, validation findings, review tasks and audit events.
- Supabase Storage for private source documents.
- Modular FastAPI backend: upload, extraction, classification, validation, review and audit services.
- React + TypeScript frontend with dashboard, document upload/list and review queue.
- PDF and DOCX text extraction; OCR-ready adapter point; optional OpenAI structured extraction.
- Human-in-the-loop: low-confidence extraction, missing fields and deviations are marked for review. No document is auto-approved.

## Architecture

```text
Browser (React + Vite)
  | Supabase Auth JWT
  v
FastAPI API  ------------------------------+
  |                                        |
  +--> Document service --> Supabase Storage (private bucket)
  |            |
  |            +--> Extraction service (PDF/DOCX; optional LLM)
  |            +--> Classification service
  |            +--> Validation engine (configured checklists)
  |            +--> Review workflow service
  |
  +--> Supabase Postgres (documents, fields, findings, reviews, audit)
```

## Quick start

### 1. Supabase setup
1. Create a Supabase project.
2. In **Project Settings → API**, copy the Project URL, anon key and service-role key.
3. Run migrations `001_initial_schema.sql` through `007_template_lifecycle.sql` in order in the Supabase SQL Editor.
4. Create a **private** Storage bucket named `property-documents` (or run the bucket section in the migration if Storage permissions allow it).
5. Configure Auth email/password sign-in. Add user profiles/roles using the `profiles` table. New users default to `viewer`; an admin can update the role in Supabase.

### 2. Backend
```bash
# From the project root
py -3.12 -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install -r backend\requirements.txt
cd backend
copy .env.example .env
# Fill SUPABASE_URL and SUPABASE_SERVICE_ROLE_KEY (never expose service role key to frontend)
uvicorn app.main:app --reload --port 8000
```
API docs: http://localhost:8000/docs

### 3. Frontend
```bash
cd frontend
npm install
cp .env.example .env
# Fill VITE_SUPABASE_URL and VITE_SUPABASE_ANON_KEY
npm run dev
```
Open http://localhost:5173.

### 4. Optional AI extraction
Set `OPENAI_API_KEY` and `OPENAI_MODEL` in backend `.env` to enable LLM-assisted structured extraction. Without it, deterministic extraction is used and uncertain fields are sent to review. Do not use model output as legal advice; reviewers remain responsible for approval.

## Supported initial document types
- KYC (identity/address records)
- Agreement / sale agreement
- Allotment letter
- Lease agreement
- Other / unclassified

The included extraction is a baseline. Production deployments should add OCR for scanned PDFs (for example Tesseract or a managed OCR provider), per-client template configuration, malware scanning, file-size limits, retention policies, and integrations with the customer's CRM/ERP/email systems.

## API overview
- `GET /health`
- `POST /api/documents` — upload and process a document (multipart `file`, optional `property_ref`)
- `GET /api/documents` — list documents visible to the authenticated user
- `GET /api/documents/{id}` — document details, fields and findings
- `GET /api/reviews` — pending review items
- `GET /api/reviews/{id}` — review details, findings, deviations, comments and history
- `POST /api/reviews/{id}/assign` — assign a review to an authorised reviewer
- `POST /api/reviews/{id}/comments` — add a reviewer comment
- `POST /api/reviews/{id}/decision` — approve/reject/needs_changes with reviewer note
- `GET /api/validation/{document_id}` — validation report and completeness score
- `GET /api/validation/{document_id}/findings` — validation findings
- `GET /api/validation/{document_id}/deviations` — contractual deviations
- `GET /api/templates` — template version history (admin)
- `POST /api/templates` — create a template version (admin)
- `PUT /api/templates/{id}` — create an updated template version (admin)
- `PUT /api/templates/{id}/activate` — activate a template version (admin)
- `PUT /api/templates/{id}/deactivate` — deactivate a template version (admin)
- `GET /api/audit` — audit trail (admin/legal)

All protected routes require `Authorization: Bearer <Supabase access token>`.

## Security notes
- Keep the Supabase service-role key on the backend only.
- The Storage bucket is private; downloads should use short-lived signed URLs in production.
- Configure Supabase RLS before production. The migration includes baseline policies and role helpers; validate them against your tenancy model.
- This repository is a development-ready foundation, not a compliance certification. Review privacy, legal, retention and security requirements before production use.
