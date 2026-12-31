from pathlib import Path
import pytest
from tools.repository_loader import RepositoryError, load_repository

def test_local_loader_excludes_generated_directories(tmp_path: Path) -> None:
    (tmp_path / "src").mkdir()
    (tmp_path / "src" / "main.py").write_text("print('source')\n", encoding="utf-8")
    (tmp_path / ".venv").mkdir()
    (tmp_path / ".venv" / "ignored.py").write_text("ignored", encoding="utf-8")
    snapshot = load_repository(str(tmp_path))
    assert snapshot.files == ["src/main.py"]
    assert snapshot.source_files["src/main.py"] == "print('source')\n"

def test_local_loader_enforces_file_limit(tmp_path: Path) -> None:
    (tmp_path / "a.py").write_text("pass", encoding="utf-8")
    (tmp_path / "b.py").write_text("pass", encoding="utf-8")
    with pytest.raises(RepositoryError, match="file limit"):
        load_repository(str(tmp_path), max_files=1)

def test_loader_rejects_non_github_remote_url() -> None:
    with pytest.raises(RepositoryError, match="public GitHub URL"):
        load_repository("https://example.com/org/repo")
