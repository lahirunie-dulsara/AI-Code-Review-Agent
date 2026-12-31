"""Application-facing repository loading service."""
from tools.repository_loader import RepositorySnapshot, load_repository

def retrieve_repository(location: str, *, max_files: int, max_file_bytes: int, max_total_bytes: int, timeout: int) -> RepositorySnapshot:
    """Retrieve and inventory Python sources using configured limits."""
    return load_repository(location, max_files=max_files, max_file_bytes=max_file_bytes, max_total_bytes=max_total_bytes, timeout=timeout)
