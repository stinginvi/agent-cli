"""解析模型输出的 ReAct 文本。

模型的自由文本不可信：可能多空格、用代码块包住 JSON、自己编 Observation。
这个文件的任务是把一段文本变成结构化的 Parsed，识别不了就抛 ParseError。

要写的函数：parse_step
"""

from __future__ import annotations

import re
from dataclasses import dataclass

from .state import ParseError


@dataclass
class Parsed:
    thought: str
    action: str | None = None
    action_input: str | None = None
    final_answer: str | None = None

    @property
    def is_final(self) -> bool:
        return self.final_answer is not None


# 标签允许大小写、冒号前后多余空格；前一个字符不能是字母（避免误伤 write_action: 之类的词）
# 冒号同时接受半角和全角：中文模型很爱输出 "Thought："
_SEP = r"\s*[:：]\s*"
_FINAL_RE = re.compile(r"(?<![A-Za-z])final\s*answer" + _SEP, re.IGNORECASE)
_ACTION_INPUT_RE = re.compile(r"(?<![A-Za-z])action\s*input" + _SEP, re.IGNORECASE)
_ACTION_RE = re.compile(r"(?<![A-Za-z])action" + _SEP, re.IGNORECASE)
_THOUGHT_RE = re.compile(r"(?<![A-Za-z])thought" + _SEP, re.IGNORECASE)

# 模型自己编的 Observation，只用来截断 Action Input，不解析
_OBSERVATION_RE = re.compile(r"(?:^|\n)\s*observation" + _SEP, re.IGNORECASE)

# Thought 段的终止标签：出现任意一个标签就说明 Thought 结束了
_STOP_RE = re.compile(
    r"(?<![A-Za-z])(?:final\s*answer|action(?:\s*input)?|observation)\s*[:：]",
    re.IGNORECASE,
)

# ```json ... ``` 包裹：语言标识和结尾的三个反引号都容忍缺失（模型可能被截断）
_FENCE_RE = re.compile(r"^```[A-Za-z0-9_+-]*[ \t]*\n?(.*?)```?\s*$", re.DOTALL)


def _extract_thought(head: str) -> str:
    """取 Thought 标签到下一个标签之间的内容，没有 Thought 就返回空串。"""
    match = _THOUGHT_RE.search(head)
    if not match:
        return ""

    rest = head[match.end():]
    stop = _STOP_RE.search(rest)
    if stop:
        rest = rest[: stop.start()]
    return rest.strip()


def _first_nonempty_line(block: str) -> str:
    """取第一行非空内容；Action 和工具名被换行拆开时靠它拼回来。"""
    for line in block.splitlines():
        line = line.strip()
        if line:
            return line
    return ""


def _extract_action_input(block: str) -> str | None:
    """Action Input 标签之后直到文本结尾的内容，去代码块、去自编 Observation。"""
    raw = block.strip()

    observation = _OBSERVATION_RE.search(raw)
    if observation:
        raw = raw[: observation.start()].strip()

    fence = _FENCE_RE.match(raw)
    if fence:
        raw = fence.group(1)

    return raw.strip() or None


def parse_step(text: str) -> Parsed:
    """把模型这一步的输出解析出来。

    合法输入有三种形态：

        形态 A（调用工具）：
            Thought: 我需要查天气
            Action: get_weather
            Action Input: {"city": "北京"}

        形态 B（给出答案）：
            Thought: 信息够了
            Final Answer: 北京今天 6℃

        形态 C（思考后还没有动作）：
            Thought: 我还需要确认用户说的是哪个城市
            （没有 Action 也没有 Final Answer）

    实现步骤：
    1. 先找 "Final Answer:"，找到就把后面的全部内容作为答案（可能跨多行），
       thought 取它前面的 Thought 段
    2. 没找到 Final Answer，就找 "Action:" 和 "Action Input:"
    3. Action Input 可能是：
       - 一行 JSON
       - markdown 代码块 ```json ... ```
       - 后面跟着换行的多行 JSON
       建议：从 Action Input 标签之后一直取到文本结尾，再去掉 ``` 包裹、strip
    4. Action 取 "Action:" 同一行的内容，strip；如果 Action Input 换行了，
       说明 Action 本身可能带换行，取第一行
    5. Thought 取 "Thought:" 到下一个标签（Action / Final Answer）之间的内容，
       去掉首尾空白；没有 Thought 时允许为空字符串
    6. 什么标签都没有 → raise ParseError("没有找到 Thought/Action/Final Answer")

    注意：模型可能自己写 "Observation:"，那是它编的，不要解析它，
    也不要把它塞进 action_input。

    提示：用 re.DOTALL 让 . 匹配换行；标签匹配要容忍大小写和前后空格。
    """
    if not text or not text.strip():
        raise ParseError("模型输出为空")

    # 1. 动作优先：只要出现 Action 就先执行。模型同时写了 Final Answer 时，
    #    说明它还没看到工具结果，那个答案可能是编的，直接忽略。
    input_match = _ACTION_INPUT_RE.search(text)
    action_limit = input_match.start() if input_match else len(text)
    action_match = _ACTION_RE.search(text, 0, action_limit)

    if action_match:
        line = _first_nonempty_line(text[action_match.end(): action_limit])
        # 模型可能在工具名后面补一句解释，只取第一个空白分隔的 token
        action = line.split()[0] if line else ""
        if not action:
            raise ParseError("Action 标签后面没有工具名")

        action_input = None
        if input_match:
            action_input = _extract_action_input(text[input_match.end():])

        return Parsed(
            thought=_extract_thought(text[: action_match.start()]),
            action=action,
            action_input=action_input,
        )

    # 2. 没有动作，再看 Final Answer：它后面的全部内容都是答案，可以跨多行
    final_match = _FINAL_RE.search(text)
    if final_match:
        answer = text[final_match.end():].strip()
        if answer:
            return Parsed(
                thought=_extract_thought(text[: final_match.start()]),
                final_answer=answer,
            )

    # 3. 只剩 Thought（形态 C）；一个标签都没有就是格式错误
    if not _THOUGHT_RE.search(text):
        raise ParseError("没有找到 Thought/Action/Final Answer")
    return Parsed(thought=_extract_thought(text))




