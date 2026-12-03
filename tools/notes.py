"""备忘工具：演示幂等写入。

前面五个工具都是只读，天然幂等——调一百次结果都一样。
写操作不一样：网络超时后模型重试一次，可能就写了两条。

幂等的标准做法不是「判断内容像不像」，而是由调用方给一个 request_id：
同一个 request_id 无论调用多少次，都只落一条数据。
"""

from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path

from .base import ToolError
from .registry import tool

NOTES_PATH = Path(__file__).resolve().parent.parent / "data" / "notes.jsonl"


def _load() -> list[dict]:
    """读出已有的全部记录。文件不存在表示还没写过。"""
    if not NOTES_PATH.exists():
        return []
    try:
        with open(NOTES_PATH, "r", encoding="utf-8") as f:
            return [json.loads(line) for line in f if line.strip()]
    except (OSError, json.JSONDecodeError) as e:
        raise ToolError(f"备忘文件读取失败：{e}") from e


@tool(
    name="append_note",
    description=(
        "追加一条备忘。同一 request_id 只会写入一次，重复调用返回第一次的结果。"
        "用户要求记下某件事时使用。"
    ),
    parameters={
        "type": "object",
        "properties": {
            "text": {
                "type": "string",
                "description": "要记录的内容，不超过 500 字",
                "maxLength": 500,
            },
            "request_id": {
                "type": "string",
                "description": "本次写入的唯一标识，由调用方生成，例如 order-20261201-001",
                "minLength": 1,
                "maxLength": 64,
            },
        },
        "required": ["text", "request_id"],
    },
)
def append_note(text: str, request_id: str) -> dict:
    records = _load()

    # 幂等检查：这个 request_id 来过就直接返回上次那条，
    # 不再写第二遍。注意查的是 request_id，不是 text——
    # 用户完全可能真的想把同一句话记两次。
    for record in records:
        if record["request_id"] == request_id:
            return {
                "duplicated": True,
                "message": "该 request_id 已经处理过，未重复写入",
                "record": record,
            }

    record = {
        "request_id": request_id,
        "text": text,
        "created_at": datetime.now().astimezone().isoformat(timespec="seconds"),
    }
    try:
        with open(NOTES_PATH, "a", encoding="utf-8") as f:
            f.write(json.dumps(record, ensure_ascii=False) + "\n")
    except OSError as e:
        raise ToolError(f"备忘写入失败：{e}") from e

    return {"duplicated": False, "record": record}
