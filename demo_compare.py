"""对比两种循环：tool_calls 版 vs ReAct 文本版。

同一个问题各跑一遍，记录模型轮数、工具调用数、token、耗时。
答案质量只能人工看，这里只比「跑这一趟花了多少代价」。
"""

from __future__ import annotations

import time

from llm import ChatClient
from loop import run_agent
from react.loop import run_react

QUESTIONS = [
    "北京今天天气怎么样？",
    "重疾险和医疗险的等待期分别是多久？",
    "订单里金额最大的那笔，客户买的是什么产品？这个产品的等待期是多久？",
]


def run_tool_calls(question: str) -> dict:
    client = ChatClient()
    trace: list[dict] = []
    start = time.perf_counter()
    answer = run_agent(question, client=client, verbose=False, trace=trace)
    return {
        "mode": "tool_calls",
        "model_calls": client.usage.calls,
        "tool_calls": len(trace),
        "prompt_tokens": client.usage.prompt_tokens,
        "completion_tokens": client.usage.completion_tokens,
        "seconds": time.perf_counter() - start,
        "ok": bool(answer) and "未完成" not in answer,
        "answer": answer,
    }


def run_text_react(question: str) -> dict:
    client = ChatClient()
    start = time.perf_counter()
    result = run_react(question, client=client, verbose=False)
    return {
        "mode": "react",
        "model_calls": client.usage.calls,
        "tool_calls": result.step_count,
        "prompt_tokens": client.usage.prompt_tokens,
        "completion_tokens": client.usage.completion_tokens,
        "seconds": time.perf_counter() - start,
        "ok": result.answer is not None,
        "answer": result.answer or f"（未完成：{result.reason}）",
    }


def print_table(rows: list[dict]) -> None:
    header = f"{'模式':<12}{'模型轮数':>8}{'工具调用':>8}{'输入token':>10}{'输出token':>10}{'耗时(s)':>9}{'成功':>6}"
    print(header)
    print("-" * len(header))
    for row in rows:
        print(
            f"{row['mode']:<12}{row['model_calls']:>8}{row['tool_calls']:>8}"
            f"{row['prompt_tokens']:>10}{row['completion_tokens']:>10}"
            f"{row['seconds']:>9.2f}{'是' if row['ok'] else '否':>6}"
        )


def main() -> None:
    for question in QUESTIONS:
        print(f"\n问题：{question}")
        rows = [run_tool_calls(question), run_text_react(question)]
        print_table(rows)
        for row in rows:
            preview = row["answer"].replace("\n", " ")[:60]
            print(f"  {row['mode']}: {preview}…")


if __name__ == "__main__":
    main()
