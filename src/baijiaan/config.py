"""Configuration loader for BaiJiaAn."""
from __future__ import annotations

import os
from dataclasses import dataclass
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
    mode: str = os.getenv("BAIJIAAN_MODE", "sim")

    @property
    def has_real_llm_key(self) -> bool:
        return bool(self.llm_api_key and self.llm_api_key != "your_api_key_here")


def get_settings() -> Settings:
    return Settings()
