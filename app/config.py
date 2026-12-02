"""Runtime configuration.

Endpoints, keys and the chat model come only from the 11 contract environment variables
(client/integration-contract.md). Everything else is in config/app.yaml.
"""
import os
from dataclasses import dataclass, field
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent

CONTRACT_VARS = [
    "HRIS_BASE_URL", "HRIS_API_KEY", "LLM_PROVIDER", "LLM_MODEL", "LLM_BASE_URL", "LLM_API_KEY",
    "LLM_CIN_BASE_URL", "LLM_CIN_API_KEY", "EMBEDDING_MODEL", "EMBEDDING_BASE_URL", "EMBEDDING_API_KEY",
]


def _env(name: str) -> str:
    return (os.environ.get(name) or "").strip()


@dataclass
class Settings:
    hris_base_url: str
    hris_api_key: str
    llm_provider: str
    llm_model: str
    llm_base_url: str
    llm_api_key: str
    llm_cin_base_url: str
    llm_cin_api_key: str
    embedding_model: str
    embedding_base_url: str
    embedding_api_key: str
    app: dict = field(default_factory=dict)

    @property
    def cin_enabled(self) -> bool:
        return bool(self.llm_cin_base_url and self.llm_cin_api_key)


def load_settings() -> Settings:
    cfg_path = Path(os.environ.get("ASKHR_CONFIG") or ROOT / "config/app.yaml")
    app_cfg = yaml.safe_load(cfg_path.read_text(encoding="utf-8")) or {}
    return Settings(
        hris_base_url=_env("HRIS_BASE_URL").rstrip("/"),
        hris_api_key=_env("HRIS_API_KEY"),
        llm_provider=(_env("LLM_PROVIDER") or "anthropic").lower(),
        llm_model=_env("LLM_MODEL"),
        llm_base_url=_env("LLM_BASE_URL").rstrip("/"),
        llm_api_key=_env("LLM_API_KEY"),
        llm_cin_base_url=_env("LLM_CIN_BASE_URL").rstrip("/"),
        llm_cin_api_key=_env("LLM_CIN_API_KEY"),
        embedding_model=_env("EMBEDDING_MODEL"),
        embedding_base_url=_env("EMBEDDING_BASE_URL").rstrip("/"),
        embedding_api_key=_env("EMBEDDING_API_KEY"),
        app=app_cfg,
    )
