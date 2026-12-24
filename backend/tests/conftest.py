import os

import supabase


os.environ.setdefault("SUPABASE_URL", "https://example.supabase.co")
os.environ.setdefault("SUPABASE_SERVICE_ROLE_KEY", "test-service-role-key")

supabase.create_client = lambda *_args, **_kwargs: object()
