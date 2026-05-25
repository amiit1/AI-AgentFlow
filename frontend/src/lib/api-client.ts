/**
 * API client for healthcare-agent backend
 */

const BACKEND_BASE_URL = process.env.NEXT_PUBLIC_BACKEND_URL || 'http://localhost:8000';

export interface ChatMessage {
  role: 'user' | 'assistant';
  content: string;
}

export interface ChatRequest {
  session_id: string;
  message: string;
  message_log?: ChatMessage[];
  token?: string;
  requested_specialization?: string;
  requested_doctor_id?: string;
}

export interface GraphNodeInfo {
  id: string;
  label: string;
  description?: string;
}

export interface GraphEdgeInfo {
  from: string;
  to: string;
  condition?: string;
}

export interface GraphTopology {
  nodes: GraphNodeInfo[];
  edges: GraphEdgeInfo[];
}

export interface ChatResponse {
  response: string;
  confirmed: boolean;
  slot?: string;
  doctors?: Doctor[];
  intent?: "booking" | "doctor_discovery" | "general" | string;
  severity?: string;
  missing_fields?: string[];
  next_question?: string;
  appointment_preview?: Record<string, unknown>;
  selected_doctor_id?: string;
  graph_trace?: string[];
  graph_topology?: GraphTopology;
}

export interface ChatHistoryResponse {
  session_id: string;
  messages: ChatMessage[];
}

export interface ChatSessionSummary {
  session_id: string;
  title: string;
  updated_at?: string;
  message_count: number;
}

export interface ChatSessionsResponse {
  sessions: ChatSessionSummary[];
}

export interface Doctor {
  id: string;
  full_name: string;
  specialization: string;
  experience_years: number;
  is_available: boolean;
  bio?: string;
  languages?: string[];
  clinic_days?: string[];
  start_hour?: number;
  end_hour?: number;
  slot_minutes?: number;
  rating?: number;
  consultation_fee?: number;
  education?: string;
  avatar_seed?: string;
}

export interface AppUser {
  id: string;
  email: string;
  is_active?: boolean;
}

export interface AuthResponse {
  access_token: string;
  token_type: 'bearer';
  user: AppUser;
}

export interface Appointment {
  id: string;
  slot_start?: string;
  patient_name: string;
  patient_email: string;
  symptoms: string[] | string;
  severity: "Low" | "Medium" | "High" | "low" | "medium" | "urgent" | string;
  status: "pending" | "confirmed" | "cancelled" | "error" | "calendar_conflict";
  patient_id?: string;
  user_id?: string;
  doctor_name?: string;
}

export interface CalendarEvent {
  id: string;
  title: string;
  start: string;
  end?: string;
  status: string;
  severity?: string;
  doctor_name?: string;
  patient_name?: string;
}

export interface PatientProfile {
  id?: string;
  user_id: string;
  email: string;
  name?: string;
  phone?: string;
  date_of_birth?: string;
  emergency_contact?: string;
  allergies?: string;
  chronic_conditions?: string;
  medications?: string;
  prior_surgeries?: string;
  notes?: string;
  updated_at?: string;
  history?: Array<{ date?: string; notes?: string; doctor?: string }>;
}

async function parseResponse<T>(response: Response): Promise<T> {
  if (!response.ok) {
    const error = await response.json().catch(() => ({ detail: 'Unknown error' }));
    throw new Error(error.detail || `Backend returned ${response.status}`);
  }
  return response.json();
}

export async function register(email: string, password: string): Promise<AuthResponse> {
  const response = await fetch(`${BACKEND_BASE_URL}/auth/register`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ email, password }),
  });
  return parseResponse<AuthResponse>(response);
}

export async function login(email: string, password: string): Promise<AuthResponse> {
  const response = await fetch(`${BACKEND_BASE_URL}/auth/login`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ email, password }),
  });
  return parseResponse<AuthResponse>(response);
}

export async function getMe(token: string): Promise<AppUser> {
  const response = await fetch(`${BACKEND_BASE_URL}/auth/me`, {
    headers: { Authorization: `Bearer ${token}` },
  });
  const data = await parseResponse<{ user: AppUser }>(response);
  return data.user;
}

/**
 * Send a chat message to the backend healthcare-agent
 */
export async function sendChatMessage(request: ChatRequest): Promise<ChatResponse> {
  try {
    const response = await fetch(`${BACKEND_BASE_URL}/chat`, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
        ...(request.token ? { Authorization: `Bearer ${request.token}` } : {}),
      },
      body: JSON.stringify({
        session_id: request.session_id,
        message: request.message,
        message_log: request.message_log?.map(m => m.content) || [],
        requested_specialization: request.requested_specialization,
        requested_doctor_id: request.requested_doctor_id,
      }),
    });

    if (!response.ok) {
      const error = await response.json().catch(() => ({ detail: 'Unknown error' }));
      throw new Error(error.detail || `Backend returned ${response.status}`);
    }

    const data: ChatResponse = await response.json();
    return data;
  } catch (error) {
    console.error('Chat API error:', error);
    throw error;
  }
}

export async function getChatHistory(token: string, sessionId: string): Promise<ChatMessage[]> {
  const response = await fetch(`${BACKEND_BASE_URL}/chat/${sessionId}/history`, {
    headers: { Authorization: `Bearer ${token}` },
  });
  const data = await parseResponse<ChatHistoryResponse>(response);
  return data.messages;
}

export async function getChatSessions(token: string): Promise<ChatSessionSummary[]> {
  const response = await fetch(`${BACKEND_BASE_URL}/chat/sessions`, {
    headers: { Authorization: `Bearer ${token}` },
  });
  const data = await parseResponse<ChatSessionsResponse>(response);
  return data.sessions;
}

/**
 * Fetch available doctors from the backend
 */
export async function getDoctors(specialization?: string): Promise<Doctor[]> {
  try {
    const url = new URL(`${BACKEND_BASE_URL}/doctors`);
    if (specialization) {
      url.searchParams.append('specialization', specialization);
    }

    const response = await fetch(url.toString());
    if (!response.ok) {
      throw new Error('Failed to fetch doctors');
    }

    const data = await response.json();
    return data.doctors;
  } catch (error) {
    console.error('Get doctors error:', error);
    throw error;
  }
}

export async function getAppointments(token: string): Promise<Appointment[]> {
  const response = await fetch(`${BACKEND_BASE_URL}/appointments/me`, {
    headers: { Authorization: `Bearer ${token}` },
  });
  const data = await parseResponse<{ appointments: Appointment[] }>(response);
  return data.appointments;
}

export async function confirmAppointment(token: string, appointmentId: string): Promise<Appointment> {
  const response = await fetch(`${BACKEND_BASE_URL}/appointments/${appointmentId}/confirm`, {
    method: 'PATCH',
    headers: { Authorization: `Bearer ${token}` },
  });
  const data = await parseResponse<{ appointment: Appointment }>(response);
  return data.appointment;
}

export async function getPatientProfile(token: string): Promise<PatientProfile> {
  const response = await fetch(`${BACKEND_BASE_URL}/patients/me`, {
    headers: { Authorization: `Bearer ${token}` },
  });
  const data = await parseResponse<{ profile: PatientProfile }>(response);
  return data.profile;
}

export async function updatePatientProfile(
  token: string,
  profile: {
    name: string;
    phone: string;
    medicalHistory: string;
    dateOfBirth?: string;
    emergencyContact?: string;
    allergies?: string;
    chronicConditions?: string;
    medications?: string;
    priorSurgeries?: string;
    notes?: string;
  }
): Promise<PatientProfile> {
  const response = await fetch(`${BACKEND_BASE_URL}/patients/me`, {
    method: 'PUT',
    headers: {
      'Content-Type': 'application/json',
      Authorization: `Bearer ${token}`,
    },
    body: JSON.stringify(profile),
  });
  const data = await parseResponse<{ profile: PatientProfile }>(response);
  return data.profile;
}

export async function getCalendarEvents(token: string): Promise<CalendarEvent[]> {
  const response = await fetch(`${BACKEND_BASE_URL}/calendar/events`, {
    headers: { Authorization: `Bearer ${token}` },
  });
  const data = await parseResponse<{ events: CalendarEvent[] }>(response);
  return data.events;
}
