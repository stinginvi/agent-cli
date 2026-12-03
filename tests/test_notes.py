import json

import pytest

import tools  # noqa: F401
import tools.notes as notes
from tools.registry import dispatch


@pytest.fixture
def note_file(tmp_path, monkeypatch):
    path = tmp_path / "notes.jsonl"
    monkeypatch.setattr(notes, "NOTES_PATH", path)
    return path


def call(text: str, request_id: str) -> dict:
    return dispatch("append_note", json.dumps({"text": text, "request_id": request_id}))


def test_同一request_id只写一次(note_file):
    first = call("明天交保费", "note-001")
    second = call("明天交保费", "note-001")

    assert first["data"]["duplicated"] is False
    assert second["data"]["duplicated"] is True
    assert len(note_file.read_text(encoding="utf-8").splitlines()) == 1


def test_重复调用返回第一次的结果(note_file):
    first = call("明天交保费", "note-001")
    second = call("内容完全不同也不影响", "note-001")

    assert second["data"]["record"]["text"] == "明天交保费"
    assert second["data"]["record"] == first["data"]["record"]


def test_不同request_id各写一条(note_file):
    call("明天交保费", "note-001")
    call("后天续保", "note-002")

    assert len(note_file.read_text(encoding="utf-8").splitlines()) == 2


def test_相同文本不同request_id写两条(note_file):
    # 用户真的可能想把同一句话记两次，所以去重键不能是文本
    call("买牛奶", "note-001")
    call("买牛奶", "note-002")

    assert len(note_file.read_text(encoding="utf-8").splitlines()) == 2


def test_空request_id被校验拦下(note_file):
    result = call("明天交保费", "")
    assert result["ok"] is False
    assert "request_id" in result["error"]
    assert not note_file.exists()


def test_超长文本被校验拦下(note_file):
    result = call("长" * 501, "note-001")
    assert result["ok"] is False
    assert "text" in result["error"]
