# API contract

All `/api/*` routes require a Supabase access token in `Authorization: Bearer <token>`.

| Method | Path | Purpose | Roles |
|---|---|---|---|
| GET | `/health` | Liveness | Public |
| POST | `/api/documents` | Upload and process multipart file; optional `property_ref` | Authenticated |
| GET | `/api/documents` | List document metadata | Authenticated |
| GET | `/api/documents/{id}` | Read document, extracted fields and findings | Authenticated (viewer limited to own docs) |
| GET | `/api/documents/{id}/preview` | Return secure PDF URL or extracted DOCX/XLSX/PPTX/TXT preview content | Authenticated (viewer limited to own docs) |
| GET | `/api/documents/{id}/download` | Download the original file with a safe attachment filename | Authenticated (viewer limited to own docs) |
| DELETE | `/api/documents/{id}` | Delete document metadata, processing data and private storage object | Authenticated (viewer limited to own docs) |
| PATCH | `/api/documents/{id}/approve` | Approve a pending document and append immutable approval history | admin, legal |
| PATCH | `/api/documents/{id}/reject` | Reject a pending document with a required reason and append immutable approval history | admin, legal |
| GET | `/api/reviews` | Pending review tasks | admin, legal, documentation |
| POST | `/api/reviews/{id}/decision` | Approve/reject/request changes | admin, legal, documentation |
| GET | `/api/audit` | Recent audit events | admin, legal |

Review body:
```json
{"decision":"approved","note":"Checked against approved project checklist."}
```
Valid decisions: `approved`, `rejected`, `needs_changes`.

## Document management

Document preview responses are generated from the original private Storage object
without rerunning extraction. PDF previews use a short-lived signed URL; other
supported formats return structured preview content for the frontend renderer.
Unsupported formats return a clear preview-unavailable response and can still be
downloaded.

Deletion removes the document row and associated field, finding, review,
validation, chunk and embedding records before removing the private Storage
object. A viewer can only manage their own documents; other authenticated roles
retain the existing workspace-level access rules.

Document approval is stored in `documents.approval_status` and is independent
from processing status. New uploads start at `pending_review`. Approval and
rejection changes are applied by a transactional database function and append
to `approval_history`; the function is executable only by the backend
service-role connection.
