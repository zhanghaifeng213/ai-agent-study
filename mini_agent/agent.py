"""第 2 级:最小 agent loop(第 3 级已接入会话内记忆管理)。

把 mini_agent/tools.py 提供的工具接入 OpenAI 风格的 tool calling,实现:
用户问题 -> 模型决策 -> 本地执行工具 -> 结果回填 -> 模型继续,直到完成。
第 3 级新增:
- memory.py:每轮调用模型前压缩上下文,避免 messages 无限增长;
- planner.py:执行前拆步骤并注入 system prompt;
- reflector.py:工具失败后追加反思提示,引导下一轮修正。

跑法(按项目约定使用 uv):
    uv run mini_agent/agent.py "列出项目根目录并读取 README.md 的前 5 行"
    uv run mini_agent/agent.py
    uv run mini_agent/agent.py --dry-run "测试 tool 分发"
    uv run mini_agent/agent.py --reflect "读取不存在的文件并自行修正"
    uv run mini_agent/agent.py --max-context-tokens 800 "..."
"""
from __future__ import annotations

import json
import os
import sys
from typing import Any

from dotenv import load_dotenv
from openai import OpenAI

try:
    from mini_agent.memory import compress_messages, total_tokens
    from mini_agent.planner import make_plan, plan_to_text
    from mini_agent.reflector import build_reflection_prompt, is_tool_failure
    from mini_agent.tools import TOOL_FUNCTIONS, TOOL_SCHEMAS, execute_tool
except ImportError:
    from memory import compress_messages, total_tokens
    from planner import make_plan, plan_to_text
    from reflector import build_reflection_prompt, is_tool_failure
    from tools import TOOL_FUNCTIONS, TOOL_SCHEMAS, execute_tool

BASE_URL = "https://open.bigmodel.cn/api/paas/v4"
MODEL = "glm-4-flash"
SYSTEM_PROMPT = (
    "你是一个执行型助手。你可以使用提供的工具读取、列出或写入项目文件。\n"
    "遇到需要真实文件信息的问题,优先调用工具获取证据,不要臆测。\n"
    "给出最终回复时简要总结关键结果,并说明你使用了哪些工具。"
)
MAX_TURNS = 8
# 单次会话允许的最大上下文 token 预算(近似),超过则触发滑动窗口压缩。
DEFAULT_MAX_CONTEXT_TOKENS = 3000


def make_client() -> OpenAI:
    load_dotenv()
    key = os.environ.get("ZHIPU_API_KEY", "").strip()
    if not key:
        sys.exit("未找到 ZHIPU_API_KEY:请先把 .env.example 复制为 .env 并填入你的 key。")
    return OpenAI(base_url=BASE_URL, api_key=key)


def ensure_messages(user_text: str) -> list[dict[str, Any]]:
    return [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": user_text},
    ]


def run_agent(
    client: OpenAI,
    user_text: str,
    *,
    dry_run: bool = False,
    use_plan: bool = False,
    use_reflect: bool = False,
    max_context_tokens: int = DEFAULT_MAX_CONTEXT_TOKENS,
) -> None:
    """执行一次最小 agent loop。

    --dry-run 仅验证工具分发与消息闭环;--use-plan 开启规划,
    执行前先用一次模型调用拆步骤,把计划注入 system prompt 再跑 loop。
    --use-reflect 开启最小反思:工具失败后追加反思提示,引导模型修正重试。
    """
    system_content = SYSTEM_PROMPT
    if use_plan:
        print("=== 规划阶段:拆解任务 ===")
        steps = make_plan(client, user_text)
        for i, step in enumerate(steps, 1):
            print(f"  {i}. {step}")
        system_content = SYSTEM_PROMPT + plan_to_text(steps)
        print("=== 进入执行阶段 ===")

    messages = [
        {"role": "system", "content": system_content},
        {"role": "user", "content": user_text},
    ]

    for turn in range(1, MAX_TURNS + 1):
        if dry_run:
            print(f"[dry-run] 第 {turn} 轮:跳过模型调用,直接结束。")
            break

        # 第 3 级:调用模型前先压缩上下文,防止 messages 无限增长
        before = total_tokens(messages)
        messages, stats = compress_messages(messages, max_tokens=max_context_tokens)
        if stats["dropped"] > 0:
            print(
                f".. 上下文压缩: {stats['before']} -> {stats['after']} token,"
                f"丢弃 {stats['dropped']} 条旧消息(当前预算 {max_context_tokens})"
            )

        response = client.chat.completions.create(
            model=MODEL,
            messages=messages,
            tools=TOOL_SCHEMAS,
        )
        msg = response.choices[0].message
        # OpenAI SDK 返回的是 Pydantic 对象,转成普通 dict 以便我们 append 进 messages
        msg_dict = msg.model_dump()
        messages.append(msg_dict)

        tool_calls = msg_dict.get("tool_calls")
        if not tool_calls:
            print("=== 最终回复 ===")
            print(msg_dict.get("content") or "(模型未返回文本)")
            return

        failed_tool_results: list[dict[str, Any]] = []
        for call in tool_calls:
            name = call["function"]["name"]
            raw_args = call["function"].get("arguments") or "{}"
            try:
                args = json.loads(raw_args)
            except json.JSONDecodeError as e:
                args = {"_raw_arguments": raw_args}
                result = f"工具 {name} 参数解析出错: {e}"
            else:
                result = execute_tool(name, args)
            print(f">> 第 {turn} 轮工具调用: {name}({args})")
            print(f"<< 工具结果: {result}")
            messages.append({
                "role": "tool",
                "tool_call_id": call["id"],
                "content": result,
            })
            if use_reflect and is_tool_failure(result):
                failed_tool_results.append({
                    "name": name,
                    "arguments": args,
                    "result": result,
                })

        if failed_tool_results:
            reflection_prompt = build_reflection_prompt(failed_tool_results)
            print(".. 反思提示:检测到工具失败,已要求模型下一轮先分析原因再修正。")
            messages.append({"role": "user", "content": reflection_prompt})

    if dry_run:
        print("\n=== dry-run 验证结果 ===")
        print(f"可用工具: {list(TOOL_FUNCTIONS.keys())}")
        print(f"工具 schema 数量: {len(TOOL_SCHEMAS)}")
        sample = execute_tool("list_dir", {"path": "."})
        print(f"工具执行样本(list_dir .):\n{sample}")


def main() -> None:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")

    args = sys.argv[1:]
    dry_run = False
    use_plan = False
    use_reflect = False
    max_context_tokens = DEFAULT_MAX_CONTEXT_TOKENS

    # 简单解析:--dry-run / --plan / --reflect / --max-context-tokens N
    parsed: list[str] = []
    i = 0
    while i < len(args):
        a = args[i]
        if a == "--dry-run":
            dry_run = True
        elif a == "--plan":
            use_plan = True
        elif a == "--reflect":
            use_reflect = True
        elif a == "--max-context-tokens":
            i += 1
            max_context_tokens = int(args[i])
        elif a.startswith("--max-context-tokens="):
            max_context_tokens = int(a.split("=", 1)[1])
        else:
            parsed.append(a)
        i += 1

    user_text = (
        parsed[0]
        if parsed
        else "请先列出项目根目录,再读取 README.md 的前 5 行,最后总结你看到了什么。"
    )

    if dry_run:
        run_agent(client=None, user_text=user_text, dry_run=True, use_reflect=use_reflect)
        return

    client = make_client()
    run_agent(
        client,
        user_text,
        use_plan=use_plan,
        use_reflect=use_reflect,
        max_context_tokens=max_context_tokens,
    )


if __name__ == "__main__":
    main()
