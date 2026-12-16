import pytest

from app.modules.user.common.domain.nickname import Nickname
from app.modules.user.common.exceptions import InvalidNickname


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("최혁", "최혁"),
        ("  John   Doe ", "John Doe"),
        ("Jean-Pierre", "Jean-Pierre"),
        ("O'Connor", "O'Connor"),
        ("hyuk_01.", "hyuk_01."),
        ("山田太郎", "山田太郎"),
        ("नमस्ते", "नमस्ते"),
        ("1234", "1234"),
        ("Jose\u0301", "José"),
        ("  " + "a" * 50, "a" * 50),
    ],
)
def test_normalized_nickname(raw, expected):
    """Scenario: multilingual names compare by normalized value."""
    # Given / When / Then: equivalent inputs produce an identical value.
    assert Nickname(raw) == Nickname(expected)
    assert Nickname(raw).value == expected


@pytest.mark.parametrize(
    "raw",
    [
        None,
        "",
        "   ",
        " 홍 ",
        "a" * 51,
        "._- '",
        "홍길동🔥",
        "A1️⃣",
        "A\nB",
        "AB\t",
        "A\x00B",
        "A\u200bB",
        "<script>",
        "a@b",
        "User#1",
    ],
)
def test_invalid_nickname(raw):
    """Scenario: invalid names fail independently of the HTTP form."""
    # Given / When / Then: invalid characters or lengths prevent construction.
    with pytest.raises(InvalidNickname):
        Nickname(raw)
