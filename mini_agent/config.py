"""通用 OpenAI 兼容模型配置。

运行时从 .env / 环境变量读取:
- API_KEY: 模型服务 API key
- BASE_URL: OpenAI 兼容端点,如 https://api.openai.com/v1
- MODEL: 模型名称

这里不绑定具体供应商,只要求服务兼容 OpenAI Chat Completions 接口。
"""
from __future__ import annotations

import os
import sys
from dataclasses import dataclass

from dotenv import load_dotenv
from openai import OpenAI


@dataclass(frozen=True)
class LLMConfig:
    api_key: str
    base_url: str
    model: str


def load_llm_config() -> LLMConfig:
    """从环境变量读取通用 LLM 配置。"""
    load_dotenv()

    api_key = os.environ.get("API_KEY", "").strip()
    base_url = os.environ.get("BASE_URL", "").strip()
    model = os.environ.get("MODEL", "").strip()

    missing = [
        name
        for name, value in (
            ("API_KEY", api_key),
            ("BASE_URL", base_url),
            ("MODEL", model),
        )
        if not value
    ]
    if missing:
        sys.exit(
            "缺少模型配置: "
            + ", ".join(missing)
            + "。请复制 .env.example 为 .env,并填入 API_KEY / BASE_URL / MODEL。"
        )

    return LLMConfig(api_key=api_key, base_url=base_url, model=model)


def make_client(config: LLMConfig | None = None) -> OpenAI:
    """创建 OpenAI 兼容客户端。"""
    config = config or load_llm_config()
    return OpenAI(base_url=config.base_url, api_key=config.api_key)
