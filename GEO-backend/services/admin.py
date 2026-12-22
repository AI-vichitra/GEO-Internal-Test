import os
from datetime import datetime, timezone
from typing import Optional
from urllib.parse import urlsplit
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from pydantic import BaseModel, StrictBool

from services.database_manager import admin_enabled, users_db
from services.admin_demo import DemoDirectory

demo = DemoDirectory() if os.getenv("ADMIN_TEST_MODE", "").lower() == "true" else None
LOCAL_HOSTS = {"localhost", "127.0.0.1", "::1"}


def demo_allowed(request: Request, account: dict) -> bool:
    if account.get("email") != "vipin@cogculture.agency":
        return False
    if not request.client or request.client.host not in LOCAL_HOSTS or request.url.hostname not in LOCAL_HOSTS:
        return False
    if any(name in request.headers for name in ("forwarded", "x-forwarded-for", "x-forwarded-host")):
        return False
    origin = request.headers.get("origin")
    return not origin or urlsplit(origin).hostname in LOCAL_HOSTS


class StatusChange(BaseModel):
    is_active: StrictBool


def check_account(account):
    if not account:
        raise HTTPException(401, "Account unavailable")
    if admin_enabled and account.get("is_active") is not True:
        raise HTTPException(403, "Account deactivated. Contact your administrator.")
    return account


def record_login(user, request: Request):
    if demo is not None:
        check_account(user)
        return "admin" if demo_allowed(request, user) else "user"
    if not admin_enabled:
        return "user"
    result = (users_db.table("users")
              .update({"last_login": datetime.now(timezone.utc).isoformat()})
              .eq("id", user["id"]).eq("is_active", True).execute())
    if not result.data:
        raise HTTPException(403, "Account deactivated. Contact your administrator.")
    return result.data[0]["role"]


def admin_router(current_account):
    router = APIRouter(prefix="/api/admin", tags=["Administration"])

    def require_admin(request: Request, account: dict = Depends(current_account)):
        if demo is not None:
            if not demo_allowed(request, account):
                raise HTTPException(403, "Local test administrator required")
            return account["id"]
        if not admin_enabled or account.get("role") != "admin" or not account.get("is_active"):
            raise HTTPException(403, "Administrator access required")
        return account["id"]

    @router.get("/stats")
    def stats(actor: str = Depends(require_admin)):
        if demo is not None:
            return demo.stats()
        counts = users_db.rpc("admin_user_stats", {}).execute().data
        return {**counts, "free": counts["total"] - counts["paid"]}

    @router.get("/users")
    def users(q: str = Query("", max_length=254), active: Optional[bool] = None,
              page: int = Query(1, ge=1), actor: str = Depends(require_admin)):
        if demo is not None:
            return demo.users(q, active, page)
        query = users_db.table("users").select(
            "id,email,role,is_active,created_at,last_login,subscription_plan,"
            "subscription_status,subscription_end", count="exact"
        )
        if q.strip():
            term = q.strip().replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_").replace("*", "\\*")
            query = query.ilike("email", f"%{term}%")
        if active is not None:
            query = query.eq("is_active", active)
        start = (page - 1) * 20
        result = (query.order("created_at", desc=True).order("id")
                  .range(start, start + 19).execute())
        return {"users": result.data, "total": result.count}

    @router.patch("/users/{user_id}/status")
    def set_status(user_id: UUID, change: StatusChange, actor: str = Depends(require_admin)):
        if str(user_id) == actor:
            raise HTTPException(403, "You cannot change your own status")
        if demo is not None:
            changed = demo.set_status(str(user_id), change.is_active)
        else:
            changed = users_db.rpc("admin_set_status", {
                "actor": actor, "target": str(user_id), "enabled": change.is_active
            }).execute().data
        if changed is not True:
            raise HTTPException(409, "Account unavailable, protected or already updated. Refresh and retry.")
        return {"is_active": change.is_active}

    return router
