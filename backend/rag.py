from __future__ import annotations

import json
import re
from typing import Any

from backend.schemas import RagHit
from backend.storage import RAG_DIR, ModelRecord, ensure_data_dirs

CHUNK_INDEX = RAG_DIR / "model_chunks.json"


def _terms(query: str) -> list[str]:
    raw_terms = [t.lower() for t in re.findall(r"[\w\u4e00-\u9fff]+", query) if t]
    terms: list[str] = []
    domain_terms = ("模型", "节点", "网格", "材质", "动画", "相机", "顶点", "三角面", "贴图", "文件", "格式")
    for term in raw_terms:
        terms.append(term)
        if re.search(r"[\u4e00-\u9fff]", term):
            terms.extend(word for word in domain_terms if word in term)
            if len(term) > 2:
                terms.extend(term[index:index + 2] for index in range(len(term) - 1))
    return list(dict.fromkeys(terms))


def _load_chunks() -> list[dict[str, Any]]:
    ensure_data_dirs()
    if not CHUNK_INDEX.exists():
        return []
    try:
        return json.loads(CHUNK_INDEX.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return []


def _write_chunks(chunks: list[dict[str, Any]]) -> None:
    ensure_data_dirs()
    CHUNK_INDEX.write_text(
        json.dumps(chunks, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )


def _names(items: Any) -> list[str]:
    if not isinstance(items, list):
        return []
    names: list[str] = []
    for item in items:
        if isinstance(item, dict):
            value = item.get("name") or item.get("uuid") or item.get("type")
            if value:
                names.append(str(value))
        elif item:
            names.append(str(item))
    return names


def build_model_chunks(record: ModelRecord) -> list[dict[str, Any]]:
    metadata = record.metadata or {}
    stats = metadata.get("stats") if isinstance(metadata.get("stats"), dict) else {}
    nodes = _names(metadata.get("nodes"))[:30]
    materials = _names(metadata.get("materials"))[:20]
    animations = _names(metadata.get("animations"))
    cameras = _names(metadata.get("cameras"))

    return [
        {
            "model_id": record.model_id,
            "source": "manifest",
            "text": (
                f"模型 {record.name}，格式 {record.format}，文件数量 {len(record.files)}，"
                f"入口文件 {record.entry_file}。"
            ),
        },
        {
            "model_id": record.model_id,
            "source": "scene-summary",
            "text": (
                "场景节点摘要: "
                + (", ".join(nodes) if nodes else "暂无节点信息")
                + "。材质: "
                + (", ".join(materials) if materials else "暂无材质信息")
                + "。"
            ),
        },
        {
            "model_id": record.model_id,
            "source": "animations",
            "text": "动画列表: " + (", ".join(animations) if animations else "无动画信息") + "。",
        },
        {
            "model_id": record.model_id,
            "source": "cameras",
            "text": "相机列表: " + (", ".join(cameras) if cameras else "无相机信息") + "。",
        },
        {
            "model_id": record.model_id,
            "source": "stats",
            "text": (
                f"统计信息: 顶点 {stats.get('vertices', 0)}，"
                f"三角面 {stats.get('triangles', 0)}，贴图 {stats.get('textures', 0)}。"
            ),
        },
    ]


def refresh_model_chunks(record: ModelRecord) -> None:
    chunks = [c for c in _load_chunks() if c.get("model_id") != record.model_id]
    chunks.extend(build_model_chunks(record))
    _write_chunks(chunks)


def search_model_chunks(query: str, model_id: str | None = None, limit: int = 5) -> list[RagHit]:
    terms = _terms(query)
    if not terms:
        return []
    hits: list[RagHit] = []
    for chunk in _load_chunks():
        if model_id and chunk.get("model_id") != model_id:
            continue
        text = str(chunk.get("text", ""))
        lowered = text.lower()
        score = sum(3 for term in terms if term in lowered)
        if score > 0:
            hits.append(RagHit(
                model_id=str(chunk.get("model_id", "")),
                source=str(chunk.get("source", "")),
                text=text,
                score=score,
            ))
    return sorted(hits, key=lambda h: -h.score)[:limit]
