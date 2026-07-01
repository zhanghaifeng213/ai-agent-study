"""第 3 级:最小反思 / 失败重试提示。

裸 agent loop 的一个常见问题:工具调用失败后,模型虽然能看到错误文本,
但不一定会主动停下来分析原因,容易用同样参数重复失败。

这里不引入复杂状态机,只做最小可跑的反思层:
1) 识别工具结果中的失败信号;
2) 在下一轮模型调用前追加一条 user 提示,要求模型先分析失败原因,
   再调整参数、换工具或明确说明无法继续。
"""
from __future__ import annotations

from typing import Any

FAILURE_MARKERS = (
    "执行出错",
    "未知工具",
    "文件不存在",
    "目录不存在",
    "拒绝访问",
    "参数解析出错",
)


def is_tool_failure(result: str) -> bool:
    """根据工具返回文本判断是否是失败结果。"""
    return any(marker in result for marker in FAILURE_MARKERS)


def build_reflection_prompt(failures: list[dict[str, Any]]) -> str:
    """把本轮失败工具调用整理成给模型的反思提示。"""
    lines = [
        "上一步有工具调用失败。继续前请先做一次简短反思:",
        "1. 判断失败原因是路径/参数错误、权限边界、文件不存在,还是工具能力不足。",
        "2. 若可以修正,下一步请调整参数或先调用 list_dir/read_file 获取证据。",
        "3. 不要用完全相同的参数重复失败调用;若无法继续,请说明限制并给出已知信息。",
        "",
        "失败详情:",
    ]
    for i, failure in enumerate(failures, 1):
        lines.append(f"{i}. 工具: {failure['name']}")
        lines.append(f"   参数: {failure['arguments']}")
        lines.append(f"   结果: {failure['result']}")
    return "\n".join(lines)


def _self_test() -> None:
    print("=== reflector.py 自测 ===")
    assert is_tool_failure("文件不存在: missing.txt")
    assert is_tool_failure("工具 read_file 执行出错: 拒绝访问")
    assert not is_tool_failure("README.md\nmini_agent/")
    print("[1] is_tool_failure OK")

    prompt = build_reflection_prompt([
        {"name": "read_file", "arguments": {"path": "missing.txt"}, "result": "文件不存在: missing.txt"}
    ])
    assert "工具: read_file" in prompt
    assert "不要用完全相同的参数重复失败调用" in prompt
    print("[2] build_reflection_prompt OK")
    print("全部通过\n")


if __name__ == "__main__":
    _self_test()
