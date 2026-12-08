"""Workspace search and hybrid retrieval endpoints."""

from __future__ import annotations

import logging
from typing import List, Optional
from pydantic import BaseModel

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.api.dependencies import (
    assert_scopes,
    ensure_repository_access_by_id,
    get_current_user,
)
from app.core.api_response import success_response
from app.db.database import get_db_session


router = APIRouter(tags=["repositories"])
logger = logging.getLogger(__name__)

class WorkspaceSearchPayload(BaseModel):
    query: str
    case_sensitive: bool = False
    whole_word: bool = False
    use_regex: bool = False
    include_globs: Optional[List[str]] = None
    exclude_globs: Optional[List[str]] = None
    max_results: Optional[int] = 500
    max_matches_per_file: Optional[int] = 50


class RetrieveRepositoryPayload(BaseModel):
    query: str
    top_k: Optional[int] = 8
    scope_paths: Optional[List[str]] = None
    patch_id: Optional[str] = None


@router.post("/repositories/{repository_id}/search")
def search_repository_workspace(
    repository_id: str,
    payload: WorkspaceSearchPayload,
    current_user: dict = Depends(get_current_user),
    session: Session = Depends(get_db_session),
) -> dict:
    """VS Code-style text search across repository files (ripgrep or Python fallback)."""
    assert_scopes(current_user, {"repository:read"})
    repo_row = ensure_repository_access_by_id(session, repository_id, current_user["id"])

    from app.services.repository_cache import resolve_repository_workspace
    from app.services.workspace_search import search_workspace

    workspace = resolve_repository_workspace(str(repo_row.get("repo_id") or ""), repo_row.get("local_path"))
    if workspace is None:
        raise HTTPException(
            status_code=404,
            detail="Repository workspace not found on disk. Clone or index the repository first.",
        )

    query = payload.query.strip()
    if not query:
        return success_response(
            {
                "files": [],
                "total_matches": 0,
                "total_files": 0,
                "truncated": False,
                "engine": "none",
            }
        )

    result = search_workspace(
        workspace,
        query,
        case_sensitive=payload.case_sensitive,
        whole_word=payload.whole_word,
        use_regex=payload.use_regex,
        include_globs=payload.include_globs,
        exclude_globs=payload.exclude_globs,
        max_results=min(int(payload.max_results or 500), 2000),
        max_matches_per_file=min(int(payload.max_matches_per_file or 50), 100),
    )
    return success_response(result.to_dict())


@router.post("/repositories/{repository_id}/retrieve")
def retrieve_repository_endpoint(
    repository_id: str,
    payload: RetrieveRepositoryPayload,
    current_user: dict = Depends(get_current_user),
    session: Session = Depends(get_db_session),
) -> dict:
    assert_scopes(current_user, {"repository:read"})
    ensure_repository_access_by_id(session, repository_id, current_user["id"])

    from app.rag.retrieval.hybrid import hybrid_retrieve
    try:
        items = hybrid_retrieve(
            session,
            repository_id=repository_id,
            query=payload.query,
            top_k=payload.top_k,
            scope_paths=payload.scope_paths,
            patch_id=payload.patch_id
        )
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Retrieval failed: {str(exc)}")

    from app.db.models import Repository
    from app.services.repository_cache import (
        normalize_repository_file_path,
        resolve_repository_workspace,
    )

    repo = session.query(Repository).filter(Repository.id == repository_id).first()
    cache_path = None
    local_path = None
    if repo:
        local_path = repo.local_path
        cache_path = resolve_repository_workspace(repo.repo_id or repository_id, repo.local_path)

    for item in items:
        raw_path = str(item.get("path") or "")
        item["path"] = normalize_repository_file_path(
            raw_path,
            workspace=cache_path,
            local_path=local_path,
        )

    return success_response({"items": items})
