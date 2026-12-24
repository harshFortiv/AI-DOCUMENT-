from app.core.supabase import supabase

def log_event(actor_id: str, action: str, entity_type: str, entity_id: str, metadata: dict | None = None):
    supabase.table("audit_logs").insert({"actor_id": actor_id, "action": action, "entity_type": entity_type, "entity_id": entity_id, "metadata": metadata or {}}).execute()
