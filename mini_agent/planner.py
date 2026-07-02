"""第 3 级:规划(plan -> execute -> verify)。

解决裸 loop 的一个问题:agent 收到任务后边想边调工具,没有全局视角,
复杂任务下容易步骤散乱、重复探查、漏步骤、兜圈子。

这里的做法最小可跑:执行前先用一次 LLM 调用把任务拆成有序步骤清单,
执行时把清单注入上下文,让 agent 对照着走。不做复杂状态机 ——
规划就是"多一次模型调用 + 计划注入",loop 内核不变。

设计取舍:为什么用 JSON object(response_format)而不是 tool calling?
因为规划不是"执行某个工具",而是"产出一份思考结果",JSON object 模式
更贴合这种"要模型吐结构化内容但不触发动作"的场景,也比靠 tool calling
兜一圈更直接。
"""
from __future__ import annotations

import json

from openai import OpenAI

MODEL = "glm-4-flash"

PLANNING_PROMPT = """你是一个任务规划器。给定用户任务和可用工具列表,把它拆成有序的执行步骤。

可用工具:
- list_dir(path): 列出项目内某目录
- read_file(path): 读取项目内某文件
- write_file(path, content): 写入项目内某文件
- search_project(query, path, max_results): 检索项目内文本片段,返回路径、行号和上下文

要求:
1. 步骤必须是有序的,每步都能映射到一次工具调用或一次思考/总结。
2. 步骤要具体、可执行,不要泛泛而谈。
3. 不要编造工具外的动作。

只输出 JSON,格式严格如下:
{"steps": ["步骤1", "步骤2", "步骤3"]}
"""


def make_plan(client: OpenAI, task: str) -> list[str]:
    """让模型把任务拆成有序步骤清单。返回字符串列表。"""
    resp = client.chat.completions.create(
        model=MODEL,
        messages=[
            {"role": "system", "content": PLANNING_PROMPT},
            {"role": "user", "content": f"任务:{task}"},
        ],
        response_format={"type": "json_object"},
    )
    raw = resp.choices[0].message.content or "{}"
    data = json.loads(raw)
    steps = data.get("steps", [])
    if not isinstance(steps, list) or not steps:
        return [f"(规划失败,退化为单步执行原任务): {task}"]
    return [str(s) for s in steps]


def plan_to_text(steps: list[str]) -> str:
    """把步骤清单格式化成可注入 system prompt 的文本。"""
    lines = ["\n\n# 执行计划(请严格按顺序执行,每完成一步再进行下一步)"]
    for i, s in enumerate(steps, 1):
        lines.append(f"{i}. {s}")
    lines.append("执行时对照这份计划,不要跳步也不要重复已完成的步骤。")
    return "\n".join(lines)


def _self_test() -> None:
    print("=== planner.py 自测 ===")
    text = plan_to_text(["列出目录", "读 README", "总结"])
    assert "执行计划" in text and "1. 列出目录" in text and "3. 总结" in text
    print("[1] plan_to_text OK")
    empty = plan_to_text([])
    assert "执行计划" in empty
    print("[2] 空步骤格式化 OK")
    print("全部通过\n")


if __name__ == "__main__":
    _self_test()
