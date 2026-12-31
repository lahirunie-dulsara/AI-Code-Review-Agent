"""Factory for the one shared configurable chat model."""
from langchain_openai import ChatOpenAI
from config.settings import Settings, settings

def get_chat_model(config: Settings = settings) -> ChatOpenAI | None:
    """Return an OpenAI-compatible chat model, or None when credentials are absent."""
    provider = config.llm_provider.strip().lower()
    if provider == "ollama":
        base_url = config.ollama_base_url
        api_key = "ollama"
    elif provider in {"openai", "openai-compatible", "openai_compatible"}:
        base_url = config.llm_base_url
        if config.llm_api_key is None and not base_url:
            return None
        api_key = config.llm_api_key.get_secret_value() if config.llm_api_key else "not-needed"
    else:
        raise ValueError("LLM_PROVIDER must be openai, openai-compatible, or ollama.")
    timeout = 180 if provider == "ollama" else 60
    return ChatOpenAI(model=config.llm_model, base_url=base_url, api_key=api_key, temperature=0, timeout=timeout, max_retries=0)
