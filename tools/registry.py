"""工具注册表：登记所有工具，并按名字分发调用。

模型只会告诉你「要调用 get_weather，参数是这段 JSON」，
真正找函数、校验参数、兜住异常，都在这里完成。
"""

from __future__ import annotations

import json
import logging
import traceback
from typing import Any

from .base import Tool, ToolError, parse_arguments, validate

logger = logging.getLogger(__name__)

TOOLS: dict[str, Tool] = {}


def tool(name: str, description: str, parameters: dict):
    """把函数登记成工具。

    用法：
        @tool(
            name="get_weather",
            description="查询城市天气。用户问天气时使用。",
            parameters={...},
        )
        def get_weather(city: str) -> dict:
            ...
    """

    def decorator(func):
        if name in TOOLS:
            raise ValueError(f"工具名重复：{name}")
        TOOLS[name] = Tool(name=name, description=description, parameters=parameters, func=func)
        logger.debug("注册工具 %s", name)
        return func

    return decorator


def schemas() -> list[dict]:
    """给模型看的工具清单。"""
    return [t.spec() for t in TOOLS.values()]


def _ok(data: Any) -> dict:
    return {"ok": True, "data": data}


def _fail(error: str, hint: str | None = None) -> dict:
    result = {"ok": False, "error": error}
    if hint:
        result["hint"] = hint
    return result


def dispatch(name: str, arguments: str) -> dict:
    """按名字执行工具，永远返回 dict，永远不抛异常。

    返回值会原样变成 role=tool 的消息发给模型，所以它既要机器能读，
    也要模型能读懂——错误信息里要写「怎么改」，而不只是「哪里错」。
    """
    entry = TOOLS.get(name)
    if entry is None:
        return _fail(
            f"没有名为 {name} 的工具",
            hint=f"可用工具：{', '.join(TOOLS)}",
        )

    try:
        args = parse_arguments(arguments)
        errors = validate(entry.parameters, args)
        if errors:
            return _fail("参数校验失败：" + "；".join(errors))
        return _ok(entry.func(**args))
    except ToolError as e:
        return _fail(str(e))
    except Exception as e:  # noqa: BLE001 —— 工具的 bug 不能拖垮整个 Agent
        logger.error("工具 %s 内部错误\n%s", name, traceback.format_exc())
        return _fail(f"工具内部错误：{type(e).__name__}: {e}")


def to_message(result: dict) -> str:
    """把结果序列化成 tool 消息的 content。中文不转义，省 token 也更好读。"""
    return json.dumps(result, ensure_ascii=False)
