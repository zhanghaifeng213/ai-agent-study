"""第 3 级:会话内记忆 / 上下文管理。

解决裸 loop 的一个问题:messages 无脑追加,多轮工具调用后上下文会越来越大,
最终撞上模型的最大上下文窗口。这里做最小可跑的版本 ——
近似 token 预估 + 滑动窗口压缩,保证:
  1) 系统提示不被丢;
  2) assistant(tool_calls) 与它触发的 tool 结果成对保留(否则 API 报"悬空 tool_call");
  3) 超过预算时从最旧的非系统消息开始丢弃;
  4) 压缩后若丢失了对话的 user 起点,补一条占位 user,
     既满足 API 对"system 之后应有 user 起始"的结构要求,
     也告知模型有历史被省略(主流 agent 框架的常见做法)。

不做的事(留给后续):跨会话持久化、基于 LLM 的摘要压缩。
"""
from __future__ import annotations

from typing import Any

# 粗略 token 估算系数:混合中英文内容,约 1 token ≈ 3 个字符。
# 不引入额外依赖(tiktoken 等),只用于触发阈值判断,不做精确计费。
_CHARS_PER_TOKEN = 3

# 压缩后补的占位 user,告知模型较早的历史已被省略
_PRUNED_NOTICE = (
    "（注:为节省上下文,部分较早的对话历史已被省略,"
    "请基于当前可见信息继续完成任务。）"
)


def estimate_tokens(text: str) -> int:
    """单段文本的近似 token 数。"""
    if not text:
        return 0
    return max(1, len(text) // _CHARS_PER_TOKEN)


def message_tokens(msg: dict[str, Any]) -> int:
    """单条 message 的近似 token 数(只算内容,忽略 role 等固定开销)。"""
    content = msg.get("content")
    total = 0
    if isinstance(content, list):
        for part in content:
            if isinstance(part, dict):
                total += estimate_tokens(str(part.get("text", "")))
    elif content:
        total += estimate_tokens(str(content))
    # function_call / tool_calls 里的 arguments 也占 token
    for key in ("tool_calls", "function_call"):
        calls = msg.get(key)
        if calls:
            total += estimate_tokens(str(calls))
    return total


def total_tokens(messages: list[dict[str, Any]]) -> int:
    return sum(message_tokens(m) for m in messages)


def _is_assistant_with_tool_calls(msg: dict[str, Any]) -> bool:
    return msg.get("role") == "assistant" and bool(msg.get("tool_calls"))


def _is_tool_result(msg: dict[str, Any]) -> bool:
    return msg.get("role") == "tool"


def _split_units(msgs: list[dict[str, Any]]) -> list[list[dict[str, Any]]]:
    """把消息序列切成原子单元:普通消息各成一个单元;
    assistant(tool_calls) + 紧随其后的所有 tool 结果合成一个单元,
    保证工具交互不会被压缩时拆散。"""
    units: list[list[dict[str, Any]]] = []
    i = 0
    while i < len(msgs):
        if _is_assistant_with_tool_calls(msgs[i]):
            unit = [msgs[i]]
            i += 1
            while i < len(msgs) and _is_tool_result(msgs[i]):
                unit.append(msgs[i])
                i += 1
            units.append(unit)
        else:
            units.append([msgs[i]])
            i += 1
    return units


def compress_messages(
    messages: list[dict[str, Any]],
    *,
    max_tokens: int,
    keep_recent: int = 4,
) -> tuple[list[dict[str, Any]], dict[str, int]]:
    """超阈值时压缩上下文。

    保留:开头的 system 消息全部 + 尾部最近 keep_recent 个原子单元。
    若丢弃了原始 user 起点,补一条占位 user,保证对话结构合法。
    返回 (压缩后的 messages, 统计信息)。未超阈值时原样返回。
    """
    before_tokens = total_tokens(messages)
    if before_tokens <= max_tokens:
        return messages, {"before": before_tokens, "after": before_tokens, "dropped": 0}

    # 1) 分离开头连续的 system 消息(始终保留)
    system_part: list[dict[str, Any]] = []
    rest = list(messages)
    while rest and rest[0].get("role") == "system":
        system_part.append(rest.pop(0))

    if not rest:
        return messages, {"before": before_tokens, "after": before_tokens, "dropped": 0}

    # 2) 按原子单元从尾部向前收集,直到达到 keep_recent 或 token 预算
    units = _split_units(rest)
    kept: list[list[dict[str, Any]]] = []
    budget_left = max_tokens - total_tokens(system_part)
    for unit in reversed(units):
        if len(kept) >= keep_recent:
            break
        unit_tokens = total_tokens(unit)
        if unit_tokens > budget_left and kept:
            break  # 预算不够,停止再往回收
        kept.insert(0, unit)
        budget_left -= unit_tokens

    compressed = system_part + [m for unit in kept for m in unit]
    dropped = len(messages) - len(compressed)
    if dropped <= 0:
        return messages, {"before": before_tokens, "after": before_tokens, "dropped": 0}

    # 3) 发生压缩时,若 system 之后第一条不是 user,补占位 user。
    #    原因:OpenAI 兼容端点要求 system 之后应有合理起始(通常 user),
    #    且直接以 assistant(tool_calls) 开头会让模型丢失任务语境。
    after_system = compressed[len(system_part):]
    if not after_system or after_system[0].get("role") != "user":
        placeholder = {"role": "user", "content": _PRUNED_NOTICE}
        compressed = system_part + [placeholder] + after_system

    return compressed, {
        "before": before_tokens,
        "after": total_tokens(compressed),
        "dropped": dropped,
    }


def self_test() -> None:
    """不依赖网络的逻辑自测:确认压缩保留 system 与最近的工具交互单元,
    并在丢失 user 起点时补占位 user。"""
    print("=== memory.py 自测 ===")

    # 基本校验:token 估算
    assert estimate_tokens("") == 0
    assert estimate_tokens("abc") == 1
    assert estimate_tokens("abcdef") == 2
    print("[1] estimate_tokens OK")

    long_text = "x" * 300  # 100 token
    msgs = [
        {"role": "system", "content": "你是助手"},
        {"role": "user", "content": long_text},          # 旧,应被丢
        {"role": "assistant", "content": long_text},     # 旧,应被丢
        {"role": "user", "content": long_text},          # 旧,应被丢
        {
            "role": "assistant",
            "content": None,
            "tool_calls": [
                {"id": "call_1", "type": "function",
                 "function": {"name": "read_file", "arguments": '{"path": "a"}'}}
            ],
        },
        {"role": "tool", "tool_call_id": "call_1", "content": long_text},
        {"role": "assistant", "content": "完成"},
    ]

    max_tokens = total_tokens(msgs) // 3
    compressed, stats = compress_messages(msgs, max_tokens=max_tokens, keep_recent=4)

    assert stats["dropped"] > 0, "应当触发压缩"
    assert stats["after"] <= stats["before"], "压缩后 token 不应增大"
    print(f"[2] 压缩触发: before={stats['before']} after={stats['after']} dropped={stats['dropped']}")

    # system 必须保留在最前
    assert compressed[0]["role"] == "system"
    assert compressed[0]["content"] == "你是助手"
    print("[3] system 保留 OK")

    # system 之后第一条必须是 user(此处为补的占位 user,因为原始 user 已被丢)
    assert compressed[1]["role"] == "user", "压缩后应保证 system 之后以 user 起始"
    print("[4] user 起始结构 OK")

    # 不能有悬空 tool_call / 孤立 tool 结果
    seen_call_ids: set[str] = set()
    for m in compressed:
        if m.get("role") == "tool":
            assert m["tool_call_id"] in seen_call_ids, f"孤立的 tool 结果: {m['tool_call_id']}"
        if m.get("tool_calls"):
            for c in m["tool_calls"]:
                seen_call_ids.add(c["id"])
    for m in compressed:
        if m.get("tool_calls"):
            for c in m["tool_calls"]:
                assert any(
                    t.get("role") == "tool" and t.get("tool_call_id") == c["id"]
                    for t in compressed
                ), f"悬空 tool_call: {c['id']}"
    print("[5] 工具交互单元完整 OK")

    # 未超阈值时原样返回(同一对象)
    same, s2 = compress_messages(msgs, max_tokens=total_tokens(msgs) + 100)
    assert same is msgs
    assert s2["dropped"] == 0
    print("[6] 未超阈值时原样返回 OK")

    print("全部通过\n")


if __name__ == "__main__":
    self_test()
