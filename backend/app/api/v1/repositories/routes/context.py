"""Per-session context entries and context token budgeting."""

from __future__ import annotations

import logging
from datetime import datetime, timezone
from pydantic import BaseModel

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.api.dependencies import (
    assert_scopes,
    ensure_repository_access_by_id,
    get_current_user,
)
from app.core.api_response import success_response
from app.db.database import get_db_session
from app.models.api_models import (
    ContextTokensRequest,
)


router = APIRouter(tags=["repositories"])
logger = logging.getLogger(__name__)

@router.post("/{repository_id}/context-tokens")
def get_context_tokens(
    repository_id: str,
    request: ContextTokensRequest,
    current_user: dict = Depends(get_current_user),
    session: Session = Depends(get_db_session),
) -> dict:
    """Calculate exact token sizes for requested context scope."""
    assert_scopes(current_user, {"repository:read"})
    ensure_repository_access_by_id(session, repository_id, current_user["id"])
    
    # Simple heuristic to calculate token counts based on repository file sizes.
    # 1 token ~= 4 bytes of code roughly.
    total_tokens = 0
    attached_tokens = 0
    scope_tokens = 0
    retrieval_tokens = 0
    
    # 1. Attached files exact size
    if request.attached_files:
        attached_size = session.execute(
            text("SELECT SUM(size_bytes) as s FROM repository_files WHERE repository_id = :rid AND path IN :paths AND status = 'INDEXED'"),
            {"rid": repository_id, "paths": tuple(request.attached_files)}
        ).mappings().first()["s"] or 0
        attached_tokens = int(attached_size / 4)
        
    # 2. Scope paths exact size
    if request.scope_paths:
        scope_conditions = " OR ".join([f"path LIKE :path_{i}" for i in range(len(request.scope_paths))])
        params = {"rid": repository_id}
        for i, p in enumerate(request.scope_paths):
            params[f"path_{i}"] = f"{p}%"
        
        scope_size = session.execute(
            text(f"SELECT SUM(size_bytes) as s FROM repository_files WHERE repository_id = :rid AND ({scope_conditions}) AND status = 'INDEXED'"),
            params
        ).mappings().first()["s"] or 0
        scope_tokens = int(scope_size / 4)
        
    # 3. Retrieval estimate
    if request.retrieval_query:
        # Typical retrieval fetches top 10 chunks of ~512 tokens each
        retrieval_tokens = 5120
        
    # Total repository exact size as baseline
    repo_total_size = session.execute(
        text("SELECT SUM(size_bytes) as s FROM repository_files WHERE repository_id = :rid AND status = 'INDEXED'"),
        {"rid": repository_id}
    ).mappings().first()["s"] or 0
    repo_total_tokens = int(repo_total_size / 4)
    
    total_tokens = attached_tokens + scope_tokens + retrieval_tokens
    
    # If no scope and no attached files, the context is effectively using the retrieval limit plus full repo scope potential
    if not request.scope_paths and not request.attached_files:
        total_tokens = repo_total_tokens
        
    return success_response({
        "attached_tokens": attached_tokens,
        "scope_tokens": scope_tokens,
        "retrieval_tokens": retrieval_tokens,
        "total_tokens": total_tokens,
        "repository_total_tokens": repo_total_tokens,
        "max_tokens": 200000
    })


# ---------------------------------------------------------------------------
# Context Persistence & Budgeting
# ---------------------------------------------------------------------------

class ContextEntryCreate(BaseModel):
    repository_id: str
    path: str
    entry_type: str  # 'FILE' | 'CHUNK'
    token_count: int
    is_pinned: bool = False
    priority: int = 0
    expires_at: datetime | None = None


def prune_session_context(session: Session, session_id: str):
    MAX_SESSION_TOKENS = 120000
    TARGET_TOKENS = 96000  # 80% of 120000
    
    from app.db.models import RepositoryContextEntry
    from sqlalchemy import func

    now = datetime.now(timezone.utc)
    # 1. Remove expired entries first
    session.query(RepositoryContextEntry).filter(
        RepositoryContextEntry.session_id == session_id,
        RepositoryContextEntry.expires_at <= now
    ).delete(synchronize_session=False)
    session.commit()

    # 2. Check total tokens
    total_tokens = session.query(func.sum(RepositoryContextEntry.token_count)).filter(
        RepositoryContextEntry.session_id == session_id
    ).scalar() or 0

    if total_tokens <= MAX_SESSION_TOKENS:
        return

    # 3. Retrieve non-pinned context entries, sorted by priority ASC, created_at ASC
    entries = session.query(RepositoryContextEntry).filter(
        RepositoryContextEntry.session_id == session_id,
        RepositoryContextEntry.is_pinned == False
    ).order_by(
        RepositoryContextEntry.priority.asc(),
        RepositoryContextEntry.created_at.asc()
    ).all()

    to_delete = []
    current_tokens = total_tokens
    for entry in entries:
        if current_tokens <= TARGET_TOKENS:
            break
        to_delete.append(entry.id)
        current_tokens -= entry.token_count

    if to_delete:
        session.query(RepositoryContextEntry).filter(
            RepositoryContextEntry.id.in_(to_delete)
        ).delete(synchronize_session=False)
        session.commit()


@router.post("/sessions/{session_id}/context")
def add_context_entry(
    session_id: str,
    payload: ContextEntryCreate,
    current_user: dict = Depends(get_current_user),
    session: Session = Depends(get_db_session),
) -> dict:
    assert_scopes(current_user, {"repository:read"})
    ensure_repository_access_by_id(session, payload.repository_id, current_user["id"])

    from app.db.models import RepositoryContextEntry
    
    # 1. Persist the new context entry
    entry = RepositoryContextEntry(
        session_id=session_id,
        repository_id=payload.repository_id,
        path=payload.path,
        entry_type=payload.entry_type,
        token_count=payload.token_count,
        is_pinned=payload.is_pinned,
        priority=payload.priority,
        expires_at=payload.expires_at
    )
    session.add(entry)
    session.commit()
    session.refresh(entry)

    # 2. Extract all attributes into a dict before pruning so we don't get ObjectDeletedError
    entry_data = {
        "id": entry.id,
        "session_id": entry.session_id,
        "repository_id": entry.repository_id,
        "path": entry.path,
        "entry_type": entry.entry_type,
        "token_count": entry.token_count,
        "is_pinned": entry.is_pinned,
        "priority": entry.priority,
        "expires_at": entry.expires_at.isoformat() if entry.expires_at else None,
        "created_at": entry.created_at.isoformat() if entry.created_at else None
    }

    # 3. Run context budgeting pruning logic
    prune_session_context(session, session_id)

    return success_response(entry_data)


@router.delete("/sessions/{session_id}/context/{entry_id}")
def delete_context_entry(
    session_id: str,
    entry_id: int,
    current_user: dict = Depends(get_current_user),
    session: Session = Depends(get_db_session),
) -> dict:
    assert_scopes(current_user, {"repository:read"})
    
    from app.db.models import RepositoryContextEntry
    entry = session.query(RepositoryContextEntry).filter(
        RepositoryContextEntry.id == entry_id,
        RepositoryContextEntry.session_id == session_id
    ).first()
    
    if not entry:
        raise HTTPException(status_code=404, detail="Context entry not found")
        
    ensure_repository_access_by_id(session, entry.repository_id, current_user["id"])

    session.delete(entry)
    session.commit()
    return success_response({"deleted": True})


@router.get("/sessions/{session_id}/context")
def get_context_entries(
    session_id: str,
    current_user: dict = Depends(get_current_user),
    session: Session = Depends(get_db_session),
) -> dict:
    assert_scopes(current_user, {"repository:read"})
    
    from app.db.models import RepositoryContextEntry
    entries = session.query(RepositoryContextEntry).filter(
        RepositoryContextEntry.session_id == session_id
    ).order_by(RepositoryContextEntry.created_at.asc()).all()

    repo_ids = {entry.repository_id for entry in entries}
    for rid in repo_ids:
        ensure_repository_access_by_id(session, rid, current_user["id"])

    items = []
    for entry in entries:
        items.append({
            "id": entry.id,
            "session_id": entry.session_id,
            "repository_id": entry.repository_id,
            "path": entry.path,
            "entry_type": entry.entry_type,
            "token_count": entry.token_count,
            "is_pinned": entry.is_pinned,
            "priority": entry.priority,
            "expires_at": entry.expires_at.isoformat() if entry.expires_at else None,
            "created_at": entry.created_at.isoformat() if entry.created_at else None
        })
        
    return success_response({"entries": items})
