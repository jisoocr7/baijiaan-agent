"""Configuration loader for BaiJiaAn."""
from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

from dotenv import load_dotenv

PROJECT_ROOT = Path(__file__).resolve().parents[2]
load_dotenv(PROJECT_ROOT / ".env", override=False)


@dataclass(frozen=True)
class Settings:
    llm_provider: str = os.getenv("LLM_PROVIDER", "OpenAI")
    llm_api_key: str = os.getenv("LLM_API_KEY", "")
    llm_api_base: str = os.getenv("LLM_API_BASE", "https://dashscope.aliyuncs.com/compatible-mode/v1")
    llm_model_name: str = os.getenv("LLM_MODEL_NAME", "qwen-plus")
    llm_fast_model_name: str = os.getenv("LLM_FAST_MODEL_NAME", "qwen-plus")
    mode: str = os.getenv("BAIJIAAN_MODE", "sim")
    api_token: str = os.getenv("BAIJIAAN_API_TOKEN", "")
    feishu_webhook_url: str = os.getenv("FEISHU_WEBHOOK_URL", "")
    ha_base_url: str = os.getenv("HA_BASE_URL", "http://127.0.0.1:8123")
    ha_access_token: str = os.getenv("HA_ACCESS_TOKEN", "")
    db_path: Path = Path(os.getenv("BAIJIAAN_DB_PATH", str(PROJECT_ROOT / "data" / "baijiaan_runtime.sqlite3")))
    daily_llm_cap: int = int(os.getenv("BAIJIAAN_DAILY_LLM_CAP", "300"))
    per_min_rate_limit: int = int(os.getenv("BAIJIAAN_RATE_LIMIT_PER_MIN", "40"))

    competition_webhook: str = field(default_factory=lambda: os.getenv("BAIJIAAN_COMPETITION_WEBHOOK", ""), repr=False)
    competition_operator: str = field(default_factory=lambda: os.getenv("BAIJIAAN_COMPETITION_OPERATOR", ""), repr=False)

    @property
    def has_real_llm_key(self) -> bool:
        return bool(self.llm_api_key and self.llm_api_key != "your_api_key_here")


def get_settings() -> Settings:
    return Settings()
