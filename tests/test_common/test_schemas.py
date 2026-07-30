from __future__ import annotations

import pytest
from pydantic import ValidationError

from common.schemas import Role, UserCreate, visibilities_for_role


def test_user_create_accepts_crew_and_admin():
    UserCreate(username="crew1", display_name="Crew Uno", password="password123", role=Role.CREW)
    UserCreate(username="admin1", display_name="Admin Uno", password="password123", role=Role.ADMIN)


def test_user_create_rejects_public_role():
    with pytest.raises(ValidationError, match="no asignable"):
        UserCreate(username="pub1", display_name="Publico", password="password123", role=Role.PUBLIC)


@pytest.mark.parametrize(
    ("role", "expected"),
    [
        (Role.PUBLIC, ["public"]),
        (Role.CREW, ["public", "internal"]),
        (Role.ADMIN, ["public", "internal"]),
    ],
)
def test_visibilities_for_role(role, expected):
    assert visibilities_for_role(role) == expected


def test_role_at_least():
    assert Role.ADMIN.at_least(Role.CREW)
    assert Role.CREW.at_least(Role.CREW)
    assert not Role.PUBLIC.at_least(Role.CREW)
