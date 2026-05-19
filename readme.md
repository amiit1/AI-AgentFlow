# MediFlow AI - Architecture and Flow Notes

This file documents how the app works end-to-end, how LangGraph and n8n fit into the flow, and where key files live. It is intended as a practical onboarding guide for developers.

## 1) High-level architecture

- Frontend: Next.js app (port 9002) with a chat UI, onboarding, and appointments dashboard.
- Backend: FastAPI app (port 8000) that hosts LangGraph and integrates with Firebase (Firestore + Admin SDK).
- n8n: Optional webhook gateway that can accept external intake and forward it to the backend.

Primary flows:

- Frontend -> FastAPI /chat -> LangGraph workflow -> Firestore + email
- n8n -> FastAPI /webhook -> LangGraph workflow -> Firestore + email

## 2) End-to-end flow (frontend path)

1. User opens the UI and completes onboarding.
2. The chat UI sends a message to the backend via POST /chat.
3. The backend builds a state payload and runs the LangGraph workflow.
4. The workflow extracts patient info, triages severity, checks history, proposes a slot, and makes a booking decision.
5. If a booking is created, Firestore is updated and an email is queued via the Firebase Trigger Email extension.
6. The dashboard fetches appointment records from Firestore and shows status updates.

## 3) End-to-end flow (n8n path)

1. n8n Webhook Trigger listens on /patient-intake.
2. Incoming requests must include x-webhook-secret from N8N_WEBHOOK_SECRET.
3. n8n forwards the JSON body to the FastAPI /webhook endpoint and echoes the response.
4. The backend runs the same LangGraph workflow as /chat.

The n8n workflow definition is stored in backend/n8n_workflow.json.

## 4) LangGraph workflow design

LangGraph is wired as a state machine with the following nodes:

- intake -> triage -> memory -> (scheduling or decision) -> decision -> END

Routing details:

- If any node sets state.error, the graph ends early.
- If severity == "urgent", the graph skips scheduling and returns an emergency response.
- Otherwise, it schedules a slot and then finalizes the booking decision.

The graph is defined in backend/graph.py and uses the shared schema in backend/state.py.

## 5) Agent responsibilities

- intake_agent: Uses Gemini (ChatGoogleGenerativeAI) to parse name, email, phone, and symptoms from the latest user message.
- triage_agent: Classifies severity as low, medium, or urgent based on symptoms.
- memory_agent: Loads patient history from Firestore if patient_id is provided.
- scheduling_agent: Finds the next available 30-minute slot in business hours and populates doctor_name.
- decision_engine: Creates Firestore records, queues confirmation email, and returns the final response.

All agents live under backend/agents/.

## 6) Firestore collections and data model

The backend uses Firestore via the Admin SDK. Key collections:

- patients/{patient_id}
  - user_id, name, email, phone, updated_at
- appointments/{appointment_id}
  - session_id, patient_id, user_id, patient_name, patient_email, patient_phone
  - symptoms, severity, slot_start, slot_end, slot_start_ts, slot_end_ts
  - doctor_name, confirmed, created_at, status, error
- calendar_events/{event_id}
  - appointment_id, patient info, slot info, severity, created_at
- mail (default)
  - queued email docs for the Firebase Trigger Email extension

See backend/services/sheets.py and backend/services/calendar.py for the data shape.

## 7) Email confirmation flow

When a booking is created, the backend queues an email document into the Firestore collection
specified by FIREBASE_MAIL_COLLECTION (default: mail). The Firebase Trigger Email extension
then sends the actual email using that queued document.

## 8) Authentication and security

- Backend accepts an optional Firebase ID token. It can be provided in the Authorization header
  (Bearer token) or in the request body as id_token.
- The token is verified using Firebase Admin SDK in backend/services/firebase.py.
- The frontend currently uses a mocked AuthContext for local testing (hardcoded user and token).
  Replace this with real Firebase Authentication for production.

## 9) Configuration and environment variables

Backend reads from .env (loaded at startup):

- GOOGLE_API_KEY (required) - Gemini API key for intake/triage
- N8N_WEBHOOK_SECRET (required) - webhook shared secret
- FIREBASE_CREDENTIALS_FILE (required) - path to service account JSON
- FIREBASE_PROJECT_ID (optional) - used by Admin SDK
- FIREBASE_MAIL_COLLECTION (optional, default: mail)
- DEFAULT_DOCTOR_NAME (optional, default: Dr. Anika Rao)

Frontend uses:

- NEXT_PUBLIC_BACKEND_URL (optional, default: http://localhost:8000)

## 10) How to run

Backend:

1. cd backend
2. pip install -r requirements.txt
3. uvicorn main:app --reload --host 0.0.0.0 --port 8000

Frontend:

1. cd frontend
2. npm install
3. npm run dev

Convenience:

- run-all.ps1 starts both backend and frontend in separate terminals.

## 11) Key files and directories

Root:

- run-all.ps1 - starts both services
- firestore.rules - Firestore security rules
- firebase_credentials.json - service account JSON (local only, do not commit)

Backend:

- backend/main.py - FastAPI entrypoint with /chat and /webhook
- backend/graph.py - LangGraph workflow wiring
- backend/state.py - shared graph state schema
- backend/agents/ - LLM agents and decision engine
- backend/services/ - Firestore, scheduling, email, history helpers
- backend/n8n_workflow.json - n8n webhook flow

Frontend:

- frontend/src/app/page.tsx - main page layout
- frontend/src/components/chat/AiChat.tsx - chat UI and API calls
- frontend/src/components/dashboard/AppointmentsDashboard.tsx - Firestore-backed dashboard
- frontend/src/context/AuthContext.tsx - auth context (currently mocked)
- frontend/src/lib/api-client.ts - backend client
- frontend/src/lib/firebase.ts - Firebase client SDK setup

## 12) Local development notes

- Firestore rules must allow the operations you expect (see firestore.rules).
- If Firestore is not configured, the scheduling/appointment steps will degrade or return dummy data.
- Replace the mocked AuthContext to test real user auth and token verification.
- The n8n workflow can be imported and run separately if you need a webhook gateway.
