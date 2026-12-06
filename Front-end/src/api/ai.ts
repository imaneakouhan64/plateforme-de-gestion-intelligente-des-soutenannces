import axios from 'axios';

const API_BASE = `http://${window.location.hostname}:5000`;

function authHeaders() {
  const token = localStorage.getItem('token');
  return token ? { Authorization: `Bearer ${token}` } : {};
}

// ---------- Jury / Analyse IA ----------
// Version asynchrone : lance l'analyse en tâche de fond
export const juryCopilotAsync = (rapportId: number) =>
  axios.post(`${API_BASE}/api/ai/jury-copilot-async/${rapportId}`, {}, { headers: authHeaders() });

// Suivi de l'avancement d'une tâche asynchrone
export const getTaskStatus = (taskId: string) =>
  axios.get(`${API_BASE}/api/ai/tasks/${taskId}`, { headers: authHeaders() });



// ---------- Étudiant : Coach oral ----------
export const analyzeOralPitch = (payload: {
  speech_text: string;
  allocated_minutes: number;
  title?: string;
  keywords?: string[];
}) => axios.post(`${API_BASE}/api/ai/oral-coach/analyze`, payload, { headers: authHeaders() });

// ---------- Étudiant : Assistant IA conversationnel ----------
export const askAssistant = (payload: {
  question: string;
  history?: { role: "user" | "assistant"; content: string }[];
  conversation_id?: number;
  model?: string;
}) => axios.post(`${API_BASE}/api/ai/student-assistant`, payload, { headers: authHeaders() });

// Modèles Gemini disponibles au choix dans l'assistant
export const getAIModels = () =>
  axios.get<{ models: { id: string; label: string }[]; default: string }>(
    `${API_BASE}/api/ai/models`, { headers: authHeaders() }
  );

// ---------- Admin : Délibération ----------
export const getPromotionDeliberation = (params: { filiere?: string; niveau?: string; date?: string }) =>
  axios.get(`${API_BASE}/api/ai/deliberation/promotion`, { params, headers: authHeaders() });

export const validateDeliberation = (payload: { filiere?: string; niveau?: string; date_soutenance?: string }) =>
  axios.post(`${API_BASE}/api/ai/deliberation/validate`, payload, { headers: authHeaders() });

// ---------- Analyse de fichiers ----------
export const analyzeFile = (file: File) => {
  const formData = new FormData();
  formData.append('file', file);
  return axios.post(`${API_BASE}/api/ai/analyze-file`, formData, {
    headers: {
      ...authHeaders(),
      'Content-Type': 'multipart/form-data'
    }
  });
};

// ---------- Transcription audio ----------
export const transcribeAudio = (audioFile: File) => {
  const formData = new FormData();
  formData.append('audio', audioFile);
  return axios.post(`${API_BASE}/api/ai/transcribe-audio`, formData, {
    headers: {
      ...authHeaders(),
      'Content-Type': 'multipart/form-data'
    }
  });
};

// ---------- Assistant IA amélioré (avec garde-fou) ----------
export const assistantEnhanced = (payload: {
  question: string;
  history?: { role: "user" | "assistant"; content: string }[];
  document_text?: string;
  conversation_id?: number;
  model?: string;
}) => axios.post(`${API_BASE}/api/ai/assistant-enhanced`, payload, { headers: authHeaders() });

// ---------- Historique des conversations IA ----------
export interface AIConversation {
  id: number;
  title: string;
  created_at: string | null;
  updated_at: string | null;
  message_count?: number;
}

export interface AIMessage {
  id: number;
  role: "user" | "assistant";
  content: string;
  source: string | null;
  created_at: string | null;
}

export const listConversations = () =>
  axios.get<AIConversation[]>(`${API_BASE}/api/ai/conversations`, { headers: authHeaders() });

export const getConversation = (id: number) =>
  axios.get<AIConversation & { messages: AIMessage[] }>(`${API_BASE}/api/ai/conversations/${id}`, { headers: authHeaders() });

export const renameConversation = (id: number, title: string) =>
  axios.put(`${API_BASE}/api/ai/conversations/${id}`, { title }, { headers: authHeaders() });

export const deleteConversation = (id: number) =>
  axios.delete(`${API_BASE}/api/ai/conversations/${id}`, { headers: authHeaders() });

export const addConversationMessage = (id: number, payload: { role: "user" | "assistant"; content: string; source?: string }) =>
  axios.post(`${API_BASE}/api/ai/conversations/${id}/messages`, payload, { headers: authHeaders() });


