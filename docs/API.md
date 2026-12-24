# API contract

All `/api/*` routes require a Supabase access token in `Authorization: Bearer <token>`.

| Method | Path | Purpose | Roles |
|---|---|---|---|
| GET | `/health` | Liveness | Public |
| POST | `/api/documents` | Upload and process multipart file; optional `property_ref` | Authenticated |
| GET | `/api/documents` | List document metadata | Authenticated |
| GET | `/api/documents/{id}` | Read document, extracted fields and findings | Authenticated (viewer limited to own docs) |
| GET | `/api/reviews` | Pending review tasks | admin, legal, documentation |
| POST | `/api/reviews/{id}/decision` | Approve/reject/request changes | admin, legal, documentation |
| GET | `/api/audit` | Recent audit events | admin, legal |

Review body:
```json
{"decision":"approved","note":"Checked against approved project checklist."}
```
Valid decisions: `approved`, `rejected`, `needs_changes`.
