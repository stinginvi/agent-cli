"""ReAct 循环的数据结构。

把这些定义单独放一份，是为了让「状态」可以打印、可以断言、可以画图，
而不是散落在循环里的几个局部变量。
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum


class Phase(str, Enum):
    """一次运行的最终状态。"""

    FINAL = "final"        # 正常拿到答案
    ABORTED = "aborted"    # 因步数/重复/解析失败终止


class ParseError(Exception):
    """模型输出不符合 ReAct 格式，无法解析。"""


@dataclass
class Step:
    """一轮完整的 Thought → Action → Observation。"""

    index: int
    thought: str
    action: str
    action_input: str
    observation: str
    ok: bool


@dataclass
class RunResult:
    """一次运行的完整结果。"""

    answer: str | None
    steps: list[Step] = field(default_factory=list)
    phase: Phase = Phase.ABORTED
    reason: str = ""

    @property
    def step_count(self) -> int:
        return len(self.steps)
