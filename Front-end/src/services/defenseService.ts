const API_BASE = "http://localhost:5000/api/v1";

const getAuthHeaders = () => ({
  Authorization: `Bearer ${localStorage.getItem("token")}`,
});

export const defenseService = {
  // Campaigns
  getCampaigns: async () => {
    const res = await fetch(`${API_BASE}/defense/campaigns`, {
      headers: getAuthHeaders(),
    });
    return res.json();
  },

  getJuryCampaigns: async () => {
    const res = await fetch(`${API_BASE}/defense/jury/campaigns`, {
      headers: getAuthHeaders(),
    });
    return res.json();
  },

  createCampaign: async (data: any) => {
    const res = await fetch(`${API_BASE}/defense/campaigns`, {
      method: "POST",
      headers: {
        ...getAuthHeaders(),
        "Content-Type": "application/json",
      },
      body: JSON.stringify(data),
    });
    return res;
  },

  updateCampaign: async (id: number, data: any) => {
    const res = await fetch(`${API_BASE}/defense/campaigns/${id}`, {
      method: "PUT",
      headers: {
        ...getAuthHeaders(),
        "Content-Type": "application/json",
      },
      body: JSON.stringify(data),
    });
    return res;
  },

  deleteCampaign: async (id: number) => {
    const res = await fetch(`${API_BASE}/defense/campaigns/${id}`, {
      method: "DELETE",
      headers: getAuthHeaders(),
    });
    return res;
  },

  // Student Files
  getStudentFiles: async (campaignId: number) => {
    const res = await fetch(`${API_BASE}/defense/campaigns/${campaignId}/students`, {
      headers: getAuthHeaders(),
    });
    return res.json();
  },

  getStudentFileDetails: async (campaignId: number, studentId: number) => {
    const res = await fetch(`${API_BASE}/defense/campaigns/${campaignId}/students/${studentId}`, {
      headers: getAuthHeaders(),
    });
    return res.json();
  },

  verifyDocument: async (campaignId: number, studentId: number, data: any) => {
    const res = await fetch(`${API_BASE}/defense/campaigns/${campaignId}/students/${studentId}/verify`, {
      method: "POST",
      headers: {
        ...getAuthHeaders(),
        "Content-Type": "application/json",
      },
      body: JSON.stringify(data),
    });
    return res;
  },

  // Student
  getStudentCampaigns: async () => {
    const res = await fetch(`${API_BASE}/defense/student/campaigns`, {
      headers: getAuthHeaders(),
    });
    return res.json();
  },

  submitDocument: async (campaignId: number, formData: FormData) => {
    const res = await fetch(`${API_BASE}/defense/student/campaigns/${campaignId}/submit`, {
      method: "POST",
      headers: getAuthHeaders(),
      body: formData,
    });
    return res;
  },

  submitZip: async (campaignId: number, formData: FormData) => {
    const res = await fetch(`${API_BASE}/defense/student/campaigns/${campaignId}/submit-zip`, {
      method: "POST",
      headers: getAuthHeaders(),
      body: formData,
    });
    return res;
  },

  downloadDocument: async (submissionId: number) => {
    const res = await fetch(`${API_BASE}/defense/student/defense-files/${submissionId}/download`, {
      headers: getAuthHeaders(),
    });
    return res;
  },

  deleteDocument: async (campaignId: number, submissionId: number) => {
    const res = await fetch(`${API_BASE}/defense/student/campaigns/${campaignId}/documents/${submissionId}`, {
      method: "DELETE",
      headers: getAuthHeaders(),
    });
    return res;
  },

  deleteZipBatch: async (campaignId: number, batchId: string) => {
    const res = await fetch(`${API_BASE}/defense/student/campaigns/${campaignId}/zip/${batchId}`, {
      method: "DELETE",
      headers: getAuthHeaders(),
    });
    return res;
  },

  getNotifications: async () => {
    const res = await fetch(`${API_BASE}/defense/student/notifications`, {
      headers: getAuthHeaders(),
    });
    return res.json();
  },

  markNotificationRead: async (notificationId: number) => {
    const res = await fetch(`${API_BASE}/defense/student/notifications/${notificationId}/read`, {
      method: "PUT",
      headers: getAuthHeaders(),
    });
    return res;
  },

  // Jury
  getApprovedReports: async (campaignId: number) => {
    const res = await fetch(`${API_BASE}/defense/jury/campaigns/${campaignId}/approved-reports`, {
      headers: getAuthHeaders(),
    });
    return res.json();
  },
};
