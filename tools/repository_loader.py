"""Bounded, non-executing Python repository ingestion."""
from __future__ import annotations
import os
import re
import subprocess
import tempfile
from pathlib import Path, PurePosixPath
from typing import Literal
from urllib.parse import urlparse
from pydantic import BaseModel, Field

EXCLUDED_DIRS = {".git", ".hg", ".svn", ".venv", "venv", "env", "__pycache__", "node_modules", "build", "dist", "target", ".tox", ".mypy_cache", ".ruff_cache"}

class RepositoryError(ValueError):
    """Raised when a repository cannot be safely loaded within configured limits."""

class RepositorySnapshot(BaseModel):
    """A bounded inventory and source snapshot. Contents are never imported or run."""
    source: Literal["local", "github"]
    display_name: str
    language: str = "Python"
    files: list[str]
    source_files: dict[str, str]
    structure: str
    total_bytes: int = Field(ge=0)

def _python_path(path: str) -> bool:
    return path.endswith(".py") and not any(part in EXCLUDED_DIRS for part in PurePosixPath(path).parts)

def _structure(paths: list[str], limit: int = 120) -> str:
    return "\n".join(paths[:limit]) + (f"\n... ({len(paths) - limit} more files)" if len(paths) > limit else "")

def _github_url(url: str) -> tuple[str, str, str]:
    parsed = urlparse(url.strip())
    if parsed.scheme != "https" or parsed.netloc.lower() != "github.com" or parsed.query or parsed.fragment:
        raise RepositoryError("Use a public GitHub URL in the form https://github.com/owner/repository.")
    parts = [part for part in parsed.path.strip("/").split("/") if part]
    if len(parts) != 2 or not all(re.fullmatch(r"[A-Za-z0-9_.-]+", part) for part in parts):
        raise RepositoryError("The GitHub URL must identify exactly one owner and repository.")
    owner, repo = parts
    repo = repo.removesuffix(".git")
    if not owner or not repo:
        raise RepositoryError("Invalid GitHub owner or repository name.")
    return owner, repo, f"https://github.com/{owner}/{repo}.git"

def _run_git(args: list[str], timeout: int, cwd: Path | None = None) -> subprocess.CompletedProcess[bytes]:
    try:
        return subprocess.run(["git", *args], cwd=cwd, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=timeout, check=True, shell=False)
    except FileNotFoundError as exc:
        raise RepositoryError("Git is required to load GitHub repositories.") from exc
    except subprocess.TimeoutExpired as exc:
        raise RepositoryError("Git operation timed out.") from exc
    except subprocess.CalledProcessError as exc:
        raise RepositoryError(f"Git could not retrieve the repository (exit code {exc.returncode}).") from exc

def _load_local(root: Path, max_files: int, max_file_bytes: int, max_total_bytes: int) -> RepositorySnapshot:
    root = root.expanduser().resolve(strict=True)
    if not root.is_dir():
        raise RepositoryError("The local repository path must be a directory.")
    files: list[str] = []
    contents: dict[str, str] = {}
    total = 0
    for current, dirs, names in os.walk(root, followlinks=False):
        current_path = Path(current)
        dirs[:] = sorted(d for d in dirs if d not in EXCLUDED_DIRS and not (current_path / d).is_symlink())
        for name in sorted(names):
            candidate = current_path / name
            if not name.endswith(".py") or candidate.is_symlink():
                continue
            rel = candidate.relative_to(root).as_posix()
            if len(files) >= max_files:
                raise RepositoryError(f"Python file limit exceeded ({max_files}).")
            size = candidate.stat().st_size
            if size > max_file_bytes:
                raise RepositoryError(f"File-size limit exceeded by {rel}.")
            total += size
            if total > max_total_bytes:
                raise RepositoryError(f"Total source limit exceeded ({max_total_bytes} bytes).")
            try:
                contents[rel] = candidate.read_text(encoding="utf-8", errors="replace")
            except OSError as exc:
                raise RepositoryError(f"Could not read {rel}.") from exc
            files.append(rel)
    files.sort()
    if not files:
        raise RepositoryError("No Python source files were found.")
    return RepositorySnapshot(source="local", display_name=root.name or str(root), files=files, source_files=contents, structure=_structure(files), total_bytes=total)

def _load_github(url: str, max_files: int, max_file_bytes: int, max_total_bytes: int, timeout: int) -> RepositorySnapshot:
    owner, repo, clone_url = _github_url(url)
    with tempfile.TemporaryDirectory(prefix="code-review-") as temp_dir:
        clone_dir = Path(temp_dir) / "repository"
        # No checkout: source remains Git objects and is never executed.
        _run_git(["-c", "core.hooksPath=NUL", "clone", "--depth", "1", "--no-checkout", "--", clone_url, str(clone_dir)], timeout)
        listing = _run_git(["-c", "core.hooksPath=NUL", "-C", str(clone_dir), "ls-tree", "-r", "--name-only", "-z", "HEAD"], timeout).stdout
        paths = sorted(p.decode("utf-8", errors="replace") for p in listing.split(b"\0") if p and _python_path(p.decode("utf-8", errors="replace")))
        if len(paths) > max_files:
            raise RepositoryError(f"Python file limit exceeded ({max_files}).")
        contents: dict[str, str] = {}
        total = 0
        for rel in paths:
            blob = _run_git(["-c", "core.hooksPath=NUL", "-C", str(clone_dir), "show", f"HEAD:{rel}"], timeout).stdout
            if len(blob) > max_file_bytes:
                raise RepositoryError(f"File-size limit exceeded by {rel}.")
            total += len(blob)
            if total > max_total_bytes:
                raise RepositoryError(f"Total source limit exceeded ({max_total_bytes} bytes).")
            contents[rel] = blob.decode("utf-8", errors="replace")
    if not paths:
        raise RepositoryError("No Python source files were found.")
    return RepositorySnapshot(source="github", display_name=f"{owner}/{repo}", files=paths, source_files=contents, structure=_structure(paths), total_bytes=total)

def load_repository(location: str, *, max_files: int = 500, max_file_bytes: int = 500_000, max_total_bytes: int = 8_000_000, timeout: int = 120) -> RepositorySnapshot:
    """Load a local directory or public GitHub URL without executing repository content."""
    if not location or not location.strip():
        raise RepositoryError("Provide a GitHub URL or local repository directory.")
    value = location.strip()
    if value.lower().startswith("https://"):
        return _load_github(value, max_files, max_file_bytes, max_total_bytes, timeout)
    if "://" in value:
        raise RepositoryError("Only HTTPS GitHub URLs and local paths are supported.")
    return _load_local(Path(value), max_files, max_file_bytes, max_total_bytes)
