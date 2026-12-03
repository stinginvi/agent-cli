"""ReAct 版命令行入口。

用法：
    python main_react.py --once "北京今天天气"
    python main_react.py --once "北京今天天气" --max-steps 5
    python main_react.py
"""

from __future__ import annotations

import argparse
import logging

from react.loop import run_react


def main() -> None:
    parser = argparse.ArgumentParser(description="手写 ReAct Agent")
    parser.add_argument("--once", help="只回答一个问题然后退出")
    parser.add_argument("--max-steps", type=int, default=8, help="最大步数")
    parser.add_argument("--debug", action="store_true", help="打印调试日志")
    args = parser.parse_args()

    logging.basicConfig(
        level=logging.DEBUG if args.debug else logging.WARNING,
        format="%(levelname)s %(name)s: %(message)s",
    )

    if args.once:
        result = run_react(args.once, max_steps=args.max_steps)
        print(f"\n{result.answer or '（未完成：' + result.reason + '）'}")
        return

    print("ReAct Agent（输入 exit 退出）")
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
        result = run_react(question, max_steps=args.max_steps)
        print(f"\nAgent：{result.answer or '（未完成：' + result.reason + '）'}")


if __name__ == "__main__":
    main()
