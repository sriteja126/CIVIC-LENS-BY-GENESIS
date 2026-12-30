export const API_BASE_URL = (import.meta.env.VITE_API_BASE_URL || 'http://localhost:8000').replace(/\/$/, '');

export function resolveAssetUrl(url) {
  if (!url) return null;
  if (url.startsWith('http://') || url.startsWith('https://') || url.startsWith('data:')) {
    return url;
  }
  return `${API_BASE_URL}${url.startsWith('/') ? '' : '/'}${url}`;
}

export function getStoredToken() {
  return localStorage.getItem('civiclens_token') || '';
}

export function setStoredToken(token) {
  if (token) {
    localStorage.setItem('civiclens_token', token);
  } else {
    localStorage.removeItem('civiclens_token');
  }
}

async function request(path, options = {}) {
  const token = getStoredToken();
  const headers = new Headers(options.headers || {});
  if (token && !headers.has('Authorization')) {
    headers.set('Authorization', `Bearer ${token}`);
  }
  if (!(options.body instanceof FormData) && !headers.has('Content-Type')) {
    headers.set('Content-Type', 'application/json');
  }

  const res = await fetch(`${API_BASE_URL}${path}`, {
    ...options,
    headers,
  });

  const text = await res.text();
  let data = null;
  try {
    data = text ? JSON.parse(text) : null;
  } catch {
    data = { detail: text };
  }

  if (!res.ok) {
    const message = data?.detail || data?.message || `Request failed (${res.status})`;
    throw new Error(typeof message === 'string' ? message : JSON.stringify(message));
  }
  return data;
}

export const api = {
  health: () => request('/api/health'),
  modelStatus: () => request('/api/ai/model-status'),

  // Auth
  login: (payload) => request('/api/auth/login', { method: 'POST', body: JSON.stringify(payload) }),
  register: (payload) => request('/api/auth/register', { method: 'POST', body: JSON.stringify(payload) }),
  me: () => request('/api/auth/me'),
  updateProfile: (payload) => request('/api/auth/profile', { method: 'PATCH', body: JSON.stringify(payload) }),
  changePassword: (payload) => request('/api/auth/change-password', { method: 'POST', body: JSON.stringify(payload) }),
  sendOtp: (payload) => request('/api/auth/otp/send', { method: 'POST', body: JSON.stringify(payload) }),
  verifyOtp: (payload) => request('/api/auth/otp/verify', { method: 'POST', body: JSON.stringify(payload) }),
  registerAuthoritySelf: (payload) => request('/api/auth/register-authority', { method: 'POST', body: JSON.stringify(payload) }),
  sendEmailOtp: () => request('/api/auth/email-otp/send', { method: 'POST' }),
  verifyEmailOtp: (payload) => request('/api/auth/email-otp/verify', { method: 'POST', body: JSON.stringify(payload) }),
  demoAccounts: () => request('/api/auth/demo-accounts'),

  // AI
  classifyImage: (file) => {
    const fd = new FormData();
    fd.append('file', file);
    return request('/api/ai/classify', { method: 'POST', body: fd });
  },
  checkDuplicates: (payload) => request('/api/ai/check-duplicates', { method: 'POST', body: JSON.stringify(payload) }),
  recommendPriority: (payload) => request('/api/ai/recommend-priority', { method: 'POST', body: JSON.stringify(payload) }),
  verifyResolution: (complaintId, file) => {
    const fd = new FormData();
    fd.append('file', file);
    return request(`/api/ai/verify-resolution/${complaintId}`, { method: 'POST', body: fd });
  },

  // Complaints
  listComplaints: (params = {}) => {
    const qs = new URLSearchParams();
    Object.entries(params).forEach(([k, v]) => {
      if (v !== undefined && v !== null && v !== '') qs.set(k, String(v));
    });
    const suffix = qs.toString() ? `?${qs.toString()}` : '';
    return request(`/api/complaints${suffix}`);
  },
  getComplaint: (id) => request(`/api/complaints/${id}`),
  trackComplaint: (trackingId) => request(`/api/complaints/track/${encodeURIComponent(trackingId)}`),
  createComplaint: (payload) => request('/api/complaints', { method: 'POST', body: JSON.stringify(payload) }),
  updateStatus: (id, payload) => request(`/api/complaints/${id}/status`, { method: 'PATCH', body: JSON.stringify(payload) }),
  assignDepartment: (id, payload) => request(`/api/complaints/${id}/assign`, { method: 'POST', body: JSON.stringify(payload) }),
  confirmDuplicate: (id, payload) => request(`/api/complaints/${id}/confirm-duplicate`, { method: 'POST', body: JSON.stringify(payload) }),
  confirmResolution: (id, payload) => request(`/api/complaints/${id}/confirm-resolution`, { method: 'POST', body: JSON.stringify(payload) }),
  submitFeedback: (id, payload) => request(`/api/complaints/${id}/feedback`, { method: 'POST', body: JSON.stringify(payload) }),
  escalateComplaint: (id, payload) => request(`/api/complaints/${id}/escalate`, { method: 'POST', body: JSON.stringify(payload) }),
  authorityDashboard: (wardId) => {
    const qs = wardId ? `?ward_id=${encodeURIComponent(wardId)}` : '';
    return request(`/api/complaints/authority/dashboard${qs}`);
  },

  // Notifications
  notifications: (unreadOnly = false) => request(`/api/notifications${unreadOnly ? '?unread_only=true' : ''}`),
  markNotificationRead: (id) => request(`/api/notifications/${id}/read`, { method: 'PATCH' }),
  markAllNotificationsRead: () => request('/api/notifications/read-all', { method: 'POST' }),

  // Reference & Location
  referenceData: () => request('/api/analytics/reference-data'),
  telanganaDistricts: (district) => {
    const qs = district ? `?district=${encodeURIComponent(district)}` : '';
    return request(`/api/location/telangana-districts${qs}`);
  },
  telanganaUlbs: (district) => {
    const qs = district ? `?district=${encodeURIComponent(district)}` : '';
    return request(`/api/location/telangana-ulbs${qs}`);
  },
  ulbWards: (ulb, district) => {
    const qs = new URLSearchParams({ ulb });
    if (district) qs.set('district', district);
    return request(`/api/location/ulb-wards?${qs.toString()}`);
  },
  resolveWard: (payload) => request('/api/location/resolve-ward', { method: 'POST', body: JSON.stringify(payload) }),
  validateLocation: (payload) => request('/api/location/validate-location', { method: 'POST', body: JSON.stringify(payload) }),
  analyticsOverview: (params = {}) => {
    const qs = new URLSearchParams();
    Object.entries(params).forEach(([k, v]) => {
      if (v !== undefined && v !== null && v !== '') qs.set(k, String(v));
    });
    const suffix = qs.toString() ? `?${qs.toString()}` : '';
    return request(`/api/analytics/overview${suffix}`);
  },
  mandalDevelopment: (district, mandal) =>
    request(
      `/api/analytics/mandal-development?district=${encodeURIComponent(district)}&mandal=${encodeURIComponent(mandal)}`
    ),
  comparePeriods: (periodAId, periodBId) => {
    const qs = new URLSearchParams();
    if (periodAId) qs.set('period_a_id', periodAId);
    if (periodBId) qs.set('period_b_id', periodBId);
    const suffix = qs.toString() ? `?${qs.toString()}` : '';
    return request(`/api/analytics/compare-periods${suffix}`);
  },
  askAssistant: (payload) => request('/api/analytics/assistant', { method: 'POST', body: JSON.stringify(payload) }),

  // Admin
  adminUsers: (params = {}) => {
    const qs = new URLSearchParams();
    Object.entries(params).forEach(([k, v]) => {
      if (v !== undefined && v !== null && v !== '') qs.set(k, String(v));
    });
    const suffix = qs.toString() ? `?${qs.toString()}` : '';
    return request(`/api/admin/users${suffix}`);
  },
  adminUpdateUser: (id, payload) => request(`/api/admin/users/${id}`, { method: 'PATCH', body: JSON.stringify(payload) }),
  adminUpdateUserStatus: (id, payload) => request(`/api/admin/users/${id}/status`, { method: 'POST', body: JSON.stringify(payload) }),
  adminRegisterAuthority: (payload) => request('/api/admin/authorities', { method: 'POST', body: JSON.stringify(payload) }),
  adminUpdateAuthorityJurisdiction: (id, payload) =>
    request(`/api/admin/authorities/${id}/jurisdiction`, { method: 'PUT', body: JSON.stringify(payload) }),
  adminCreateMunicipality: (payload) => request('/api/admin/municipalities', { method: 'POST', body: JSON.stringify(payload) }),
  adminCreateWard: (payload) => request('/api/admin/wards', { method: 'POST', body: JSON.stringify(payload) }),
  adminCreateDepartment: (payload) => request('/api/admin/departments', { method: 'POST', body: JSON.stringify(payload) }),
  adminCreateCategory: (payload) => request('/api/admin/categories', { method: 'POST', body: JSON.stringify(payload) }),
  adminCreatePeriod: (payload) => request('/api/admin/periods', { method: 'POST', body: JSON.stringify(payload) }),
  adminActivityLogs: () => request('/api/admin/activity-logs'),
};
