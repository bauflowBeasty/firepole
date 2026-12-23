import json
from datetime import UTC, datetime
from pathlib import Path

from firepole.domain.models import Quality, new_item
from firepole.domain.serialization import item_to_dict
from firepole.services.repositories import JsonFile, JsonQueueRepository

NOW = datetime(2026, 12, 4, tzinfo=UTC)


def test_json_file_missing_returns_none(tmp_path: Path) -> None:
    assert JsonFile(tmp_path / "a.json").read() is None


def test_json_file_atomic_write_roundtrip(tmp_path: Path) -> None:
    file = JsonFile(tmp_path / "sub" / "a.json")
    file.write({"x": [1, "ñ"]})
    assert file.read() == {"x": [1, "ñ"]}
    assert not (tmp_path / "sub" / "a.json.tmp").exists()


def test_json_file_corrupt_makes_backup(tmp_path: Path) -> None:
    path = tmp_path / "queue.json"
    path.write_text("{nope", encoding="utf-8")
    assert JsonFile(path).read() is None
    assert (tmp_path / "queue.json.bak").read_text(encoding="utf-8") == "{nope"


def test_queue_repository_roundtrip(tmp_path: Path) -> None:
    repo = JsonQueueRepository(JsonFile(tmp_path / "queue.json"))
    items = [
        new_item("https://x.test/1", Quality.BEST, tmp_path, 0, NOW),
        new_item("https://x.test/2", Quality.AUDIO_MP3, tmp_path, 1, NOW),
    ]
    repo.save(items)
    assert repo.load() == items


def test_queue_repository_skips_invalid_items(tmp_path: Path) -> None:
    valid = new_item("https://x.test/1", Quality.BEST, tmp_path, 0, NOW)
    path = tmp_path / "queue.json"
    path.write_text(
        json.dumps({"version": 1, "items": [{"bad": 1}, item_to_dict(valid)]}), encoding="utf-8"
    )
    assert JsonQueueRepository(JsonFile(path)).load() == [valid]


def test_queue_repository_unexpected_shape(tmp_path: Path) -> None:
    path = tmp_path / "queue.json"
    path.write_text("[1, 2]", encoding="utf-8")
    assert JsonQueueRepository(JsonFile(path)).load() == []


def test_json_file_invalid_bytes_makes_backup(tmp_path: Path) -> None:
    path = tmp_path / "settings.json"
    path.write_bytes(b'{"a": "\xff\xfe"}')
    assert JsonFile(path).read() is None
    assert (tmp_path / "settings.json.bak").exists()


def test_queue_repository_backs_up_before_dropping_data(tmp_path: Path) -> None:
    path = tmp_path / "queue.json"
    path.write_text(json.dumps({"version": 1, "items": [{"bad": 1}]}), encoding="utf-8")
    assert JsonQueueRepository(JsonFile(path)).load() == []
    assert json.loads((tmp_path / "queue.json.bak").read_text(encoding="utf-8"))["items"]


def test_queue_repository_backs_up_unknown_version(tmp_path: Path) -> None:
    path = tmp_path / "queue.json"
    path.write_text(json.dumps({"version": 2, "entries": []}), encoding="utf-8")
    assert JsonQueueRepository(JsonFile(path)).load() == []
    assert (tmp_path / "queue.json.bak").exists()
