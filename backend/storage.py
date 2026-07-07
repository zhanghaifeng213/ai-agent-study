from __future__ import annotations

import json
import shutil
import uuid
import zipfile
from datetime import datetime, timezone
from pathlib import Path
from typing import BinaryIO

from fastapi import HTTPException, UploadFile

from backend.schemas import ModelRecord, ModelUploadResponse

ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT / "data"
UPLOADS_DIR = DATA_DIR / "uploads" / "models"
METADATA_DIR = DATA_DIR / "metadata" / "models"
RAG_DIR = DATA_DIR / "rag"

ENTRY_EXTENSIONS = {".glb", ".gltf"}
RESOURCE_EXTENSIONS = {
    ".glb",
    ".gltf",
    ".bin",
    ".png",
    ".jpg",
    ".jpeg",
    ".webp",
    ".ktx2",
    ".basis",
}


def ensure_data_dirs() -> None:
    for path in (UPLOADS_DIR, METADATA_DIR, RAG_DIR):
        path.mkdir(parents=True, exist_ok=True)


def _safe_relative_name(name: str) -> str:
    normalized = name.replace("\\", "/").lstrip("/")
    parts = [part for part in normalized.split("/") if part not in {"", ".", ".."}]
    if not parts:
        raise HTTPException(status_code=400, detail="文件名无效。")
    return "/".join(parts)


def _safe_join(base: Path, relative: str) -> Path:
    target = (base / relative).resolve()
    if not target.is_relative_to(base.resolve()):
        raise HTTPException(status_code=400, detail="文件路径越界。")
    return target


def _copy_upload(src: BinaryIO, dest: Path) -> None:
    dest.parent.mkdir(parents=True, exist_ok=True)
    with dest.open("wb") as out:
        shutil.copyfileobj(src, out)


def _rewind_upload(upload: UploadFile) -> None:
    try:
        upload.file.seek(0)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=f"无法读取上传文件: {upload.filename}") from exc


def _ensure_non_empty(path: Path, rel: str) -> None:
    if not path.exists() or path.stat().st_size <= 0:
        raise HTTPException(status_code=400, detail=f"上传文件为空或未完整写入: {rel}")


def _validate_glb(path: Path, rel: str) -> None:
    _ensure_non_empty(path, rel)
    if path.stat().st_size < 20:
        raise HTTPException(status_code=400, detail=f"GLB 文件过小或损坏: {rel}")
    header = path.read_bytes()[:12]
    if header[:4] != b"glTF":
        raise HTTPException(status_code=400, detail=f"不是有效的 GLB 文件: {rel}")
    version = int.from_bytes(header[4:8], "little")
    declared_length = int.from_bytes(header[8:12], "little")
    actual_length = path.stat().st_size
    if version != 2:
        raise HTTPException(status_code=400, detail=f"仅支持 glTF 2.0 GLB 文件: {rel}")
    if declared_length != actual_length:
        raise HTTPException(
            status_code=400,
            detail=f"GLB 文件长度不匹配，可能上传不完整: {rel}",
        )


def _validate_gltf(path: Path, rel: str) -> None:
    _ensure_non_empty(path, rel)
    try:
        json.loads(path.read_text(encoding="utf-8"))
    except Exception as exc:
        raise HTTPException(status_code=400, detail=f"不是有效的 glTF JSON 文件: {rel}") from exc


def _validate_resource(path: Path, rel: str) -> None:
    suffix = Path(rel).suffix.lower()
    if suffix == ".glb":
        _validate_glb(path, rel)
    elif suffix == ".gltf":
        _validate_gltf(path, rel)
    else:
        _ensure_non_empty(path, rel)


def _extract_zip(upload: UploadFile, model_dir: Path) -> list[str]:
    saved: list[str] = []
    _rewind_upload(upload)
    try:
        with zipfile.ZipFile(upload.file) as archive:
            for member in archive.infolist():
                if member.is_dir():
                    continue
                rel = _safe_relative_name(member.filename)
                if Path(rel).suffix.lower() not in RESOURCE_EXTENSIONS:
                    continue
                dest = _safe_join(model_dir, rel)
                with archive.open(member) as src:
                    _copy_upload(src, dest)
                _validate_resource(dest, rel)
                saved.append(rel)
    except zipfile.BadZipFile as exc:
        raise HTTPException(status_code=400, detail="ZIP 文件损坏或无法读取。") from exc
    return saved


def _find_entry(files: list[str]) -> str:
    entries = [f for f in files if Path(f).suffix.lower() in ENTRY_EXTENSIONS]
    if not entries:
        raise HTTPException(status_code=400, detail="缺少 .glb 或 .gltf 入口文件。")
    glb_entries = [f for f in entries if f.lower().endswith(".glb")]
    return sorted(glb_entries or entries)[0]


def _record_path(model_id: str) -> Path:
    return METADATA_DIR / f"{model_id}.json"


def write_record(record: ModelRecord) -> None:
    ensure_data_dirs()
    _record_path(record.model_id).write_text(
        record.model_dump_json(indent=2),
        encoding="utf-8",
    )


def read_record(model_id: str) -> ModelRecord:
    path = _record_path(model_id)
    if not path.exists():
        raise HTTPException(status_code=404, detail="模型不存在。")
    return ModelRecord.model_validate_json(path.read_text(encoding="utf-8"))


def list_records() -> list[ModelRecord]:
    ensure_data_dirs()
    records: list[ModelRecord] = []
    for path in sorted(METADATA_DIR.glob("*.json")):
        try:
            records.append(ModelRecord.model_validate_json(path.read_text(encoding="utf-8")))
        except Exception:
            continue
    return records


def create_model_from_uploads(files: list[UploadFile]) -> ModelUploadResponse:
    ensure_data_dirs()
    if not files:
        raise HTTPException(status_code=400, detail="请至少上传一个模型文件。")

    model_id = str(uuid.uuid4())
    model_dir = UPLOADS_DIR / model_id
    model_dir.mkdir(parents=True, exist_ok=False)

    try:
        saved: list[str] = []
        for upload in files:
            rel = _safe_relative_name(upload.filename or "")
            suffix = Path(rel).suffix.lower()
            if suffix == ".zip":
                saved.extend(_extract_zip(upload, model_dir))
                continue
            if suffix not in RESOURCE_EXTENSIONS:
                raise HTTPException(status_code=400, detail=f"不支持的文件格式: {rel}")
            _rewind_upload(upload)
            dest = _safe_join(model_dir, rel)
            _copy_upload(upload.file, dest)
            _validate_resource(dest, rel)
            saved.append(dest.relative_to(model_dir).as_posix())

        entry = _find_entry(saved)
        fmt = "glb" if entry.lower().endswith(".glb") else "gltf"
        now = datetime.now(timezone.utc).isoformat()
        record = ModelRecord(
            model_id=model_id,
            name=Path(entry).name,
            entry_file=f"/api/models/{model_id}/file/{entry}",
            format=fmt,
            files=sorted(saved),
            uploaded_at=now,
            metadata={},
        )
        write_record(record)
        return ModelUploadResponse(**record.model_dump())
    except Exception:
        if model_dir.exists():
            shutil.rmtree(model_dir)
        raise


def update_model_metadata(model_id: str, metadata: dict) -> ModelRecord:
    record = read_record(model_id)
    updated = record.model_copy(update={"metadata": metadata})
    write_record(updated)
    return updated


def resolve_model_file(model_id: str, relative_path: str) -> Path:
    model_dir = (UPLOADS_DIR / model_id).resolve()
    if not model_dir.exists():
        raise HTTPException(status_code=404, detail="模型文件目录不存在。")
    target = _safe_join(model_dir, relative_path)
    if not target.exists() or not target.is_file():
        raise HTTPException(status_code=404, detail="文件不存在。")
    return target


def record_to_json(record: ModelRecord) -> dict:
    return json.loads(record.model_dump_json())
