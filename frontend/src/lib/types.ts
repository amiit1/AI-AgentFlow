export type Severity = "low" | "medium" | "urgent";
export type AppointmentStatus = "pending" | "confirmed" | "cancelled" | "calendar_conflict" | "error";

export interface Doctor {
  id: string;
  full_name: string;
  specialization: string;
  experience_years: number;
  rating: number;
  bio: string;
  languages?: string[];
  clinic_days?: string[];
  start_hour?: number;
  end_hour?: number;
  slot_minutes?: number;
  consultation_fee?: number;
  education?: string;
  avatar_seed?: string;
  is_available: boolean;
}

export interface Appointment {
  id?: string;
  patient_id: string;
  patient_name: string;
  patient_email: string;
  patient_phone?: string;
  symptoms: string | string[];
  severity: Severity;
  slot_start: string;
  slot_end?: string;
  status: AppointmentStatus;
  doctor_id?: string;
  doctor_name?: string;
  created_at: string;
  updated_at?: string;
  confirmed_at?: string;
  session_id?: string;
}

export interface Patient {
  id: string;
  email: string;
  full_name: string;
  created_at: string;
}
