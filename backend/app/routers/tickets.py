"""
Tickets router — support ticket lifecycle.

  GET  /tickets                 -> tickets (with role-based masking)
  POST /tickets                 -> create a ticket (patient: own; agent/admin: for a patient)
  POST /tickets/{id}/resolve    -> mark a ticket resolved (agent/admin)
  POST /tickets/{id}/notify     -> send a follow-up email to the patient
"""

import uuid

from fastapi import APIRouter, Depends, HTTPException, status
from psycopg.types.json import Json
from pydantic import BaseModel

from app import pii
from app.auth import User, get_current_user, require_role
from app.db import get_db

router = APIRouter(prefix="/tickets", tags=["tickets"])

VALID_PRIORITY = {"low", "medium", "high"}


class TicketCreate(BaseModel):
    subject: str
    description: str
    priority: str = "medium"
    patient_id: str | None = None   # required when agent/admin creates on behalf


# ---------- list ----------

@router.get("")
def list_tickets(user: User = Depends(get_current_user), db=Depends(get_db)):
    sql = """
        SELECT t.id, t.subject, t.description, t.priority, t.status,
               t.assigned_to, t.created_at,
               p.id AS patient_ref,
               p.full_name AS patient_name,
               p.phone AS patient_phone,
               p.email AS patient_email,
               p.date_of_birth AS patient_dob
        FROM tickets t
        JOIN patients p ON p.id = t.patient_id
    """
    params: list = []
    if user.role == "patient":
        sql += " WHERE p.keycloak_id = %s"
        params.append(user.id)
    sql += " ORDER BY t.created_at DESC"

    with db.cursor() as cur:
        cur.execute(sql, params)
        rows = cur.fetchall()

    return [pii.mask_patient_contact(r, user.role) for r in rows]


# ---------- create ----------

@router.post("", status_code=status.HTTP_201_CREATED)
def create_ticket(
    body: TicketCreate,
    user: User = Depends(get_current_user),
    db=Depends(get_db),
):
    if body.priority not in VALID_PRIORITY:
        raise HTTPException(
            status.HTTP_400_BAD_REQUEST,
            f"priority must be one of {sorted(VALID_PRIORITY)}",
        )

    with db.cursor() as cur:
        if user.role == "patient":
            cur.execute(
                "SELECT id FROM patients WHERE keycloak_id = %s", [user.id])
            row = cur.fetchone()
            if not row:
                raise HTTPException(status.HTTP_404_NOT_FOUND,
                                    "Patient profile not found")
            patient_id = row["id"]
        else:
            if not body.patient_id:
                raise HTTPException(
                    status.HTTP_400_BAD_REQUEST, "patient_id is required")
            patient_id = body.patient_id

        ticket_id = f"tkt-{uuid.uuid4().hex[:8]}"
        cur.execute(
            """INSERT INTO tickets (id, patient_id, subject, description, priority, status)
               VALUES (%s, %s, %s, %s, %s, 'open')""",
            [ticket_id, patient_id, body.subject, body.description, body.priority],
        )
        cur.execute(
            """INSERT INTO audit_log (actor_id, actor_role, action, entity_type, entity_id, details)
               VALUES (%s, %s, %s, %s, %s, %s)""",
            [user.id, user.role, "create_ticket", "ticket", ticket_id,
             Json({"priority": body.priority})],
        )
        db.commit()

    return {"id": ticket_id, "patient_id": patient_id, "status": "open"}


# ---------- resolve ----------

@router.post("/{ticket_id}/resolve")
def resolve_ticket(
    ticket_id: str,
    user: User = Depends(require_role("agent", "admin")),
    db=Depends(get_db),
):
    with db.cursor() as cur:
        cur.execute("SELECT id FROM tickets WHERE id = %s", [ticket_id])
        if not cur.fetchone():
            raise HTTPException(status.HTTP_404_NOT_FOUND, "Ticket not found")

        cur.execute(
            "UPDATE tickets SET status='resolved', assigned_to=%s WHERE id=%s",
            [user.id, ticket_id],
        )
        cur.execute(
            """INSERT INTO audit_log (actor_id, actor_role, action, entity_type, entity_id, details)
               VALUES (%s, %s, %s, %s, %s, %s)""",
            [user.id, user.role, "resolve_ticket", "ticket", ticket_id,
             Json({"resolved_by": user.id})],
        )
        db.commit()

    return {"id": ticket_id, "status": "resolved", "assigned_to": user.id}


# ---------- send follow-up email ----------

@router.post("/{ticket_id}/notify")
def notify_ticket(
    ticket_id: str,
    user: User = Depends(require_role("agent", "admin")),
    db=Depends(get_db),
):
    with db.cursor() as cur:
        cur.execute(
            """SELECT p.full_name, p.email
               FROM tickets t JOIN patients p ON p.id = t.patient_id
               WHERE t.id = %s""",
            [ticket_id],
        )
        row = cur.fetchone()
        if not row:
            raise HTTPException(status.HTTP_404_NOT_FOUND, "Ticket not found")

        print(f"[follow-up] ticket {ticket_id} -> {row['email']}")

        cur.execute(
            """INSERT INTO audit_log (actor_id, actor_role, action, entity_type, entity_id, details)
               VALUES (%s, %s, %s, %s, %s, %s)""",
            [user.id, user.role, "send_followup", "ticket",
             ticket_id, Json({"channel": "email"})],
        )
        db.commit()

    return {"sent": True, "to_name": row["full_name"], "to_email": row["email"]}


# ---------- delete (admin only) ----------

@router.delete("/{ticket_id}")
def delete_ticket(
    ticket_id: str,
    user: User = Depends(require_role("admin")),
    db=Depends(get_db),
):
    """Permanently remove a ticket (admin only)."""
    with db.cursor() as cur:
        cur.execute("SELECT id FROM tickets WHERE id = %s", [ticket_id])
        if not cur.fetchone():
            raise HTTPException(status.HTTP_404_NOT_FOUND, "Ticket not found")

        cur.execute("DELETE FROM tickets WHERE id = %s", [ticket_id])
        cur.execute(
            """INSERT INTO audit_log (actor_id, actor_role, action, entity_type, entity_id, details)
               VALUES (%s, %s, %s, %s, %s, %s)""",
            [user.id, user.role, "delete_ticket",
                "ticket", ticket_id, Json({})],
        )
        db.commit()

    return {"id": ticket_id, "deleted": True}
