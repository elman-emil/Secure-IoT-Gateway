"""Authentication with JWT tokens from Authentik (or Keycloak).

Kong checks tokens before requests reach this API. This module checks them again
inside the backend (defense in depth) and reads the user's roles.
With AUTH_ENABLED=false (local development) every request is a "dev" user.
"""
from dataclasses import dataclass, field

import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.config import settings

bearer = HTTPBearer(auto_error=False)
_jwks_client: jwt.PyJWKClient | None = None


@dataclass
class User:
    username: str
    roles: set[str] = field(default_factory=set)


def _roles_from_claims(claims: dict) -> set[str]:
    roles = set(claims.get("groups", []))  # Authentik
    roles |= set(claims.get("roles", []))
    roles |= set(claims.get("realm_access", {}).get("roles", []))  # Keycloak
    return {str(r).lower() for r in roles}


def get_current_user(
    creds: HTTPAuthorizationCredentials | None = Depends(bearer),
) -> User:
    if not settings.auth_enabled:
        return User(username="dev", roles={"admin", "operator", "viewer"})

    if creds is None:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Missing token",
                            headers={"WWW-Authenticate": "Bearer"})

    global _jwks_client
    if _jwks_client is None:
        _jwks_client = jwt.PyJWKClient(settings.jwks_url)

    try:
        key = _jwks_client.get_signing_key_from_jwt(creds.credentials).key
        claims = jwt.decode(
            creds.credentials,
            key,
            algorithms=["RS256", "ES256"],
            audience=settings.jwt_audience or None,
            issuer=settings.jwt_issuer or None,
            options={"verify_aud": bool(settings.jwt_audience)},
        )
    except jwt.PyJWTError:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Invalid or expired token",
                            headers={"WWW-Authenticate": "Bearer"})

    username = claims.get("preferred_username") or claims.get("sub", "unknown")
    return User(username=username, roles=_roles_from_claims(claims))


def require_command_role(user: User = Depends(get_current_user)) -> User:
    """Only admin/operator (COMMAND_ROLES) may send commands to the car."""
    if not user.roles & settings.command_roles:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Your role cannot send commands")
    return user
