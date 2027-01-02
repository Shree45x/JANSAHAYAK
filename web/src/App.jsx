// The main component. It remembers the chat and the language, and talks to the backend.
// The components below it only show things and report what the citizen did.
import { useEffect, useRef, useState } from 'react'

import { newSessionId, sendMessage } from './api.js'
import Composer from './components/Composer.jsx'
import Header from './components/Header.jsx'
import Message from './components/Message.jsx'
import Welcome from './components/Welcome.jsx'
import { TEXTS } from './texts.js'

const LANGUAGE_KEY = 'jansahayak-language'

// Read the language chosen last time. Some browsers block storage, so a failure is fine.
function savedLanguage() {
  try {
    const code = localStorage.getItem(LANGUAGE_KEY)
    return TEXTS[code] ? code : 'mr-IN'
  } catch {
    return 'mr-IN'
  }
}

export default function App() {
  const [language, setLanguage] = useState(savedLanguage)
  const [sessionId, setSessionId] = useState(newSessionId)
  // Every message is { from: 'citizen' | 'bot', text, ... }
  const [messages, setMessages] = useState([])
  const [isWaiting, setIsWaiting] = useState(false)
  // The text that could not be sent, so the citizen can send it again with one tap
  const [failedText, setFailedText] = useState(null)
  const bottom = useRef(null)
  // Always the id of the chat on the screen, also inside a slow request
  const currentSession = useRef(sessionId)
  const texts = TEXTS[language]

  // When the language changes: save it, and tell the browser for screen readers
  useEffect(() => {
    document.documentElement.lang = language
    try {
      localStorage.setItem(LANGUAGE_KEY, language)
    } catch {
      // Not saved. The app still works.
    }
  }, [language])

  // Scroll down when something new appears in the chat
  useEffect(() => {
    if (messages.length > 0) bottom.current?.scrollIntoView({ block: 'end' })
  }, [messages, isWaiting, failedText])

  // Ask the backend, and add its answer to the chat
  async function askBackend(text) {
    setFailedText(null)
    setIsWaiting(true)
    try {
      const answer = await sendMessage(text, sessionId)
      // The citizen may have started a new chat while we waited. Then drop this answer.
      if (currentSession.current !== sessionId) return
      setMessages((old) => [
        // Show the message as the server saved it, with personal numbers hidden
        ...old.slice(0, -1),
        { from: 'citizen', text: answer.transcript },
        { from: 'bot', text: answer.reply_text, ...answer },
      ])
    } catch {
      if (currentSession.current === sessionId) setFailedText(text)
    } finally {
      if (currentSession.current === sessionId) setIsWaiting(false)
    }
  }

  // Show the citizen's message at once, and then ask the backend
  function send(text) {
    setMessages((old) => [...old, { from: 'citizen', text }])
    askBackend(text)
  }

  // Forget this chat. The new id means the backend starts from zero too.
  function startNewChat() {
    const id = newSessionId()
    currentSession.current = id
    setSessionId(id)
    setMessages([])
    setFailedText(null)
    setIsWaiting(false)
  }

  const isEmpty = messages.length === 0
  // After a failure the citizen must send the same text again, or start a new chat
  const isBlocked = isWaiting || failedText !== null

  return (
    <div className="app">
      <Header
        texts={texts}
        language={language}
        onLanguage={setLanguage}
        onNewChat={isEmpty ? null : startNewChat}
      />

      <main className="chat">
        {isEmpty && <Welcome texts={texts} language={language} onAsk={send} />}

        {/* role="log" makes screen readers read every new message aloud */}
        <div className="messages" role="log">
          {messages.map((message, index) => (
            <Message
              key={index}
              message={message}
              // Only the newest question gets answer buttons
              onAnswer={index === messages.length - 1 && !isBlocked ? send : null}
            />
          ))}
          {isWaiting && (
            <p className="thinking">
              <span className="dots" aria-hidden="true"><i /><i /><i /></span>
              {texts.thinking}
            </p>
          )}
          {failedText !== null && (
            <div className="failed">
              <p>{texts.failed}</p>
              <button type="button" onClick={() => askBackend(failedText)}>{texts.retry}</button>
            </div>
          )}
        </div>
        <div ref={bottom} />
      </main>

      <Composer key={sessionId} texts={texts} isBlocked={isBlocked} onSend={send} />
    </div>
  )
}
