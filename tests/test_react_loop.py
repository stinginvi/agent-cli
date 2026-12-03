"""测试 ReAct 循环的控制流。

模型用 FakeClient 顶替，工具用 monkeypatch 顶替——
这里测的是「循环怎么走」，不是「模型聪不聪明」。
"""

import pytest

from react import loop as react_loop
from react.loop import run_react
from react.state import Phase


class FakeClient:
    """按顺序吐出预设的模型输出，不访问网络。"""

    def __init__(self, replies: list[str]):
        self.replies = list(replies)
        self.calls = 0
        self.last_messages: list[dict] = []

    def chat_with_tools(self, messages, tools=None):
        self.calls += 1
        self.last_messages = [dict(m) for m in messages]
        return {"content": self.replies.pop(0), "tool_calls": [], "message": None}


def action(query: str) -> str:
    return (
        "Thought: 需要搜索条款\n"
        "Action: search_docs\n"
        f'Action Input: {{"query": "{query}"}}'
    )


def final(answer: str) -> str:
    return f"Thought: 信息够了\nFinal Answer: {answer}"


@pytest.fixture
def ok_dispatch(monkeypatch):
    def fake(name, arguments):
        return {"ok": True, "data": {"name": name, "arguments": arguments}}

    monkeypatch.setattr(react_loop, "dispatch", fake)


@pytest.fixture
def fail_dispatch(monkeypatch):
    def fake(name, arguments):
        return {"ok": False, "error": "工具挂了"}

    monkeypatch.setattr(react_loop, "dispatch", fake)


def test_直接给出答案():
    client = FakeClient([final("42")])
    result = run_react("问题", client=client, verbose=False)

    assert result.phase is Phase.FINAL
    assert result.answer == "42"
    assert result.step_count == 0


def test_一步工具后给出答案(ok_dispatch):
    client = FakeClient([action("等待期"), final("180 天")])
    result = run_react("问题", client=client, verbose=False)

    assert result.phase is Phase.FINAL
    assert result.step_count == 1
    assert result.steps[0].action == "search_docs"
    assert result.steps[0].ok is True


def test_达到最大步数(ok_dispatch):
    client = FakeClient([action("一"), action("二"), action("三")])
    result = run_react("问题", client=client, max_steps=2, verbose=False)

    assert result.phase is Phase.ABORTED
    assert "最大步数" in result.reason
    assert result.step_count == 2


def test_重复动作三次终止(ok_dispatch):
    same = action("等待期")
    client = FakeClient([same, same, same])
    result = run_react("问题", client=client, verbose=False)

    assert result.phase is Phase.ABORTED
    assert "重复" in result.reason
    # 第一次执行，第二次反思，第三次终止 —— 只落地 1 步
    assert result.step_count == 1


def test_连续解析失败终止():
    client = FakeClient(["我觉得应该查一下", "算了直接说吧"])
    result = run_react("问题", client=client, verbose=False)

    assert result.phase is Phase.ABORTED
    assert "解析失败" in result.reason


def test_工具失败后插入反思提示(fail_dispatch):
    client = FakeClient([action("等待期"), final("没查到")])
    result = run_react("问题", client=client, verbose=False)

    assert result.phase is Phase.FINAL
    user_turns = [m["content"] for m in client.last_messages if m["role"] == "user"]
    assert any("上一步失败" in text for text in user_turns)
