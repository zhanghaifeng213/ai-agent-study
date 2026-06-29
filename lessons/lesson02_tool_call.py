"""第 2 课:单步 tool calling 闭环。

目标:完整跑一遍"模型决定调用工具 -> 本地执行工具 -> 结果回填 -> 模型用自然语言收尾"。
这是 agent 的最小闭环单元。第 2 级的 agent loop 本质上就是把这一套包进一个 while 循环。

跑法:
    uv run lessons/lesson02_tool_call.py
"""
import json
import os
import sys

from dotenv import load_dotenv
from openai import OpenAI

BASE_URL = "https://open.bigmodel.cn/api/paas/v4"
MODEL = "glm-4-flash"


# 工具的"使用说明书",用 JSON Schema 描述。模型只看 description 和 parameters 来决定怎么用。
tools = [
    {
        "type": "function",
        "function": {
            "name": "get_weather",
            "description": "查询某个城市的当前天气。当用户问天气时调用。",
            "parameters": {
                "type": "object",
                "properties": {
                    "city": {"type": "string", "description": "城市名,例如 北京"},
                },
                "required": ["city"],
            },
        },
    }
]


def get_weather(city: str) -> str:
    # 这是"假"实现:真实场景应调用天气 API。这里先硬编码,目的是把闭环跑通。
    return f"{city} 今天晴,气温 26 度,东南风 2 级。"


def run_tool(name: str, arguments: dict) -> str:
    # 把模型给出的工具名映射到本地函数。在第 2 级的 agent 里这里会是一张表。
    if name == "get_weather":
        return get_weather(**arguments)
    return f"未知工具: {name}"


def make_client() -> OpenAI:
    load_dotenv()
    key = os.environ.get("ZHIPU_API_KEY", "").strip()
    if not key:
        sys.exit("未找到 ZHIPU_API_KEY:请先把 .env.example 复制为 .env 并填入你的 key。")
    return OpenAI(base_url=BASE_URL, api_key=key)


def main() -> None:
    client = make_client()

    messages = [
        {"role": "system", "content": "你是天气助手。需要天气信息时请调用 get_weather 工具,拿到结果后用自然语言回答用户。"},
        {"role": "user", "content": "北京今天天气怎么样?"},
    ]

    # 第 1 步:带上工具定义发请求,让模型决定"要不要调用工具、调用哪个、参数是什么"
    response = client.chat.completions.create(model=MODEL, messages=messages, tools=tools)
    msg = response.choices[0].message
    messages.append(msg)  # 把 assistant 这条(可能含 tool_calls)追加进上下文

    if not msg.tool_calls:
        print("模型没有调用工具,直接回复:")
        print(msg.content)
        return

    # 第 2 步:逐个执行模型要求调用的工具(模型可能一次要求调多个)
    for call in msg.tool_calls:
        name = call.function.name
        args = json.loads(call.function.arguments or "{}")
        print(f"\n>> 模型调用工具: {name}({args})")
        result = run_tool(name, args)
        print(f"<< 工具返回: {result}")
        # 关键:用 role=tool 把结果回填,并带上对应的 tool_call_id,让模型知道这是哪次调用的结果
        messages.append({
            "role": "tool",
            "tool_call_id": call.id,
            "content": result,
        })

    # 第 3 步:把工具结果交还给模型,让它用自然语言收尾
    final = client.chat.completions.create(model=MODEL, messages=messages, tools=tools)
    print("\n=== 模型最终回复 ===")
    print(final.choices[0].message.content)


if __name__ == "__main__":
    main()
