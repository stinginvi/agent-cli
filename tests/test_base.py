import pytest

from tools.base import ToolError, parse_arguments, validate

SCHEMA = {
    "type": "object",
    "properties": {
        "city": {"type": "string", "maxLength": 5},
        "limit": {"type": "integer", "minimum": 1, "maximum": 5},
        "mode": {"type": "string", "enum": ["fast", "slow"]},
    },
    "required": ["city"],
}


def test_合法参数没有错误():
    assert validate(SCHEMA, {"city": "北京", "limit": 3}) == []


def test_缺少必填参数():
    errors = validate(SCHEMA, {})
    assert errors == ["缺少必填参数 city"]


def test_类型不对():
    errors = validate(SCHEMA, {"city": "北京", "limit": "3"})
    assert "limit 应为 integer" in errors[0]


def test_布尔值不算整数():
    # isinstance(True, int) 为 True，这是个经典坑
    errors = validate(SCHEMA, {"city": "北京", "limit": True})
    assert len(errors) == 1


def test_枚举外取值():
    errors = validate(SCHEMA, {"city": "北京", "mode": "medium"})
    assert "只能是" in errors[0]


def test_小于最小值():
    errors = validate(SCHEMA, {"city": "北京", "limit": 0})
    assert "不能小于 1" in errors[0]


def test_超过最大长度():
    errors = validate(SCHEMA, {"city": "一二三四五六"})
    assert "长度不能超过 5" in errors[0]


def test_一次返回全部错误():
    errors = validate(SCHEMA, {"limit": 0, "mode": "medium"})
    assert len(errors) == 3  # 缺 city、limit 越界、mode 非法


def test_未知参数被忽略():
    assert validate(SCHEMA, {"city": "北京", "extra": 1}) == []


def test_解析空字符串():
    assert parse_arguments("") == {}
    assert parse_arguments("null") == {}


def test_解析非法JSON():
    with pytest.raises(ToolError, match="不是合法 JSON"):
        parse_arguments("{city: 北京}")


def test_解析结果不是对象():
    with pytest.raises(ToolError, match="必须是 JSON 对象"):
        parse_arguments("[1, 2]")
