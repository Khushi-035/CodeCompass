"""Repository API router.

Endpoints are grouped by concern in ``routes/``; this module assembles them
into the single ``router`` mounted by the application.
"""

from __future__ import annotations

from fastapi import APIRouter

from . import service  # noqa: F401  (re-exported for patching in tests)
from .routes import context, files, indexing, patches, repos, search, snapshots

router = APIRouter(tags=["repositories"])

for _module in (indexing, repos, patches, snapshots, files, search, context):
    router.include_router(_module.router)
