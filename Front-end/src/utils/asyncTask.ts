import axios from "axios";

const API_BASE = `http://${window.location.hostname}:5000`;

function authHeaders() {
  const token = localStorage.getItem("token");
  return token ? { Authorization: `Bearer ${token}` } : {};
}

/**
 * Interroge /api/ai/tasks/<task_id> jusqu'à ce que la tâche se termine.
 * Retourne le contenu de `task.result` (même forme que l'ancienne réponse synchrone).
 * Fonctionne pour toutes les tâches de fond : analyse fichier, audio, plagiat,
 * matching jury, coach oral, planification.
 */
export async function pollTaskResult(
  taskId: string,
  opts: { timeoutMs?: number; intervalMs?: number } = {}
): Promise<any> {
  const timeoutMs = opts.timeoutMs ?? 10 * 60 * 1000; // 10 min (analyses plagiat longues)
  const intervalMs = opts.intervalMs ?? 2500;
  const deadline = Date.now() + timeoutMs;

  while (Date.now() < deadline) {
    const res = await axios.get(`${API_BASE}/api/ai/tasks/${taskId}`, {
      headers: authHeaders(),
    });
    const t = res.data?.task;
    if (!t) throw new Error("Tâche introuvable");
    if (t.status === "completed") return t.result;
    if (t.status === "error") throw new Error(t.error || "Erreur lors du traitement");
    if (t.status === "cancelled") throw new Error("Traitement annulé");
    await new Promise((r) => setTimeout(r, intervalMs));
  }
  throw new Error("Délai d'attente dépassé pour le traitement");
}
