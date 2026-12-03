# agent-cli

不依赖 Agent 框架的多工具助手，W16–W17 的手写实现。

只用原生 OpenAI SDK 和 DeepSeek 的 function calling，把 Agent 的每一层都摊开：

```
模型回答 → 有 tool_calls 就执行 → 结果塞回 messages → 再问模型
```

## 快速开始

```bash
python -m venv .venv
.venv/Scripts/pip install -r requirements.txt

python seed_db.py          # 生成本地演示库
set DEEPSEEK_API_KEY=...   # 或在 .env 里配置

python main.py --once "北京今天天气怎么样"
python main.py             # 交互模式
```

## 结构

| 文件 | 作用 |
|---|---|
| `llm.py` | 调用模型，返回文字或工具调用请求 |
| `loop.py` | Agent 主循环 |
| `tools/base.py` | 工具定义、JSON Schema 校验、`ToolError` |
| `tools/registry.py` | 注册表、分发、异常兜底 |
| `tools/weather.py` | 天气（样板工具，已实现） |
| `tools/search.py` | 本地文档搜索 |
| `tools/database.py` | sqlite 只读查询 |
| `tools/files.py` | 列目录、读文件（含路径穿越防护） |
| `tools/http.py` | HTTP 请求（域名白名单） |
| `seed_db.py` | 生成演示数据库 |

## 本周（W16）要掌握的四个点

| 知识点 | 在哪看 |
|---|---|
| 工具 Schema | `tools/weather.py` 的 `parameters`；模型靠它决定「什么时候调、传什么」 |
| 参数校验 | `tools/base.py` 的 `validate()`，一次返回全部错误 |
| 错误返回 | `tools/registry.py` 的 `dispatch()`，永远返回 dict，永远不抛异常 |
| 幂等 | 五个工具先全部只读；写操作的幂等留到 W17 讨论 |

## 新增一个工具

```python
from .base import ToolError
from .registry import tool

@tool(
    name="my_tool",
    description="什么时候该用它，一两句话说清楚。",
    parameters={
        "type": "object",
        "properties": {"arg": {"type": "string", "description": "..."}},
        "required": ["arg"],
    },
)
def my_tool(arg: str) -> dict:
    return {"result": arg}
```

然后在 `tools/__init__.py` 里导入这个模块。

## 测试

```bash
.venv/Scripts/python -m pytest
```
