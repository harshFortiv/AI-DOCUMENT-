# Workflow and functional design

## End-to-end flow
1. **Authenticate** — staff sign in through Supabase Auth. The API validates the access token and reads the user's role from `profiles`.
2. **Ingest** — a staff member uploads a PDF/DOCX/TXT/CSV and optionally enters a property/unit reference.
3. **Store** — the original file is saved to the private `property-documents` bucket. Metadata is written to `documents`.
4. **Classify** — keyword classification proposes KYC, agreement, allotment letter, lease agreement or other, with a confidence score.
5. **Extract** — parsers extract PDF/DOCX text. Deterministic patterns capture dates, amounts, contact details, PAN candidates and postal codes. If configured, an LLM proposes additional structured fields; missing values must remain null.
6. **Validate** — required-data checks, confidence thresholds and baseline clause-presence checks generate `validation_findings`. Clause-presence is only a signal: equivalent wording and legal meaning require a human reviewer.
7. **Route** — any finding or low classification confidence creates a pending `review_tasks` record. The document remains `needs_review`.
8. **Human decision** — legal/documentation reviewers add notes and approve, reject or request changes. The decision and actor are recorded in `audit_logs`.
9. **Traceability** — document metadata, field confidence, findings, review decisions and audit events remain linked by document ID.

## Roles
| Role | Intended access |
|---|---|
| admin | Workspace-wide operations and administration |
| legal | Review queue, audit history and document checks |
| documentation | Review queue and document operations |
| viewer | Upload/list own documents; no review decisions |

Role assignment is intentionally not self-service. Assign roles through a trusted Supabase administrator workflow.

## Important implementation boundaries
- Current classifier and field extraction are baseline heuristics, not a trained production model.
- Clause checks look for phrase presence only. They do not prove contractual compliance or semantic equivalence.
- Scanned/image-only PDFs need OCR; the current PDF parser may return little/no text and trigger review.
- CRM, ERP, email and third-party document storage connectors are extension points, not yet connected.
- The initial UI exposes a document register and reviewer queue; field-level correction UI and signed download links are recommended next increments.
