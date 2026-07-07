from __future__ import annotations

import json
import os
from dataclasses import dataclass
from typing import Any

from dotenv import load_dotenv
from openai import OpenAI

from backend.schemas import ModelRecord, RagHit, validate_three_commands


@dataclass(frozen=True)
class AgentResult:
    reply: str
    commands: list[dict[str, Any]]


def _client_from_env() -> tuple[OpenAI, str] | None:
    load_dotenv()
    api_key = os.environ.get("API_KEY", "").strip()
    base_url = os.environ.get("BASE_URL", "").strip()
    model = os.environ.get("MODEL", "").strip()
    if not api_key or not base_url or not model:
        return None
    return OpenAI(base_url=base_url, api_key=api_key), model


def _metadata_summary(record: ModelRecord, rag_hits: list[RagHit]) -> str:
    metadata = record.metadata or {}
    compact = {
        "model_id": record.model_id,
        "name": record.name,
        "format": record.format,
        "files": record.files,
        "nodes": metadata.get("nodes", [])[:30] if isinstance(metadata.get("nodes"), list) else [],
        "meshes": metadata.get("meshes", [])[:20] if isinstance(metadata.get("meshes"), list) else [],
        "materials": metadata.get("materials", [])[:20] if isinstance(metadata.get("materials"), list) else [],
        "animations": metadata.get("animations", []) if isinstance(metadata.get("animations"), list) else [],
        "cameras": metadata.get("cameras", []) if isinstance(metadata.get("cameras"), list) else [],
        "stats": metadata.get("stats", {}),
        "rag_hits": [hit.model_dump() for hit in rag_hits],
    }
    return json.dumps(compact, ensure_ascii=False)


def generate_agent_reply(
    *,
    message: str,
    record: ModelRecord,
    rag_hits: list[RagHit],
    scene_state: dict[str, Any],
) -> AgentResult | None:
    configured = _client_from_env()
    if not configured:
        return None
    client, model = configured

    system = (
        "你是一个 3D glTF 模型交互 Agent。"
        "你需要根据模型资料回答用户问题，并在需要控制场景时输出 ThreeCommand 数组。"
        "只能输出 JSON object，格式为 {\"reply\": string, \"commands\": []}。"
        "commands 必须符合: rotate/scale/translate/animation/camera。"
        "无法确定控制动作时 commands 返回空数组。"
    )
    user = {
        "message": message,
        "scene_state": scene_state,
        "model_context": _metadata_summary(record, rag_hits),
    }

    try:
        response = client.chat.completions.create(
            model=model,
            messages=[
                {"role": "system", "content": system},
                {"role": "user", "content": json.dumps(user, ensure_ascii=False)},
            ],
            response_format={"type": "json_object"},
            temperature=0.2,
        )
        content = response.choices[0].message.content or "{}"
        data = json.loads(content)
    except Exception:
        return None

    reply = str(data.get("reply") or "已收到你的请求。")
    commands = validate_three_commands(data.get("commands", []))
    return AgentResult(reply=reply, commands=commands)
