from pathlib import Path

import pytest

from firepole.domain.naming import (
    MAX_TITLE_LENGTH,
    is_partial_of,
    max_title_length,
    sanitize_title,
    unique_base,
)


def test_sanitize_invalid_chars() -> None:
    assert sanitize_title('a<b>c:d"e/f\\g|h?i*j') == "a_b_c_d_e_f_g_h_i_j"


def test_sanitize_control_chars_and_spaces() -> None:
    assert sanitize_title("a\tb\n  c") == "a_b_ c"


def test_sanitize_reserved() -> None:
    assert sanitize_title("con") == "_con"
    assert sanitize_title("COM1") == "_COM1"
    assert sanitize_title("Console") == "Console"


def test_sanitize_empty_and_long() -> None:
    assert sanitize_title("") == "video"
    assert sanitize_title(None) == "video"
    assert sanitize_title("...") == "video"
    assert len(sanitize_title("x" * 300)) == 150
    assert sanitize_title("abc. . ") == "abc"


def test_unique_base() -> None:
    assert unique_base("Song", ["Song.mp4", "song (2).mp3"]) == "Song (3)"
    assert unique_base("Song", []) == "Song"
    assert unique_base("Song", ["Songbook.mp4"]) == "Song"


@pytest.mark.parametrize(
    "name",
    [
        "Video (2).mp4.part",
        "Video (2).part",
        "Video (2).f137.mp4",
        "Video (2).f251.webm.part",
        "Video (2).mp4.ytdl",
        "Video (2).temp.mp4",
        "Video (2).mp4.part-Frag12",
        "Video (2).mp4.part-Frag12.part",
        "video (2).MP4.PART",
    ],
)
def test_is_partial_of_true(name: str) -> None:
    assert is_partial_of("Video (2)", name)


@pytest.mark.parametrize(
    "name",
    ["Video.mp4", "Video (2).mp4.part", "Video.mp4.bak", "OtherVideo.mp4.part", "Video.mp3"],
)
def test_is_partial_of_false(name: str) -> None:
    assert not is_partial_of("Video", name)


@pytest.mark.parametrize("title", ["Aux. The Movie", "nul.tar.gz", "COM1 .x", "con"])
def test_sanitize_reserved_name_before_first_dot(title: str) -> None:
    assert sanitize_title(title).startswith("_")


def test_sanitize_respects_max_length() -> None:
    assert len(sanitize_title("a" * 300, max_length=40)) == 40


def test_max_title_length_leaves_room_in_windows_paths() -> None:
    assert max_title_length(Path("C:/Users/me/Videos/Firepole")) == MAX_TITLE_LENGTH
    long_folder = Path("C:/" + "x" * 180)
    assert len(str(long_folder)) + 1 + max_title_length(long_folder) + 30 <= 250
    assert max_title_length(Path("C:/" + "x" * 400)) == 20
