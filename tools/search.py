"""搜索工具：在本地文档库里按关键词查找。

要写的函数：search_docs
"""

from __future__ import annotations

from pathlib import Path

from .base import ToolError
from .registry import tool

DOCS_DIR = Path(__file__).resolve().parent.parent / "data" / "docs"


@tool(
    name="search_docs",
    description="在本地保险条款文档中按关键词搜索，返回最相关的原文片段。用户问条款、保障范围、等待期等问题时使用。",
    parameters={
        "type": "object",
        "properties": {
            "query": {
                "type": "string",
                "description": "搜索关键词，用空格分隔多个词，例如：等待期 住院",
            },
            "limit": {
                "type": "integer",
                "description": "返回的最大条数，默认 3",
                "minimum": 1,
                "maximum": 5,
            },
        },
        "required": ["query"],
    },
)
def search_docs(query: str, limit: int = 3) -> dict:
    """在 DOCS_DIR 下所有 .md 文件里逐行搜索。

    实现步骤：
    1. words = query.split()，为空则抛 ToolError("查询不能为空")
    2. 遍历 DOCS_DIR.rglob("*.md")，逐行读取（encoding="utf-8"）
    3. 每行统计命中了几个词，命中数 > 0 才算候选
    4. 按命中数从高到低排序，取前 limit 条
    5. 没有候选时返回空列表，不要报错——「没搜到」是正常结果
    6. 返回结构：
       {"query": query, "hits": [{"file": "xxx.md", "line": 12, "text": "..."}]}

    注意：text 要做去空白处理，并限制在 200 字以内，避免把整段塞给模型。
    """
    words = query.split()
    if not words:
        raise ToolError("查询不能为空")

    hits = []
    for doc_path in DOCS_DIR.rglob("*.md"):
        # 文件名命中的词也加分：问「重疾险」时，重疾险条款.md 里的行
        # 应该压过只在正文里出现「等待期」的医疗险。否则同分时
        # 谁排前面取决于文件遍历顺序，结果不稳定。
        name_bonus = sum(word in doc_path.name for word in words)
        with open(doc_path, "r", encoding="utf-8") as f:
            for lineno, line in enumerate(f, start=1):
                score = sum(word in line for word in words) + name_bonus
                if score == 0:
                    continue
                hits.append(
                    {
                        "file": doc_path.name,
                        "line": lineno,
                        "text": line.strip()[:200],
                        "score": score,
                    }
                )

    # 先收集全部候选再排序切片。如果在遍历时就 break，
    # 外层循环还会进入下一个文件，limit 永远失效。
    hits.sort(key=lambda hit: hit["score"], reverse=True)
    return {"query": query, "hits": hits[:limit]}
