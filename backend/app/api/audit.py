from fastapi import APIRouter, Depends
from app.core.auth import require_roles
from app.core.supabase import supabase
router = APIRouter(prefix="/audit", tags=["audit"])
@router.get("")
def audit_logs(user=Depends(require_roles("admin", "legal"))):
    return supabase.table("audit_logs").select("*").order("created_at", desc=True).limit(500).execute().data or []
