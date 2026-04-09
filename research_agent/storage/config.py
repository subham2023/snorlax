"""
Configuration management for research-agent.
Reads/writes ~/.research_agent/config.toml with sensible defaults.
Also loads environment variables from .env files.
"""

import os
from pathlib import Path
from typing import Any

import toml
from dotenv import load_dotenv

# Load .env from current directory or project root
load_dotenv()

DEFAULT_CONFIG_DIR = Path.home() / ".research_agent"
DEFAULT_CONFIG_PATH = DEFAULT_CONFIG_DIR / "config.toml"
DEFAULT_DB_PATH = DEFAULT_CONFIG_DIR / "research_agent.db"

DEFAULT_CONFIG: dict[str, Any] = {
    "openrouter_api_key": "",
    "openrouter_model": "google/gemini-2.0-flash-001",
    "core_api_key": "",
    "unpaywall_email": "",
    "default_output_dir": str(Path.home() / "research_papers"),
    "default_count": 10,
    "sci_hub_fallback": False,
    "preferred_sources": "all",
    "max_concurrent_downloads": 3,
}


class Config:
    """Singleton-style configuration loader for research-agent."""

    _instance: "Config | None" = None
    _data: dict[str, Any]

    def __new__(cls) -> "Config":
        if cls._instance is None:
            cls._instance = super().__new__(cls)
            cls._instance._load()
        return cls._instance

    def _load(self) -> None:
        """Load config from TOML file, creating defaults if absent."""
        DEFAULT_CONFIG_DIR.mkdir(parents=True, exist_ok=True)

        if DEFAULT_CONFIG_PATH.exists():
            self._data = {**DEFAULT_CONFIG, **toml.load(DEFAULT_CONFIG_PATH)}
        else:
            self._data = DEFAULT_CONFIG.copy()
            self._save()

        # Environment variables override file config
        env_overrides = {
            "openrouter_api_key": os.getenv("OPENROUTER_API_KEY"),
            "core_api_key": os.getenv("CORE_API_KEY"),
            "unpaywall_email": os.getenv("UNPAYWALL_EMAIL"),
        }
        for key, val in env_overrides.items():
            if val:
                self._data[key] = val

    def _save(self) -> None:
        """Persist current config to TOML file."""
        with open(DEFAULT_CONFIG_PATH, "w", encoding="utf-8") as f:
            toml.dump(self._data, f)

    def get(self, key: str, default: Any = None) -> Any:
        return self._data.get(key, default)

    def set(self, key: str, value: Any) -> None:
        self._data[key] = value
        self._save()

    @property
    def openrouter_api_key(self) -> str:
        return self._data.get("openrouter_api_key", "")

    @property
    def openrouter_model(self) -> str:
        return self._data.get("openrouter_model", "google/gemini-2.0-flash-001")

    @property
    def core_api_key(self) -> str:
        return self._data.get("core_api_key", "")

    @property
    def unpaywall_email(self) -> str:
        return self._data.get("unpaywall_email", "")

    @property
    def default_output_dir(self) -> str:
        return self._data.get("default_output_dir", str(Path.home() / "research_papers"))

    @property
    def default_count(self) -> int:
        return int(self._data.get("default_count", 10))

    @property
    def sci_hub_fallback(self) -> bool:
        return bool(self._data.get("sci_hub_fallback", False))

    @property
    def preferred_sources(self) -> str:
        return self._data.get("preferred_sources", "all")

    @property
    def max_concurrent_downloads(self) -> int:
        return int(self._data.get("max_concurrent_downloads", 3))

    @property
    def config_path(self) -> Path:
        return DEFAULT_CONFIG_PATH

    @property
    def db_path(self) -> Path:
        return DEFAULT_DB_PATH

    def as_dict(self) -> dict[str, Any]:
        return self._data.copy()
