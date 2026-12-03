"""工具的基础设施：数据类、错误约定、参数校验。

一个工具由三部分组成：
    1. 给模型看的说明书（name / description / parameters）
    2. 给程序执行的函数
    3. 出问题时返回的错误（而不是直接崩）

这三样必须由同一处定义，否则说明书和执行逻辑迟早对不上。
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from typing import Any, Callable


class ToolError(Exception):
    """工具的「可预期错误」：参数不对、没找到、上游超时。

    这类错误不抛给程序，而是转成 {"ok": false, ...} 还给模型，
    让模型自己决定是换个参数重试，还是换一个工具。
    真正不可预期的 bug（比如 KeyError）才应该让程序崩掉并报警。
    """


@dataclass
class Tool:
    name: str
    description: str
    parameters: dict  # JSON Schema
    func: Callable[..., Any]

    def spec(self) -> dict:
        """转成 OpenAI / DeepSeek 的 tools 参数格式。"""
        return {
            "type": "function",
            "function": {
                "name": self.name,
                "description": self.description,
                "parameters": self.parameters,
            },
        }


# JSON Schema 类型 → Python 类型
JSON_TYPES: dict[str, tuple[type, ...]] = {
    "string": (str,),
    "integer": (int,),
    "number": (int, float),
    "boolean": (bool,),
    "array": (list,),
    "object": (dict,),
}


def _type_ok(value: Any, expected: str) -> bool:
    """检查类型。注意 bool 是 int 的子类，必须单独排除。"""
    if expected == "integer" and isinstance(value, bool):
        return False
    if expected == "number" and isinstance(value, bool):
        return False
    return isinstance(value, JSON_TYPES[expected])


def validate(schema: dict, args: dict) -> list[str]:
    """按 JSON Schema 校验参数，返回所有错误（不是遇到第一个就返回）。

    一次把所有问题说清楚，模型才能一次改对；
    每次只报一个错，模型要来回好几轮，白花钱。
    """
    errors: list[str] = []
    props = schema.get("properties", {})

    for key in schema.get("required", []):
        if key not in args:
            errors.append(f"缺少必填参数 {key}")

    for key, value in args.items():
        rule = props.get(key)
        if rule is None:
            # 未知参数：宽松放行。模型的输出偶尔会多带字段，
            # 为此拒绝整次调用，代价大于收益。
            continue

        expected = rule.get("type")
        if expected and not _type_ok(value, expected):
            errors.append(f"{key} 应为 {expected}，实际是 {type(value).__name__}")
            continue  # 类型都不对，后面的范围检查没有意义

        if "enum" in rule and value not in rule["enum"]:
            errors.append(f"{key} 只能是 {rule['enum']} 之一，实际是 {value!r}")

        if "minimum" in rule and value < rule["minimum"]:
            errors.append(f"{key} 不能小于 {rule['minimum']}")
        if "maximum" in rule and value > rule["maximum"]:
            errors.append(f"{key} 不能大于 {rule['maximum']}")

        if "minLength" in rule and isinstance(value, str) and len(value) < rule["minLength"]:
            errors.append(f"{key} 长度不能少于 {rule['minLength']}")
        if "maxLength" in rule and isinstance(value, str) and len(value) > rule["maxLength"]:
            errors.append(f"{key} 长度不能超过 {rule['maxLength']}")

    return errors


def parse_arguments(raw: str) -> dict:
    """模型给的 arguments 是一段 JSON 字符串，这里解析。

    模型可能返回空字符串（无参数工具）或 `null`，这两种都当空字典。
    """
    if not raw or raw.strip() in {"", "null"}:
        return {}
    try:
        args = json.loads(raw)
    except json.JSONDecodeError as e:
        raise ToolError(f"参数不是合法 JSON：{e}") from e
    if not isinstance(args, dict):
        raise ToolError(f"参数必须是 JSON 对象，实际是 {type(args).__name__}")
    return args
