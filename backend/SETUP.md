# Backend Setup

## Environment

Required variables:

- `GOOGLE_API_KEY`
- `MONGODB_URI`
- `MONGODB_DB`
- `JWT_SECRET`

Optional variables:

- `SMTP_HOST`
- `SMTP_PORT`
- `SMTP_USERNAME`
- `SMTP_PASSWORD`
- `SMTP_FROM_EMAIL`
- `SMTP_FROM_NAME`
- `SMTP_USE_TLS`
- `N8N_WEBHOOK_SECRET`
- `CLINIC_TIMEZONE`
- `CLINIC_OPEN_HOUR`
- `CLINIC_CLOSE_HOUR`
- `CLINIC_SLOT_MINUTES`
- `DEFAULT_DOCTOR_NAME`

## Local MongoDB

Use the root `docker-compose.yml` to start MongoDB with the backend and frontend.

## Seed Doctors

Run from the backend directory after MongoDB is available:

```bash
python scripts/populate_doctors.py
```

## Seed Calendar

The app uses a free internal MongoDB-backed clinic calendar. Seed default clinic hours with:

```bash
python scripts/seed_calendar.py
```

## Authentication

Authenticated requests use the backend bearer token:

```text
Authorization: Bearer <ACCESS_TOKEN>
```

## Email

Confirmation emails are sent through SMTP. Each confirmation email includes an `appointment.ics` attachment so patients can add the booking to their own calendar.
