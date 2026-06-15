"""
PII masking & redaction layer.

Role-based rule (what each role sees):
  - admin   -> everything, unmasked
  - agent   -> full contact (name, phone, email, id) so they can confirm
               bookings and follow up; deep clinical PII (date of birth,
               medical notes) stays masked
  - patient -> their own record, but contact PII (email, phone, dob) masked;
               name shown

`redact_text` is a separate safety net for free text headed to the LLM.
"""

import re

MASK = "*"


# ---------- field-level masking primitives ----------

def mask_phone(phone: str) -> str:
    """Keep only the last 4 digits: +447700900001 -> *********0001"""
    if not phone or len(phone) <= 4:
        return phone
    return MASK * (len(phone) - 4) + phone[-4:]


def mask_name(name: str) -> str:
    """Emily Carter -> E*** C***"""
    if not name:
        return name
    return " ".join(part[0] + MASK * 3 for part in name.split() if part)


def mask_email(email: str) -> str:
    """emily.carter@example.com -> emi***@example.com (first 3 chars shown)"""
    if not email or "@" not in email:
        return email
    local, domain = email.split("@", 1)
    masked_local = (local[:3] + MASK * 3) if local else MASK * 3
    return f"{masked_local}@{domain}"


def mask_dob(dob: str) -> str:
    """1991-04-12 -> ****-**-** (hide date of birth)"""
    if not dob:
        return dob
    return "****-**-**"


def mask_medical_note(note: str) -> str:
    """Medical detail is fully hidden from non-admins."""
    if not note:
        return note
    return "[redacted - medical detail]"


# ---------- patient contact fields used in dashboards ----------

def mask_patient_contact(row: dict, role: str) -> dict:
    """
    Apply role-based masking to a row that contains patient contact fields
    (patient_name, patient_phone, patient_email, patient_dob).

    Mutates and returns the row. Admin and agent see full contact; patient
    sees contact masked; date of birth is masked for everyone except admin.
    """
    if role == "admin":
        return row  # full, unmasked

    if role == "patient":
        if row.get("patient_email"):
            row["patient_email"] = mask_email(row["patient_email"])
        if row.get("patient_phone"):
            row["patient_phone"] = mask_phone(row["patient_phone"])

    # agent + patient: hide date of birth (deep PII, not needed to operate)
    if row.get("patient_dob"):
        row["patient_dob"] = mask_dob(row["patient_dob"])

    return row


# ---------- LLM boundary: redact free text ----------

_EMAIL_RE = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
_PHONE_RE = re.compile(r"(\+?\d[\d\s-]{7,}\d)")


def redact_text(text: str) -> str:
    """
    Strip obvious PII (emails, phone numbers) from free text BEFORE it is
    sent to the LLM, so raw PHI never enters the model context.
    """
    if not text:
        return text
    text = _EMAIL_RE.sub("[email]", text)
    text = _PHONE_RE.sub("[phone]", text)
    return text
