# Deployment and configuration

## Supabase
1. Create a Supabase project and run migrations `001_initial_schema.sql` through `007_template_lifecycle.sql` in order.
2. Verify Auth email/password is enabled.
3. Confirm the `property-documents` bucket exists and is private.
4. Create a test account through Supabase Auth. The trigger creates its profile with the `viewer` role.
5. Promote the initial administrator from the Supabase SQL editor, replacing the email:

```sql
update public.profiles p
set role = 'admin'
from auth.users u
where p.id = u.id and u.email = 'admin@yourcompany.com';
```

6. Set backend secrets in `backend/.env`. Never put the service role key in Vite variables or browser code.

## Local development
Run backend and frontend separately using the root README. For Docker Compose, create both environment files first and export frontend build args in the shell or a root `.env` file.

## Production checklist
- HTTPS, secure headers, rate limiting and request-size limits at the gateway.
- Restrict CORS to approved application origins.
- Add malware scanning and content-type/magic-byte validation.
- Add OCR for scanned documents and async job processing for large files.
- Use short-lived signed Storage URLs; never expose bucket contents publicly.
- Add tenant/workspace IDs to all business tables and enforce tenant isolation in queries/RLS before multi-company use.
- Review RLS policies and role model with the customer's security team. Service-role backend access bypasses RLS, so every API authorization check is critical.
- Configure backup, retention, deletion, audit-log retention and data residency policies.
- Add observability, retry/dead-letter handling and idempotency for integrations.
- Use client-approved templates/checklists and have legal stakeholders validate every rule.
