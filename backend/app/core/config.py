"""Application configuration loaded from environment variables."""

from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

# Project root: .../PreWise_Assignment
BASE_DIR = Path(__file__).resolve().parents[3]
PROMPTS_DIR = BASE_DIR / "prompts"
EVALUATION_DIR = BASE_DIR / "evaluation"


class Settings(BaseSettings):
    """Environment-driven settings for LeadPilot backend."""

    model_config = SettingsConfigDict(
        env_file=str(BASE_DIR / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_env: str = Field(default="development")
    app_name: str = Field(default="LeadPilot")
    database_url: str = Field(default=f"sqlite:///{(BASE_DIR / 'leadpilot.db').as_posix()}")

    # Provider-independent LLM settings (never hardcode secrets)
    llm_provider: Literal["none", "openai", "gemini", "openai_compatible"] = Field(default="none")
    llm_api_key: str = Field(default="")
    llm_model: str = Field(default="gemini-3.5-flash-lite")
    llm_base_url: str = Field(default="")
    llm_timeout_seconds: float = Field(default=20.0, ge=1.0, le=120.0)
    llm_max_retries: int = Field(default=2, ge=0, le=5)

    # Prompt & scoring configuration
    prompt_version: str = Field(default="v2")
    hot_score_threshold: int = Field(default=75, ge=50, le=100)
    warm_score_threshold: int = Field(default=45, ge=10, le=74)
    low_confidence_threshold: float = Field(default=0.60, ge=0.1, le=0.95)
    max_followups_per_lead: int = Field(default=3, ge=1, le=10)

    # CORS
    cors_origins: str = Field(
        default=(
            "https://leadpilot-ai-lead-automation.vercel.app,"
            "http://localhost:5173,http://127.0.0.1:5173,"
            "http://localhost:4173,http://127.0.0.1:4173"
        )
    )

    @property
    def effective_llm_provider(self) -> str:
        if self.llm_provider != "none":
            return self.llm_provider
        key = self.llm_api_key.strip()
        if key.startswith("AIza"):
            return "gemini"
        return "none"

    @property
    def active_llm_mode(self) -> str:
        if self.effective_llm_provider != "none" and self.llm_api_key.strip():
            return "live_llm"
        return "deterministic_fallback"


@lru_cache
def get_settings() -> Settings:
    return Settings()
