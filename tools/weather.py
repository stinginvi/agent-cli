"""天气工具：调用公开的 wttr.in，不需要 API key。

这是本周的「样板工具」，注意三件事：
    1. 描述写得像给同事交代任务，而不是像函数文档
    2. 返回值是整理过的字典，字段名自带含义和单位
    3. 上游失败时抛 ToolError，让模型看到原因并决定怎么办
"""

from __future__ import annotations

from urllib.parse import quote

import requests

from .base import ToolError
from .registry import tool


@tool(
    name="get_weather",
    description="查询某个城市当前的天气、温度和湿度。用户问天气、气温、是否下雨时使用。",
    parameters={
        "type": "object",
        "properties": {
            "city": {
                "type": "string",
                "description": "城市名，中文或英文均可，例如 北京、Shanghai",
                "maxLength": 32,
            }
        },
        "required": ["city"],
    },
)
def get_weather(city: str) -> dict:
    url = f"https://wttr.in/{quote(city)}"
    try:
        resp = requests.get(url, params={"format": "j1"}, timeout=8)
        resp.raise_for_status()
        data = resp.json()
    except requests.RequestException as e:
        raise ToolError(f"天气服务暂时不可用（{type(e).__name__}），可以稍后重试") from e

    current = data["current_condition"][0]
    return {
        "city": city,
        "temp_c": current.get("temp_C"),
        "feels_like_c": current.get("FeelsLikeC"),
        "description": current["weatherDesc"][0]["value"],
        "humidity_percent": current.get("humidity"),
        "wind_kmph": current.get("windspeedKmph"),
    }
