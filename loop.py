"""最小的 Agent 循环。

四步反复执行，直到模型不再要求调用工具：

    模型回答 → 有 tool_calls 就执行 → 结果塞回 messages → 再问模型

W17 会在此基础上加最大步数、反思、状态流转。W16 先把它跑通。
"""

from __future__ import annotations

import json
import logging

from llm import ChatClient, assistant_message
from tools.registry import dispatch, schemas, to_message

logger = logging.getLogger(__name__)

MAX_STEPS = 8

SYSTEM_PROMPT = """你是一个可以使用工具的助手。

规则：
1. 需要外部信息时调用工具，不要凭记忆编造。
2. 工具返回 {"ok": false} 时，先看 error 和 hint，修正参数后重试一次；
   仍然失败就如实告诉用户，不要假装成功。
3. 一次可以调用多个工具。拿到结果后再组织最终回答。
4. 回答里说明信息来自哪个工具。"""


def run_agent(
    question: str,
    client: ChatClient | None = None,
    verbose: bool = True,
    trace: list | None = None,
) -> str:
    """trace 传入列表时，会把每次工具调用追加进去，用于统计和对比。"""
    client = client or ChatClient()
    messages: list[dict] = [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": question},
    ]

    for step in range(1, MAX_STEPS + 1):
        reply = client.chat_with_tools(messages, schemas())
        messages.append(assistant_message(reply))

        if not reply["tool_calls"]:
            return reply["content"]

        if verbose:
            print(f"\n[第 {step} 步] 模型请求调用 {len(reply['tool_calls'])} 个工具")

        for call in reply["tool_calls"]:
            if verbose:
                print(f"  → {call['name']}({call['arguments']})")

            result = dispatch(call["name"], call["arguments"])
            if trace is not None:
                trace.append(
                    {"name": call["name"], "arguments": call["arguments"], "ok": result["ok"]}
                )

            if verbose:
                preview = json.dumps(result, ensure_ascii=False)
                print(f"  ← {'成功' if result['ok'] else '失败'}：{_short(preview)}")

            messages.append(
                {
                    "role": "tool",
                    "tool_call_id": call["id"],
                    "content": to_message(result),
                }
            )

    return "（已达到最大步数，模型仍在请求调用工具，已中止）"


def _short(text: str, limit: int = 160) -> str:
    return text if len(text) <= limit else text[:limit] + "…"
