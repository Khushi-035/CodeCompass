"""ACT patch draft endpoints: create, validate, apply, cancel."""

from __future__ import annotations

import logging
from datetime import datetime, timezone
from pydantic import BaseModel

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.api.dependencies import (
    assert_scopes,
    ensure_repository_access_by_id,
    get_current_user,
)
from app.core.api_response import success_response
from app.db.database import get_db_session
from .. import service


router = APIRouter(tags=["repositories"])
logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# ACT Patch Draft
# ---------------------------------------------------------------------------

@router.get("/repositories/{repository_id}/patches")
def list_patches(
    repository_id: str,
    current_user: dict = Depends(get_current_user),
    session: Session = Depends(get_db_session),
) -> dict:
    """List all patches for a repository."""
    assert_scopes(current_user, {"repository:read"})
    ensure_repository_access_by_id(session, repository_id, current_user["id"])
    
    from app.db.models import ActPatchDraft
    patches = session.query(ActPatchDraft).filter(ActPatchDraft.repository_id == repository_id).order_by(ActPatchDraft.created_at.desc()).all()
    
    return success_response([{
        "id": p.id,
        "repository_id": p.repository_id,
        "base_commit_sha": p.base_commit_sha,
        "status": p.status,
        "created_at": p.created_at.isoformat() if p.created_at else None,
        "validation_logs": p.validation_logs
    } for p in patches])

@router.get("/repositories/{repository_id}/patches/{patch_id}")
def get_patch(
    repository_id: str,
    patch_id: str,
    current_user: dict = Depends(get_current_user),
    session: Session = Depends(get_db_session),
) -> dict:
    """Get a specific patch."""
    assert_scopes(current_user, {"repository:read"})
    ensure_repository_access_by_id(session, repository_id, current_user["id"])
    
    from app.db.models import ActPatchDraft
    patch = session.query(ActPatchDraft).filter(
        ActPatchDraft.id == patch_id,
        ActPatchDraft.repository_id == repository_id
    ).first()
    
    if not patch:
        raise HTTPException(status_code=404, detail="Patch not found")

    from app.db.models import Repository
    from app.services.repository_cache import resolve_repository_workspace

    repo = session.query(Repository).filter(Repository.id == repository_id).first()
    base_sha = patch.base_commit_sha or ""

    def _fetch_original(file_path: str) -> str:
        """Best-effort: read the file at base_commit_sha from the local repo cache."""
        if not repo:
            return ""
        repo_id_str = repo.repo_id or repository_id
        cache_path = resolve_repository_workspace(repo_id_str, repo.local_path)
        if not cache_path:
            return ""
        from app.services.repository_cache import read_repository_file

        raw = read_repository_file(cache_path, file_path, base_sha or None)
        if raw is None:
            return ""
        return raw.decode("utf-8", errors="replace")

    from app.utils.diff_utils import apply_unified_diff

    patch_files = []
    for f in patch.patch_files:
        original = _fetch_original(f.file_path) if f.action != "create" else ""
        file_diff = f.file_diff or ""
        modified = apply_unified_diff(original, file_diff) if original and file_diff else file_diff
        patch_files.append(
            {
                "path": f.file_path,
                "action": f.action,
                "original_content": original,
                "modified_content": modified,
                "file_diff": file_diff,
            }
        )

    return success_response({
        "id": patch.id,
        "repository_id": patch.repository_id,
        "base_commit_sha": patch.base_commit_sha,
        "status": patch.status,
        "created_at": patch.created_at.isoformat() if patch.created_at else None,
        "validation_logs": patch.validation_logs,
        "patch_files": patch_files,
    })


from typing import List, Optional

class PatchFilePayload(BaseModel):
    file_path: str
    action: str  # 'ADDED' | 'MODIFIED' | 'DELETED'
    file_diff: str
    content_hash_before: Optional[str] = None
    content_hash_after: Optional[str] = None

class CreatePatchPayload(BaseModel):
    base_commit_sha: str
    patch_files: List[PatchFilePayload]


@router.post("/repositories/{repository_id}/patches", status_code=status.HTTP_201_CREATED)
def create_patch(
    repository_id: str,
    payload: CreatePatchPayload,
    current_user: dict = Depends(get_current_user),
    session: Session = Depends(get_db_session),
) -> dict:
    assert_scopes(current_user, {"repository:write"})
    ensure_repository_access_by_id(session, repository_id, current_user["id"])

    from app.db.models import ActPatchDraft, ActPatchFile
    from datetime import timedelta
    import uuid

    patch_id = str(uuid.uuid4())
    draft = ActPatchDraft(
        id=patch_id,
        repository_id=repository_id,
        base_commit_sha=payload.base_commit_sha,
        status="DRAFT",
        expires_at=datetime.now(timezone.utc) + timedelta(hours=24)
    )
    session.add(draft)

    for pf in payload.patch_files:
        db_file = ActPatchFile(
            patch_id=patch_id,
            file_path=pf.file_path,
            action=pf.action,
            file_diff=pf.file_diff,
            content_hash_before=pf.content_hash_before,
            content_hash_after=pf.content_hash_after
        )
        session.add(db_file)

    session.commit()
    return success_response({
        "patch_id": patch_id,
        "status": "DRAFT",
        "created_at": draft.created_at.isoformat()
    }, status_code=status.HTTP_201_CREATED)


@router.post("/repositories/{repository_id}/patches/{patch_id}/validate")
def validate_patch(
    repository_id: str,
    patch_id: str,
    current_user: dict = Depends(get_current_user),
    session: Session = Depends(get_db_session),
) -> dict:
    assert_scopes(current_user, {"repository:write"})
    ensure_repository_access_by_id(session, repository_id, current_user["id"])

    from app.db.models import ActPatchDraft, Repository
    from app.services.sandbox_manager import SandboxManager
    from app.services.validation_engine import ValidationEngine
    from pathlib import Path

    draft = session.query(ActPatchDraft).filter(
        ActPatchDraft.id == patch_id,
        ActPatchDraft.repository_id == repository_id
    ).first()
    
    if not draft:
        raise HTTPException(status_code=404, detail="Patch draft not found")

    repo = session.query(Repository).filter(Repository.id == repository_id).first()
    if not repo or not repo.local_path:
        raise HTTPException(status_code=400, detail="Repository local path not configured")

    sandbox_manager = SandboxManager()
    validation_engine = ValidationEngine()

    draft.status = "REVIEW"
    session.commit()

    sandbox_path = None
    try:
        sandbox_path = sandbox_manager.create_sandbox(
            patch_id=patch_id,
            repository_path=Path(repo.local_path),
            commit_sha=draft.base_commit_sha
        )
        # Apply patch files
        sandbox_manager.apply_patch_files(sandbox_path, draft.patch_files)
        
        modified_files = [f.file_path for f in draft.patch_files]
        success, logs = validation_engine.validate_patch(
            sandbox_path=sandbox_path,
            patch_id=patch_id,
            modified_files=modified_files
        )

        draft.status = "APPROVED" if success else "REJECTED"
        draft.validation_logs = logs
        session.commit()
    except Exception as exc:
        draft.status = "REJECTED"
        draft.validation_logs = f"Validation exception occurred: {str(exc)}"
        session.commit()
    finally:
        if sandbox_path:
            try:
                sandbox_manager.destroy_sandbox(patch_id, Path(repo.local_path))
            except Exception:
                pass

    return success_response({
        "patch_id": patch_id,
        "status": draft.status,
        "validation_logs": draft.validation_logs
    })


@router.post("/repositories/{repository_id}/patches/{patch_id}/apply")
def apply_patch(
    repository_id: str,
    patch_id: str,
    current_user: dict = Depends(get_current_user),
    session: Session = Depends(get_db_session),
) -> dict:
    assert_scopes(current_user, {"repository:write"})
    ensure_repository_access_by_id(session, repository_id, current_user["id"])

    from app.db.models import ActPatchDraft, Repository, RepositorySnapshot
    from app.services.conflict_service import ConflictService
    from app.services.sandbox_manager import SandboxManager
    from app.services.indexing_helpers import create_snapshot
    from pathlib import Path
    import subprocess

    draft = session.query(ActPatchDraft).filter(
        ActPatchDraft.id == patch_id,
        ActPatchDraft.repository_id == repository_id
    ).first()
    
    if not draft:
        raise HTTPException(status_code=404, detail="Patch draft not found")

    # Conflict check
    conflict_service = ConflictService(session)
    if conflict_service.detect_drift(repository_id, draft):
        draft.status = "CONFLICTED"
        session.commit()
        raise HTTPException(status_code=409, detail="Conflict detected, apply blocked.")

    repo = session.query(Repository).filter(Repository.id == repository_id).first()
    if not repo or not repo.local_path:
        raise HTTPException(status_code=400, detail="Repository local path not configured")

    cache_path = Path(repo.local_path)

    # 1. Resolve pre-apply snapshot
    pre_snap = session.query(RepositorySnapshot).filter(
        RepositorySnapshot.repository_id == repository_id,
        RepositorySnapshot.commit_sha == draft.base_commit_sha
    ).first()
    
    pre_snap_id = pre_snap.id if pre_snap else None
    if not pre_snap_id:
        pre_snap_id = create_snapshot(
            session, repository_id=repository_id, commit_sha=draft.base_commit_sha,
            files_count=0, files_skipped=0, chunks_count=0
        )

    sandbox_manager = SandboxManager()
    try:
        # Apply the patch directly to repository cache
        sandbox_manager.apply_patch_files(cache_path, draft.patch_files)

        # Get local commit or mock SHA to represent post-patch state
        cmd = ["git", "-C", str(cache_path), "rev-parse", "HEAD"]
        res = subprocess.run(cmd, capture_output=True, text=True)
        head_sha = res.stdout.strip() if res.returncode == 0 else "local-patch-sha"
        post_commit_sha = f"{head_sha}-patched-{patch_id[:8]}"

        # Generate post-apply snapshot
        files_count = len(draft.patch_files)
        post_snap_id = create_snapshot(
            session, repository_id=repository_id, commit_sha=post_commit_sha,
            files_count=files_count, files_skipped=0, chunks_count=files_count
        )

        draft.status = "APPLIED"
        draft.applied_at = datetime.now(timezone.utc)
        draft.applied_by = current_user["email"]
        draft.applied_commit_sha_before = draft.base_commit_sha
        draft.pre_apply_snapshot_id = pre_snap_id
        draft.post_apply_snapshot_id = post_snap_id
        
        # Patch chunk lifecycle cleanup
        # Delete related patch chunks
        session.execute(
            text("DELETE FROM patch_chunks WHERE patch_id = :pid"),
            {"pid": patch_id}
        )
        
        # Delete Qdrant vectors
        try:
            from app.services.qdrant_service import QdrantService
            QdrantService().delete_points_by_patch(patch_id)
        except Exception as e:
            logger.warning(f"Failed to delete Qdrant points for patch {patch_id}: {e}")

        # Trigger cache re-indexing (dead code removed)
        try:
            service.queue_repository_indexing(
                session,
                repository_row={"id": repository_id, "repo_id": repo.repo_id, "remote_url": repo.remote_url, "default_branch": repo.default_branch, "local_path": repo.local_path},
                commit_sha=post_commit_sha,
                repo_path=str(cache_path),
                repo_url=repo.remote_url,
                repo_ref=repo.default_branch,
                source="manual"
            )
        except Exception as e:
            logger.warning(f"Failed to queue indexing during patch apply: {e}")

        session.commit()
    except Exception as exc:
        draft.status = "FAILED"
        draft.validation_logs = f"Apply error: {str(exc)}"
        session.commit()
        raise HTTPException(status_code=500, detail=f"Failed to apply patch: {str(exc)}")

    from app.db.models import ChangeSet
    cs = session.query(ChangeSet).filter(ChangeSet.patch_id == patch_id).first()
    if cs and cs.status == "PATCH_APPROVED":
        cs.status = "APPLIED"
        cs.updated_at = datetime.now(timezone.utc)

    session.commit()

    return success_response({
        "patch_id": patch_id,
        "status": "APPLIED"
    })




# ---------------------------------------------------------------------------
# ACT Patch Draft — Cancel / Delete
# ---------------------------------------------------------------------------

@router.delete(
    "/repositories/{repository_id}/patches/{patch_id}",
    status_code=status.HTTP_200_OK,
)
def cancel_patch_draft(
    repository_id: str,
    patch_id: str,
    current_user: dict = Depends(get_current_user),
    session: Session = Depends(get_db_session),
) -> dict:
    """
    Cancel and permanently delete an ACT patch draft.

    - 404 if the patch does not exist or belongs to another repository.
    - 409 if the patch has already been applied (status == 'APPLIED').
    - On success: removes sandbox worktree, deletes Qdrant vectors, deletes
      patch_chunks and the ActPatchDraft record (cascades to patch_files).
    """
    assert_scopes(current_user, {"repository:write"})
    ensure_repository_access_by_id(session, repository_id, current_user["id"])

    from app.db.models import ActPatchDraft
    from app.services.sandbox_manager import SandboxManager
    from app.services.qdrant_service import QdrantService

    patch: ActPatchDraft | None = (
        session.query(ActPatchDraft)
        .filter(
            ActPatchDraft.id == patch_id,
            ActPatchDraft.repository_id == repository_id,
        )
        .first()
    )

    if patch is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Patch draft {patch_id} not found for repository {repository_id}.",
        )

    if patch.status == "APPLIED":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Patch draft {patch_id} has already been applied and cannot be deleted.",
        )

    # 1. Collect Qdrant point IDs from patch_chunks before deletion
    qdrant_ids = [
        chunk.qdrant_point_id
        for chunk in patch.patch_chunks
        if chunk.qdrant_point_id
    ]

    # 2. Remove Qdrant vectors (best-effort; don't block deletion on failure)
    if qdrant_ids:
        try:
            QdrantService().delete_points_by_ids(qdrant_ids)
        except Exception as exc:  # noqa: BLE001
            logging.getLogger(__name__).warning(
                "cancel_patch_draft - qdrant deletion failed patch_id=%s error=%s",
                patch_id,
                exc,
            )

    # 3. Destroy sandbox worktree (best-effort)
    repo_row = session.execute(
        text("SELECT local_path FROM repositories WHERE id = :id"),
        {"id": repository_id},
    ).mappings().first()

    if repo_row and repo_row["local_path"]:
        from pathlib import Path as _Path
        try:
            SandboxManager().destroy_sandbox(
                patch_id=patch_id,
                repository_path=_Path(repo_row["local_path"]),
            )
        except Exception as exc:  # noqa: BLE001
            logging.getLogger(__name__).warning(
                "cancel_patch_draft - worktree removal failed patch_id=%s error=%s",
                patch_id,
                exc,
            )

    # 4. Delete patch record (cascades to patch_files and patch_chunks via FK)
    session.delete(patch)
    session.commit()

    return success_response({"patch_id": patch_id, "status": "CANCELLED"})
