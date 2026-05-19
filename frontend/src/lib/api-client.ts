'use server';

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
  patient_id?: string;
  id_token?: string;
}

export interface ChatResponse {
  response: string;
  confirmed: boolean;
  slot?: string;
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
      },
      body: JSON.stringify({
        session_id: request.session_id,
        message: request.message,
        message_log: request.message_log?.map(m => m.content) || [],
        patient_id: request.patient_id,
        id_token: request.id_token,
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
