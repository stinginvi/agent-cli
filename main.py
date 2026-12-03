"""命令行入口。

用法：
    python main.py                         交互模式
    python main.py --once "北京今天天气"     单次提问
    python main.py --debug                 打开调试日志
"""

from __future__ import annotations

import argparse
import logging

from loop import run_agent


def main() -> None:
    parser = argparse.ArgumentParser(description="多工具 Agent")
    parser.add_argument("--once", help="只回答一个问题然后退出")
    parser.add_argument("--debug", action="store_true", help="打印调试日志")
    args = parser.parse_args()

    logging.basicConfig(
        level=logging.DEBUG if args.debug else logging.WARNING,
        format="%(levelname)s %(name)s: %(message)s",
    )

    if args.once:
        print(run_agent(args.once))
        return

    print("多工具 Agent（输入 exit 退出）")
    while True:
        try:
            question = input("\n你：").strip()
        except (EOFError, KeyboardInterrupt):
            print()
            break
        if question.lower() in {"exit", "quit", "q"}:
            break
        if not question:
            continue
        answer = run_agent(question)
        print(f"\nAgent：{answer}")


if __name__ == "__main__":
    main()
