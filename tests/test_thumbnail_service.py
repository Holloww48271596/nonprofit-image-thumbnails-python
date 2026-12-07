import pytest

from src.thumbnail_service import thumbnail_plan


@pytest.mark.parametrize("kind, expected", [
    ("receipt", (640, 480)),
    ("reminder", (800, 450)),
    ("report", (1200, 675)),
])
def test_thumbnail_plan_matches_the_asset_surface(kind, expected):
    assert thumbnail_plan(kind) == expected


def test_thumbnail_plan_rejects_unknown_asset_kind():
    with pytest.raises(ValueError, match="Unsupported asset kind"):
        thumbnail_plan("donor-profile")
