"""
Profile router.

  GET   /me/profile                       -> patient's own contact (full; own data)
  PATCH /me/profile                       -> patient updates their own phone/email
  POST  /patients/{ref}/verify-contact    -> agent/admin marks contact as verified

Patient contact updates go through this structured endpoint (not the chat
agent), so raw PII is never sent through the LLM. Every change is audit-logged.
"""

import re

from fastapi import APIRouter, Depends, HTTPException, status
from psycopg.types.json import Json
from pydantic import BaseModel

from app.auth import User, get_current_user, require_role
from app.db import get_db
from app.provisioning import ensure_patient_record

router = APIRouter(tags=["profile"])

_EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


class ProfileUpdate(BaseModel):
    phone: str | None = None
    email: str | None = None


def _patient_by_kc(db, keycloak_id: str):
    with db.cursor() as cur:
        cur.execute(
            "SELECT id, full_name, phone, email FROM patients WHERE keycloak_id = %s",
            [keycloak_id],
        )
        return cur.fetchone()


# ---------- patient: view own profile ----------

@router.get("/me/profile")
def get_my_profile(user: User = Depends(get_current_user), db=Depends(get_db)):
    if user.role != "patient":
        raise HTTPException(status.HTTP_403_FORBIDDEN,
                            "Only patients have a profile")
    ensure_patient_record(db, user)          # create on first login if needed
    row = _patient_by_kc(db, user.id)
    if not row:
        raise HTTPException(status.HTTP_404_NOT_FOUND,
                            "Patient profile not found")
    return {
        "patient_ref": row["id"],
        "full_name": row["full_name"],
        "phone": row["phone"],
        "email": row["email"],
    }


# ---------- patient: update own contact ----------

@router.patch("/me/profile")
def update_my_profile(
    body: ProfileUpdate,
    user: User = Depends(get_current_user),
    db=Depends(get_db),
):
    if user.role != "patient":
        raise HTTPException(status.HTTP_403_FORBIDDEN,
                            "Only patients can update their profile")
    row = _patient_by_kc(db, user.id)
    if not row:
        raise HTTPException(status.HTTP_404_NOT_FOUND,
                            "Patient profile not found")

    new_phone = body.phone.strip() if body.phone else row["phone"]
    new_email = body.email.strip() if body.email else row["email"]

    if new_email and not _EMAIL_RE.match(new_email):
        raise HTTPException(status.HTTP_400_BAD_REQUEST,
                            "Please enter a valid email address")
    if new_phone and len(new_phone) < 7:
        raise HTTPException(status.HTTP_400_BAD_REQUEST,
                            "Please enter a valid phone number")

    with db.cursor() as cur:
        cur.execute(
            "UPDATE patients SET phone = %s, email = %s WHERE id = %s",
            [new_phone, new_email, row["id"]],
        )
        cur.execute(
            """INSERT INTO audit_log (actor_id, actor_role, action, entity_type, entity_id, details)
               VALUES (%s, %s, %s, %s, %s, %s)""",
            [user.id, user.role, "update_contact", "patient", row["id"],
             Json({"self_service": True})],
        )
        db.commit()

    return {
        "patient_ref": row["id"],
        "full_name": row["full_name"],
        "phone": new_phone,
        "email": new_email,
    }


# ---------- agent/admin: verify a patient's contact ----------

@router.post("/patients/{patient_ref}/verify-contact")
def verify_contact(
    patient_ref: str,
    user: User = Depends(require_role("agent", "admin")),
    db=Depends(get_db),
):
    """Record that an agent confirmed the patient's contact details are correct."""
    with db.cursor() as cur:
        cur.execute(
            "SELECT id, full_name FROM patients WHERE id = %s", [patient_ref])
        row = cur.fetchone()
        if not row:
            raise HTTPException(status.HTTP_404_NOT_FOUND, "Patient not found")
        cur.execute(
            """INSERT INTO audit_log (actor_id, actor_role, action, entity_type, entity_id, details)
               VALUES (%s, %s, %s, %s, %s, %s)""",
            [user.id, user.role, "verify_contact", "patient", patient_ref,
             Json({"verified": True})],
        )
        db.commit()

    return {"patient_ref": patient_ref, "verified": True, "name": row["full_name"]}
