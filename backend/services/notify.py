from __future__ import annotations

from datetime import datetime, timezone
from email.message import EmailMessage
from email.utils import formataddr
from smtplib import SMTP, SMTP_SSL
from zoneinfo import ZoneInfo

from config.settings import get_settings

NEPAL_TZ = ZoneInfo("Asia/Kathmandu")


def _format_slot(slot_iso: str) -> tuple[str, str]:
    """Return a human-readable slot time and a short date string for email subject."""
    slot_dt = datetime.fromisoformat(slot_iso).astimezone(NEPAL_TZ)
    return slot_dt.strftime("%d %b %Y, %I:%M %p NPT"), slot_dt.strftime("%d %b %Y")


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


def _escape_html(value: object) -> str:
    """Escape dynamic content for the HTML email template."""
    text = str(value or "")
    return (
        text.replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
        .replace('"', "&quot;")
        .replace("'", "&#x27;")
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
    severity = str(state.get("severity") or "Routine").title()
    symptoms = state.get("symptoms") or []
    symptoms_text = ", ".join(symptoms) if isinstance(symptoms, list) else str(symptoms)
    safe_patient_name = _escape_html(patient_name)
    safe_slot_text = _escape_html(slot_text)
    safe_doctor_name = _escape_html(doctor_name)
    safe_severity = _escape_html(severity)
    safe_symptoms = _escape_html(symptoms_text or "Not specified")

    subject = f"Appointment Confirmed - {slot_date}"
    html_body = f"""
    <!doctype html>
    <html lang="en">
      <body style="margin:0; padding:0; background:#eef5f7; color:#172033; font-family:Arial, Helvetica, sans-serif;">
        <table role="presentation" width="100%" cellspacing="0" cellpadding="0" style="background:#eef5f7; padding:28px 12px;">
          <tr>
            <td align="center">
              <table role="presentation" width="100%" cellspacing="0" cellpadding="0" style="max-width:640px; background:#ffffff; border:1px solid #dbe7ec; border-radius:12px; overflow:hidden;">
                <tr>
                  <td style="background:#0f8fb3; padding:24px 28px; color:#ffffff;">
                    <div style="font-size:13px; font-weight:700; letter-spacing:0.08em; text-transform:uppercase;">MediFlow</div>
                    <h1 style="margin:10px 0 0; font-size:26px; line-height:1.2;">Appointment confirmed</h1>
                  </td>
                </tr>
                <tr>
                  <td style="padding:28px;">
                    <p style="margin:0 0 18px; font-size:16px; line-height:1.55;">Hi {safe_patient_name},</p>
                    <p style="margin:0 0 22px; font-size:16px; line-height:1.55;">
                      Your appointment has been confirmed. Please arrive 10 minutes early for check-in.
                    </p>

                    <table role="presentation" width="100%" cellspacing="0" cellpadding="0" style="border:1px solid #dbe7ec; border-radius:10px; overflow:hidden; margin:0 0 22px;">
                      <tr>
                        <td style="padding:16px 18px; background:#f8fbfc; border-bottom:1px solid #dbe7ec; font-size:13px; color:#5b6b7a;">Date and time</td>
                        <td style="padding:16px 18px; background:#f8fbfc; border-bottom:1px solid #dbe7ec; font-size:15px; font-weight:700; text-align:right;">{safe_slot_text}</td>
                      </tr>
                      <tr>
                        <td style="padding:16px 18px; border-bottom:1px solid #dbe7ec; font-size:13px; color:#5b6b7a;">Doctor</td>
                        <td style="padding:16px 18px; border-bottom:1px solid #dbe7ec; font-size:15px; font-weight:700; text-align:right;">{safe_doctor_name}</td>
                      </tr>
                      <tr>
                        <td style="padding:16px 18px; border-bottom:1px solid #dbe7ec; font-size:13px; color:#5b6b7a;">Priority</td>
                        <td style="padding:16px 18px; border-bottom:1px solid #dbe7ec; font-size:15px; font-weight:700; text-align:right;">{safe_severity}</td>
                      </tr>
                      <tr>
                        <td style="padding:16px 18px; font-size:13px; color:#5b6b7a;">Reason for visit</td>
                        <td style="padding:16px 18px; font-size:15px; font-weight:700; text-align:right;">{safe_symptoms}</td>
                      </tr>
                    </table>

                    <table role="presentation" width="100%" cellspacing="0" cellpadding="0" style="margin:0 0 22px;">
                      <tr>
                        <td style="padding:16px 18px; background:#edf8f4; border:1px solid #cce9df; border-radius:10px;">
                          <div style="font-size:14px; font-weight:700; color:#146b58; margin-bottom:6px;">Clinic location</div>
                          <div style="font-size:14px; line-height:1.5; color:#244056;">City Clinic, 123 Health Street, Kathmandu</div>
                        </td>
                      </tr>
                    </table>

                    <p style="margin:0 0 12px; font-size:14px; line-height:1.55; color:#435366;">
                      A calendar file is attached so you can add this booking to your calendar.
                    </p>
                    <p style="margin:0; font-size:14px; line-height:1.55; color:#435366;">
                      To cancel or reschedule, please call 01-XXXXXXX.
                    </p>
                  </td>
                </tr>
                <tr>
                  <td style="padding:18px 28px; background:#f8fbfc; border-top:1px solid #dbe7ec; font-size:12px; line-height:1.5; color:#718092;">
                    This is an automated message from City Clinic. Please do not reply to this email.
                  </td>
                </tr>
              </table>
            </td>
          </tr>
        </table>
      </body>
    </html>
    """

    message = EmailMessage()
    message["From"] = _smtp_from()
    message["To"] = recipient
    message["Subject"] = subject
    message.set_content(
        f"Hi {patient_name},\n\n"
        "Your appointment has been confirmed.\n\n"
        f"Date and time: {slot_text}\n"
        f"Doctor: {doctor_name}\n"
        f"Priority: {severity}\n"
        f"Reason for visit: {symptoms_text or 'Not specified'}\n"
        "Clinic: City Clinic, 123 Health Street, Kathmandu\n\n"
        "An appointment.ics calendar file is attached so you can add this booking to your calendar.\n"
        "To cancel or reschedule, please call 01-XXXXXXX."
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
