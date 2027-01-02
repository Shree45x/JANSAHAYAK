// The top bar: the name, the "New chat" button and the language switch.
import { LANGUAGES } from '../texts.js'

export default function Header({ texts, language, onLanguage, onNewChat }) {
  return (
    <header className="header">
      <span className="logo" aria-hidden="true">ज</span>
      <span className="name">{texts.appName}</span>
      {/* onNewChat is null while the chat is empty, so there is nothing to clear */}
      {onNewChat && (
        <button type="button" className="new-chat" onClick={onNewChat}>{texts.newChat}</button>
      )}
      <div className="languages" role="group" aria-label={texts.chooseLanguage}>
        {LANGUAGES.map(({ code, label }) => (
          <button
            key={code}
            type="button"
            lang={code}
            aria-pressed={code === language}
            onClick={() => onLanguage(code)}
          >
            {label}
          </button>
        ))}
      </div>
    </header>
  )
}
