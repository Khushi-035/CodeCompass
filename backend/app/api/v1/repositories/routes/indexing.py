"""Indexing job endpoints: queue indexing and report progress."""

from __future__ import annotations

import logging

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.api.dependencies import (
    assert_scopes,
    ensure_repository_access,
    ensure_repository_access_by_id,
    get_current_user,
)
from app.core.api_response import success_response
from app.db.database import get_db_session
from app.models.api_models import (
    IndexRequest,
    IndexResponse,
)
from .. import service


router = APIRouter(tags=["repositories"])
logger = logging.getLogger(__name__)

@router.post("/index", status_code=status.HTTP_202_ACCEPTED)
def index_repo(
    req: IndexRequest,
    current_user: dict = Depends(get_current_user),
    session: Session = Depends(get_db_session),
) -> dict:
    assert_scopes(current_user, {"indexing:write"})
    logger.info("index_start - request repository_id=%s", req.repository_id)

    if req.repository_id:
        repository_row = ensure_repository_access_by_id(session, req.repository_id, current_user["id"])
    else:
        repository_row = ensure_repository_access(session, req.repo_id, current_user["id"])

    try:
        queued = service.queue_repository_indexing(
            session,
            repository_row=repository_row,
            commit_sha=req.commit_sha,
            repo_path=req.repo_path,
            repo_url=req.repo_url,
            repo_ref=req.repo_ref,
            source="manual",
            prevent_duplicate_commit=False,
            full_reindex=bool(req.full_reindex),
        )
    except service.IndexingAlreadyRunningError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    except Exception as exc:
        logger.exception("index_start - queue dispatch failed repository_id=%s", repository_row["id"])
        raise HTTPException(status_code=503, detail="Failed to enqueue indexing job") from exc

    return success_response(
        IndexResponse(indexed_chunks=0, indexing_job_id=queued["indexing_job_id"]).model_dump(),
        status_code=status.HTTP_202_ACCEPTED,
    )

@router.get("/index/progress/{indexing_job_id}")
def get_index_progress(
    indexing_job_id: str,
    current_user: dict = Depends(get_current_user),
    session: Session = Depends(get_db_session),
) -> dict:
    data = service.get_index_job_progress(
        session,
        indexing_job_id=indexing_job_id,
        user_id=str(current_user["id"]),
    )
    if not data:
        raise HTTPException(status_code=404, detail="Indexing job not found")
    return success_response(data)
@router.get("/indexing-jobs")
def list_indexing_jobs(
    repository_id: str | None = None,
    current_user: dict = Depends(get_current_user),
    session: Session = Depends(get_db_session),
) -> dict:
    assert_scopes(current_user, {"repository:read"})
    from app.db.models import IndexingJob, Repository
    
    query = session.query(IndexingJob).join(Repository)
    query = query.filter(Repository.owner_user_id == current_user["id"])
    if repository_id:
        query = query.filter(IndexingJob.repository_id == repository_id)
        
    jobs = query.order_by(IndexingJob.created_at.desc()).limit(100).all()
    
    payload = []
    for j in jobs:
        payload.append({
            "id": j.id,
            "repository_id": j.repository_id,
            "status": j.status,
            "message": j.message,
            "commit_sha": j.commit_sha,
            "trigger_type": j.trigger_type,
            "priority": j.priority,
            "files_indexed": j.files_indexed,
            "files_skipped": j.files_skipped,
            "chunks_created": j.chunks_created,
            "errors": j.errors,
            "stats": j.stats,
            "started_at": j.started_at.isoformat() if j.started_at else None,
            "finished_at": j.finished_at.isoformat() if j.finished_at else None,
            "created_at": j.created_at.isoformat(),
            "updated_at": j.updated_at.isoformat(),
        })
        
    return success_response(payload)
