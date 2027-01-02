// The box at the bottom where the citizen writes a message.
import { useState } from 'react'

export default function Composer({ texts, isBlocked, onSend }) {
  const [draft, setDraft] = useState('')
  const canSend = draft.trim() !== '' && !isBlocked

  // Runs for the button and for the Enter key
  function submit(event) {
    event.preventDefault() // without this, the browser reloads the page
    if (!canSend) return
    onSend(draft.trim())
    setDraft('')
  }

  return (
    <form className="composer" onSubmit={submit}>
      {/* maxLength is the same limit as in app/schemas.py */}
      <input
        value={draft}
        onChange={(event) => setDraft(event.target.value)}
        aria-label={texts.message}
        placeholder={texts.placeholder}
        maxLength={1000}
        autoComplete="off"
      />
      <button type="submit" disabled={!canSend}>{texts.send}</button>
    </form>
  )
}
