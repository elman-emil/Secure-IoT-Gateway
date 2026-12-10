"""Tests for role checks (no real Authentik needed)."""
import pytest
from fastapi import HTTPException

from app.security import User, _roles_from_claims, require_command_role


def test_roles_from_authentik_and_keycloak():
    assert _roles_from_claims({"groups": ["Operator"]}) == {"operator"}
    assert _roles_from_claims({"realm_access": {"roles": ["admin"]}}) == {"admin"}


def test_viewer_cannot_send_commands():
    with pytest.raises(HTTPException) as exc:
        require_command_role(User(username="v", roles={"viewer"}))
    assert exc.value.status_code == 403


def test_operator_can_send_commands():
    assert require_command_role(User(username="o", roles={"operator"})).username == "o"
