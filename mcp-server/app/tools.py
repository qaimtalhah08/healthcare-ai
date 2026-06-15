"""
MCP tools — the agent's capabilities (the "skills").

Each @mcp.tool() is exposed to the agent over the MCP protocol. The docstrings
matter: the LLM reads them to decide when to call each tool. Tools stay thin —
they delegate all database work to the repository and return JSON-safe data.
"""

from mcp.server.fastmcp import FastMCP
from mcp.server.transport_security import TransportSecuritySettings

from app import repository

# Disable the DNS-rebinding host check so the backend can reach this server
# via the Docker service hostname "mcp-server" (otherwise: 421 Invalid Host).
mcp = FastMCP(
    "healthcare",
    transport_security=TransportSecuritySettings(
        enable_dns_rebinding_protection=False,
    ),
)


@mcp.tool()
def get_slots(doctor_id: str | None = None) -> list[dict]:
    """
    List available appointment slots.

    Optionally filter by doctor_id. Returns each slot's id, start/end time,
    and the doctor's name and specialization.
    """
    return repository.get_available_slots(doctor_id)


@mcp.tool()
def get_patient(patient_id: str) -> dict | None:
    """
    Get a minimal patient summary: id, full name, and date of birth.

    Does NOT return phone, email, or medical notes (privacy-protected).
    """
    return repository.get_patient_summary(patient_id)


@mcp.tool()
def get_my_contact_details(patient_id: str) -> dict | None:
    """
    Get the contact details the clinic holds for a patient, MASKED for privacy.

    Phone is returned with only the last 4 digits visible, and email with only
    the first 3 characters visible (e.g. phone '*********0001', email
    'emi***@example.com'). Use this when a patient asks what phone number or
    email the clinic has on file for them. Never reveal full contact details.
    """
    return repository.get_patient_contact_masked(patient_id)


@mcp.tool()
def book_appointment(patient_id: str, slot_id: str) -> dict:
    """
    Book an appointment for a patient in the given slot.

    The appointment is created with status 'pending' and must be confirmed
    by a support agent. Returns an error if the slot is already booked.
    """
    return repository.create_appointment(patient_id, slot_id)


@mcp.tool()
def create_support_ticket(
    patient_id: str,
    subject: str,
    description: str,
    priority: str = "medium",
) -> dict:
    """
    Create a support ticket for a patient.

    Use this when the patient reports an issue or complaint.
    priority must be one of: low, medium, high.
    """
    return repository.create_ticket(patient_id, subject, description, priority)
