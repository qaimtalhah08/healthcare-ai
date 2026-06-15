"""
Patients router (staff-facing).

  GET  /patients     -> list patients (agent/admin)
  POST /patients     -> register a new patient: creates a Keycloak login AND
                        the patients record, linked by keycloak_id (agent/admin)

This is the "reception desk" flow. Patient self-registration is handled
separately by Keycloak's own registration page + just-in-time provisioning.
"""

import uuid

from fastapi import APIRouter, Depends, HTTPException, status
from psycopg.types.json import Json
from pydantic import BaseModel

from app import keycloak_admin
from app.auth import User, require_role
from app.db import get_db

router = APIRouter(prefix="/patients", tags=["patients"])


class PatientCreate(BaseModel):
    full_name: str
    email: str
    username: str
    password: str
    phone: str | None = None
    date_of_birth: str | None = None   # YYYY-MM-DD


@router.get("")
def list_patients(
    user: User = Depends(require_role("agent", "admin")),
    db=Depends(get_db),
):
    with db.cursor() as cur:
        cur.execute(
            "SELECT id, full_name, email, phone FROM patients ORDER BY created_at DESC"
        )
        return cur.fetchall()


@router.post("", status_code=status.HTTP_201_CREATED)
def create_patient(
    body: PatientCreate,
    user: User = Depends(require_role("agent", "admin")),
    db=Depends(get_db),
):
    name = body.full_name.strip()
    if not name or not body.email or not body.username or not body.password:
        raise HTTPException(status.HTTP_400_BAD_REQUEST,
                            "full_name, email, username and password are required")

    parts = name.split(" ", 1)
    first, last = parts[0], (parts[1] if len(parts) > 1 else "")

    # 1) create the Keycloak login (with the patient role)
    try:
        kc_id = keycloak_admin.create_keycloak_user(
            body.username, body.email, first, last, body.password
        )
    except ValueError as exc:
        raise HTTPException(status.HTTP_409_CONFLICT, str(exc))
    except Exception as exc:  # Keycloak unreachable / misconfigured
        raise HTTPException(status.HTTP_502_BAD_GATEWAY,
                            f"Keycloak error: {exc}")

    # 2) create the patient record linked to that login
    patient_id = f"pat-{uuid.uuid4().hex[:8]}"
    with db.cursor() as cur:
        cur.execute(
            """INSERT INTO patients (id, full_name, email, phone, date_of_birth, keycloak_id)
               VALUES (%s, %s, %s, %s, %s, %s)""",
            [patient_id, name, body.email, body.phone or None,
             body.date_of_birth or None, kc_id],
        )
        cur.execute(
            """INSERT INTO audit_log (actor_id, actor_role, action, entity_type, entity_id, details)
               VALUES (%s, %s, %s, %s, %s, %s)""",
            [user.id, user.role, "create_patient", "patient", patient_id,
             Json({"by": "staff", "username": body.username})],
        )
        db.commit()

    return {"patient_ref": patient_id, "full_name": name, "username": body.username}
