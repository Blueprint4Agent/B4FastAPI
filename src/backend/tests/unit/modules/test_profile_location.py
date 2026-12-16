import asyncio
from unittest.mock import AsyncMock

import pytest

from app.modules.user.profile.exceptions import InvalidProfileLocation
from app.modules.user.profile.module import ProfileModuleImpl
from app.modules.user.profile.repository import ProfileRepository


@pytest.mark.parametrize(
    ("changes", "expected"),
    [
        ({"bio": "Hello"}, {"bio": "Hello"}),
        ({"location": "KR:11"}, {"location": "KR:11"}),
        ({"location": None}, {"location": None}),
        ({"location": "  ", "bio": "Hello"}, {"location": None, "bio": "Hello"}),
    ],
)
def test_profile_location_patch(changes, expected):
    """Scenario: only explicitly supplied locations change."""
    # Given: a module called without the HTTP form.
    repository = AsyncMock(spec=ProfileRepository)
    original = changes.copy()
    # When: the user updates their profile.
    asyncio.run(ProfileModuleImpl(repository).update_profile(1, changes))
    # Then: the repository receives normalized changes without mutating the input.
    repository.update_profile.assert_awaited_once_with(1, expected)
    assert changes == original


@pytest.mark.parametrize("value", ["US:11", " KR:11 ", " " * 101, 123])
def test_invalid_profile_location_prevents_write(value):
    """Scenario: direct module calls cannot persist unsupported locations."""
    # Given: an account module with a recording repository.
    repository = AsyncMock(spec=ProfileRepository)
    # When: a location is invalid.
    with pytest.raises(InvalidProfileLocation):
        asyncio.run(ProfileModuleImpl(repository).update_profile(1, {"location": value}))
    # Then: no write is attempted.
    repository.update_profile.assert_not_called()
