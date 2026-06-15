"""
Repository — all database access for the MCP tools.

Tools never write raw SQL; they call these functions. This keeps DB logic
in one place and the tool definitions clean. Every write also records an
audit_log entry.

Privacy note: get_patient_summary intentionally returns NO contact details
or medical notes, so raw PHI never flows back to the LLM via a tool result.
"""

import os
import uuid

from psycopg.rows import dict_row
from psycopg.types.json import Json
from psycopg_pool import ConnectionPool

DATABASE_URL = os.environ["DATABASE_URL"]

pool = ConnectionPool(
    conninfo=DATABASE_URL,
    min_size=1,
    max_size=5,
    open=True,
    kwargs={"row_factory": dict_row},
)


def _audit(cur, action, entity_type, entity_id, details):
    """Insert an audit row. actor is the AI agent here (system)."""
    cur.execute(
        """INSERT INTO audit_log (actor_id, actor_role, action, entity_type, entity_id, details)
           VALUES (%s, %s, %s, %s, %s, %s)""",
        [None, "system", action, entity_type, entity_id, Json(details)],
    )


# ---------- reads ----------

def get_available_slots(doctor_id: str | None = None, limit: int = 10) -> list[dict]:
    sql = """
        SELECT s.id, s.start_time, s.end_time,
               d.id AS doctor_id, d.full_name AS doctor_name, d.specialization
        FROM appointment_slots s
        JOIN doctors d ON d.id = s.doctor_id
        WHERE s.is_booked = FALSE
    """
    params: list = []
    if doctor_id:
        sql += " AND s.doctor_id = %s"
        params.append(doctor_id)
    sql += " ORDER BY s.start_time LIMIT %s"
    params.append(limit)

    with pool.connection() as conn, conn.cursor() as cur:
        cur.execute(sql, params)
        rows = cur.fetchall()

    for r in rows:                       # make datetimes JSON-friendly
        r["start_time"] = r["start_time"].isoformat()
        r["end_time"] = r["end_time"].isoformat()
    return rows


def get_patient_summary(patient_id: str) -> dict | None:
    """Minimal, privacy-safe summary (no phone/email/medical note)."""
    with pool.connection() as conn, conn.cursor() as cur:
        cur.execute(
            "SELECT id, full_name, date_of_birth FROM patients WHERE id = %s",
            [patient_id],
        )
        row = cur.fetchone()
    if row:
        row["date_of_birth"] = row["date_of_birth"].isoformat()
    return row


# ---------- masked contact (patient-facing) ----------

_MASK = "*"


def _mask_phone(phone: str) -> str:
    """Show only the last 4 digits: +447700900001 -> *********0001"""
    if not phone or len(phone) <= 4:
        return phone
    return _MASK * (len(phone) - 4) + phone[-4:]


def _mask_email(email: str) -> str:
    """Show only the first 3 characters: emily.carter@x.com -> emi***@x.com"""
    if not email or "@" not in email:
        return email
    local, domain = email.split("@", 1)
    keep = local[:3]
    return f"{keep}{_MASK * 3}@{domain}"


def get_patient_contact_masked(patient_id: str) -> dict | None:
    """
    The patient's own contact details, MASKED for safe display.

    Phone -> last 4 digits only; email -> first 3 characters only. Used when a
    patient asks what contact details the clinic holds for them. Full PII never
    leaves the database.
    """
    with pool.connection() as conn, conn.cursor() as cur:
        cur.execute(
            "SELECT id, full_name, phone, email FROM patients WHERE id = %s",
            [patient_id],
        )
        row = cur.fetchone()
    if not row:
        return None
    return {
        "patient_id": row["id"],
        "full_name": row["full_name"],
        "phone": _mask_phone(row["phone"]),
        "email": _mask_email(row["email"]),
    }


# ---------- writes ----------

def create_appointment(patient_id: str, slot_id: str) -> dict:
    appointment_id = f"apt-{uuid.uuid4().hex[:8]}"
    with pool.connection() as conn, conn.cursor() as cur:
        # FOR UPDATE locks this slot row until commit, so two concurrent
        # bookings of the same slot are serialized (no double-booking).
        cur.execute(
            "SELECT is_booked FROM appointment_slots WHERE id = %s FOR UPDATE",
            [slot_id],
        )
        slot = cur.fetchone()
        if slot is None:
            return {"error": "slot not found"}
        if slot["is_booked"]:
            return {"error": "slot already booked"}

        cur.execute(
            """INSERT INTO appointments (id, patient_id, slot_id, status)
               VALUES (%s, %s, %s, 'pending')""",
            [appointment_id, patient_id, slot_id],
        )
        cur.execute(
            "UPDATE appointment_slots SET is_booked = TRUE WHERE id = %s", [slot_id])
        _audit(cur, "create_appointment", "appointment",
               appointment_id, {"slot_id": slot_id})
        conn.commit()

    return {"appointment_id": appointment_id, "status": "pending"}


def create_ticket(patient_id: str, subject: str, description: str,
                  priority: str = "medium") -> dict:
    ticket_id = f"tkt-{uuid.uuid4().hex[:8]}"
    with pool.connection() as conn, conn.cursor() as cur:
        cur.execute(
            """INSERT INTO tickets (id, patient_id, subject, description, priority, status)
               VALUES (%s, %s, %s, %s, %s, 'open')""",
            [ticket_id, patient_id, subject, description, priority],
        )
        _audit(cur, "create_ticket", "ticket", ticket_id,
               {"priority": priority, "source": "ai_agent"})
        conn.commit()

    return {"ticket_id": ticket_id, "status": "open"}
