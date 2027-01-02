// One message in the chat. A bot message can also have an official link and answer buttons.
import { TEXTS } from '../texts.js'

export default function Message({ message, onAnswer }) {
  if (message.from === 'citizen') {
    return <p className="bubble citizen">{message.text}</p>
  }

  // The buttons use the language of the question, not the language of the screen
  const texts = TEXTS[message.language]
  const answers = {
    yes_no: [texts.yes, texts.no, texts.notSure],
    number: [texts.notSure], // the citizen writes the number, such as the age
  }[message.answer_type]

  return (
    <div className="bot" lang={message.language}>
      <div className={message.route === 'scam' ? 'bubble warning' : 'bubble'}>
        <p>{message.text}</p>
        {message.source_url && (
          <p className="source">
            {texts.source}:{' '}
            <a href={message.source_url} target="_blank" rel="noreferrer">
              {new URL(message.source_url).hostname.replace('www.', '')}
            </a>
            {message.source_note && ` (${message.source_note})`}
          </p>
        )}
      </div>
      {answers && onAnswer && (
        <div className="choices">
          {answers.map((answer) => (
            <button key={answer} type="button" onClick={() => onAnswer(answer)}>{answer}</button>
          ))}
        </div>
      )}
    </div>
  )
}
