"""文件工具：读文件、列目录。

要写的函数：list_files、read_file
"""

from __future__ import annotations

from pathlib import Path

from .base import ToolError
from .registry import tool

# 所有文件操作都被限制在这个目录里
DATA_DIR = Path(__file__).resolve().parent.parent / "data"


def safe_path(relative: str) -> Path:
    """把相对路径解析成绝对路径，并确保它没有跑到 DATA_DIR 外面。

    这层防护叫「路径穿越」：用户或模型可能传入 ../../.env 试图读密钥。
    实现提示：
    1. target = (DATA_DIR / relative).resolve()
    2. 用 target.is_relative_to(DATA_DIR.resolve()) 判断，不满足就抛 ToolError
    3. 返回 target
    """
    # TODO: 你来写（4 行左右）
    target = (DATA_DIR / relative).resolve()
    if not target.is_relative_to(DATA_DIR.resolve()):
        raise ToolError("路径穿越")
    return target


@tool(
    name="list_files",
    description="列出 data 目录下的文件。用户问有哪些资料、有哪些文档时使用。",
    parameters={
        "type": "object",
        "properties": {
            "directory": {
                "type": "string",
                "description": "相对 data 的目录，默认空字符串表示 data 根目录",
                "maxLength": 200,
            }
        },
    },
)
def list_files(directory: str = "") -> dict:
    """列出目录内容。

    实现提示：
    1. target = safe_path(directory)
    2. 不是目录就抛 ToolError
    3. 返回 {"directory": ..., "files": [{"name":..., "type":"file|dir", "size":...}]}
    4. 按名字排序，最多列 100 项
    """
    target = safe_path(directory)
    if not target.is_dir():
        raise ToolError("不是目录")
    return {
        "directory": directory,
        "files": [
            {"name": f.name, "type": "dir" if f.is_dir() else "file", "size": f.stat().st_size}
            for f in sorted(target.iterdir(), key=lambda p: p.name)
        ][:100],
    }


@tool(
    name="read_file",
    description="读取 data 目录下的一个文本文件。用户需要查看文档内容时使用。",
    parameters={
        "type": "object",
        "properties": {
            "path": {
                "type": "string",
                "description": "相对 data 的文件路径，例如 docs/重疾险条款.md",
            }
        },
        "required": ["path"],
    },
)
def read_file(path: str) -> dict:
    """读取文件内容。

    实现提示：
    1. target = safe_path(path)
    2. 不存在或不是文件就抛 ToolError，错误信息里带上传入的 path
    3. encoding="utf-8" 读取，失败时抛 ToolError（不要偷偷忽略编码错误）
    4. 内容超过 4000 字时截断，并在返回里注明 truncated=True
    5. 返回 {"path": ..., "content": ..., "truncated": bool}
    """
    target = safe_path(path)
    if not target.is_file():
        raise ToolError(f"不是文件：{path}")
    try:
        with open(target, "r", encoding="utf-8") as f:
            content = f.read()
    except UnicodeDecodeError as e:
        raise ToolError(f"不是 UTF-8 文本文件：{path}") from e

    truncated = len(content) > 4000
    return {"path": path, "content": content[:4000], "truncated": truncated}
