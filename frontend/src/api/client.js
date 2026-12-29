const BASE_URL = (import.meta.env.VITE_API_BASE_URL || 'http://127.0.0.1:8000').replace(/\/$/, '');

let activeUsername = '';

export function setActiveUsername(username) {
  activeUsername = username || '';
}

export function getApiBaseUrl() {
  return BASE_URL;
}

export class ApiError extends Error {
  constructor(message, status, payload) {
    super(message);
    this.name = 'ApiError';
    this.status = status;
    this.payload = payload;
  }
}

export async function apiRequest(path, options = {}) {
  const url = `${BASE_URL}${path.startsWith('/') ? path : `/${path}`}`;
  const headers = {
    Accept: 'application/json',
    ...(options.body ? { 'Content-Type': 'application/json' } : {}),
    ...(activeUsername ? { 'X-Username': activeUsername } : {}),
    ...(options.headers || {})
  };

  const response = await fetch(url, {
    method: options.method || 'GET',
    headers,
    body: options.body ? JSON.stringify(options.body) : undefined
  });

  if (options.responseType === 'blob') {
    if (!response.ok) {
      const text = await response.text();
      throw new ApiError(`Request failed (${response.status})`, response.status, text);
    }
    return response.blob();
  }

  const contentType = response.headers.get('content-type') || '';
  const payload = contentType.includes('application/json') ? await response.json() : await response.text();

  if (!response.ok) {
    const detail = payload && typeof payload === 'object' ? payload.detail : null;
    const message =
      (detail && typeof detail === 'object' ? detail.message : detail) ||
      (payload && payload.message) ||
      `HTTP ${response.status}`;
    throw new ApiError(typeof message === 'string' ? message : JSON.stringify(message), response.status, payload);
  }

  return payload;
}
