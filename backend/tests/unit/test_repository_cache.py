import subprocess
from pathlib import Path

from app.core.config import settings
from app.services.repository_cache import (
    WORKING_COPY_COMMIT,
    normalize_repository_file_path,
    read_repository_file,
    read_workspace_file_bytes,
    repo_cache_root,
    repository_cache_dir,
    resolve_git_commit,
    slugify_repo_id,
)


def test_repo_cache_path_is_absolute_under_backend():
    cache = Path(settings.repo_cache_path)
    assert cache.is_absolute()
    assert cache.name == ".repo_cache"


def test_repository_cache_dir_slug():
    path = repository_cache_dir("octocat/codecompass")
    assert path.parent == repo_cache_root()
    assert path.name == slugify_repo_id("octocat/codecompass")


def _init_git_repo(path: Path, filename: str, content: str) -> None:
    path.mkdir(parents=True)
    (path / filename).write_text(content, encoding="utf-8")
    subprocess.run(["git", "init"], cwd=path, check=True, capture_output=True)
    subprocess.run(["git", "add", filename], cwd=path, check=True, capture_output=True)
    subprocess.run(
        ["git", "commit", "-m", "init"],
        cwd=path,
        check=True,
        capture_output=True,
        env={"GIT_AUTHOR_NAME": "test", "GIT_AUTHOR_EMAIL": "t@e.com", "GIT_COMMITTER_NAME": "test", "GIT_COMMITTER_EMAIL": "t@e.com", **dict(__import__("os").environ)},
    )


def test_resolve_git_commit_maps_working_copy_to_head(tmp_path: Path):
    repo = tmp_path / "repo"
    _init_git_repo(repo, "README.md", "hello")

    resolved = resolve_git_commit(repo, WORKING_COPY_COMMIT)
    head = subprocess.run(
        ["git", "-C", str(repo), "rev-parse", "HEAD"],
        capture_output=True,
        text=True,
        check=True,
    ).stdout.strip()

    assert resolved == head


def test_read_repository_file_uses_working_tree_for_working_copy(tmp_path: Path):
    repo = tmp_path / "repo"
    _init_git_repo(repo, "CHANGELOG.md", "# Changes\n")

    raw = read_repository_file(repo, "CHANGELOG.md", WORKING_COPY_COMMIT)
    assert raw is not None
    assert b"Changes" in raw


def test_read_workspace_file_bytes_rejects_traversal(tmp_path: Path):
    repo = tmp_path / "repo"
    repo.mkdir()
    (repo / "safe.txt").write_text("ok", encoding="utf-8")

    assert read_workspace_file_bytes(repo, "../outside.txt") is None


def test_normalize_repository_file_path_relative_to_workspace(tmp_path: Path):
    repo = tmp_path / "codecompass"
    assets = repo / "assets"
    assets.mkdir(parents=True)
    script = assets / "script.js"
    script.write_text("console.log(1)", encoding="utf-8")

    abs_path = str(script.resolve())
    assert normalize_repository_file_path(abs_path, workspace=repo) == "assets/script.js"
    assert normalize_repository_file_path("assets/script.js", workspace=repo) == "assets/script.js"


def test_normalize_repository_file_path_strips_after_workspace_name(tmp_path: Path):
    repo = tmp_path / "codecompass"
    docs = repo / "docs"
    docs.mkdir(parents=True)
    changelog = docs / "CHANGELOG.md"
    changelog.write_text("# Log", encoding="utf-8")

    long_path = "Projects/CodeCompass/codecompass/docs/CHANGELOG.md"
    assert normalize_repository_file_path(long_path, workspace=repo) == "docs/CHANGELOG.md"


def test_normalize_repo_path_empty():
    from app.services.repository_cache import normalize_repo_path

    assert normalize_repo_path(None) is None
    assert normalize_repo_path("   ") is None
    assert normalize_repo_path(" /path ") == "/path"


def test_resolve_repository_workspace_prefers_cache(tmp_path: Path, monkeypatch):
    from app.services.repository_cache import resolve_repository_workspace

    cache_dir = tmp_path / "cache" / "repo-slug"
    cache_dir.mkdir(parents=True)
    monkeypatch.setattr(
        "app.services.repository_cache.repository_cache_dir",
        lambda repo_id: cache_dir if repo_id == "org/repo" else tmp_path / "missing",
    )
    assert resolve_repository_workspace("org/repo", local_path=str(tmp_path / "other")) == cache_dir


def test_read_workspace_file_bytes_returns_content(tmp_path: Path):
    repo = tmp_path / "repo"
    repo.mkdir()
    (repo / "note.txt").write_text("hello", encoding="utf-8")
    raw = read_workspace_file_bytes(repo, "note.txt")
    assert raw == b"hello"


def test_find_workspace_files_by_basename(tmp_path: Path):
    from app.services.repository_cache import find_workspace_files_by_basename

    repo = tmp_path / "repo"
    css_dir = repo / "assets" / "css"
    css_dir.mkdir(parents=True)
    (css_dir / "style.css").write_text("body {}", encoding="utf-8")
    matches = find_workspace_files_by_basename(repo, "style.css")
    assert matches == ["assets/css/style.css"]


def test_resolve_act_file_paths_resolves_basename(tmp_path: Path):
    from app.services.repository_cache import resolve_act_file_paths

    repo = tmp_path / "repo"
    css_dir = repo / "css"
    css_dir.mkdir(parents=True)
    (css_dir / "layout.css").write_text("{}", encoding="utf-8")
    resolved = resolve_act_file_paths(["layout.css", "Node.js"], repo)
    assert resolved == ["css/layout.css"]
