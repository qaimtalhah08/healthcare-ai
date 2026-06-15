"""
Bookings router — direct REST endpoints (used by dashboards, not the agent).

  GET  /bookings/slots             -> available appointment slots
  GET  /bookings                   -> appointments (with role-based masking)
  POST /bookings/{id}/confirm      -> finalize a pending booking (agent/admin)
  POST /bookings/{id}/cancel       -> cancel a booking (agent/admin)
  POST /bookings/{id}/notify       -> send a follow-up email to the patient
"""

from fastapi import APIRouter, Depends, HTTPException, status
from psycopg.types.json import Json

from app import pii
from app.auth import User, get_current_user, require_role
from app.db import get_db

router = APIRouter(prefix="/bookings", tags=["bookings"])


# ---------- available slots ----------

@router.get("/slots")
def list_slots(
    doctor_id: str | None = None,
    user: User = Depends(get_current_user),
    db=Depends(get_db),
):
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
    sql += " ORDER BY s.start_time"

    with db.cursor() as cur:
        cur.execute(sql, params)
        return cur.fetchall()


# ---------- list appointments ----------

@router.get("")
def list_bookings(user: User = Depends(get_current_user), db=Depends(get_db)):
    sql = """
        SELECT a.id, a.status, a.created_at,
               sl.start_time, sl.end_time,
               d.full_name AS doctor_name,
               p.id AS patient_ref,
               p.full_name AS patient_name,
               p.phone AS patient_phone,
               p.email AS patient_email,
               p.date_of_birth AS patient_dob
        FROM appointments a
        JOIN appointment_slots sl ON sl.id = a.slot_id
        JOIN doctors d ON d.id = sl.doctor_id
        JOIN patients p ON p.id = a.patient_id
    """
    params: list = []
    if user.role == "patient":          # patient sees only their own
        sql += " WHERE p.keycloak_id = %s"
        params.append(user.id)
    sql += " ORDER BY a.created_at DESC"

    with db.cursor() as cur:
        cur.execute(sql, params)
        rows = cur.fetchall()

    return [pii.mask_patient_contact(r, user.role) for r in rows]


# ---------- confirm (human-in-the-loop finalize) ----------

@router.post("/{appointment_id}/confirm")
def confirm_booking(
    appointment_id: str,
    user: User = Depends(require_role("agent", "admin")),
    db=Depends(get_db),
):
    with db.cursor() as cur:
        cur.execute(
            "SELECT id, slot_id, status FROM appointments WHERE id = %s",
            [appointment_id],
        )
        appt = cur.fetchone()
        if not appt:
            raise HTTPException(status.HTTP_404_NOT_FOUND,
                                "Appointment not found")
        if appt["status"] != "pending":
            raise HTTPException(
                status.HTTP_400_BAD_REQUEST,
                f"Cannot confirm an appointment that is '{appt['status']}'",
            )

        cur.execute(
            "UPDATE appointments SET status='confirmed', confirmed_by=%s WHERE id=%s",
            [user.id, appointment_id],
        )
        cur.execute(
            "UPDATE appointment_slots SET is_booked=TRUE WHERE id=%s",
            [appt["slot_id"]],
        )
        cur.execute(
            """INSERT INTO audit_log (actor_id, actor_role, action, entity_type, entity_id, details)
               VALUES (%s, %s, %s, %s, %s, %s)""",
            [user.id, user.role, "confirm_appointment", "appointment",
             appointment_id, Json({"confirmed": True})],
        )
        db.commit()

    return {"id": appointment_id, "status": "confirmed", "confirmed_by": user.id}


# ---------- cancel ----------

@router.post("/{appointment_id}/cancel")
def cancel_booking(
    appointment_id: str,
    user: User = Depends(require_role("agent", "admin")),
    db=Depends(get_db),
):
    with db.cursor() as cur:
        cur.execute(
            "SELECT id, slot_id, status FROM appointments WHERE id = %s",
            [appointment_id],
        )
        appt = cur.fetchone()
        if not appt:
            raise HTTPException(status.HTTP_404_NOT_FOUND,
                                "Appointment not found")

        cur.execute(
            "UPDATE appointments SET status='cancelled' WHERE id=%s",
            [appointment_id],
        )
        cur.execute(
            "UPDATE appointment_slots SET is_booked=FALSE WHERE id=%s",
            [appt["slot_id"]],
        )
        cur.execute(
            """INSERT INTO audit_log (actor_id, actor_role, action, entity_type, entity_id, details)
               VALUES (%s, %s, %s, %s, %s, %s)""",
            [user.id, user.role, "cancel_appointment", "appointment",
             appointment_id, Json({"reason": "agent_action"})],
        )
        db.commit()

    return {"id": appointment_id, "status": "cancelled"}


# ---------- send follow-up email ----------

@router.post("/{appointment_id}/notify")
def notify_booking(
    appointment_id: str,
    user: User = Depends(require_role("agent", "admin")),
    db=Depends(get_db),
):
    """Send a follow-up email to the patient about this appointment.

    The backend looks up the real email server-side and 'sends' it (simulated
    here; plug in SMTP in production). Logged to the audit trail.
    """
    with db.cursor() as cur:
        cur.execute(
            """SELECT p.full_name, p.email
               FROM appointments a JOIN patients p ON p.id = a.patient_id
               WHERE a.id = %s""",
            [appointment_id],
        )
        row = cur.fetchone()
        if not row:
            raise HTTPException(status.HTTP_404_NOT_FOUND,
                                "Appointment not found")

        # --- simulated email send (replace with SMTP / provider) ---
        print(f"[follow-up] appointment {appointment_id} -> {row['email']}")

        cur.execute(
            """INSERT INTO audit_log (actor_id, actor_role, action, entity_type, entity_id, details)
               VALUES (%s, %s, %s, %s, %s, %s)""",
            [user.id, user.role, "send_followup", "appointment",
             appointment_id, Json({"channel": "email"})],
        )
        db.commit()

    return {"sent": True, "to_name": row["full_name"], "to_email": row["email"]}


# ---------- delete (admin only) ----------

@router.delete("/{appointment_id}")
def delete_booking(
    appointment_id: str,
    user: User = Depends(require_role("admin")),
    db=Depends(get_db),
):
    """Permanently remove an appointment (admin only). Frees its slot."""
    with db.cursor() as cur:
        cur.execute("SELECT slot_id FROM appointments WHERE id = %s", [
                    appointment_id])
        appt = cur.fetchone()
        if not appt:
            raise HTTPException(status.HTTP_404_NOT_FOUND,
                                "Appointment not found")

        cur.execute("DELETE FROM appointments WHERE id = %s", [appointment_id])
        cur.execute("UPDATE appointment_slots SET is_booked=FALSE WHERE id=%s", [
                    appt["slot_id"]])
        cur.execute(
            """INSERT INTO audit_log (actor_id, actor_role, action, entity_type, entity_id, details)
               VALUES (%s, %s, %s, %s, %s, %s)""",
            [user.id, user.role, "delete_appointment",
                "appointment", appointment_id, Json({})],
        )
        db.commit()

    return {"id": appointment_id, "deleted": True}
