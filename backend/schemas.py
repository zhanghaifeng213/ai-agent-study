from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field, TypeAdapter, ValidationError


class ModelUploadResponse(BaseModel):
    model_id: str
    name: str
    entry_file: str
    format: Literal["glb", "gltf"]
    status: str = "uploaded"


class ModelRecord(ModelUploadResponse):
    files: list[str] = Field(default_factory=list)
    uploaded_at: str
    metadata: dict[str, Any] = Field(default_factory=dict)


class ChatRequest(BaseModel):
    model_id: str
    message: str
    scene_state: dict[str, Any] = Field(default_factory=dict)


class RagHit(BaseModel):
    model_id: str
    source: str
    text: str
    score: int


class RotateCommand(BaseModel):
    type: Literal["rotate"]
    target: str = "model"
    axis: Literal["x", "y", "z"]
    value: float
    durationMs: int | None = None


class ScaleCommand(BaseModel):
    type: Literal["scale"]
    target: str = "model"
    value: float | tuple[float, float, float]
    durationMs: int | None = None


class TranslateCommand(BaseModel):
    type: Literal["translate"]
    target: str = "model"
    offset: tuple[float, float, float]
    durationMs: int | None = None


class AnimationCommand(BaseModel):
    type: Literal["animation"]
    action: Literal["play", "pause", "stop"]
    clip: str | None = None


class CameraCommand(BaseModel):
    type: Literal["camera"]
    action: Literal["fit", "reset"]


ThreeCommand = RotateCommand | ScaleCommand | TranslateCommand | AnimationCommand | CameraCommand
ThreeCommandItem = TypeAdapter(ThreeCommand)


def validate_three_commands(commands: Any) -> list[dict[str, Any]]:
    if not isinstance(commands, list):
        return []
    valid: list[dict[str, Any]] = []
    for command in commands:
        try:
            parsed = ThreeCommandItem.validate_python(command)
        except ValidationError:
            continue
        valid.append(parsed.model_dump(exclude_none=True, mode="json"))
    return valid
