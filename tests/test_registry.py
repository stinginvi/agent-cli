import json

import pytest

import tools  # noqa: F401 —— 导入即注册全部工具
from tools.registry import TOOLS, dispatch, schemas


class FakeResponse:
    def __init__(self, payload):
        self._payload = payload

    def raise_for_status(self):
        pass

    def json(self):
        return self._payload


WEATHER_PAYLOAD = {
    "current_condition": [
        {
            "temp_C": "18",
            "FeelsLikeC": "17",
            "weatherDesc": [{"value": "Partly cloudy"}],
            "humidity": "45",
            "windspeedKmph": "12",
        }
    ]
}


def test_工具都注册了():
    assert {"get_weather", "search_docs", "query_db", "list_files", "read_file", "http_get"} <= set(TOOLS)


def test_schemas_格式正确():
    for spec in schemas():
        assert spec["type"] == "function"
        assert spec["function"]["name"]
        assert spec["function"]["parameters"]["type"] == "object"


def test_未知工具():
    result = dispatch("no_such_tool", "{}")
    assert result["ok"] is False
    assert "没有名为 no_such_tool 的工具" in result["error"]
    assert "get_weather" in result["hint"]


def test_参数校验失败时不会执行函数():
    result = dispatch("get_weather", "{}")
    assert result["ok"] is False
    assert "city" in result["error"]


def test_参数不是JSON():
    result = dispatch("get_weather", "{city: 北京}")
    assert result["ok"] is False
    assert "JSON" in result["error"]


def test_天气工具成功(monkeypatch):
    monkeypatch.setattr("tools.weather.requests.get", lambda *a, **kw: FakeResponse(WEATHER_PAYLOAD))
    result = dispatch("get_weather", json.dumps({"city": "北京"}))
    assert result["ok"] is True
    data = result["data"]
    assert data["temp_c"] == "18"
    assert data["description"] == "Partly cloudy"
    assert data["humidity_percent"] == "45"


def test_天气工具上游失败(monkeypatch):
    def boom(*args, **kwargs):
        raise __import__("requests").RequestException("timeout")

    monkeypatch.setattr("tools.weather.requests.get", boom)
    result = dispatch("get_weather", json.dumps({"city": "北京"}))
    assert result["ok"] is False
    assert "天气服务暂时不可用" in result["error"]


def test_搜索最多返回limit条():
    result = dispatch("search_docs", json.dumps({"query": "等待期", "limit": 2}))
    assert result["ok"] is True
    assert len(result["data"]["hits"]) <= 2


def test_搜索结果是行号和文本():
    result = dispatch("search_docs", json.dumps({"query": "等待期", "limit": 1}))
    hit = result["data"]["hits"][0]
    assert isinstance(hit["line"], int)
    assert isinstance(hit["text"], str)


def test_搜索按命中词数排序():
    result = dispatch("search_docs", json.dumps({"query": "等待期 住院", "limit": 5}))
    scores = [hit["score"] for hit in result["data"]["hits"]]
    assert scores == sorted(scores, reverse=True)


def test_读文件字段恒定():
    result = dispatch("read_file", json.dumps({"path": "docs/理赔指南.md"}))
    assert result["ok"] is True
    assert result["data"]["truncated"] is False


def test_读文件拦截路径穿越():
    result = dispatch("read_file", json.dumps({"path": "../config.py"}))
    assert result["ok"] is False
    assert "路径" in result["error"]


def test_数据库拦截写操作():
    # 首词不是 SELECT：直接拒绝
    result = dispatch("query_db", json.dumps({"sql": "DELETE FROM orders"}))
    assert result["ok"] is False
    assert "SELECT" in result["error"]

    # 藏在后面的写操作：被禁用词拦下
    result = dispatch("query_db", json.dumps({"sql": "SELECT * FROM orders; DELETE FROM orders"}))
    assert result["ok"] is False
    assert "DELETE" in result["error"]


def test_http_拦截重定向():
    class RedirectResponse:
        status_code = 302
        is_redirect = True
        headers = {"Location": "http://192.168.1.1/admin"}
        text = ""

        def raise_for_status(self):
            pass

    monkeypatch = pytest.MonkeyPatch()
    monkeypatch.setattr("tools.http.requests.get", lambda *a, **kw: RedirectResponse())
    try:
        result = dispatch("http_get", json.dumps({"url": "https://httpbin.org/redirect-to?url=x"}))
    finally:
        monkeypatch.undo()
    assert result["ok"] is False
    assert "重定向" in result["error"]
