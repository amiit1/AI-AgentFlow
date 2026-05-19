import { Timestamp } from "firebase/firestore";

export type Severity = "Low" | "Medium" | "High";
export type AppointmentStatus = "confirmed" | "pending" | "cancelled";

export interface Doctor {
  id: string;
  full_name: string;
  specialization: string;
  experience_years: number;
  rating: number;
  bio: string;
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
  slot_start: Timestamp;
  slot_end?: Timestamp;
  status: AppointmentStatus;
  doctor_id?: string;
  doctor_name?: string;
  created_at: Timestamp;
  updated_at?: Timestamp;
  confirmed_at?: Timestamp;
  session_id?: string;
}

export interface Patient {
  id: string;
  email: string;
  full_name: string;
  created_at: Timestamp;
}
