from __future__ import annotations

from datetime import datetime
from zoneinfo import ZoneInfo

from config.settings import get_settings
from services.firebase import get_firestore_client

IST = ZoneInfo("Asia/Kolkata")


def _format_slot(slot_iso: str) -> tuple[str, str]:
    """Return a human-readable slot time and a short date string for email subject."""
    slot_dt = datetime.fromisoformat(slot_iso).astimezone(IST)
    return slot_dt.strftime("%d %b %Y, %I:%M %p IST"), slot_dt.strftime("%d %b %Y")


def send_confirmation_email(state: dict) -> None:
    """
    Queue an HTML email via Firestore for the Firebase Trigger Email extension.
    """
    settings = get_settings()
    recipient = (state.get("patient_email") or "").strip()

    if not recipient:
        raise ValueError("patient_email is required to send confirmation email")

    slot_text, slot_date = _format_slot(state.get("available_slot", ""))
    patient_name = state.get("patient_name", "Patient")
    doctor_name = state.get("doctor_name", settings.default_doctor_name)

    subject = f"Appointment Confirmed - {slot_date}"
    html_body = f"""
    <html>
      <body style="font-family: Arial, sans-serif; color: #1f2a44;">
        <h2>Appointment Confirmed</h2>
        <p>Hi {patient_name},</p>
        <p>Your appointment is confirmed for <strong>{slot_text}</strong> with <strong>{doctor_name}</strong>.</p>
        <p><strong>Clinic:</strong> City Clinic, 123 Health Street, Kathmandu</p>
        <p>If you need to cancel or reschedule, please call 01-XXXXXXX.</p>
        <hr />
        <p style="font-size: 12px; color: #6b7a90;">This is an automated message from City Clinic.</p>
      </body>
    </html>
    """

    db = get_firestore_client()
    db.collection(settings.firebase_mail_collection).add(
        {
            "to": [recipient],
            "message": {
                "subject": subject,
                "html": html_body,
            },
        }
    )
