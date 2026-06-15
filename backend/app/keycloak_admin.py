"""
Keycloak Admin API helper.

Used by the staff "Register patient" flow to create a login account for a new
patient (Keycloak user + 'patient' role). Talks to Keycloak over the internal
docker network using the admin credentials.
"""

import httpx

from app.config import settings

_TIMEOUT = 10


def _admin_token() -> str:
    url = f"{settings.KEYCLOAK_URL}/realms/master/protocol/openid-connect/token"
    resp = httpx.post(
        url,
        data={
            "grant_type": "password",
            "client_id": "admin-cli",
            "username": settings.KC_ADMIN_USER,
            "password": settings.KC_ADMIN_PASSWORD,
        },
        timeout=_TIMEOUT,
    )
    resp.raise_for_status()
    return resp.json()["access_token"]


def create_keycloak_user(
    username: str,
    email: str,
    first_name: str,
    last_name: str,
    password: str,
    role: str = "patient",
) -> str:
    """Create a Keycloak user with the given realm role. Returns the new user id."""
    token = _admin_token()
    headers = {"Authorization": f"Bearer {token}"}
    base = f"{settings.KEYCLOAK_URL}/admin/realms/{settings.KEYCLOAK_REALM}"

    # 1) create the user
    resp = httpx.post(
        f"{base}/users",
        headers=headers,
        json={
            "username": username,
            "email": email,
            "firstName": first_name,
            "lastName": last_name,
            "enabled": True,
            "emailVerified": True,
            "credentials": [
                {"type": "password", "value": password, "temporary": False}
            ],
        },
        timeout=_TIMEOUT,
    )
    if resp.status_code == 409:
        raise ValueError("A user with that username or email already exists")
    resp.raise_for_status()

    # 2) look up the new user's id
    r = httpx.get(
        f"{base}/users",
        headers=headers,
        params={"username": username, "exact": "true"},
        timeout=_TIMEOUT,
    )
    r.raise_for_status()
    users = r.json()
    if not users:
        raise RuntimeError("User was created but could not be found")
    user_id = users[0]["id"]

    # 3) assign the requested realm role
    rr = httpx.get(f"{base}/roles/{role}", headers=headers, timeout=_TIMEOUT)
    rr.raise_for_status()
    role_obj = rr.json()
    httpx.post(
        f"{base}/users/{user_id}/role-mappings/realm",
        headers=headers,
        json=[{"id": role_obj["id"], "name": role_obj["name"]}],
        timeout=_TIMEOUT,
    ).raise_for_status()

    return user_id
