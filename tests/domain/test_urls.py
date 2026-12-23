import pytest

from firepole.domain.urls import canonical_url, split_links


@pytest.mark.parametrize(
    "url",
    [
        "https://youtu.be/abc123?si=xyz",
        "https://www.youtube.com/watch?v=abc123&t=10s",
        "https://m.youtube.com/watch?feature=share&v=abc123",
        "https://youtube.com/shorts/abc123?feature=share",
        "HTTPS://WWW.YOUTUBE.COM/watch?v=abc123#comments",
    ],
)
def test_youtube_variants_are_the_same_video(url: str) -> None:
    assert canonical_url(url) == canonical_url("https://www.youtube.com/watch?v=abc123")


def test_tracking_parameters_are_ignored() -> None:
    a = canonical_url("https://www.tiktok.com/@user/video/123?is_from_webapp=1&utm_source=x")
    assert a == canonical_url("https://tiktok.com/@user/video/123/")


def test_meaningful_parameters_are_kept() -> None:
    assert canonical_url("https://x.test/watch?id=1") != canonical_url("https://x.test/watch?id=2")


def test_different_youtube_videos_differ() -> None:
    assert canonical_url("https://youtu.be/aaa") != canonical_url("https://youtu.be/bbb")


def test_split_links() -> None:
    assert split_links(" https://a.test/1  https://b.test/2\nhttps://c.test/3 ") == [
        "https://a.test/1",
        "https://b.test/2",
        "https://c.test/3",
    ]
    assert split_links("   ") == []
