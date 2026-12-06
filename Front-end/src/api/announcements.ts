import axios from 'axios';

const API_BASE = `http://${window.location.hostname}:5000`;

function authHeaders() {
  const token = localStorage.getItem('token');
  return token ? { Authorization: `Bearer ${token}` } : {};
}

export const announcementsService = {
  list: (targetRole?: string) =>
    axios.get(`${API_BASE}/api/announcements/`, {
      params: targetRole ? { target: targetRole } : {},
      headers: authHeaders()
    }),

  create: (formData: FormData) =>
    axios.post(`${API_BASE}/api/announcements/`, formData, {
      headers: { ...authHeaders(), 'Content-Type': 'multipart/form-data' }
    }),

  update: (id: number, formData: FormData) =>
    axios.put(`${API_BASE}/api/announcements/${id}`, formData, {
      headers: { ...authHeaders(), 'Content-Type': 'multipart/form-data' }
    }),

  delete: (id: number) =>
    axios.delete(`${API_BASE}/api/announcements/${id}`, { headers: authHeaders() }),

  downloadAttachment: (id: number) =>
    `${API_BASE}/api/announcements/attachment/${id}`,

  markAsRead: (id: number) =>
    axios.post(`${API_BASE}/api/announcements/${id}/mark-read`, {}, {
      headers: authHeaders()
    }),

  listJuryMembers: () =>
    axios.get(`${API_BASE}/api/announcements/jury-members`, {
      headers: authHeaders()
    }),

  dismiss: (id: number) =>
    axios.post(`${API_BASE}/api/announcements/${id}/dismiss`, {}, {
      headers: authHeaders()
    })
};
