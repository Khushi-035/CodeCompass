"""Repository snapshot listing, updates, and diffs."""

from __future__ import annotations

import logging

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
    SnapshotResponse,
    SnapshotUpdateRequest,
)


router = APIRouter(tags=["repositories"])
logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Snapshots
# ---------------------------------------------------------------------------

@router.get("/repositories/{repository_id}/snapshots")
def list_snapshots(
    repository_id: str,
    current_user: dict = Depends(get_current_user),
    session: Session = Depends(get_db_session),
) -> dict:
    assert_scopes(current_user, {"repository:read"})
    ensure_repository_access_by_id(session, repository_id, current_user["id"])

    rows = session.execute(
        text(
            """
            SELECT id, repository_id, commit_sha, indexed_at,
                   files_count, chunks_count, files_skipped, is_pinned, is_release
            FROM repository_snapshots
            WHERE repository_id = :repository_id
            ORDER BY indexed_at DESC
            LIMIT 100
            """
        ),
        {"repository_id": repository_id},
    ).mappings().all()

    items = []
    for row in rows:
        d = dict(row)
        if d.get("indexed_at") and hasattr(d["indexed_at"], "isoformat"):
            d["indexed_at"] = d["indexed_at"].isoformat()
        items.append(SnapshotResponse(**d).model_dump())

    return success_response({"snapshots": items, "total": len(items)})


@router.patch("/repositories/{repository_id}/snapshots/{snapshot_id}")
def update_snapshot(
    repository_id: str,
    snapshot_id: str,
    req: SnapshotUpdateRequest,
    current_user: dict = Depends(get_current_user),
    session: Session = Depends(get_db_session),
) -> dict:
    """Pin/unpin, mark a snapshot as a release, or update status."""
    assert_scopes(current_user, {"repository:write"})
    ensure_repository_access_by_id(session, repository_id, current_user["id"])

    updates: list[str] = []
    params: dict = {"id": snapshot_id, "repository_id": repository_id}

    if req.is_pinned is not None:
        updates.append("is_pinned = :is_pinned")
        params["is_pinned"] = req.is_pinned
    if req.is_release is not None:
        updates.append("is_release = :is_release")
        params["is_release"] = req.is_release
    if req.status is not None:
        updates.append("status = :status")
        params["status"] = req.status

    if not updates:
        raise HTTPException(status_code=400, detail="No fields to update")

    session.execute(
        text(f"UPDATE repository_snapshots SET {', '.join(updates)} WHERE id = :id AND repository_id = :repository_id"),
        params,
    )
    session.commit()
    return success_response({"updated": True})



@router.get("/repositories/{repository_id}/snapshots/{snapshot_id}/diff")
def get_snapshot_diff(
    repository_id: str,
    snapshot_id: str,
    compare_with: str,
    current_user: dict = Depends(get_current_user),
    session: Session = Depends(get_db_session),
) -> dict:
    """Compare files between two historical snapshots with hash-based rename detection."""
    assert_scopes(current_user, {"repository:read"})
    ensure_repository_access_by_id(session, repository_id, current_user["id"])
    
    from app.db.models import RepositorySnapshot, SnapshotFile
    
    snap_a = session.query(RepositorySnapshot).filter(
        RepositorySnapshot.id == snapshot_id,
        RepositorySnapshot.repository_id == repository_id
    ).first()
    
    snap_b = session.query(RepositorySnapshot).filter(
        RepositorySnapshot.id == compare_with,
        RepositorySnapshot.repository_id == repository_id
    ).first()
    
    if not snap_a or not snap_b:
        raise HTTPException(status_code=404, detail="One or both snapshots not found")
        
    files_a = session.query(SnapshotFile).filter(SnapshotFile.snapshot_id == snapshot_id).all()
    files_b = session.query(SnapshotFile).filter(SnapshotFile.snapshot_id == compare_with).all()
    
    map_a = {f.path: f for f in files_a}
    map_b = {f.path: f for f in files_b}
    
    paths_a = set(map_a.keys())
    paths_b = set(map_b.keys())
    
    added_paths = paths_b - paths_a
    removed_paths = paths_a - paths_b
    common_paths = paths_a & paths_b
    
    modified = []
    for path in common_paths:
        if map_a[path].content_hash != map_b[path].content_hash:
            modified.append(path)
            
    # Rename detection based on hash equality only
    added_by_hash = {}
    for path in added_paths:
        h = map_b[path].content_hash
        if h:
            added_by_hash.setdefault(h, []).append(path)
            
    renamed = []
    matched_added = set()
    for path in sorted(removed_paths):
        h = map_a[path].content_hash
        if h and h in added_by_hash:
            candidates = sorted(added_by_hash[h])
            for cand in candidates:
                if cand not in matched_added:
                    renamed.append({"from": path, "to": cand})
                    matched_added.add(cand)
                    break
                    
    matched_removed = {r["from"] for r in renamed}
    true_added = sorted(list(added_paths - matched_added))
    true_removed = sorted(list(removed_paths - matched_removed))
    
    return success_response({
        "added": true_added,
        "removed": true_removed,
        "modified": sorted(modified),
        "renamed": renamed
    })
