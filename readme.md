# MediFlow AI

MediFlow AI is a modern healthcare solution designed to streamline patient intake, triage, and scheduling using AI. It features a conversational interface powered by LangGraph and Gemini, a real-time dashboard for managing appointments, MongoDB persistence, and backend-owned authentication.

## Architecture

- **Frontend**: Next.js (TypeScript) with Tailwind CSS and Radix UI components.
- **Backend**: FastAPI (Python) hosting the LangGraph workflow.
- **AI/LLM**: Google Gemini (via LangChain) for natural language understanding and decision making.
- **Database/Auth**: MongoDB with FastAPI-managed bearer-token authentication.
- **Automation**: n8n for external workflow orchestration.

## Getting Started

### Prerequisites

- Node.js (v18+)
- Python (3.10+)
- MongoDB or Docker
- Google Gemini API Key

### Backend Setup

1. Navigate to the `backend` directory:
   ```bash
   cd backend
   ```
2. Install dependencies:
   ```bash
   pip install -r requirements.txt
   ```
3. Create a `.env` file (see [Environment Variables](#environment-variables)).
4. Run the server:
   ```bash
   uvicorn main:app --reload --port 8000
   ```

### Frontend Setup

1. Navigate to the `frontend` directory:
   ```bash
   cd frontend
   ```
2. Install dependencies:
   ```bash
   npm install
   ```
3. Run the development server:
   ```bash
   npm run dev
   ```
   *The frontend will be available at `http://localhost:9002`.*

### Docker Deployment

You can run the entire stack (frontend and backend) simultaneously using Docker Compose.

1. Create your local environment file:
   ```bash
   cp .env.example .env
   ```
2. Fill in at least `GOOGLE_API_KEY` and `JWT_SECRET`.
3. For Docker, keep:
   ```env
   MONGODB_URI=mongodb://mongo:27017
   DOCKER_PUBLIC_BACKEND_URL=http://localhost:8000
   ```
   `mongo` is the Docker service name used by the backend container. `DOCKER_PUBLIC_BACKEND_URL` is embedded into the frontend and must be reachable from your browser, so use `localhost:8000` for local Docker.
4. Run the stack from the project root:
   ```bash
   docker-compose up --build
   ```
5. Seed initial data in another terminal:
   ```bash
   docker-compose exec backend python scripts/populate_doctors.py
   docker-compose exec backend python scripts/seed_calendar.py
   ```
6. The services will be available at:
   - **Frontend**: `http://localhost:9002`
   - **Backend API**: `http://localhost:8000`

## Environment Variables

### Backend (.env)
- `GOOGLE_API_KEY`: Your Google Gemini API key.
- `N8N_WEBHOOK_SECRET`: Shared secret for optional n8n webhook validation. Leave empty to disable `/webhook`.
- `MONGODB_URI`: MongoDB connection string.
- `MONGODB_DB`: MongoDB database name.
- `JWT_SECRET`: Secret used to sign backend bearer tokens.
- `SMTP_HOST`: SMTP server hostname for confirmation emails (optional).
- `SMTP_PORT`: SMTP server port (default: `587`).
- `SMTP_USERNAME`: SMTP username (optional if the server does not require auth).
- `SMTP_PASSWORD`: SMTP password (optional if the server does not require auth).
- `SMTP_FROM_EMAIL`: Sender email address.
- `SMTP_FROM_NAME`: Sender display name (default: `MediFlow`).
- `SMTP_USE_TLS`: Whether to use TLS/starttls (default: `true`).
- `CLINIC_TIMEZONE`: Clinic timezone (default: `Asia/Kathmandu`).
- `CLINIC_OPEN_HOUR`: Opening hour in 24-hour time (default: `9`).
- `CLINIC_CLOSE_HOUR`: Closing hour in 24-hour time (default: `17`).
- `CLINIC_SLOT_MINUTES`: Appointment slot duration (default: `30`).
- `DEFAULT_DOCTOR_NAME`: Default doctor name for scheduling (optional).

### Frontend (.env)
- `NEXT_PUBLIC_BACKEND_URL`: URL of the FastAPI backend (default: `http://localhost:8000`).

## Project Structure

- `backend/`: FastAPI application, LangGraph agents, and services.
  - `agents/`: LLM-based logic for intake, triage, and scheduling.
  - `services/`: Integrations with MongoDB, Calendar, and Notify.
- `frontend/`: Next.js application with React components.
  - `src/components/`: UI components for Chat, Dashboard, and Auth.
  - `src/context/`: Authentication and state management.
- `docs/`: Additional documentation and design blueprints.

## License

This project is licensed under the MIT License.
