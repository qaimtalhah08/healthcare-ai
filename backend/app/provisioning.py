"""
Just-in-time patient provisioning.

A self-registered patient has a Keycloak account but no `patients` row on their
first login. ensure_patient_record creates that row from the token's name/email
claims (phone and date of birth are left NULL — the patient completes them later
via the "My details" form). Idempotent: returns the existing id if already there.
"""

import uuid

from psycopg.types.json import Json

from app.auth import User


def ensure_patient_record(db, user: User) -> str | None:
    """Return the patient's id, creating the record on first login if needed."""
    if user.role != "patient":
        return None

    with db.cursor() as cur:
        cur.execute(
            "SELECT id FROM patients WHERE keycloak_id = %s", [user.id])
        row = cur.fetchone()
        if row:
            return row["id"]

        patient_id = f"pat-{uuid.uuid4().hex[:8]}"
        full_name = (user.name or user.username or "New Patient").strip()
        email = user.email or ""

        cur.execute(
            """INSERT INTO patients (id, full_name, email, keycloak_id)
               VALUES (%s, %s, %s, %s)""",
            [patient_id, full_name, email, user.id],
        )
        cur.execute(
            """INSERT INTO audit_log (actor_id, actor_role, action, entity_type, entity_id, details)
               VALUES (%s, %s, %s, %s, %s, %s)""",
            [user.id, user.role, "register_patient", "patient", patient_id,
             Json({"self_service": True})],
        )
        db.commit()
        return patient_id
