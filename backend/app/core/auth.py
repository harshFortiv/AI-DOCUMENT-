from fastapi import Depends, HTTPException
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from app.core.supabase import supabase

bearer = HTTPBearer(auto_error=False)


def ensure_profile(user):
    user_id = str(user.id)
    try:
        profile_response = (
            supabase.table("profiles")
            .select("role,full_name")
            .eq("id", user_id)
            .maybe_single()
            .execute()
        )
        profile = profile_response.data or {}
    except Exception:
        raise HTTPException(
            status_code=503,
            detail="Unable to load authenticated user profile",
        ) from None

    if profile:
        return profile

    metadata = getattr(user, "user_metadata", None) or {}
    full_name = metadata.get("full_name", "")

    try:
        (
            supabase.table("profiles")
            .upsert(
                {"id": user_id, "full_name": full_name},
                on_conflict="id",
                ignore_duplicates=True,
            )
            .execute()
        )
    except Exception:
        raise HTTPException(
            status_code=503,
            detail="Unable to create authenticated user profile",
        ) from None

    return {"role": "viewer", "full_name": full_name}


def current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer),
):
    if credentials is None or not credentials.credentials:
        raise HTTPException(status_code=401, detail="Missing access token")

    token = credentials.credentials
    try:
        result = supabase.auth.get_user(token)
    except Exception as exc:
        status = getattr(exc, "status", None)
        if status in (401, 403):
            raise HTTPException(
                status_code=401,
                detail="Invalid or expired access token",
            ) from None
        raise HTTPException(
            status_code=503,
            detail="Authentication service unavailable",
        ) from None

    if not result or not result.user:
        raise HTTPException(status_code=401, detail="Invalid or expired access token")

    profile = ensure_profile(result.user)

    return {
        "id": str(result.user.id),
        "email": result.user.email,
        "role": profile.get("role", "viewer"),
        "full_name": profile.get("full_name"),
    }

def require_roles(*roles):
    def dependency(user=Depends(current_user)):
        if user["role"] not in roles:
            raise HTTPException(status_code=403, detail="Insufficient permissions")
        return user
    return dependency
