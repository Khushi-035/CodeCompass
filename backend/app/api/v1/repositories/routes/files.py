"""File content, tree, search, and skipped-file endpoints."""

from __future__ import annotations

import logging
from typing import Any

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
from .. import service


router = APIRouter(tags=["repositories"])
logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# File Content
# ---------------------------------------------------------------------------

@router.get("/repositories/{repository_id}/file")
def get_file_content(
    repository_id: str,
    path: str,
    commit_sha: str | None = None,
    current_user: dict = Depends(get_current_user),
    session: Session = Depends(get_db_session),
) -> dict:
    """
    Return raw file content from the repository workspace (git show or working tree).
    """
    assert_scopes(current_user, {"repository:read"})
    ensure_repository_access_by_id(session, repository_id, current_user["id"])

    if ".." in path or path.startswith("/"):
        raise HTTPException(status_code=400, detail="Path traversal not allowed")

    from app.db.models import Repository, IndexingJob
    repo = session.query(Repository).filter(Repository.id == repository_id).first()
    if not repo:
        raise HTTPException(status_code=404, detail="Repository not found")

    from app.services.repository_cache import (
        normalize_repository_file_path,
        read_repository_file,
        resolve_repository_workspace,
    )

    repo_id_str = repo.repo_id or repository_id
    cache_path = resolve_repository_workspace(repo_id_str, repo.local_path)

    if not cache_path:
        raise HTTPException(status_code=404, detail="Repository cache not found on disk")

    path = normalize_repository_file_path(
        path,
        workspace=cache_path,
        local_path=repo.local_path,
    )
    if ".." in path.split("/"):
        raise HTTPException(status_code=400, detail="Path traversal not allowed")

    target_commit = commit_sha
    if not target_commit:
        job = session.query(IndexingJob).filter(
            IndexingJob.repository_id == repository_id,
            IndexingJob.status == 'completed'
        ).order_by(IndexingJob.created_at.desc()).first()
        if not job:
            raise HTTPException(status_code=404, detail="No indexed commit found")
        target_commit = job.commit_sha

    raw = read_repository_file(cache_path, path, target_commit)
    if raw is None:
        raise HTTPException(
            status_code=404,
            detail=f"File '{path}' not found in repository workspace",
        )

    content = raw.decode("utf-8", errors="replace")
    ext = path.split(".")[-1] if "." in path else ""

    return success_response({
        "path": path,
        "content": content,
        "language": ext,
        "size_bytes": len(raw)
    })

# ---------------------------------------------------------------------------
# File Tree
# ---------------------------------------------------------------------------

@router.get("/repositories/{repository_id}/tree")
def get_file_tree(
    repository_id: str,
    path: str | None = None,
    limit: int = 100,
    cursor: str | None = None,
    snapshot_id: str | None = None,
    patch_id: str | None = None,
    current_user: dict = Depends(get_current_user),
    session: Session = Depends(get_db_session),
) -> dict:
    """
    Return lazy tree entries (directories and files) directly under `path`.
    Cursor-paginated and sorted alphabetically. Supports historical snapshots.
    """
    assert_scopes(current_user, {"repository:read"})
    ensure_repository_access_by_id(session, repository_id, current_user["id"])

    if patch_id:
        from app.db.models import ActPatchDraft, ActPatchFile, SnapshotFile, RepositoryFile, RepositorySnapshot
        
        # 1. Verify patch draft exists and is accessible
        patch_draft = session.query(ActPatchDraft).filter(
            ActPatchDraft.id == patch_id,
            ActPatchDraft.repository_id == repository_id
        ).first()
        if not patch_draft:
            raise HTTPException(status_code=404, detail="Patch draft not found")

        # 2. Get baseline files
        base_files = []
        if snapshot_id:
            snap = session.query(RepositorySnapshot).filter(
                RepositorySnapshot.id == snapshot_id,
                RepositorySnapshot.repository_id == repository_id
            ).first()
            if not snap:
                raise HTTPException(status_code=404, detail="Snapshot not found")
            files_rows = session.query(SnapshotFile).filter(SnapshotFile.snapshot_id == snapshot_id).all()
            for f in files_rows:
                base_files.append({
                    "path": f.path,
                    "type": f.file_type or "FILE",
                    "size_bytes": f.size_bytes or 0,
                    "hash": f.content_hash,
                    "extension": f.path.split(".")[-1] if "." in f.path else None
                })
        else:
            files_rows = session.query(RepositoryFile).filter(
                RepositoryFile.repository_id == repository_id,
                RepositoryFile.type == "FILE"
            ).all()
            for f in files_rows:
                base_files.append({
                    "path": f.path,
                    "type": f.type,
                    "size_bytes": f.size_bytes or 0,
                    "hash": f.hash,
                    "extension": f.extension
                })

        # 3. Load patch files overlay
        patch_files = session.query(ActPatchFile).filter(ActPatchFile.patch_id == patch_id).all()
        patch_map = {f.file_path: f for f in patch_files}

        # 4. Compute overlay
        overlay_files = {}
        for f in base_files:
            p_file = patch_map.get(f["path"])
            if p_file:
                if p_file.action == "DELETED":
                    continue
                elif p_file.action == "MODIFIED":
                    f["hash"] = p_file.content_hash_after
                    overlay_files[f["path"]] = f
            else:
                overlay_files[f["path"]] = f

        for f_path, p_file in patch_map.items():
            if p_file.action == "ADDED":
                overlay_files[f_path] = {
                    "path": f_path,
                    "type": "FILE",
                    "size_bytes": 0,
                    "hash": p_file.content_hash_after,
                    "extension": f_path.split(".")[-1] if "." in f_path else None
                }

        # 5. Segment logic (nested directories under prefix path)
        prefix = path.strip("/") + "/" if path else ""
        prefix_len = len(prefix)

        items_map = {}
        for f_path, f in overlay_files.items():
            if not f_path.startswith(prefix):
                continue
            rel_path = f_path[prefix_len:]
            if not rel_path:
                continue

            if "/" in rel_path:
                dir_name = rel_path.split("/")[0]
                full_dir_path = f"{path}/{dir_name}" if path else dir_name
                if dir_name not in items_map:
                    items_map[dir_name] = {
                        "id": f"dir_{repository_id}_{full_dir_path}",
                        "path": full_dir_path,
                        "type": "DIRECTORY",
                        "extension": None,
                        "size_bytes": None,
                        "status": "INDEXED"
                    }
            else:
                if rel_path not in items_map:
                    items_map[rel_path] = {
                        "id": f"file_patch_{patch_id}_{f_path}",
                        "path": f_path,
                        "type": "FILE",
                        "extension": f["extension"],
                        "size_bytes": f["size_bytes"],
                        "status": "INDEXED"
                    }

        sorted_names = sorted(items_map.keys())

        cursor_name = None
        if cursor:
            try:
                import base64
                cursor_name = base64.b64decode(cursor.encode("utf-8")).decode("utf-8")
            except Exception:
                pass

        if cursor_name:
            filtered_names = [name for name in sorted_names if name > cursor_name]
        else:
            filtered_names = sorted_names

        paginated_names = filtered_names[:limit]
        items = [items_map[name] for name in paginated_names]

        next_cursor = None
        if len(filtered_names) > limit:
            last_name = paginated_names[-1]
            import base64
            next_cursor = base64.b64encode(last_name.encode("utf-8")).decode("utf-8")

        return success_response({
            "items": items,
            "next_cursor": next_cursor
        })

    if snapshot_id:
        from app.db.models import RepositorySnapshot, SnapshotFile
        snap = session.query(RepositorySnapshot).filter(
            RepositorySnapshot.id == snapshot_id,
            RepositorySnapshot.repository_id == repository_id
        ).first()
        if not snap:
            raise HTTPException(status_code=404, detail="Snapshot not found")
            
        # Browse historical repository states from snapshot_files
        query = session.query(SnapshotFile).filter(SnapshotFile.snapshot_id == snapshot_id)
        if path:
            prefix = path.strip("/") + "/"
            files = query.filter(SnapshotFile.path.like(prefix + "%")).all()
        else:
            prefix = ""
            files = query.all()
            
        items_map = {}
        for f in files:
            rel_path = f.path[len(prefix):]
            if "/" in rel_path:
                dir_name = rel_path.split("/")[0]
                full_dir_path = f"{path}/{dir_name}" if path else dir_name
                if dir_name not in items_map:
                    items_map[dir_name] = {
                        "id": f"dir_{repository_id}_{full_dir_path}",
                        "path": full_dir_path,
                        "type": "DIRECTORY",
                        "extension": None,
                        "size_bytes": None,
                        "status": "INDEXED"
                    }
            else:
                if rel_path not in items_map:
                    items_map[rel_path] = {
                        "id": f"file_{snapshot_id}_{f.path}",
                        "path": f.path,
                        "type": f.file_type or "FILE",
                        "extension": rel_path.split(".")[-1] if "." in rel_path else None,
                        "size_bytes": f.size_bytes or 0,
                        "status": "INDEXED"
                    }
                    
        sorted_names = sorted(items_map.keys())
        
        cursor_name = None
        if cursor:
            try:
                import base64
                cursor_name = base64.b64decode(cursor.encode("utf-8")).decode("utf-8")
            except Exception:
                pass
                
        if cursor_name:
            filtered_names = [name for name in sorted_names if name > cursor_name]
        else:
            filtered_names = sorted_names
            
        paginated_names = filtered_names[:limit]
        items = [items_map[name] for name in paginated_names]
        
        next_cursor = None
        if len(filtered_names) > limit:
            last_name = paginated_names[-1]
            import base64
            next_cursor = base64.b64encode(last_name.encode("utf-8")).decode("utf-8")
            
        return success_response({
            "items": items,
            "next_cursor": next_cursor
        })

    is_sqlite = (session.bind.dialect.name == "sqlite")
    find_func = "instr" if is_sqlite else "strpos"

    if path:
        path = path.strip("/")

    if path:
        prefix = path + "/"
        prefix_len = len(prefix) + 1
        like_pattern = prefix + "%"
        
        subq = f"""
            SELECT DISTINCT
              CASE
                WHEN {find_func}(substr(path, :prefix_len), '/') = 0 THEN substr(path, :prefix_len)
                ELSE substr(substr(path, :prefix_len), 1, {find_func}(substr(path, :prefix_len), '/') - 1)
              END as name,
              CASE
                WHEN {find_func}(substr(path, :prefix_len), '/') = 0 THEN 'FILE'
                ELSE 'DIRECTORY'
              END as type
            FROM repository_files
            WHERE repository_id = :repository_id AND path LIKE :like_pattern
        """
        params = {
            "repository_id": repository_id,
            "prefix_len": prefix_len,
            "like_pattern": like_pattern,
        }
    else:
        subq = f"""
            SELECT DISTINCT
              CASE
                WHEN {find_func}(path, '/') = 0 THEN path
                ELSE substr(path, 1, {find_func}(path, '/') - 1)
              END as name,
              CASE
                WHEN {find_func}(path, '/') = 0 THEN 'FILE'
                ELSE 'DIRECTORY'
              END as type
            FROM repository_files
            WHERE repository_id = :repository_id
        """
        params = {
            "repository_id": repository_id,
        }

    cursor_name = None
    if cursor:
        try:
            import base64
            cursor_name = base64.b64decode(cursor.encode("utf-8")).decode("utf-8")
        except Exception:
            pass

    if cursor_name:
        cursor_where = "WHERE name > :cursor_name"
        params["cursor_name"] = cursor_name
    else:
        cursor_where = ""

    outer_sql = f"""
        SELECT name, type FROM ({subq}) AS subq
        {cursor_where}
        ORDER BY name ASC
        LIMIT :limit
    """
    params["limit"] = limit

    rows = session.execute(text(outer_sql), params).mappings().all()

    items = []
    file_names = []
    for row in rows:
        name = row["name"]
        item_type = row["type"]
        
        full_path = f"{path}/{name}" if path else name
        if item_type == "DIRECTORY":
            items.append({
                "id": f"dir_{repository_id}_{full_dir_path}" if 'full_dir_path' in locals() else f"dir_{repository_id}_{full_path}",
                "path": full_path,
                "type": "DIRECTORY",
                "extension": None,
                "size_bytes": None,
                "status": "INDEXED"
            })
        else:
            file_names.append(name)

    if file_names:
        file_paths = [f"{path}/{name}" if path else name for name in file_names]
        placeholders = ", ".join(f":f_{i}" for i in range(len(file_paths)))
        file_params = {f"f_{i}": fp for i, fp in enumerate(file_paths)}
        file_params["repository_id"] = repository_id
        
        file_rows = session.execute(
            text(
                f"""
                SELECT id, path, type, extension, size_bytes, status
                FROM repository_files
                WHERE repository_id = :repository_id AND path IN ({placeholders})
                """
            ),
            file_params
        ).mappings().all()
        
        file_map = {row["path"]: row for row in file_rows}
        for name in file_names:
            full_path = f"{path}/{name}" if path else name
            if full_path in file_map:
                f_row = file_map[full_path]
                items.append({
                    "id": f_row["id"],
                    "path": f_row["path"],
                    "type": "FILE",
                    "extension": f_row["extension"],
                    "size_bytes": f_row["size_bytes"],
                    "status": f_row["status"]
                })
            else:
                items.append({
                    "id": f"file_{repository_id}_{full_path}",
                    "path": full_path,
                    "type": "FILE",
                    "extension": name.split(".")[-1] if "." in name else None,
                    "size_bytes": 0,
                    "status": "INDEXED"
                })

    items.sort(key=lambda x: (0 if x["type"] == "DIRECTORY" else 1, x["path"].split("/")[-1].lower()))

    next_cursor = None
    if len(rows) == limit:
        last_name = rows[-1]["name"]
        import base64
        next_cursor = base64.b64encode(last_name.encode("utf-8")).decode("utf-8")

    return success_response({
        "items": items,
        "next_cursor": next_cursor
    })


@router.get("/repositories/{repository_id}/files/search")
def search_repository_files(
    repository_id: str,
    q: str = "",
    limit: int = 20,
    current_user: dict = Depends(get_current_user),
    session: Session = Depends(get_db_session),
) -> dict:
    """Fuzzy path search for @-mention autocomplete in the composer."""
    assert_scopes(current_user, {"repository:read"})
    ensure_repository_access_by_id(session, repository_id, current_user["id"])

    limit = max(1, min(limit, 50))
    query = (q or "").strip().lower()

    if not query:
        rows = session.execute(
            text(
                """
                SELECT path, type, extension
                FROM repository_files
                WHERE repository_id = :repository_id
                  AND status = 'INDEXED'
                ORDER BY path ASC
                LIMIT :limit
                """
            ),
            {"repository_id": repository_id, "limit": limit},
        ).mappings().all()
        items = [
            {"path": str(row["path"]), "type": "FILE", "extension": row.get("extension")}
            for row in rows
        ]
        return success_response({"items": items})

    like_pattern = f"%{query}%"
    rows = session.execute(
        text(
            """
            SELECT path, type, extension
            FROM repository_files
            WHERE repository_id = :repository_id
              AND status = 'INDEXED'
              AND LOWER(path) LIKE :like_pattern
            ORDER BY path ASC
            LIMIT :limit
            """
        ),
        {"repository_id": repository_id, "like_pattern": like_pattern, "limit": limit},
    ).mappings().all()

    items: list[dict[str, Any]] = []
    seen_dirs: set[str] = set()
    for row in rows:
        path = str(row["path"])
        items.append({
            "path": path,
            "type": "FILE",
            "extension": row.get("extension"),
        })
        parts = path.split("/")
        for i in range(1, len(parts)):
            dir_path = "/".join(parts[:i])
            if query in dir_path.lower() and dir_path not in seen_dirs:
                seen_dirs.add(dir_path)
                items.append({"path": dir_path, "type": "DIRECTORY", "extension": None})

    items.sort(key=lambda x: (0 if x["type"] == "DIRECTORY" else 1, x["path"].lower()))
    return success_response({"items": items[:limit]})



@router.get("/repositories/{repository_id}/files/skipped")
def list_skipped_files(
    repository_id: str,
    limit: int = 200,
    offset: int = 0,
    reason: str | None = None,
    current_user: dict = Depends(get_current_user),
    session: Session = Depends(get_db_session),
) -> dict:
    """List files excluded from indexing with skip reasons."""
    assert_scopes(current_user, {"repository:read"})
    ensure_repository_access_by_id(session, repository_id, current_user["id"])
    result = service.list_skipped_repository_files(
        session,
        repository_id,
        limit=limit,
        offset=offset,
        reason=reason,
    )
    return success_response(result)
