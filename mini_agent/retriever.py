"""第 3 级:RAG 的最小本地检索器。

这里先不接 embedding / 向量库,只做一个透明、无依赖的关键词检索:
把项目内文本文件按行扫描,命中查询词时返回带路径和行号的短片段。

它体现 RAG 的核心闭环:
用户问题 -> 检索相关上下文 -> 把证据片段交给模型 -> 模型基于证据回答。
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

TEXT_SUFFIXES = {
    ".md",
    ".py",
    ".txt",
    ".toml",
    ".json",
    ".yaml",
    ".yml",
}
SKIP_DIRS = {".git", ".venv", "__pycache__"}
SKIP_PREFIXES = {("agent_memory", "archive")}
SKIP_FILES = {".env", "uv.lock"}


@dataclass(frozen=True)
class SearchHit:
    path: str
    line: int
    score: int
    snippet: str


def _resolve(path: str) -> Path:
    p = (ROOT / path).resolve()
    if not p.is_relative_to(ROOT):
        raise PermissionError(f"拒绝访问项目目录之外的路径: {path}")
    return p


def _is_skipped(path: Path) -> bool:
    rel_parts = path.relative_to(ROOT).parts
    if path.name in SKIP_FILES:
        return True
    if any(part in SKIP_DIRS for part in rel_parts):
        return True
    return any(rel_parts[:len(prefix)] == prefix for prefix in SKIP_PREFIXES)


def _iter_text_files(base: Path) -> list[Path]:
    if base.is_file():
        return [base] if base.suffix in TEXT_SUFFIXES and not _is_skipped(base) else []

    files: list[Path] = []
    for path in base.rglob("*"):
        if not path.is_file() or _is_skipped(path):
            continue
        if path.suffix in TEXT_SUFFIXES:
            files.append(path)
    return sorted(files)


def _terms(query: str) -> list[str]:
    terms = [t.lower() for t in re.findall(r"[\w\u4e00-\u9fff]+", query)]
    return [t for t in terms if t]


def _line_score(line: str, terms: list[str]) -> int:
    lowered = line.lower()
    score = 0
    for term in terms:
        if term in lowered:
            score += 3
    # 查询整体短语命中更有价值。
    joined = " ".join(terms)
    if joined and joined in lowered:
        score += 5
    return score


def _snippet(lines: list[str], index: int, context_lines: int) -> str:
    start = max(0, index - context_lines)
    end = min(len(lines), index + context_lines + 1)
    return "\n".join(
        f"{line_no}: {lines[line_no - 1].rstrip()}"
        for line_no in range(start + 1, end + 1)
    )


def search_project(query: str, path: str = ".", max_results: int = 5) -> str:
    """在项目文本文件中检索相关片段。"""
    query_terms = _terms(query)
    if not query_terms:
        return "查询为空:请提供要检索的关键词。"
    max_results = max(1, min(max_results, 20))

    base = _resolve(path)
    if not base.exists():
        return f"路径不存在: {path}"

    hits: list[SearchHit] = []
    for file_path in _iter_text_files(base):
        try:
            lines = file_path.read_text(encoding="utf-8").splitlines()
        except UnicodeDecodeError:
            continue

        for index, line in enumerate(lines):
            score = _line_score(line, query_terms)
            if score <= 0:
                continue
            rel = file_path.relative_to(ROOT).as_posix()
            hits.append(SearchHit(
                path=rel,
                line=index + 1,
                score=score,
                snippet=_snippet(lines, index, context_lines=1),
            ))

    if not hits:
        return f"未找到相关片段: {query}"

    hits = sorted(hits, key=lambda h: (-h.score, h.path, h.line))[:max_results]
    blocks: list[str] = []
    for i, hit in enumerate(hits, 1):
        blocks.append(
            f"[{i}] {hit.path}:{hit.line} score={hit.score}\n{hit.snippet}"
        )
    return "\n\n".join(blocks)


def _self_test() -> None:
    print("=== retriever.py 自测 ===")
    result = search_project("agent loop", max_results=3)
    assert "README.md" in result or "mini_agent" in result
    assert "score=" in result
    print("[1] search_project 命中 OK")

    missing = search_project("zzzz-not-exists-token", max_results=3)
    assert "未找到相关片段" in missing
    print("[2] 未命中 OK")

    empty = search_project("")
    assert "查询为空" in empty
    print("[3] 空查询 OK")
    print("全部通过\n")


if __name__ == "__main__":
    _self_test()
