"""LLM 调用封装。

和 chat-cli 的区别只有一处：这里的回答可能不是文字，而是一串「工具调用请求」。
"""

from __future__ import annotations

import logging
import random
import time
from dataclasses import dataclass

from openai import APIConnectionError, APIStatusError, APITimeoutError, OpenAI

import config

logger = logging.getLogger(__name__)

RETRYABLE_STATUS = {408, 429, 500, 502, 503, 504}


@dataclass
class Usage:
    """一次运行累计的调用次数和 token。"""

    calls: int = 0
    prompt_tokens: int = 0
    completion_tokens: int = 0

    @property
    def total_tokens(self) -> int:
        return self.prompt_tokens + self.completion_tokens

    def add(self, usage) -> None:
        self.calls += 1
        if usage is None:
            return
        self.prompt_tokens += getattr(usage, "prompt_tokens", 0) or 0
        self.completion_tokens += getattr(usage, "completion_tokens", 0) or 0


class ChatClient:
    def __init__(self, model: str | None = None) -> None:
        self.model = model or config.get_model()
        self.client = OpenAI(
            api_key=config.get_api_key(),
            base_url=config.get_base_url(),
            timeout=60,
        )
        self.usage = Usage()

    def _extra_body(self) -> dict:
        if config.thinking_enabled():
            return {}
        return {"thinking": {"type": "disabled"}}

    def chat_with_tools(self, messages: list[dict], tools: list[dict] | None = None) -> dict:
        """发一轮请求，返回统一结构：

        {
            "content":   模型的文字（没有就是空字符串）,
            "tool_calls": [{"id": ..., "name": ..., "arguments": "..."}],
            "message":   原始 assistant 消息，需原样追加回 messages,
        }

        finish_reason 是 "tool_calls" 时，content 通常为空。
        """
        start = time.perf_counter()
        resp = self._request(messages, tools)
        msg = resp.choices[0].message

        tool_calls = [
            {
                "id": call.id,
                "name": call.function.name,
                "arguments": call.function.arguments,
            }
            for call in (msg.tool_calls or [])
        ]

        usage = resp.usage
        self.usage.add(usage)
        logger.info(
            "model=%s in=%s out=%s %dms tool_calls=%d",
            self.model,
            getattr(usage, "prompt_tokens", "?"),
            getattr(usage, "completion_tokens", "?"),
            (time.perf_counter() - start) * 1000,
            len(tool_calls),
        )

        return {"content": msg.content or "", "tool_calls": tool_calls, "message": msg}

    def _request(self, messages: list[dict], tools: list[dict] | None):
        """带指数退避的重试。只重试「值得重试」的错误。"""
        attempts = 4
        last_error: Exception | None = None

        for attempt in range(attempts):
            try:
                kwargs = {
                    "model": self.model,
                    "messages": messages,
                    "extra_body": self._extra_body(),
                }
                if tools:
                    kwargs["tools"] = tools
                return self.client.chat.completions.create(**kwargs)
            except APIStatusError as e:
                last_error = e
                if e.status_code not in RETRYABLE_STATUS or attempt == attempts - 1:
                    raise
                logger.warning("HTTP %s，第 %d 次重试", e.status_code, attempt + 1)
            except (APIConnectionError, APITimeoutError) as e:
                last_error = e
                if attempt == attempts - 1:
                    raise
                logger.warning("连接/超时错误，第 %d 次重试：%s", attempt + 1, e)
            time.sleep(2**attempt + random.uniform(0, 0.5))

        raise RuntimeError(f"重试结束仍未成功：{last_error}")


def assistant_message(reply: dict) -> dict:
    """把模型回复转成可以追加回 messages 的 assistant 消息。

    有 tool_calls 时必须原样带回去，否则下一轮模型不知道
    别人替它调了工具，会重复发起同样的调用。
    """
    message = {"role": "assistant", "content": reply["content"] or None}
    if reply["tool_calls"]:
        message["tool_calls"] = [
            {
                "id": call["id"],
                "type": "function",
                "function": {"name": call["name"], "arguments": call["arguments"]},
            }
            for call in reply["tool_calls"]
        ]
    return message
