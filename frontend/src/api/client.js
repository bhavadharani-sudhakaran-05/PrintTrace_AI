const API_BASE = '/api';

async function request(path, options = {}) {
  const res = await fetch(`${API_BASE}${path}`, options);
  const data = await res.json().catch(() => ({}));
  if (!res.ok) {
    throw new Error(data.error || `Request failed (${res.status})`);
  }
  return data;
}

export const api = {
  getAuthProviders: () => request('/auth/providers'),
  login: (payload) =>
    request('/auth/login', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload)
    }),
  register: (payload) =>
    request('/auth/register', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload)
    }),
  verifyEmail: (payload) =>
    request('/auth/verify-email', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload)
    }),
  resendCode: (email) =>
    request('/auth/resend-code', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ email })
    }),
  forgotPassword: (email) =>
    request('/auth/forgot-password', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ email })
    }),
  resetPassword: (payload) =>
    request('/auth/reset-password', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload)
    }),
  getMe: (token) =>
    request('/auth/me', {
      headers: { Authorization: `Bearer ${token}` }
    }),
  getDashboard: () => request('/dashboard'),
  getBatches: (params = {}) => {
    const qs = new URLSearchParams(
      Object.entries(params).filter(([, v]) => v !== undefined && v !== '')
    ).toString();
    return request(`/batches${qs ? `?${qs}` : ''}`);
  },
  getBatchById: (id) => request(`/batches/${id}`),
  updateBatch: (id, payload) =>
    request(`/batches/${id}`, {
      method: 'PATCH',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload)
    }),
  deleteBatch: (id) =>
    request(`/batches/${id}`, {
      method: 'DELETE'
    }),
  analyzeInspection: (formData) =>
    request('/analyze', {
      method: 'POST',
      body: formData
    }),
  getAnalytics: () => request('/analytics'),
  getSettings: () => request('/settings'),
  updateSettings: (payload) =>
    request('/settings', {
      method: 'PUT',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload)
    })
};

export const SAMPLE_FABRIC_IMAGES = [
  {
    id: 'sample-cracking.png',
    label: 'Cracking Sample',
    defect: 'Cracking',
    url: '/uploads/samples/sample-cracking.png',
    preset: {
      ink_type: 'Reactive Ink',
      fabric_type: 'Cotton',
      temperature_c: 160,
      curing_time_sec: 60,
      printing_pressure_bar: 2.5
    }
  },
  {
    id: 'sample-bleeding.png',
    label: 'Bleeding Sample',
    defect: 'Bleeding',
    url: '/uploads/samples/sample-bleeding.png',
    preset: {
      ink_type: 'Water-Based Ink',
      ink_viscosity: 'Low (210 cP)',
      fabric_type: 'Polyester-Cotton Blend',
      temperature_c: 165,
      curing_time_sec: 90,
      printing_pressure_bar: 3.7,
      ambient_humidity_pct: 76
    }
  },
  {
    id: 'sample-fading.png',
    label: 'Fading Sample',
    defect: 'Fading',
    url: '/uploads/samples/sample-fading.png',
    preset: {
      ink_type: 'Discharge Ink',
      fabric_type: 'Cotton',
      temperature_c: 192,
      curing_time_sec: 135,
      printing_pressure_bar: 1.9
    }
  },
  {
    id: 'sample-pinholes.png',
    label: 'Pinholes Sample',
    defect: 'Pinholes',
    url: '/uploads/samples/sample-pinholes.png',
    preset: {
      ink_type: 'Silicone Ink',
      ink_viscosity: 'High (760 cP)',
      fabric_type: 'Polyester',
      temperature_c: 164,
      curing_time_sec: 95,
      printing_pressure_bar: 1.7,
      print_speed_m_min: 16
    }
  },
  {
    id: 'sample-uneven.png',
    label: 'Uneven Coverage',
    defect: 'Uneven Coverage',
    url: '/uploads/samples/sample-uneven.png',
    preset: {
      ink_type: 'Plastisol Ink',
      ink_viscosity: 'High (790 cP)',
      fabric_type: 'Cotton',
      temperature_c: 168,
      curing_time_sec: 95,
      printing_pressure_bar: 1.5
    }
  },
  {
    id: 'sample-clean.png',
    label: 'Clean Print (Pass)',
    defect: 'No Defect',
    url: '/uploads/samples/sample-clean.png',
    preset: {
      ink_type: 'Reactive Ink',
      fabric_type: 'Cotton',
      temperature_c: 170,
      curing_time_sec: 95,
      printing_pressure_bar: 2.5
    }
  }
];
