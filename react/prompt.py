"""ReAct 的提示词。

工具清单不是手抄的，而是从注册表自动生成——
加一个新工具，提示词自己就更新了，不会出现「文档和代码对不上」。
"""

from __future__ import annotations

import tools  # noqa: F401 —— 导入即注册全部工具
from tools.registry import TOOLS

SYSTEM_PROMPT = """你是一个使用 ReAct 方式工作的助手。

每一步只输出下面两种格式之一，不要输出别的内容。

格式一：调用工具
Thought: 你当前的思考
Action: 工具名
Action Input: 工具的 JSON 参数

格式二：给出最终答案
Thought: 你当前的思考
Final Answer: 给用户的回答

规则：
1. 一次只能调用一个工具。
2. Action Input 必须是合法的 JSON 对象，没有参数时写 {{}}。
3. 绝对不要自己写 Observation，工具执行结果由系统提供。
4. 工具返回 ok 为 false 时，先分析原因，再决定换参数、换工具还是直接说明失败。
5. 信息足够时，直接输出 Final Answer，不要为了调用工具而调用。

可用工具：
{tools}
"""

REFLECT_PROMPT = """上一步失败了。请先分析原因：
- 是参数写错了？给出修正后的 Action Input。
- 是工具选错了？换一个更合适的工具。
- 是信息已经够了？直接给出 Final Answer。
不要原样重复上一次的 Action 和参数。"""

REPEAT_PROMPT = """你刚刚已经调用过这个工具和同样的参数，结果没有变化。
请换一种做法：改参数、换工具，或者基于已有结果直接给出 Final Answer。
如果确实无法完成，直接用 Final Answer 如实说明。"""

FORMAT_PROMPT = """你的输出不符合要求的格式。请只输出下面之一：

Thought: 你的思考
Action: 工具名
Action Input: {{}}

或：

Thought: 你的思考
Final Answer: 回答内容

上一条错误：{error}
"""


def render_tools() -> str:
    """把工具注册表渲染成提示词里的清单。"""
    lines = []
    for entry in TOOLS.values():
        props = entry.parameters.get("properties", {})
        required = set(entry.parameters.get("required", []))

        params = []
        for name, rule in props.items():
            label = f"{name}: {rule.get('type', 'string')}"
            if name in required:
                label += "，必填"
            params.append(label)

        signature = ", ".join(params) if params else "无参数"
        lines.append(f"- {entry.name}({signature})")
        lines.append(f"  {entry.description}")

    return "\n".join(lines)


def system_message() -> str:
    return SYSTEM_PROMPT.format(tools=render_tools())
