"""演示：为什么写操作需要幂等。

场景：模型调用写工具后网络超时，它不知道到底成没成功，
于是按提示词的建议「重试一次」。没有幂等键，就会写两条。
"""

import json
import tempfile
from pathlib import Path

import tools  # noqa: F401 —— 导入即注册
import tools.notes as notes
from tools.registry import dispatch


def text_of(result: dict) -> str:
    data = result.get("data", {})
    if data.get("duplicated"):
        return f"重复请求，未写入（原记录 {data['record']['request_id']}）"
    return f"已写入（{data['record']['request_id']}）"


def main() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        notes.NOTES_PATH = Path(tmp) / "notes.jsonl"

        print("场景：用户说「帮我记一下明天交保费」，模型连续调用了两次。\n")

        print("① 没有幂等键的写法：每次调用直接追加")
        for i in range(2):
            with open(notes.NOTES_PATH, "a", encoding="utf-8") as f:
                f.write(json.dumps({"text": "明天交保费", "call": i + 1}, ensure_ascii=False) + "\n")
        lines = notes.NOTES_PATH.read_text(encoding="utf-8").splitlines()
        print(f"   文件里有 {len(lines)} 条记录 → 用户看到两条一样的备忘\n")

        notes.NOTES_PATH.unlink()

        print("② append_note：同一个 request_id 调两次")
        for i in range(2):
            result = dispatch(
                "append_note",
                json.dumps({"text": "明天交保费", "request_id": "note-001"}, ensure_ascii=False),
            )
            print(f"   第 {i + 1} 次：{text_of(result)}")
        lines = notes.NOTES_PATH.read_text(encoding="utf-8").splitlines()
        print(f"   文件里有 {len(lines)} 条记录\n")

        print("③ 换一个 request_id：确实是新请求，正常写入")
        result = dispatch(
            "append_note",
            json.dumps({"text": "后天续保", "request_id": "note-002"}, ensure_ascii=False),
        )
        print(f"   {text_of(result)}")
        lines = notes.NOTES_PATH.read_text(encoding="utf-8").splitlines()
        print(f"   文件里有 {len(lines)} 条记录")

        print(
            "\n结论：幂等的关键不是「内容去重」，而是调用方给一个稳定的 request_id。\n"
            "本演示用的是文件读写，多进程并发下仍可能重复；\n"
            "生产环境靠数据库唯一索引兜底，把 request_id 设为 UNIQUE。"
        )


if __name__ == "__main__":
    main()
