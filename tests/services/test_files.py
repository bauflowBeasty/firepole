from pathlib import Path

from firepole.services.files import delete_partials, ensure_folder, existing_names


def test_delete_partials_keeps_finished(tmp_path: Path) -> None:
    for name in ["Video.mp4", "Video.f137.mp4.part", "Video (2).mp4.part"]:
        (tmp_path / name).write_text("x")
    assert delete_partials(tmp_path, "Video") == 1
    assert sorted(p.name for p in tmp_path.iterdir()) == ["Video (2).mp4.part", "Video.mp4"]


def test_delete_partials_missing_folder(tmp_path: Path) -> None:
    assert delete_partials(tmp_path / "nope", "Video") == 0


def test_existing_names(tmp_path: Path) -> None:
    (tmp_path / "a.mp4").write_text("x")
    assert existing_names(tmp_path) == ["a.mp4"]
    assert existing_names(tmp_path / "nope") == []


def test_ensure_folder(tmp_path: Path) -> None:
    target = tmp_path / "a" / "b"
    ensure_folder(target)
    assert target.is_dir()
