"""手写 ReAct 循环。

和 W16 的 tool_calls 版相比，这里没有协议保证：
模型输出是自由文本，解析可能失败，动作可能重复，步数可能失控。
所以循环里多了三样东西：解析失败计数、重复动作检测、反思提示。
"""

from __future__ import annotations

import logging

from llm import ChatClient
from tools.registry import dispatch, to_message

from .parser import parse_step
from .prompt import FORMAT_PROMPT, REFLECT_PROMPT, REPEAT_PROMPT, system_message
from .state import ParseError, Phase, RunResult, Step

logger = logging.getLogger(__name__)

MAX_PARSE_FAILURES = 2   # 连续解析失败几次就放弃
MAX_REPEATS = 3          # 同一个动作出现几次就放弃
OBSERVATION_PREVIEW = 200


def run_react(
    question: str,
    client: ChatClient | None = None,
    max_steps: int = 8,
    verbose: bool = True,
) -> RunResult:
    client = client or ChatClient()
    messages: list[dict] = [
        {"role": "system", "content": system_message()},
        {"role": "user", "content": question},
    ]

    steps: list[Step] = []
    seen: dict[tuple[str, str], int] = {}
    parse_failures = 0

    for index in range(1, max_steps + 1):
        raw = client.chat_with_tools(messages, None)["content"]

        try:
            parsed = parse_step(raw)
            parse_failures = 0
        except ParseError as e:
            parse_failures += 1
            if verbose:
                print(f"[{index}] 解析失败：{e}")
            messages.append({"role": "assistant", "content": raw})
            messages.append(
                {"role": "user", "content": FORMAT_PROMPT.format(error=e)}
            )
            if parse_failures >= MAX_PARSE_FAILURES:
                return RunResult(
                    answer=None,
                    steps=steps,
                    phase=Phase.ABORTED,
                    reason=f"连续 {MAX_PARSE_FAILURES} 次解析失败，模型没有遵守格式",
                )
            continue

        if parsed.is_final:
            if verbose:
                # 只报长度，正文由调用方打印一次，避免重复输出
                print(f"[{index}] 输出 Final Answer（{len(parsed.final_answer)} 字）")
            return RunResult(
                answer=parsed.final_answer,
                steps=steps,
                phase=Phase.FINAL,
                reason="得到最终答案",
            )

        if not parsed.action:
            # 只有 Thought，没有动作：再给一轮机会，让它继续
            if verbose:
                print(f"[{index}] 只有思考，没有动作")
            messages.append({"role": "assistant", "content": raw})
            messages.append(
                {"role": "user", "content": "请继续：调用一个工具，或者给出 Final Answer。"}
            )
            continue

        action_input = parsed.action_input or "{}"

        # 死循环检测：同样的工具 + 同样的参数，反复调用不会有新信息
        key = (parsed.action, action_input)
        seen[key] = seen.get(key, 0) + 1
        if seen[key] >= MAX_REPEATS:
            return RunResult(
                answer=None,
                steps=steps,
                phase=Phase.ABORTED,
                reason=f"动作 {parsed.action} 重复 {MAX_REPEATS} 次，疑似死循环",
            )
        if seen[key] == 2:
            if verbose:
                print(f"[{index}] 重复动作，插入反思提示")
            messages.append({"role": "assistant", "content": raw})
            messages.append({"role": "user", "content": REPEAT_PROMPT})
            continue

        result = dispatch(parsed.action, action_input)
        observation = to_message(result)
        steps.append(
            Step(
                index=index,
                thought=parsed.thought,
                action=parsed.action,
                action_input=action_input,
                observation=observation,
                ok=result["ok"],
            )
        )

        if verbose:
            preview = observation[:OBSERVATION_PREVIEW]
            if len(observation) > OBSERVATION_PREVIEW:
                preview += "…"
            print(f"[{index}] Thought: {parsed.thought}")
            print(f"    Action: {parsed.action} {action_input}")
            print(f"    Observation: {preview}")

        messages.append({"role": "assistant", "content": raw})
        turn = f"Observation: {observation}"
        if not result["ok"]:
            turn += "\n\n" + REFLECT_PROMPT
        messages.append({"role": "user", "content": turn})

    return RunResult(
        answer=None,
        steps=steps,
        phase=Phase.ABORTED,
        reason=f"达到最大步数 {max_steps}",
    )
