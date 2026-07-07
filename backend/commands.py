from __future__ import annotations

import re
from typing import Any, Literal

Axis = Literal["x", "y", "z"]


def _selected_target(scene_state: dict[str, Any]) -> str:
    selected = scene_state.get("selected_node")
    return str(selected) if selected else "model"


def _number(text: str, default: float) -> float:
    match = re.search(r"-?\d+(?:\.\d+)?", text)
    return float(match.group(0)) if match else default


def _axis(text: str) -> Axis:
    lowered = text.lower()
    if re.search(r"(?<![a-z])x(?![a-z])|x\s*[- ]?axis|x\s*轴|绕\s*x", lowered):
        return "x"
    if re.search(r"(?<![a-z])z(?![a-z])|z\s*[- ]?axis|z\s*轴|绕\s*z", lowered):
        return "z"
    return "y"


def _first_animation(metadata: dict[str, Any]) -> str | None:
    animations = metadata.get("animations")
    if isinstance(animations, list) and animations:
        first = animations[0]
        if isinstance(first, dict):
            return str(first.get("name") or first.get("clip") or "") or None
        return str(first)
    return None


def _translate_offset(message: str) -> list[float]:
    amount = _number(message, 0.5)
    lowered = message.lower()
    if any(word in message for word in ("左", "向左")) or "left" in lowered:
        return [-amount, 0, 0]
    if any(word in message for word in ("右", "向右")) or "right" in lowered:
        return [amount, 0, 0]
    if any(word in message for word in ("上", "向上")) or "up" in lowered:
        return [0, amount, 0]
    if any(word in message for word in ("下", "向下")) or "down" in lowered:
        return [0, -amount, 0]
    if any(word in message for word in ("前", "向前")) or "forward" in lowered:
        return [0, 0, amount]
    if any(word in message for word in ("后", "向后", "後")) or "back" in lowered:
        return [0, 0, -amount]
    return [amount, 0, 0]


def parse_3d_commands(
    message: str,
    *,
    metadata: dict[str, Any],
    scene_state: dict[str, Any],
) -> list[dict[str, Any]]:
    text = message.lower()
    target = _selected_target(scene_state)
    commands: list[dict[str, Any]] = []

    if any(word in message for word in ("旋转", "转动", "绕")) or "rotate" in text:
        commands.append({
            "type": "rotate",
            "target": target,
            "axis": _axis(message),
            "value": _number(message, 45),
            "durationMs": 800,
        })

    if any(word in message for word in ("缩放", "放大", "缩小")) or "scale" in text:
        default = 0.8 if "缩小" in message else 1.2
        value = _number(message, default)
        commands.append({
            "type": "scale",
            "target": target,
            "value": value,
            "durationMs": 800,
        })

    if any(word in message for word in ("移动", "平移", "挪动")) or "translate" in text or "move" in text:
        commands.append({
            "type": "translate",
            "target": target,
            "offset": _translate_offset(message),
            "durationMs": 800,
        })

    has_animation_action = (
        any(word in message for word in ("播放", "暂停", "停止")) or
        any(word in text for word in ("play", "pause", "stop"))
    )
    if has_animation_action:
        action = "play"
        if "暂停" in message or "pause" in text:
            action = "pause"
        elif any(word in message for word in ("停止", "停下")) or "stop" in text:
            action = "stop"
        clip = _first_animation(metadata)
        commands.append({
            "type": "animation",
            "action": action,
            **({"clip": clip} if clip else {}),
        })

    if any(word in message for word in ("相机", "视角", "归位", "适配")) or "camera" in text:
        action = "reset" if "归位" in message or "reset" in text else "fit"
        commands.append({"type": "camera", "action": action})

    return commands
