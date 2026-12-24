from supabase import create_client, Client

from app.core.config import settings, Settings


def create_supabase_client(config: Settings) -> Client:
    return create_client(
        config.supabase_url,
        config.supabase_service_role_key.get_secret_value()
    )


supabase: Client = create_supabase_client(settings)