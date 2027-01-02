// Every call to the backend lives here. The rest of the app never uses fetch directly.

// LLM answers can be slow, but nobody should wait longer than this
const TIMEOUT_MS = 30000

// Send a request and return the JSON. Any problem becomes an error that App.jsx can show.
async function request(path, options = {}) {
  const response = await fetch(`/api${path}`, {
    ...options,
    signal: AbortSignal.timeout(TIMEOUT_MS),
  })
  if (!response.ok) throw new Error(`The server answered ${response.status}`)
  return response.json()
}

// Send one message of the citizen. Returns reply_text, language, source_url and more.
// The full list of fields is in app/schemas.py.
export function sendMessage(text, sessionId) {
  return request('/chat', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ text, session_id: sessionId }),
  })
}

// Get the schemes that the assistant knows.
export function getSchemes() {
  return request('/schemes')
}

// Make a random id for one chat. It is long, so nobody can guess someone else's chat.
export function newSessionId() {
  const bytes = crypto.getRandomValues(new Uint8Array(16))
  return Array.from(bytes, (byte) => byte.toString(16).padStart(2, '0')).join('')
}
