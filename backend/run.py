import logging

import uvicorn

from app.core.config import settings


logging.basicConfig(
    level=getattr(logging, str(settings.log_level).upper(), logging.INFO),
    format="%(asctime)s [%(levelname)s] %(name)s - %(message)s",
)
logger = logging.getLogger(__name__)

if __name__ == "__main__":
    logger.info("run_server - starting host=%s port=%s env=%s", settings.app_host, settings.app_port, settings.app_env)
    uvicorn.run(
        "app.main:app",
        host=settings.app_host,
        port=settings.app_port,
        reload=settings.app_env == "development",
        # Watch only the application code. Cloned repositories live in
        # .repo_cache and must never trigger a reload (it kills running indexing jobs).
        reload_dirs=["app"] if settings.app_env == "development" else None,
    )
