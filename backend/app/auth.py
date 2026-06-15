"""
Authentication & authorization.

- Verifies the incoming JWT's signature using Keycloak's public keys (JWKS).
- Extracts the user's role (admin > agent > patient).
- Provides `get_current_user` (who are you?) and `require_role` (are you allowed?).

Routers use these as FastAPI dependencies:
    user = Depends(get_current_user)                  # any logged-in user
    user = Depends(require_role("agent", "admin"))    # only these roles
"""

import httpx
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from jose import JWTError, jwt
from pydantic import BaseModel

from app.config import settings

bearer = HTTPBearer()

# Our app roles, highest authority first.
ROLE_PRIORITY = ["admin", "agent", "doctor", "patient"]


class User(BaseModel):
    # Keycloak subject id (matches patients.keycloak_id)
    id: str
    username: str | None = None
    email: str | None = None
    name: str | None = None
    role: str                # admin | agent | patient


# ---------- JWKS (Keycloak public signing keys) ----------

_jwks_cache: dict | None = None


def _get_jwks() -> dict:
    """Fetch and cache Keycloak's JWKS (public keys used to verify JWTs)."""
    global _jwks_cache
    if _jwks_cache is None:
        resp = httpx.get(settings.KEYCLOAK_JWKS_URL, timeout=10)
        resp.raise_for_status()
        _jwks_cache = resp.json()
    return _jwks_cache


def _resolve_role(claims: dict) -> str:
    """Pick the highest-priority role from the token's realm roles."""
    roles = claims.get("realm_access", {}).get("roles", [])
    for role in ROLE_PRIORITY:
        if role in roles:
            return role
    raise HTTPException(
        status_code=status.HTTP_403_FORBIDDEN,
        detail="No valid role (admin/agent/patient) assigned to user",
    )


# ---------- dependencies ----------

def get_current_user(
    cred: HTTPAuthorizationCredentials = Depends(bearer),
) -> User:
    """Validate the JWT and return the current user."""
    token = cred.credentials
    try:
        header = jwt.get_unverified_header(token)
        jwks = _get_jwks()
        key = next((k for k in jwks["keys"]
                   if k["kid"] == header.get("kid")), None)
        if key is None:
            raise HTTPException(status.HTTP_401_UNAUTHORIZED,
                                "Signing key not found")

        # NOTE (dev): audience/issuer checks relaxed because Keycloak's internal
        # docker host differs from the browser host. In production set KC_HOSTNAME
        # and verify both `aud` and `iss`.
        claims = jwt.decode(
            token,
            key,
            algorithms=["RS256"],
            options={"verify_aud": False},
        )
    except JWTError as exc:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED,
                            f"Invalid token: {exc}")

    return User(
        id=claims.get("sub"),
        username=claims.get("preferred_username"),
        email=claims.get("email"),
        name=claims.get("name") or " ".join(
            p for p in [claims.get("given_name"), claims.get("family_name")] if p
        ) or None,
        role=_resolve_role(claims),
    )


def require_role(*allowed_roles: str):
    """Dependency factory: allow only the given roles."""
    def checker(user: User = Depends(get_current_user)) -> User:
        if user.role not in allowed_roles:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Requires role: {', '.join(allowed_roles)}",
            )
        return user
    return checker
