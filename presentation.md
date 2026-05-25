# MediFlow AI Architecture Presentation

## 1. Product Overview

MediFlow AI is a full-stack healthcare appointment platform. It combines a patient-facing conversational assistant, authenticated patient profile management, appointment dashboards, a calendar view, and a backend agent workflow that performs intake, triage, doctor selection, scheduling, confirmation, persistence, and email notification.

The core idea is that patients should not need to manually navigate appointment forms. They describe symptoms or appointment needs in natural language, and the system guides them through the booking process with safety checks and explicit confirmation before writing an appointment.

## 2. High-Level System Architecture

```text
User Browser
  |
  | Next.js / React UI
  v
Frontend Application
  |
  | HTTPS / JSON / Bearer token
  v
FastAPI Backend
  |
  | LangGraph workflow
  v
AI Agent Nodes
  |
  | MongoDB, calendar service, RAG, SMTP
  v
Persistence and External Services
```

Main technology choices:

- Frontend: Next.js, React, TypeScript, Tailwind CSS, Radix UI components, Framer Motion.
- Backend: FastAPI, Pydantic, LangGraph, LangChain, Google Gemini.
- Persistence: MongoDB.
- Authentication: backend-owned email/password login with bearer tokens.
- Scheduling: internal calendar service backed by MongoDB appointments and calendar blocks.
- Notifications: SMTP email with an attached `.ics` calendar event.
- Timezone: clinic time is standardized to Nepal Time, `Asia/Kathmandu`.

## 3. Repository Layout

```text
mediflow/
  backend/
    main.py                  FastAPI app, API routes, auth-protected endpoints
    graph.py                 LangGraph workflow definition
    state.py                 Shared appointment workflow state schema
    agents/
      intake.py              Extracts patient details, symptoms, intent
      triage.py              Classifies severity
      memory.py              Loads patient history and clinic guidelines
      scheduling.py          Chooses doctor and appointment slot
      decision.py            Confirms, writes, emails, finalizes booking
      general.py             Handles doctor discovery and general questions
    services/
      auth.py                Registration, login, JWT validation
      mongo.py               Mongo client, indexes, serialization helpers
      calendar.py            Slot search, collision checks, calendar events
      sheets.py              Appointment and patient persistence adapter
      notify.py              Confirmation email and ICS generation
      rag.py                 Clinic guideline retrieval
    scripts/
      populate_doctors.py    Seed doctor directory
      seed_calendar.py       Seed calendar blocks
      seed_demo_data.py      Optional demo data

  frontend/
    src/app/page.tsx         Main authenticated app shell
    src/lib/api-client.ts    Typed backend API client
    src/context/AuthContext.tsx
    src/components/
      chat/AiChat.tsx        Conversational booking UI
      dashboard/AppointmentsDashboard.tsx
      calendar/CalendarView.tsx
      profile/PatientProfile.tsx
      auth/AuthForm.tsx
      onboarding/Onboarding.tsx
      ui/                   Shared UI primitives

  docker-compose.yml         Local full-stack orchestration
  readme.md                  Setup and environment documentation
```

## 4. Frontend Architecture

The frontend is a client-rendered Next.js app. The main entry point is `frontend/src/app/page.tsx`.

### 4.1 Application Shell

`page.tsx` wraps the app in `AuthProvider`, then renders different experiences based on authentication state:

1. Loading state while restoring token from `localStorage`.
2. Auth form when the user is not logged in.
3. Onboarding for first-time users.
4. Main authenticated application with sidebar navigation.

Authenticated views:

- Assistant chat
- My Appointments dashboard
- Calendar view
- Patient profile

The active view is controlled by local React state, `currentView`, and switched through `AppSidebar`.

### 4.2 Authentication Flow

Authentication state lives in `frontend/src/context/AuthContext.tsx`.

Responsibilities:

- Store the current user and bearer token.
- Restore saved token from `localStorage`.
- Validate token through `/auth/me`.
- Expose `signIn`, `signUp`, and `signOut`.
- Persist the token under `mediflow_token`.

Frontend auth does not directly own user records. It delegates registration, login, and token validation to the backend.

### 4.3 API Client Layer

`frontend/src/lib/api-client.ts` centralizes backend communication.

It defines typed request and response objects for:

- Auth: register, login, current user.
- Chat: send message, get chat history, list chat sessions.
- Doctors: list available doctors.
- Appointments: get current user's appointments.
- Profile: get/update patient profile.
- Calendar: get calendar events.

This keeps components focused on UI state and avoids duplicating fetch logic.

### 4.4 Chat UI

`frontend/src/components/chat/AiChat.tsx` is the main patient interaction surface.

Key frontend responsibilities:

- Maintains the active chat `sessionId`.
- Lists saved chat sessions in a dropdown.
- Allows starting a new chat session.
- Loads transcript for the selected session.
- Sends user messages to `/chat`.
- Renders assistant messages with Markdown.
- Renders doctor selection cards.
- Renders appointment review cards with doctor details, day, time, and confirm/change actions.
- Displays all appointment times in Nepal Time.

The chat session design is important because each session keeps its own conversation transcript and booking draft. This prevents one conversation's booking state from leaking into another.

### 4.5 Appointment Review Card

Before a booking is written, the assistant returns an `appointment_preview`. The frontend renders this as a review card containing:

- Doctor name
- Specialization
- Experience
- Rating
- Bio
- Languages
- Severity
- Date in Nepal Time
- Time in Nepal Time
- Confirm day/time button
- Change button

The card does not directly write to the database. It sends a normal chat message back to the backend, such as `Yes, confirm this day and time.`

### 4.6 Dashboard

`AppointmentsDashboard.tsx` lists appointments returned by `/appointments/me`.

Current role:

- Display appointments.
- Show appointment status.
- Download/print a PDF-like summary.
- Format appointment time explicitly in Nepal Time.

The dashboard no longer performs the normal confirmation step for new bookings. The chat confirmation already finalizes the appointment. The legacy backend confirm endpoint remains for old pending records.

### 4.7 Calendar View

`CalendarView.tsx` consumes `/calendar/events`.

It visualizes appointments in calendar form. Events are scoped to the authenticated user and include appointment status, doctor name, patient name, severity, start, and end time.

### 4.8 Profile UI

`PatientProfile.tsx` allows the patient to maintain details used by the agent:

- Name
- Phone
- Medical history
- Date of birth
- Emergency contact
- Allergies
- Chronic conditions
- Medications
- Prior surgeries
- Notes

These fields are fed into the backend agent as profile context.

## 5. Backend Architecture

The backend is a FastAPI application defined in `backend/main.py`.

It has four major responsibilities:

1. Authentication and user identity.
2. API routes for frontend features.
3. Agent orchestration through LangGraph.
4. Integration with MongoDB, scheduling, email, and guideline retrieval.

### 5.1 FastAPI Route Groups

Important route groups:

- `/auth/register`: create user and return bearer token.
- `/auth/login`: validate credentials and return bearer token.
- `/auth/me`: return current authenticated user.
- `/chat`: run the agent workflow for a user message.
- `/chat/sessions`: list stored chat sessions.
- `/chat/{session_id}/history`: load a session transcript.
- `/doctors`: return available doctors.
- `/appointments/me`: return the user's appointments.
- `/appointments/{appointment_id}/confirm`: legacy confirmation path.
- `/calendar/events`: return calendar event data.
- `/patients/me`: get/update patient profile.
- `/webhook`: optional n8n-compatible webhook entry point.
- `/health`: basic health check.

Most application routes require `get_current_user`, which validates the bearer token.

### 5.2 Backend-Owned Authentication

`backend/services/auth.py` owns authentication.

Conceptually:

1. User registers or logs in with email/password.
2. Backend validates credentials.
3. Backend signs a bearer token.
4. Frontend stores the token.
5. Future requests include `Authorization: Bearer <token>`.
6. Protected routes resolve the current user from the token.

The backend is the source of truth for user identity.

## 6. Agent Workflow Architecture

The agent workflow is defined in `backend/graph.py` using LangGraph.

### 6.1 Workflow Nodes

```text
intake
  |
  | intent general / doctor_discovery
  v
general -> END

intake
  |
  | intent booking
  v
triage -> memory -> scheduling -> decision -> END
```

Conditional edges:

- After `intake`, route to `general` for general questions or doctor discovery.
- Otherwise route to `triage`.
- After `memory`, urgent cases go directly to `decision`.
- After `scheduling`, the graph may stop if the user must choose a doctor or if the scheduler intentionally skipped decision.
- Otherwise route to `decision`.

### 6.2 Shared State

`backend/state.py` defines `AppointmentState`.

This state is passed between nodes and contains:

- User and patient ids
- Patient name, email, phone
- Symptoms
- Severity
- Profile context
- Appointment context
- Clinic guideline context
- Selected doctor
- Requested specialization
- Available slot and slot end
- Booking preview
- Confirmation status
- Response text
- Doctor cards
- Missing fields
- Error state

The state object is the contract between agents.

### 6.3 Intake Agent

`agents/intake.py`

Responsibilities:

- Read the conversation.
- Extract patient name, email, phone.
- Extract symptoms.
- Infer intent:
  - booking
  - doctor discovery
  - general question
- Preserve booking flow when the user replies to booking prompts.
- Route confirmation/change messages back into booking when a booking draft exists.

It uses Gemini through LangChain, with deterministic fallback heuristics for symptoms and intent.

### 6.4 Triage Agent

`agents/triage.py`

Responsibilities:

- Classify symptom severity as:
  - low
  - medium
  - urgent

Urgent examples include chest pain, shortness of breath, stroke signs, high fever, anaphylaxis, and severe sudden pain.

Urgent cases do not proceed to normal scheduling. They produce emergency guidance.

### 6.5 Memory Agent

`agents/memory.py`

Responsibilities:

- Fetch patient history.
- Fetch relevant clinic guidelines through RAG.
- Add both to state.

Inputs include symptoms and requested specialization. Outputs are used by decision logic and future prompt context.

### 6.6 Scheduling Agent

`agents/scheduling.py`

Responsibilities:

- Infer appropriate specialty from symptoms and message content.
- Prefer General Practitioner for common primary-care symptoms such as fever, cold, flu, cough, routine checkups, and normal headache.
- Route severe neurologic headache patterns to Neurology.
- Resolve selected doctor.
- If multiple doctors match a specialty, return doctor cards and pause booking.
- Parse requested times such as `11AM`, `11:30 AM`, or `2pm`.
- Search for the next available slot for the selected doctor.
- Respect doctor-specific appointment collisions.
- Restore a stored booking preview when the user confirms.

Doctor routing examples:

- Fever + headache: General Practitioner.
- Chest pain: Cardiology or urgent triage depending severity.
- Sore throat: ENT.
- Rash: Dermatology.
- Child fever: Pediatrics when child context exists.
- Severe headache with neurologic terms: Neurology.

### 6.7 Decision Agent

`agents/decision.py`

Responsibilities:

- Reject urgent cases with emergency guidance.
- Ensure required booking fields exist.
- Create an appointment preview before writing data.
- Ask the user to confirm day/time.
- If the user rejects, clear the preview and ask what to change.
- Before writing, recheck doctor-specific slot availability.
- Write the appointment as confirmed after chat confirmation.
- Create an internal calendar event.
- Send confirmation email with `.ics`.
- Clear booking preview and next question after finalization.

This node is the main guardrail before side effects.

### 6.8 General Agent

`agents/general.py`

Responsibilities:

- Answer general clinic questions.
- Show available doctors for discovery.
- Return profile or appointment context when asked.
- Avoid treating stale confirmation messages as new bookings.

## 7. Booking Flow

Normal booking flow:

```text
User: I have a fever and headache
  |
intake extracts symptoms and booking intent
  |
triage classifies severity
  |
memory loads profile, history, and guidelines
  |
scheduling chooses General Practitioner and a free doctor-specific slot
  |
decision returns appointment_preview
  |
Frontend renders review card
  |
User confirms day/time
  |
scheduling restores preview
  |
decision rechecks availability
  |
appointment is written as confirmed
  |
calendar event is created
  |
email + ICS are sent
```

Important property: the appointment is not written until after explicit user confirmation in chat.

## 8. Changing Appointment Time

If the user rejects the preview and asks for a new time, such as:

```text
I want 11AM
```

The scheduler:

1. Parses `11AM`.
2. Keeps the current doctor context when available.
3. Searches for the next free 11:00 slot for that doctor.
4. Returns a new appointment preview.
5. If unavailable, asks the user for another time or doctor.

This avoids silently falling back to the earliest slot.

## 9. Doctor and Slot Collision Model

The scheduling service is in `backend/services/calendar.py`.

It checks:

- Existing appointments with status `pending` or `confirmed`.
- Calendar blocks from `calendar_blocks`.
- Clinic business hours.
- Weekends.
- Slot duration.
- Doctor-specific collisions.

Doctor-specific logic:

- If a doctor is selected, appointments for that `doctor_id` block that doctor.
- Legacy appointments without a `doctor_id` also block the slot to remain safe.
- Manual calendar blocks block everyone.

The decision agent performs a final availability check immediately before writing the appointment. This protects against race conditions where another user books the same doctor/time after the preview was shown.

## 10. Persistence Architecture

MongoDB collections:

### users

Stores authentication identity.

Typical fields:

- email
- password hash
- active flag
- timestamps

### patients

Stores user profile and medical context.

Typical fields:

- user_id
- name
- email
- phone
- allergies
- chronic_conditions
- medications
- prior_surgeries
- notes
- history
- updated_at

### appointments

Stores appointment records.

Typical fields:

- session_id
- user_id
- patient_id
- patient_name
- patient_email
- patient_phone
- symptoms
- severity
- slot_start
- slot_end
- slot_start_ts
- slot_end_ts
- doctor_id
- doctor_name
- confirmed
- status
- created_at
- updated_at
- error

### doctors

Seeded by `scripts/populate_doctors.py`.

Typical fields:

- full_name
- specialization
- experience_years
- is_available
- bio
- languages
- clinic_days
- start_hour
- end_hour
- slot_minutes
- rating
- consultation_fee
- education
- avatar_seed

### chat_sessions

Stores separate chat histories and active booking drafts.

Typical fields:

- user_id
- session_id
- messages
- booking_draft
- created_at
- updated_at

### calendar_blocks

Stores manual unavailable time ranges.

Typical fields:

- start
- end
- reason

### calendar_events

Stores internal audit events for appointment creation.

Typical fields:

- appointment_id
- patient_id
- user_id
- patient_name
- patient_email
- symptoms
- severity
- slot_start
- slot_end
- doctor_name
- provider
- created_at

## 11. Chat Session Architecture

Each chat session is isolated by `session_id`.

Frontend behavior:

- Stores last active session id in `localStorage`.
- Lists previous sessions using `/chat/sessions`.
- Loads selected transcript with `/chat/{session_id}/history`.
- Starts a new session with a new UUID.

Backend behavior:

- Stores messages inside `chat_sessions`.
- Builds a readable title from the first user message.
- Stores `booking_draft` for unconfirmed appointment previews.
- Clears `booking_draft` once the appointment is confirmed or abandoned.

This prevents repeated confirmation loops and keeps booking state scoped to one conversation.

## 12. Profile and History Context

The backend builds profile context in `main.py`.

It includes:

- User id
- Name
- Email
- Phone
- All non-empty profile fields
- Up to the latest five medical history entries

This context is passed into the agent state for every authenticated chat call. The agent can use it to prefill booking fields and respond to profile/history questions.

## 13. Notification Architecture

`backend/services/notify.py` sends the confirmation email.

Email behavior:

- Uses SMTP settings from environment variables.
- Sends plain-text and HTML versions.
- Includes a table-based HTML layout for email-client compatibility.
- Includes appointment details:
  - date/time in Nepal Time
  - doctor
  - priority
  - reason for visit
  - clinic location
- Attaches `appointment.ics`.

The `.ics` attachment uses UTC timestamps internally, which is standard for calendar interoperability. Display text uses Nepal Time.

## 14. Timezone Strategy

The clinic timezone is `Asia/Kathmandu`.

Rules:

- Calendar slot generation uses clinic timezone.
- Email display uses Nepal Time and labels it `NPT`.
- Frontend chat preview formats with `timeZone: "Asia/Kathmandu"`.
- Dashboard and PDF formatting use `Asia/Kathmandu`.
- Naive backend datetimes default to Nepal Time before conversion to UTC for storage.
- Mongo stores UTC timestamp fields for efficient overlap queries.

This avoids browser-local timezone drift.

## 15. Error Handling and Safety

Safety behaviors:

- Urgent symptoms are redirected to emergency guidance.
- Required booking fields are checked before confirmation.
- User must confirm day/time before appointment write.
- Slot availability is checked at proposal time and again at write time.
- Stale confirmation messages are rejected when no booking draft exists.
- Duplicate pending holds for the same user and slot are released during legacy confirmation.
- SMTP failure marks booking flow as failed and updates appointment error state.

## 16. Deployment Architecture

The app can run locally through Docker Compose.

Services:

- frontend: Next.js application on port 9002.
- backend: FastAPI application on port 8000.
- mongo: MongoDB database.

Typical startup:

```bash
docker-compose up --build
docker-compose exec backend python scripts/populate_doctors.py
docker-compose exec backend python scripts/seed_calendar.py
```

Frontend browser access:

```text
http://localhost:9002
```

Backend API:

```text
http://localhost:8000
```

## 17. Environment Configuration

Important backend variables:

- `GOOGLE_API_KEY`
- `JWT_SECRET`
- `MONGODB_URI`
- `MONGODB_DB`
- `SMTP_HOST`
- `SMTP_PORT`
- `SMTP_USERNAME`
- `SMTP_PASSWORD`
- `SMTP_FROM_EMAIL`
- `SMTP_FROM_NAME`
- `SMTP_USE_TLS`
- `CLINIC_TIMEZONE`
- `CLINIC_OPEN_HOUR`
- `CLINIC_CLOSE_HOUR`
- `CLINIC_SLOT_MINUTES`
- `DEFAULT_DOCTOR_NAME`

Important frontend variable:

- `NEXT_PUBLIC_BACKEND_URL`

## 18. Why This Architecture Works

The system uses a controlled workflow rather than an unconstrained autonomous agent. That is a better fit for healthcare scheduling because:

- Side effects are isolated to the decision node.
- Confirmation checkpoints are explicit.
- Slot collisions are checked by deterministic code.
- Urgent triage has a fixed safety path.
- Patient data stays scoped to authenticated backend context.
- Appointment writes and emails happen only after required validation.

The agent is still flexible where natural language matters: intake, triage, doctor discovery, and conversational changes. The deterministic services handle reliability-critical work: authentication, persistence, calendar collision checks, and notifications.

## 19. Key End-to-End Flow Summary

```text
Patient logs in
  |
Frontend stores token
  |
Patient sends chat message
  |
Backend loads profile, appointments, session draft, transcript
  |
LangGraph runs intake -> triage -> memory -> scheduling -> decision
  |
Assistant returns doctor cards or appointment preview
  |
Patient confirms day/time
  |
Backend rechecks doctor slot
  |
Appointment is saved as confirmed
  |
Calendar event is written
  |
Confirmation email and ICS are sent
  |
Dashboard and calendar show the booking
```

## 20. Main Extension Points

Future improvements can be added cleanly:

- Doctor-specific working hours and clinic days in the calendar service.
- More structured date preference parsing.
- Rescheduling and cancellation workflows.
- Admin dashboard for clinic staff.
- More granular audit logs for agent/tool actions.
- Stronger concurrency controls with unique slot indexes or transactions.
- SMS or WhatsApp reminders.
- Patient document upload and summarization.
- Staff-side calendar block management.
