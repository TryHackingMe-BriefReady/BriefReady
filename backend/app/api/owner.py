"""Browser-held owner keys: analyses are private without any login."""

from __future__ import annotations

import hashlib
import hmac

from fastapi import Depends, HTTPException, Request
from sqlalchemy.orm import Session


from app.api.auth_routes import current_user_id
from app.database import get_db
from app.models import AnalysisORM


def owner_hash(request: Request) -> str | None:
    """Who owns new rows: "user:<id>" when signed in, else the guest key's hash."""
    user_id = current_user_id(request)
    if user_id:
        return f"user:{user_id}"
    key = request.headers.get("x-owner-key", "").strip()
    return hashlib.sha256(key.encode()).hexdigest() if len(key) >= 32 else None


def require_owner(request: Request, db: Session = Depends(get_db)) -> None:
    """Router-wide guard for every route with an {analysis_id}.

    Someone else's analysis looks exactly like a missing one. Rows created before owner
    keys existed have no owner: still reachable by their id, but never listed.
    """
    analysis_id = request.path_params.get("analysis_id")
    if not analysis_id:
        return
    row = db.get(AnalysisORM, analysis_id)
    if row is None or row.owner_hash is None:
        return  # the route itself answers 404 for a missing row
    if not hmac.compare_digest(row.owner_hash, owner_hash(request) or ""):
        raise HTTPException(status_code=404, detail="Analysis not found.")
