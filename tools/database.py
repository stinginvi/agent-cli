"""数据库工具：只读查询本地 sqlite。

要写的函数：query_db
"""

from __future__ import annotations

import re
import sqlite3
from pathlib import Path

from .base import ToolError
from .registry import tool

DB_PATH = Path(__file__).resolve().parent.parent / "data" / "demo.db"

FORBIDDEN = {
    "insert", "update", "delete", "drop", "alter", "create",
    "attach", "detach", "pragma", "vacuum", "replace",
}

# 把 SQL 拆成单词用（下划线算单词的一部分，所以 created_at 是一个词）
WORD = re.compile(r"[a-z_]+")

# 单次返回的行数上限
PAGE_SIZE = 50


@tool(
    name="query_db",
    description="查询订单数据库（orders 表：id, user_name, product, amount, status, created_at）。只支持单条 SELECT。用户问订单、金额、状态时使用。",
    parameters={
        "type": "object",
        "properties": {
            "sql": {
                "type": "string",
                "description": "一条 SELECT 语句，例如：SELECT * FROM orders WHERE status = 'paid'",
            }
        },
        "required": ["sql"],
    },
)
def query_db(sql: str) -> dict:
    """执行只读查询。

    实现步骤：
    1. 检查 sql 的第一个单词必须是 select（不区分大小写），否则抛 ToolError
    2. 检查 sql 里不能出现 FORBIDDEN 中的任意关键词（按单词匹配，别用 in，会误伤 created_at）
    3. 去掉结尾的分号，禁止一次执行多条语句
    4. 用只读连接打开：
       sqlite3.connect(f"file:{DB_PATH}?mode=ro", uri=True)
    5. 查询结果最多返回 50 行，并在返回里注明总数和是否被截断
    6. 返回结构：
       {"columns": [...], "rows": [[...], ...], "total": 12, "truncated": False}

    注意：连接用完要关；sqlite3.Error 转成 ToolError，把原始错误信息带给模型，
    模型看到 "no such column: xxx" 才能自己改 SQL。
    """
    # 关键字按「单词」切出来比对：既能命中 delete( 、drop; 这种紧贴标点的写法，
    # 又不会误伤 created_at 。
    words = WORD.findall(sql.lower())

    # 1. 首单词必须是 select。只对 words 做小写判断，原 SQL 一个字都不改——
    #    否则 WHERE status = 'PAID' 会被顺手改成 'paid'，查不到数据还不报错。
    if not words or words[0] != "select":
        raise ToolError("sql 必须是单条 SELECT 语句，例如：SELECT * FROM orders LIMIT 5")

    # 2. 禁用关键词
    hit = sorted(FORBIDDEN.intersection(words))
    if hit:
        raise ToolError(f"query_db 只做只读查询，不支持 {hit[0].upper()}，请改写成 SELECT")

    # 3. 去掉结尾分号，然后禁止多条语句。
    #    保守做法：字符串字面量里带分号（WHERE product = 'a;b'）也会被拦下，
    #    这条查询很少见，先按「宁可错拦」处理。
    sql = sql.strip().rstrip(";").strip()
    if ";" in sql:
        raise ToolError("一次只能执行一条语句：请只提交一条 SELECT，不要带多余的分号")

    # 4. 只读连接；无论成功失败都关连接
    try:
        conn = sqlite3.connect(f"file:{DB_PATH}?mode=ro", uri=True)
        try:
            cursor = conn.execute(sql)
            columns = [description[0] for description in cursor.description]
            # 5. total 要的是「命中多少行」，不是「返回了多少行」，所以单独数一次
            total = conn.execute(f"SELECT COUNT(*) FROM ({sql})").fetchone()[0]
            # 多取一行用来判断有没有被截断，不用把整张表读进内存
            rows = cursor.fetchmany(PAGE_SIZE + 1)
        finally:
            conn.close()
    except sqlite3.Error as e:
        # 原始错误原样带出去：模型看到 "no such column: xxx" 才能自己改 SQL
        raise ToolError(f"SQL 执行失败：{e}") from e

    truncated = len(rows) > PAGE_SIZE
    return {
        "columns": columns,
        "rows": [list(row) for row in rows[:PAGE_SIZE]],
        "total": total,
        "truncated": truncated,
    }

