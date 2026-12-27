# PropertyDoc AI

PropertyDoc AI is a full-stack document intelligence workspace for real-estate operations. It uses React, Vite, FastAPI, Supabase Auth, Supabase Postgres, and Supabase Storage to upload, classify, extract, validate, review, and audit property documents.

The application is designed for a human-in-the-loop workflow. Extraction and validation provide evidence and review signals; they do not automatically approve legally significant documents.

## Table of contents

- [What the application does](#what-the-application-does)
- [Architecture](#architecture)
- [Repository layout](#repository-layout)
- [Document processing flow](#document-processing-flow)
- [Template and review lifecycle](#template-and-review-lifecycle)
- [Prerequisites](#prerequisites)
- [Supabase setup](#supabase-setup)
- [Local setup](#local-setup)
- [Environment variables](#environment-variables)
- [Running the applications](#running-the-applications)
- [API reference](#api-reference)
- [Frontend pages](#frontend-pages)
- [Testing](#testing)
- [Security](#security)
- [Troubleshooting](#troubleshooting)
- [Known limitations](#known-limitations)
- [Additional documentation](#additional-documentation)

## What the application does

PropertyDoc AI supports:

- Supabase email/password authentication
- Role-aware access for `admin`, `legal`, `documentation`, and `viewer`
- Private document upload to Supabase Storage
- PDF, DOCX, TXT, CSV, XLSX, and PPTX text extraction
- Secure document preview, download, and confirmed deletion
- Document approval and rejection with immutable review history
- Optional OCR fallback for scanned PDFs
- Deterministic document classification
- Category-specific structured extraction
- Field confidence and source-page metadata
- Mandatory field and date/monetary format validation
- Approved template registration and versioning
- Contractual clause comparison and deviation detection
- Human review assignment, comments, decisions, and history
- Audit logging
- Document ownership enforcement

The current implementation is suitable for development and controlled demonstrations. It is not a legal-compliance certification.

## Architecture

```text
React + TypeScript + Vite
        |
        | Supabase Auth session / access token
        v
FastAPI application
        |
        +--> Supabase Auth verification
        |
        +--> Document processing pipeline
        |       +--> Format-specific extraction
        |       +--> Classification
        |       +--> Structured field extraction
        |       +--> Confidence scoring
        |       +--> Template validation
        |       +--> Deviation detection
        |
        +--> Supabase Storage
        |       +--> Private property-documents bucket
        |
        +--> Supabase PostgreSQL
                +--> Profiles, documents, fields
                +--> Validation findings/results
                +--> Templates and template versions
                +--> Deviations
                +--> Reviews, comments, approval history
                +--> Audit events
```

The backend uses the Supabase service-role key for server-side database and storage operations. The frontend uses only the Supabase anonymous/publishable key and never receives the service-role key.

## Repository layout

```text
property-doc-intelligence/
├── .venv/                         # Root Python virtual environment
├── backend/
│   ├── app/
│   │   ├── api/                   # Thin FastAPI routers
│   │   ├── core/                  # Configuration, auth, Supabase client
│   │   ├── schemas/               # Pydantic request/response models
│   │   └── services/
│   │       ├── classification/
│   │       ├── confidence/
│   │       ├── extraction/
│   │       ├── processing/
│   │       ├── review/
│   │       ├── templates/
│   │       └── validation/
│   ├── tests/
│   ├── requirements.txt
│   └── .env.example
├── frontend/
│   ├── src/
│   │   ├── components/
│   │   ├── lib/
│   │   ├── pages/
│   │   ├── App.tsx
│   │   └── main.tsx
│   ├── package.json
│   └── .env.example
├── supabase/
│   └── migrations/
├── docs/
├── .gitignore
└── README.md
```

## Document processing flow

The upload-to-review flow is:

```text
Authenticated document upload
        |
        v
Multipart validation and size check
        |
        v
Private Supabase Storage upload
        |
        v
PostgreSQL processing record
        |
        v
Format-specific text extraction
        |
        v
Document classification
        |
        v
Structured field extraction
        |
        v
Confidence scoring
        |
        v
Template validation
        |
        v
Contractual deviation detection
        |
        v
Persist findings, deviations and review task
        |
        v
Human review and audit history
```

The document register also provides secure in-app preview, original-file
download, and confirmed deletion. Deletion removes document metadata,
processing data, optional chunk/embedding records, and the private Storage
object.

Authorized `admin` and `legal` users can approve or reject pending documents.
New uploads default to `Pending Review`; approved/rejected state and reviewer
timestamps are persisted in PostgreSQL and appended to the approval history.

### Supported document categories

- KYC documents
- Sale agreements
- Allotment letters
- Lease agreements
- Rental agreements
- Identity documents
- Other/unclassified documents

### Supported file formats

- PDF
- DOCX
- TXT
- CSV
- XLSX
- PPTX

Scanned PDFs use PDFium rendering plus Tesseract OCR when direct text extraction returns no readable text.

## Template and review lifecycle

### Template lifecycle

Templates use the following lifecycle states:

```text
DRAFT
  |
  v
PENDING_APPROVAL
  |
  +--> APPROVED
  |       |
  |       v
  |     ACTIVE
  |
  +--> REJECTED
          |
          v
        DRAFT/RESUBMIT
```

`INACTIVE` is used when an approved template is deactivated.

Only `admin` and `legal` users can register, submit, approve, reject, activate, or deactivate templates. Viewers cannot manage templates.

### Template registration

The Template Management screen accepts an original baseline document and:

1. Uses the existing Phase 2 extraction service.
2. Classifies the document.
3. Extracts structured fields.
4. Derives field rules and clause references from the real document content.
5. Stores the baseline document path and extracted metadata.
6. Creates a DRAFT template version.

The original synthetic lease can be registered as:

```text
Name: Residential Lease Agreement
Category: lease_agreement
Version: 1
```

### Review lifecycle

Review tasks support:

- `pending`
- `in_review`
- `approved`
- `rejected`
- `changes_requested`

Only `admin` and `legal` users can approve or reject documents. `documentation` users can participate in review work but cannot make final approval decisions.

Critical deviations are never automatically approved.

## Prerequisites

### Required

- Windows PowerShell
- Python 3.12
- Node.js and npm
- A Supabase project
- Supabase Auth email/password enabled
- A private Supabase Storage bucket named `property-documents`

### Optional

- Tesseract OCR executable for scanned PDFs
- OpenAI API key for optional LLM-assisted extraction

Python 3.12 is preferred. The project has been validated with Python 3.12.

## Supabase setup

### 1. Create a Supabase project

From Project Settings -> API, obtain:

- Project URL
- Anonymous/publishable key
- Service-role key

Never expose the service-role key in frontend code or Vite variables.

### 2. Apply migrations in order

Run these files in the Supabase SQL Editor in numeric order:

```text
001_initial_schema.sql
002_profile_sync.sql
003_document_processing_metadata.sql
004_validation_templates.sql
005_phase4_review_deviations.sql
006_contractual_deviations.sql
007_template_lifecycle.sql
```

Migration 007 is forward-only and is required for template lifecycle and baseline registration fields.

After applying migrations, reload the PostgREST schema cache:

```sql
NOTIFY pgrst, 'reload schema';
```

### 3. Confirm Storage

Confirm that the private bucket exists:

```text
property-documents
```

The bucket must be private. The backend uses the service-role key to upload and remove source documents.

### 4. Configure profiles and roles

New Auth users receive a profile through the profile trigger. The default role is `viewer`.

Promote an initial administrator through a trusted Supabase SQL workflow:

```sql
update public.profiles p
set role = 'admin'
from auth.users u
where p.id = u.id
  and u.email = 'admin@yourcompany.com';
```

Do not allow ordinary users to assign their own roles.

## Local setup

### 1. Create the root virtual environment

From the project root:

```powershell
py -3.12 -m venv .venv
```

The virtual environment must remain at:

```text
property-doc-intelligence\.venv\
```

Do not create a second virtual environment inside `backend`.

### 2. Activate the environment

```powershell
.venv\Scripts\Activate.ps1
```

If PowerShell blocks activation, allow local scripts for the current user:

```powershell
Set-ExecutionPolicy -Scope CurrentUser RemoteSigned
```

### 3. Install backend dependencies

```powershell
python -m pip install -r backend\requirements.txt
```

### 4. Configure backend environment

From the project root:

```powershell
Copy-Item backend\.env.example backend\.env
```

Edit `backend\.env` and fill valid Supabase values.

### 5. Install frontend dependencies

```powershell
cd frontend
npm install
Copy-Item .env.example .env
```

Edit `frontend\.env` and fill valid Vite values.

## Environment variables

### Backend: `backend/.env`

```dotenv
APP_ENV=development
API_PREFIX=/api
SUPABASE_URL=https://YOUR_PROJECT.supabase.co
SUPABASE_SERVICE_ROLE_KEY=YOUR_SERVICE_ROLE_KEY
SUPABASE_JWT_SECRET=YOUR_JWT_SECRET
STORAGE_BUCKET=property-documents
MAX_UPLOAD_MB=20
LOW_CONFIDENCE_THRESHOLD=0.75
OPENAI_API_KEY=
OPENAI_MODEL=gpt-4o-mini
TESSERACT_CMD=
CORS_ORIGINS=http://localhost:5173,http://127.0.0.1:5173
```

Important:

- `SUPABASE_SERVICE_ROLE_KEY` is backend-only.
- Never put the service-role key in `frontend/.env`.
- `TESSERACT_CMD` is optional. If Tesseract is in `PATH`, it can remain empty.
- `SUPABASE_JWT_SECRET` is optional for the current server-verification flow.

### Frontend: `frontend/.env`

```dotenv
VITE_SUPABASE_URL=https://YOUR_PROJECT.supabase.co
VITE_SUPABASE_ANON_KEY=YOUR_SUPABASE_ANON_KEY
VITE_API_BASE_URL=http://localhost:8000
```

The frontend uses `VITE_API_BASE_URL` for all backend requests.

## Running the applications

### Start the backend

From the project root:

```powershell
.venv\Scripts\Activate.ps1
cd backend
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

Backend URLs:

- API: http://localhost:8000
- Health: http://localhost:8000/health
- Swagger UI: http://localhost:8000/docs
- OpenAPI JSON: http://localhost:8000/openapi.json

### Start the frontend

In a separate terminal:

```powershell
cd D:\property-doc-intelligence\frontend
npm run dev
```

Frontend URL:

```text
http://localhost:5173
```

The frontend also supports the `127.0.0.1` origin through CORS configuration.

## API reference

All `/api/*` endpoints require:

```http
Authorization: Bearer <Supabase access token>
```

### Health

| Method | Path | Purpose |
|---|---|---|
| GET | `/health` | Public liveness check |

### Documents

| Method | Path | Purpose |
|---|---|---|
| POST | `/api/documents` | Upload and process a multipart document |
| GET | `/api/documents` | List documents visible to the authenticated user |
| GET | `/api/documents/{document_id}` | Read document metadata, fields, and findings |

### Validation

| Method | Path | Purpose |
|---|---|---|
| GET | `/api/validation/{document_id}` | Validation report and completeness |
| GET | `/api/validation/{document_id}/findings` | Validation findings |
| GET | `/api/validation/{document_id}/deviations` | Persisted or newly generated deviations |

### Templates

| Method | Path | Purpose | Roles |
|---|---|---|---|
| GET | `/api/templates` | List template versions | admin, legal |
| POST | `/api/templates` | Create JSON-rule template | admin, legal |
| POST | `/api/templates/register` | Upload baseline document and extract template rules | admin, legal |
| PUT | `/api/templates/{id}` | Create an updated template version | admin, legal |
| PATCH | `/api/templates/{id}` | Edit draft template metadata | admin, legal |
| POST | `/api/templates/{id}/submit` | Submit DRAFT/REJECTED template | admin, legal |
| POST | `/api/templates/{id}/approve` | Approve pending template | admin, legal |
| POST | `/api/templates/{id}/reject` | Reject pending template | admin, legal |
| PUT | `/api/templates/{id}/activate` | Activate approved template | admin, legal |
| PUT | `/api/templates/{id}/deactivate` | Deactivate template | admin, legal |

### Reviews

| Method | Path | Purpose |
|---|---|---|
| GET | `/api/reviews` | Pending/in-review tasks |
| GET | `/api/reviews/{task_id}` | Review details, findings, deviations, comments, history |
| POST | `/api/reviews/{task_id}/assign` | Assign a reviewer |
| POST | `/api/reviews/{task_id}/comments` | Add reviewer comment |
| POST | `/api/reviews/{task_id}/decision` | Approve, reject, or request changes |
| GET | `/api/reviews/{task_id}/history` | Review comments and approval history |

Review decision body:

```json
{
  "decision": "approved",
  "note": "Reviewed against the approved template."
}
```

Supported decisions:

- `approved`
- `rejected`
- `needs_changes`
- `changes_requested`

### Audit

| Method | Path | Purpose |
|---|---|---|
| GET | `/api/audit` | Recent audit events |

## Frontend pages

- Dashboard
- Documents
- Validation dashboard
- Deviation analysis
- Review dashboard
- Template management
- Audit history

The frontend uses the current authenticated Supabase session to retrieve an access token and sends it to protected backend routes.

## Testing

### Backend tests

From the project root:

```powershell
.venv\Scripts\Activate.ps1
cd backend
pytest
```

Or directly:

```powershell
Set-Location D:\property-doc-intelligence\backend
..\.venv\Scripts\python.exe -m pytest -q
```

Backend tests cover:

- Configuration loading
- Authentication
- Profile creation
- Upload and failure handling
- Classification
- PDF/DOCX extraction
- Structured extraction
- Confidence scoring
- Template validation
- Deviation detection
- Template registration and lifecycle
- Review permissions
- Migration structure
- Health and CORS behavior

### Frontend build

```powershell
cd D:\property-doc-intelligence\frontend
npm run build
```

The build runs TypeScript checking and Vite production bundling.

## Security

### Authentication

- Supabase Auth access tokens are verified by the backend.
- The backend uses `supabase.auth.get_user(token)`.
- No manually generated JWTs are accepted.
- Missing, invalid, or expired tokens return HTTP 401.

### Authorization

- Document ownership is enforced by verified user UUID.
- Viewer users are restricted to their own documents.
- Review decisions are limited to `admin` and `legal`.
- Template management is limited to `admin` and `legal`.
- Audit access is limited to `admin` and `legal`.

### Secrets

- Never commit `backend/.env`.
- Never place `SUPABASE_SERVICE_ROLE_KEY` in frontend variables.
- Never log access tokens, passwords, API keys, or KYC content.
- The frontend uses only `VITE_SUPABASE_ANON_KEY`.

### Row Level Security

Supabase RLS is enabled on core tables. The backend uses the service-role key after verifying the user token, so every API authorization check remains critical.

## Troubleshooting

### Backend cannot import settings

Confirm:

```text
backend/.env
```

contains valid `SUPABASE_URL` and `SUPABASE_SERVICE_ROLE_KEY`.

### Backend starts but upload returns 502

Inspect the operation-specific backend log:

- `storage_upload`
- `document_insert`
- `document_processing`
- `document_result_persistence`
- `document_response_serialization`

The log includes operation name, exception type, safe message, and correlation ID. It does not include secrets or document content.

### `contractual_deviations` is missing

Apply:

```text
supabase/migrations/006_contractual_deviations.sql
```

Then reload the schema cache:

```sql
NOTIFY pgrst, 'reload schema';
```

### Template lifecycle columns are missing

Apply:

```text
supabase/migrations/007_template_lifecycle.sql
```

The migration intentionally drops and recreates only the compatibility views, preserving the underlying `validation_templates` table and records.

### No approved active template

The deviation engine intentionally returns a clear error if no approved active template exists. Register, submit, approve, and activate a template before requesting deviation analysis.

### CORS errors

Confirm `backend/.env` includes:

```dotenv
CORS_ORIGINS=http://localhost:5173,http://127.0.0.1:5173
```

Confirm the frontend uses:

```dotenv
VITE_API_BASE_URL=http://localhost:8000
```

### OCR unavailable

Install Tesseract or set:

```dotenv
TESSERACT_CMD=C:\path\to\tesseract.exe
```

OCR failures are reported explicitly rather than producing synthetic text.

## Known limitations

- Deterministic extraction is baseline heuristics, not a trained production model.
- OCR depends on an installed Tesseract executable.
- Clause validation is evidence-based and does not prove legal compliance.
- Template rules are currently JSON-managed in the UI.
- Production deployments should add malware scanning, asynchronous processing, signed storage URLs, and retention policies.
- Multi-tenant isolation should be reviewed before production use.
- The application is a development-ready foundation, not a legal-compliance certification.

## Additional documentation

- [API contract](docs/API.md)
- [Workflow and functional design](docs/WORKFLOW.md)
- [Deployment and configuration](docs/DEPLOYMENT.md)
