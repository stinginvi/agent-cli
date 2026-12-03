"""HTTP 工具：抓取一个网页或接口。

要写的函数：http_get
"""

from __future__ import annotations

from urllib.parse import urlparse

import requests

from .base import ToolError
from .registry import tool

# 只允许访问这些域名。白名单是防 SSRF 的最低成本手段。
ALLOWED_HOSTS = {"wttr.in", "api.github.com", "httpbin.org"}


def check_url(url: str) -> None:
    """校验 URL 是否允许访问。

    实现提示：
    1. 解析 url，scheme 只允许 http / https，否则抛 ToolError
    2. host 必须在 ALLOWED_HOSTS 里，否则抛 ToolError
       错误信息里列出允许的域名，模型才知道该怎么改
    3. host 如果本身就是 IP（用 ipaddress.ip_address 判断）
       一律拒绝——内网 IP 是 SSRF 的入口
    """
    # TODO: 你来写（6 行左右）
    parsed_url = urlparse(url)
    if parsed_url.scheme not in ("http", "https"):
        raise ToolError("不允许的 URL 方案，只允许 http 或 https")
    if parsed_url.hostname not in ALLOWED_HOSTS:
        raise ToolError(f"不允许访问 {parsed_url.hostname}，只允许访问 {', '.join(ALLOWED_HOSTS)}")
    if parsed_url.hostname and parsed_url.hostname.split(".")[-1].isdigit():
        raise ToolError("不允许访问 IP 地址")


@tool(
    name="http_get",
    description="访问一个允许的网址并返回文本内容。用户需要查询外部信息时使用。",
    parameters={
        "type": "object",
        "properties": {
            "url": {
                "type": "string",
                "description": "完整网址，必须以 http:// 或 https:// 开头",
                "maxLength": 500,
            }
        },
        "required": ["url"],
    },
)
def http_get(url: str) -> dict:
    """发起 GET 请求。

    实现提示：
    1. 先调用 check_url(url)
    2. requests.get(url, timeout=10)，失败时抛 ToolError
    3. 只返回前 3000 字，避免把整页 HTML 塞进上下文
    4. 返回 {"url":..., "status":..., "content":..., "truncated": bool}
    """
    check_url(url)
    try:
        # 不跟重定向：跟随的话，白名单只检查了第一跳，
        # 302 到内网地址就绕过去了（SSRF）。
        response = requests.get(url, timeout=10, allow_redirects=False)
        response.raise_for_status()
    except requests.RequestException as e:
        raise ToolError(f"请求出错：{e}") from e

    if response.is_redirect:
        location = response.headers.get("Location", "未知地址")
        raise ToolError(f"不允许重定向到 {location}")
    return {
        "url": url,
        "status": response.status_code,
        "content": response.text[:3000],
        "truncated": len(response.text) > 3000,
    }

