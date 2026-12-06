const API_BASE = (import.meta.env.VITE_API_BASE_URL || '/api').replace(/\/$/, '')

let refreshRequest

async function request(path, options = {}) {
  let response
  try {
    response = await fetch(`${API_BASE}/auth${path}`, {
      ...options,
      credentials: 'include',
      signal: AbortSignal.timeout(20000),
      headers: {
        ...(options.body ? { 'Content-Type': 'application/json' } : {}),
        ...options.headers,
      },
    })
  } catch {
    throw new Error('Cannot reach the authentication service. Check the backend and retry.')
  }

  const data = await response.json()
  if (!response.ok) {
    const error = new Error(
      data.detail || data.message || 'The authentication request failed.',
    )
    error.status = response.status
    throw error
  }
  return data
}

export function register(email, password) {
  return request('/register', {
    method: 'POST',
    body: JSON.stringify({ email, password }),
  })
}

export function login(email, password) {
  return request('/login', {
    method: 'POST',
    body: JSON.stringify({ email, password }),
  })
}

export function refresh() {
  if (!refreshRequest) {
    refreshRequest = request('/refresh', { method: 'POST' }).finally(() => {
      refreshRequest = undefined
    })
  }
  return refreshRequest
}

export function logout() {
  return request('/logout', { method: 'POST' })
}

export function getCurrentUser(accessToken) {
  return request('/me', {
    headers: { Authorization: `Bearer ${accessToken}` },
  })
}
