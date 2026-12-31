"""Environment-backed application settings."""
from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

class Settings(BaseSettings):
    """Runtime configuration; secrets are never included in repr output."""
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")
    llm_provider: str = "openai"
    llm_model: str = "gpt-4o-mini"
    llm_base_url: str | None = None
    llm_api_key: SecretStr | None = None
    ollama_base_url: str = "http://localhost:11434/v1"
    max_files: int = 500
    max_file_bytes: int = 500_000
    max_total_bytes: int = 8_000_000
    clone_timeout_seconds: int = 120
    analysis_timeout_seconds: int = 30

settings = Settings()
