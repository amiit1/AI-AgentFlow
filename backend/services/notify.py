from __future__ import annotations

from datetime import datetime, timezone
from email.message import EmailMessage
from email.utils import formataddr
from smtplib import SMTP, SMTP_SSL
from zoneinfo import ZoneInfo

from config.settings import get_settings

IST = ZoneInfo("Asia/Kathmandu")


def _format_slot(slot_iso: str) -> tuple[str, str]:
    """Return a human-readable slot time and a short date string for email subject."""
    slot_dt = datetime.fromisoformat(slot_iso).astimezone(IST)
    return slot_dt.strftime("%d %b %Y, %I:%M %p IST"), slot_dt.strftime("%d %b %Y")


def _ics_datetime(value: str) -> str:
    """Format an ISO datetime as an iCalendar UTC timestamp."""
    dt = datetime.fromisoformat(value).astimezone(timezone.utc)
    return dt.strftime("%Y%m%dT%H%M%SZ")


def _escape_ics_text(value: str) -> str:
    """Escape text according to the iCalendar text value rules."""
    return (
        value.replace("\\", "\\\\")
        .replace("\n", "\\n")
        .replace(";", "\\;")
        .replace(",", "\\,")
    )


def _build_ics_attachment(state: dict) -> str:
    """Build an iCalendar file users can add to their calendar from email."""
    appointment_id = str(state.get("appointment_id") or state.get("session_id") or "appointment")
    patient_email = (state.get("patient_email") or "").strip()
    doctor_name = state.get("doctor_name") or get_settings().default_doctor_name
    symptoms = ", ".join(state.get("symptoms") or [])
    summary = f"MediFlow Appointment with {doctor_name}"
    description = "Confirmed MediFlow appointment."
    if symptoms:
        description = f"{description}\\nSymptoms: {symptoms}"

    lines = [
        "BEGIN:VCALENDAR",
        "VERSION:2.0",
        "PRODID:-//MediFlow//Appointment Booking//EN",
        "CALSCALE:GREGORIAN",
        "METHOD:PUBLISH",
        "BEGIN:VEVENT",
        f"UID:{appointment_id}@mediflow",
        f"DTSTAMP:{datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')}",
        f"DTSTART:{_ics_datetime(state.get('available_slot', ''))}",
        f"DTEND:{_ics_datetime(state.get('slot_end', ''))}",
        f"SUMMARY:{_escape_ics_text(summary)}",
        f"DESCRIPTION:{_escape_ics_text(description)}",
        "LOCATION:City Clinic, 123 Health Street, Kathmandu",
        "STATUS:CONFIRMED",
    ]
    if patient_email:
        lines.append(f"ATTENDEE;ROLE=REQ-PARTICIPANT;RSVP=FALSE:mailto:{patient_email}")
    lines.extend(["END:VEVENT", "END:VCALENDAR"])
    return "\r\n".join(lines) + "\r\n"


def _smtp_from() -> str:
    settings = get_settings()
    from_email = settings.smtp_from_email or settings.smtp_username
    if not from_email:
        raise ValueError("SMTP_FROM_EMAIL or SMTP_USERNAME is required to send email")
    return formataddr((settings.smtp_from_name, from_email))


def send_confirmation_email(state: dict) -> None:
    """Send an HTML confirmation email with an .ics attachment via SMTP."""
    settings = get_settings()
    recipient = (state.get("patient_email") or "").strip()

    if not recipient:
        raise ValueError("patient_email is required to send confirmation email")

    if not settings.smtp_host:
        print("SMTP_HOST missing; skipping confirmation email.")
        return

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
        <p>An <strong>appointment.ics</strong> calendar file is attached so you can add this booking to your calendar.</p>
        <p>If you need to cancel or reschedule, please call 01-XXXXXXX.</p>
        <hr />
        <p style="font-size: 12px; color: #6b7a90;">This is an automated message from City Clinic.</p>
      </body>
    </html>
    """

    message = EmailMessage()
    message["From"] = _smtp_from()
    message["To"] = recipient
    message["Subject"] = subject
    message.set_content(
        f"Hi {patient_name},\n\n"
        f"Your appointment is confirmed for {slot_text} with {doctor_name}.\n"
        "An appointment.ics calendar file is attached.\n\n"
        "City Clinic, 123 Health Street, Kathmandu"
    )
    message.add_alternative(html_body, subtype="html")
    message.add_attachment(
        _build_ics_attachment(state),
        subtype="calendar",
        filename="appointment.ics",
        params={"method": "PUBLISH", "charset": "UTF-8"},
    )

    smtp_class = SMTP_SSL if settings.smtp_port == 465 and settings.smtp_use_tls else SMTP
    with smtp_class(settings.smtp_host, settings.smtp_port, timeout=15) as smtp:
        if settings.smtp_use_tls and smtp_class is SMTP:
            smtp.starttls()
        if settings.smtp_username and settings.smtp_password:
            smtp.login(settings.smtp_username, settings.smtp_password)
        smtp.send_message(message)
