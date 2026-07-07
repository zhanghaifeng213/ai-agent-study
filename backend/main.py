from __future__ import annotations

import asyncio
import json
import uuid
from typing import Any

from fastapi import FastAPI, File, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, StreamingResponse

from backend.agent_service import generate_agent_reply
from backend.commands import parse_3d_commands
from backend.rag import refresh_model_chunks, search_model_chunks
from backend.schemas import ChatRequest, ModelRecord, ModelUploadResponse, RagHit, validate_three_commands
from backend.storage import (
    create_model_from_uploads,
    list_records,
    read_record,
    resolve_model_file,
    update_model_metadata,
)

app = FastAPI(title="AI Agent 3D Model API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


def _sse(event: str, data: dict[str, Any]) -> str:
    return f"event: {event}\ndata: {json.dumps(data, ensure_ascii=False)}\n\n"


@app.get("/api/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.post("/api/models/upload", response_model=ModelUploadResponse)
async def upload_model(files: list[UploadFile] = File(...)) -> ModelUploadResponse:
    return create_model_from_uploads(files)


@app.get("/api/models", response_model=list[ModelRecord])
def get_models() -> list[ModelRecord]:
    return list_records()


@app.get("/api/models/{model_id}", response_model=ModelRecord)
def get_model(model_id: str) -> ModelRecord:
    return read_record(model_id)


@app.get("/api/models/{model_id}/file/{file_path:path}")
def get_model_file(model_id: str, file_path: str) -> FileResponse:
    return FileResponse(resolve_model_file(model_id, file_path))


@app.put("/api/models/{model_id}/metadata", response_model=ModelRecord)
async def put_model_metadata(model_id: str, metadata: dict[str, Any]) -> ModelRecord:
    record = update_model_metadata(model_id, metadata)
    refresh_model_chunks(record)
    return record


@app.get("/api/rag/search", response_model=list[RagHit])
def search_rag(query: str, model_id: str | None = None, limit: int = 5) -> list[RagHit]:
    return search_model_chunks(query, model_id=model_id, limit=limit)


@app.post("/api/chat/stream")
async def chat_stream(payload: ChatRequest) -> StreamingResponse:
    record = read_record(payload.model_id)
    rag_hits = search_model_chunks(payload.message, model_id=payload.model_id, limit=4)
    commands = validate_three_commands(
        parse_3d_commands(
            payload.message,
            metadata=record.metadata,
            scene_state=payload.scene_state,
        )
    )

    if commands:
        reply = f"已理解你的指令，将执行 {len(commands)} 个 3D 控制动作。"
    elif agent_result := generate_agent_reply(
        message=payload.message,
        record=record,
        rag_hits=rag_hits,
        scene_state=payload.scene_state,
    ):
        reply = agent_result.reply
        commands = agent_result.commands
    elif rag_hits:
        joined = " ".join(hit.text for hit in rag_hits[:2])
        reply = f"根据当前模型资料：{joined}"
    else:
        reply = (
            "我已收到你的问题，但当前模型资料中没有找到足够信息。"
            "你可以先上传模型并写入元数据，或使用旋转、缩放、移动、播放动画等控制指令。"
        )

    async def event_generator():
        for start in range(0, len(reply), 12):
            await asyncio.sleep(0.02)
            yield _sse("token", {"text": reply[start:start + 12]})
        if commands:
            yield _sse("command", {"commands": commands})
        yield _sse("done", {"conversation_id": str(uuid.uuid4())})

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )
