"""parser.py 的测试 —— 这一份留给你写。

下面的用例是验收清单，每个用例都对应 parser 的一种输入形态。
完整实现 parse_step 之后，把这些用例填上断言。

建议先跑：
    .venv/Scripts/python -m pytest tests/test_parser.py -v
"""

import json

import pytest

from react.parser import parse_step
from react.state import ParseError


def test_解析标准的工具调用():
    text = (
        "Thought: 我需要查天气\n"
        "Action: get_weather\n"
        'Action Input: {"city": "北京"}'
    )
    parsed = parse_step(text)

    assert parsed.thought == "我需要查天气"
    assert parsed.action == "get_weather"
    assert parsed.action_input == '{"city": "北京"}'
    assert not parsed.is_final


def test_解析最终答案():
    text = "Thought: 信息够了\nFinal Answer: 北京今天 6 度。"
    parsed = parse_step(text)

    assert parsed.is_final
    assert parsed.final_answer == "北京今天 6 度。"
    assert parsed.thought == "信息够了"


def test_final_answer_可以跨多行():
    text = "Thought: 够了\nFinal Answer: 第一行\n第二行\n第三行"
    parsed = parse_step(text)

    assert parsed.final_answer == "第一行\n第二行\n第三行"


def test_action_input_被代码块包裹():
    text = (
        "Thought: 查一下\n"
        "Action: search_docs\n"
        "Action Input:\n"
        "```json\n"
        '{"query": "等待期"}\n'
        "```"
    )
    parsed = parse_step(text)

    assert "```" not in parsed.action_input
    assert json.loads(parsed.action_input) == {"query": "等待期"}


def test_只有思考没有动作():
    text = "Thought: 我还需要确认城市"
    parsed = parse_step(text)

    assert parsed.action is None
    assert parsed.final_answer is None
    assert parsed.thought == "我还需要确认城市"


def test_容忍大小写和多余空格():
    text = "  thought :  查天气  \n ACTION :  get_weather  \n action input :  {}  "
    parsed = parse_step(text)

    assert parsed.action == "get_weather"
    assert parsed.action_input == "{}"


def test_完全不合格式时抛异常():
    with pytest.raises(ParseError):
        parse_step("我也不知道该说什么")


def test_空字符串抛异常():
    with pytest.raises(ParseError):
        parse_step("")


def test_容忍全角冒号():
    text = "Thought：查天气\nAction：get_weather\nAction Input：{}"
    parsed = parse_step(text)

    assert parsed.thought == "查天气"
    assert parsed.action == "get_weather"
    assert parsed.action_input == "{}"


def test_action_后面带解释时只取工具名():
    text = "Thought: 查天气\nAction: get_weather 查询城市天气\nAction Input: {}"
    parsed = parse_step(text)

    assert parsed.action == "get_weather"


def test_动作优先于最终答案():
    # 模型没看到工具结果就给了答案，这个答案可能是编的，先执行动作
    text = (
        "Thought: 查天气\n"
        "Action: get_weather\n"
        'Action Input: {"city": "北京"}\n'
        "Final Answer: 北京晴"
    )
    parsed = parse_step(text)

    assert parsed.action == "get_weather"
    assert parsed.final_answer is None
