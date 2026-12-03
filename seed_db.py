"""生成演示用的 sqlite 数据库：data/demo.db。

重复执行会重建。真实项目里数据库不该用脚本重建，
这里只是为了让你有一个能查的数据源。
"""

import sqlite3
from pathlib import Path

DB_PATH = Path(__file__).parent / "data" / "demo.db"

ORDERS = [
    (1, "张伟", "安心保重疾险", 4800.00, "paid", "2026-10-01"),
    (2, "李娜", "安心保医疗险", 680.00, "paid", "2026-10-03"),
    (3, "王强", "安心保意外险", 199.00, "pending", "2026-10-05"),
    (4, "刘洋", "安心保重疾险", 5200.00, "paid", "2026-10-08"),
    (5, "陈静", "安心保医疗险", 720.00, "refunded", "2026-10-09"),
    (6, "杨帆", "安心保重疾险", 4800.00, "paid", "2026-10-12"),
    (7, "赵敏", "安心保意外险", 199.00, "paid", "2026-10-15"),
    (8, "周涛", "安心保医疗险", 680.00, "pending", "2026-10-18"),
    (9, "吴磊", "安心保重疾险", 5600.00, "paid", "2026-10-20"),
    (10, "郑爽", "安心保意外险", 299.00, "paid", "2026-10-22"),
    (11, "孙丽", "安心保医疗险", 720.00, "paid", "2026-10-25"),
    (12, "马超", "安心保重疾险", 4800.00, "refunded", "2026-10-28"),
]

PRODUCTS = [
    ("安心保重疾险", "重疾险", 4800.00, 180),
    ("安心保医疗险", "医疗险", 680.00, 30),
    ("安心保意外险", "意外险", 199.00, 0),
]


def main() -> None:
    if DB_PATH.exists():
        DB_PATH.unlink()

    conn = sqlite3.connect(DB_PATH)
    try:
        conn.executescript(
            """
            CREATE TABLE orders (
                id INTEGER PRIMARY KEY,
                user_name TEXT NOT NULL,
                product TEXT NOT NULL,
                amount REAL NOT NULL,
                status TEXT NOT NULL,
                created_at TEXT NOT NULL
            );
            CREATE TABLE products (
                name TEXT PRIMARY KEY,
                category TEXT NOT NULL,
                price REAL NOT NULL,
                waiting_days INTEGER NOT NULL
            );
            """
        )
        conn.executemany("INSERT INTO orders VALUES (?, ?, ?, ?, ?, ?)", ORDERS)
        conn.executemany("INSERT INTO products VALUES (?, ?, ?, ?)", PRODUCTS)
        conn.commit()
    finally:
        conn.close()

    print(f"已生成 {DB_PATH}：orders {len(ORDERS)} 行，products {len(PRODUCTS)} 行")


if __name__ == "__main__":
    main()
