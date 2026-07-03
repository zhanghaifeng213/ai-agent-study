"""第 1 课:最基础的 LLM 对话。

目标:跑通 chat.completions,看清 messages 的三种角色(system / user / assistant)。
这是所有 agent 的地基 —— agent loop 里反复做的就是"把 messages 发给模型、再把模型回的内容追加回 messages"。

跑法:
    uv run lessons/lesson01_hello_chat.py
    uv run lessons/lesson01_hello_chat.py "用一句话说说你都能做什么"
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from mini_agent.config import load_llm_config, make_client


def main() -> None:
    config = load_llm_config()
    client = make_client(config)

    # messages 是整个对话的上下文,按角色累积:
    #   system    设定模型身份/行为(整段对话固定)
    #   user      你说的话
    #   assistant 模型之前的回复(多轮对话时需要带上)
    user_text = sys.argv[1] if len(sys.argv) > 1 else "用一句话解释什么是 function calling(工具调用)。"
    messages = [
        {"role": "system", "content": "你是一个简洁友好的学习助手,回答控制在两句话以内。"},
        {"role": "user", "content": user_text},
    ]

    print("=== 发送给模型的 messages ===")
    for m in messages:
        print(f"[{m['role']}] {m['content']}")

    # 最核心的一行:把 messages 发给模型,拿回补全结果
    response = client.chat.completions.create(
        model=config.model,
        messages=messages,
    )

    print("\n=== 模型回复 ===")
    reply = response.choices[0].message.content
    print(reply)

    # 看一眼底层消耗,建立"每次调用都有成本"的直觉
    print("\n=== 元信息 ===")
    print(f"model: {response.model}")
    if response.usage:
        u = response.usage
        print(f"tokens: prompt={u.prompt_tokens} completion={u.completion_tokens} total={u.total_tokens}")


if __name__ == "__main__":
    main()
