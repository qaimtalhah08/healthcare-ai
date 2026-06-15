"""
Doctors router.

Staff (admin):
  POST /doctors                 -> register a doctor (Keycloak login + record)
  GET  /doctors                 -> list doctors

Doctor (self-service):
  GET    /doctor/me             -> own profile + patient/appointment counts
  GET    /doctor/slots          -> own availability slots
  POST   /doctor/slots          -> add an availability slot
  DELETE /doctor/slots/{id}     -> remove an unbooked slot
  GET    /doctor/appointments   -> own appointments (patient name + time)
"""

import uuid
from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, status
from psycopg.types.json import Json
from pydantic import BaseModel

from app import keycloak_admin
from app.auth import User, get_current_user, require_role
from app.db import get_db

router = APIRouter(tags=["doctors"])


# ============================================================
# Staff: register / list doctors
# ============================================================

class DoctorCreate(BaseModel):
    full_name: str
    specialization: str
    email: str
    username: str
    password: str
    room_no: str | None = None


@router.post("/doctors", status_code=status.HTTP_201_CREATED)
def create_doctor(
    body: DoctorCreate,
    user: User = Depends(require_role("admin")),
    db=Depends(get_db),
):
    name = body.full_name.strip()
    if not (name and body.specialization and body.email and body.username and body.password):
        raise HTTPException(status.HTTP_400_BAD_REQUEST,
                            "full_name, specialization, email, username and password are required")

    parts = name.split(" ", 1)
    first, last = parts[0], (parts[1] if len(parts) > 1 else "")

    try:
        kc_id = keycloak_admin.create_keycloak_user(
            body.username, body.email, first, last, body.password, role="doctor"
        )
    except ValueError as exc:
        raise HTTPException(status.HTTP_409_CONFLICT, str(exc))
    except Exception as exc:
        raise HTTPException(status.HTTP_502_BAD_GATEWAY,
                            f"Keycloak error: {exc}")

    doctor_id = f"doc-{uuid.uuid4().hex[:8]}"
    with db.cursor() as cur:
        cur.execute(
            """INSERT INTO doctors (id, full_name, specialization, room_no, keycloak_id)
               VALUES (%s, %s, %s, %s, %s)""",
            [doctor_id, name, body.specialization, body.room_no or None, kc_id],
        )
        cur.execute(
            """INSERT INTO audit_log (actor_id, actor_role, action, entity_type, entity_id, details)
               VALUES (%s, %s, %s, %s, %s, %s)""",
            [user.id, user.role, "create_doctor", "doctor", doctor_id,
             Json({"username": body.username})],
        )
        db.commit()

    return {"doctor_ref": doctor_id, "full_name": name, "username": body.username}


@router.get("/doctors")
def list_doctors(
    user: User = Depends(require_role("agent", "admin")),
    db=Depends(get_db),
):
    with db.cursor() as cur:
        cur.execute(
            "SELECT id, full_name, specialization, room_no FROM doctors ORDER BY full_name"
        )
        return cur.fetchall()


# ============================================================
# Doctor self-service
# ============================================================

def _doctor_by_kc(db, keycloak_id: str):
    with db.cursor() as cur:
        cur.execute(
            "SELECT id, full_name, specialization FROM doctors WHERE keycloak_id = %s",
            [keycloak_id],
        )
        return cur.fetchone()


def _require_doctor(db, user: User) -> dict:
    doc = _doctor_by_kc(db, user.id)
    if not doc:
        raise HTTPException(status.HTTP_404_NOT_FOUND,
                            "Doctor profile not found")
    return doc


@router.get("/doctor/me")
def doctor_me(user: User = Depends(require_role("doctor")), db=Depends(get_db)):
    doc = _require_doctor(db, user)
    with db.cursor() as cur:
        cur.execute(
            """SELECT COUNT(DISTINCT a.patient_id) AS patient_count,
                      COUNT(*) FILTER (WHERE a.status <> 'cancelled') AS appointment_count
               FROM appointments a
               JOIN appointment_slots s ON s.id = a.slot_id
               WHERE s.doctor_id = %s""",
            [doc["id"]],
        )
        stats = cur.fetchone()
    return {
        "id": doc["id"],
        "full_name": doc["full_name"],
        "specialization": doc["specialization"],
        "patient_count": stats["patient_count"],
        "appointment_count": stats["appointment_count"],
    }


class SlotCreate(BaseModel):
    start_time: str   # ISO, e.g. "2026-06-22T08:30"
    end_time: str


@router.get("/doctor/slots")
def my_slots(user: User = Depends(require_role("doctor")), db=Depends(get_db)):
    doc = _require_doctor(db, user)
    with db.cursor() as cur:
        cur.execute(
            """SELECT id, start_time, end_time, is_booked
               FROM appointment_slots WHERE doctor_id = %s ORDER BY start_time""",
            [doc["id"]],
        )
        return cur.fetchall()


@router.post("/doctor/slots", status_code=status.HTTP_201_CREATED)
def add_slot(
    body: SlotCreate,
    user: User = Depends(require_role("doctor")),
    db=Depends(get_db),
):
    doc = _require_doctor(db, user)
    try:
        start = datetime.fromisoformat(body.start_time)
        end = datetime.fromisoformat(body.end_time)
    except ValueError:
        raise HTTPException(status.HTTP_400_BAD_REQUEST,
                            "Invalid date/time format")
    if end <= start:
        raise HTTPException(status.HTTP_400_BAD_REQUEST,
                            "End time must be after start time")

    slot_id = f"slot-{uuid.uuid4().hex[:8]}"
    with db.cursor() as cur:
        cur.execute(
            "SELECT 1 FROM appointment_slots WHERE doctor_id = %s AND start_time = %s",
            [doc["id"], start],
        )
        if cur.fetchone():
            raise HTTPException(status.HTTP_409_CONFLICT,
                                "You already have a slot at that time")
        cur.execute(
            """INSERT INTO appointment_slots (id, doctor_id, start_time, end_time)
               VALUES (%s, %s, %s, %s)""",
            [slot_id, doc["id"], start, end],
        )
        cur.execute(
            """INSERT INTO audit_log (actor_id, actor_role, action, entity_type, entity_id, details)
               VALUES (%s, %s, %s, %s, %s, %s)""",
            [user.id, user.role, "add_slot", "slot",
                slot_id, Json({"doctor_id": doc["id"]})],
        )
        db.commit()

    return {"id": slot_id, "start_time": start.isoformat(), "end_time": end.isoformat()}


@router.delete("/doctor/slots/{slot_id}")
def remove_slot(
    slot_id: str,
    user: User = Depends(require_role("doctor")),
    db=Depends(get_db),
):
    doc = _require_doctor(db, user)
    with db.cursor() as cur:
        cur.execute(
            "SELECT is_booked FROM appointment_slots WHERE id = %s AND doctor_id = %s",
            [slot_id, doc["id"]],
        )
        row = cur.fetchone()
        if not row:
            raise HTTPException(status.HTTP_404_NOT_FOUND, "Slot not found")
        if row["is_booked"]:
            raise HTTPException(status.HTTP_400_BAD_REQUEST,
                                "Cannot remove a slot that is already booked")
        cur.execute("DELETE FROM appointment_slots WHERE id = %s", [slot_id])
        db.commit()
    return {"id": slot_id, "deleted": True}


@router.get("/doctor/appointments")
def my_appointments(user: User = Depends(require_role("doctor")), db=Depends(get_db)):
    doc = _require_doctor(db, user)
    with db.cursor() as cur:
        cur.execute(
            """SELECT a.id, a.status, s.start_time, p.full_name AS patient_name
               FROM appointments a
               JOIN appointment_slots s ON s.id = a.slot_id
               JOIN patients p ON p.id = a.patient_id
               WHERE s.doctor_id = %s
               ORDER BY s.start_time""",
            [doc["id"]],
        )
        return cur.fetchall()


# ============================================================
# Doctor: act on OWN appointments (confirm / cancel / reschedule / follow-up)
# ============================================================

def _owned_appointment(cur, doctor_id: str, appointment_id: str):
    """Return the appointment only if its slot belongs to this doctor."""
    cur.execute(
        """SELECT a.id, a.slot_id, a.status, a.patient_id
           FROM appointments a
           JOIN appointment_slots s ON s.id = a.slot_id
           WHERE a.id = %s AND s.doctor_id = %s""",
        [appointment_id, doctor_id],
    )
    return cur.fetchone()


@router.post("/doctor/appointments/{appointment_id}/confirm")
def doctor_confirm(appointment_id: str, user: User = Depends(require_role("doctor")), db=Depends(get_db)):
    doc = _require_doctor(db, user)
    with db.cursor() as cur:
        appt = _owned_appointment(cur, doc["id"], appointment_id)
        if not appt:
            raise HTTPException(status.HTTP_404_NOT_FOUND,
                                "Appointment not found")
        if appt["status"] != "pending":
            raise HTTPException(status.HTTP_400_BAD_REQUEST,
                                f"Cannot confirm a '{appt['status']}' appointment")
        cur.execute("UPDATE appointments SET status='confirmed', confirmed_by=%s WHERE id=%s",
                    [user.id, appointment_id])
        cur.execute("UPDATE appointment_slots SET is_booked=TRUE WHERE id=%s", [
                    appt["slot_id"]])
        cur.execute(
            """INSERT INTO audit_log (actor_id, actor_role, action, entity_type, entity_id, details)
               VALUES (%s,%s,%s,%s,%s,%s)""",
            [user.id, user.role, "confirm_appointment", "appointment", appointment_id, Json({})])
        db.commit()
    return {"id": appointment_id, "status": "confirmed"}


@router.post("/doctor/appointments/{appointment_id}/cancel")
def doctor_cancel(appointment_id: str, user: User = Depends(require_role("doctor")), db=Depends(get_db)):
    doc = _require_doctor(db, user)
    with db.cursor() as cur:
        appt = _owned_appointment(cur, doc["id"], appointment_id)
        if not appt:
            raise HTTPException(status.HTTP_404_NOT_FOUND,
                                "Appointment not found")
        cur.execute("UPDATE appointments SET status='cancelled' WHERE id=%s", [
                    appointment_id])
        cur.execute("UPDATE appointment_slots SET is_booked=FALSE WHERE id=%s", [
                    appt["slot_id"]])
        cur.execute(
            """INSERT INTO audit_log (actor_id, actor_role, action, entity_type, entity_id, details)
               VALUES (%s,%s,%s,%s,%s,%s)""",
            [user.id, user.role, "cancel_appointment", "appointment", appointment_id, Json({})])
        db.commit()
    return {"id": appointment_id, "status": "cancelled"}


@router.post("/doctor/appointments/{appointment_id}/notify")
def doctor_notify(appointment_id: str, user: User = Depends(require_role("doctor")), db=Depends(get_db)):
    doc = _require_doctor(db, user)
    with db.cursor() as cur:
        if not _owned_appointment(cur, doc["id"], appointment_id):
            raise HTTPException(status.HTTP_404_NOT_FOUND,
                                "Appointment not found")
        cur.execute(
            """SELECT p.full_name, p.email FROM appointments a
               JOIN patients p ON p.id = a.patient_id WHERE a.id = %s""",
            [appointment_id])
        row = cur.fetchone()
        print(f"[follow-up] doctor {doc['id']} -> {row['email']}")
        cur.execute(
            """INSERT INTO audit_log (actor_id, actor_role, action, entity_type, entity_id, details)
               VALUES (%s,%s,%s,%s,%s,%s)""",
            [user.id, user.role, "send_followup", "appointment", appointment_id, Json({"channel": "email"})])
        db.commit()
    return {"sent": True, "to_name": row["full_name"], "to_email": row["email"]}


class Reschedule(BaseModel):
    slot_id: str   # the new slot (must be an open slot owned by this doctor)


@router.post("/doctor/appointments/{appointment_id}/reschedule")
def doctor_reschedule(appointment_id: str, body: Reschedule,
                      user: User = Depends(require_role("doctor")), db=Depends(get_db)):
    doc = _require_doctor(db, user)
    with db.cursor() as cur:
        appt = _owned_appointment(cur, doc["id"], appointment_id)
        if not appt:
            raise HTTPException(status.HTTP_404_NOT_FOUND,
                                "Appointment not found")

        cur.execute("SELECT is_booked, doctor_id FROM appointment_slots WHERE id=%s FOR UPDATE",
                    [body.slot_id])
        new = cur.fetchone()
        if not new or new["doctor_id"] != doc["id"]:
            raise HTTPException(status.HTTP_400_BAD_REQUEST,
                                "That slot is not one of yours")
        if new["is_booked"]:
            raise HTTPException(status.HTTP_409_CONFLICT,
                                "That slot is already booked")

        cur.execute("UPDATE appointment_slots SET is_booked=FALSE WHERE id=%s", [
                    appt["slot_id"]])
        cur.execute(
            "UPDATE appointment_slots SET is_booked=TRUE WHERE id=%s", [body.slot_id])
        cur.execute("UPDATE appointments SET slot_id=%s, status='pending' WHERE id=%s",
                    [body.slot_id, appointment_id])
        cur.execute(
            """INSERT INTO audit_log (actor_id, actor_role, action, entity_type, entity_id, details)
               VALUES (%s,%s,%s,%s,%s,%s)""",
            [user.id, user.role, "reschedule_appointment", "appointment", appointment_id,
             Json({"new_slot": body.slot_id})])
        db.commit()
    return {"id": appointment_id, "slot_id": body.slot_id, "status": "pending"}


@router.patch("/doctor/slots/{slot_id}")
def doctor_edit_slot(slot_id: str, body: SlotCreate,
                     user: User = Depends(require_role("doctor")), db=Depends(get_db)):
    doc = _require_doctor(db, user)
    try:
        start = datetime.fromisoformat(body.start_time)
        end = datetime.fromisoformat(body.end_time)
    except ValueError:
        raise HTTPException(status.HTTP_400_BAD_REQUEST,
                            "Invalid date/time format")
    if end <= start:
        raise HTTPException(status.HTTP_400_BAD_REQUEST,
                            "End time must be after start time")
    with db.cursor() as cur:
        cur.execute("SELECT is_booked FROM appointment_slots WHERE id=%s AND doctor_id=%s",
                    [slot_id, doc["id"]])
        row = cur.fetchone()
        if not row:
            raise HTTPException(status.HTTP_404_NOT_FOUND, "Slot not found")
        if row["is_booked"]:
            raise HTTPException(status.HTTP_400_BAD_REQUEST,
                                "Cannot edit a booked slot")
        cur.execute("UPDATE appointment_slots SET start_time=%s, end_time=%s WHERE id=%s",
                    [start, end, slot_id])
        db.commit()
    return {"id": slot_id, "start_time": start.isoformat(), "end_time": end.isoformat()}


# ============================================================
# Admin: manage ANY doctor's rota
# ============================================================

@router.get("/doctors/{doctor_ref}/slots")
def admin_list_slots(doctor_ref: str, user: User = Depends(require_role("agent", "admin")), db=Depends(get_db)):
    with db.cursor() as cur:
        cur.execute(
            "SELECT id, start_time, end_time, is_booked FROM appointment_slots WHERE doctor_id=%s ORDER BY start_time",
            [doctor_ref])
        return cur.fetchall()


@router.post("/doctors/{doctor_ref}/slots", status_code=status.HTTP_201_CREATED)
def admin_add_slot(doctor_ref: str, body: SlotCreate,
                   user: User = Depends(require_role("agent", "admin")), db=Depends(get_db)):
    try:
        start = datetime.fromisoformat(body.start_time)
        end = datetime.fromisoformat(body.end_time)
    except ValueError:
        raise HTTPException(status.HTTP_400_BAD_REQUEST,
                            "Invalid date/time format")
    if end <= start:
        raise HTTPException(status.HTTP_400_BAD_REQUEST,
                            "End time must be after start time")
    slot_id = f"slot-{uuid.uuid4().hex[:8]}"
    with db.cursor() as cur:
        cur.execute("SELECT 1 FROM doctors WHERE id=%s", [doctor_ref])
        if not cur.fetchone():
            raise HTTPException(status.HTTP_404_NOT_FOUND, "Doctor not found")
        cur.execute(
            "INSERT INTO appointment_slots (id, doctor_id, start_time, end_time) VALUES (%s,%s,%s,%s)",
            [slot_id, doctor_ref, start, end])
        cur.execute(
            """INSERT INTO audit_log (actor_id, actor_role, action, entity_type, entity_id, details)
               VALUES (%s,%s,%s,%s,%s,%s)""",
            [user.id, user.role, "add_slot", "slot", slot_id, Json({"doctor_id": doctor_ref})])
        db.commit()
    return {"id": slot_id, "start_time": start.isoformat(), "end_time": end.isoformat()}


@router.delete("/doctors/{doctor_ref}/slots/{slot_id}")
def admin_remove_slot(doctor_ref: str, slot_id: str,
                      user: User = Depends(require_role("agent", "admin")), db=Depends(get_db)):
    with db.cursor() as cur:
        cur.execute("SELECT is_booked FROM appointment_slots WHERE id=%s AND doctor_id=%s",
                    [slot_id, doctor_ref])
        row = cur.fetchone()
        if not row:
            raise HTTPException(status.HTTP_404_NOT_FOUND, "Slot not found")
        if row["is_booked"]:
            raise HTTPException(status.HTTP_400_BAD_REQUEST,
                                "Cannot remove a booked slot")
        cur.execute("DELETE FROM appointment_slots WHERE id=%s", [slot_id])
        db.commit()
    return {"id": slot_id, "deleted": True}


# ============================================================
# Everyone (logged-in): doctor availability (open future slots)
# ============================================================

@router.get("/availability")
def availability(user: User = Depends(get_current_user), db=Depends(get_db)):
    """Doctors with their open (unbooked, upcoming) slots — so patients can see
    when each doctor is available."""
    with db.cursor() as cur:
        cur.execute(
            """SELECT d.id AS doctor_id, d.full_name, d.specialization,
                      s.id AS slot_id, s.start_time, s.end_time
               FROM doctors d
               JOIN appointment_slots s ON s.doctor_id = d.id
               WHERE s.is_booked = FALSE AND s.start_time > now()
               ORDER BY d.full_name, s.start_time""")
        rows = cur.fetchall()

    doctors: dict = {}
    for r in rows:
        d = doctors.setdefault(r["doctor_id"], {
            "doctor_id": r["doctor_id"],
            "full_name": r["full_name"],
            "specialization": r["specialization"],
            "slots": [],
        })
        d["slots"].append({
            "slot_id": r["slot_id"],
            "start_time": r["start_time"].isoformat(),
            "end_time": r["end_time"].isoformat(),
        })
    return list(doctors.values())
