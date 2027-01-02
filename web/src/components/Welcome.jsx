// The first screen, before any message: the schemes we know, and our promise to the citizen.
import { useEffect, useState } from 'react'

import { getSchemes } from '../api.js'
import { schemeName } from '../texts.js'

export default function Welcome({ texts, language, onAsk }) {
  const [schemes, setSchemes] = useState([])
  const [hasFailed, setHasFailed] = useState(false)

  // Load the list once. It comes from the OKF files, so a new file appears here by itself.
  useEffect(() => {
    getSchemes().then(setSchemes).catch(() => setHasFailed(true))
  }, [])

  return (
    <section className="welcome">
      <h1>{texts.title}</h1>
      <p className="intro">{texts.intro}</p>

      {hasFailed && <p className="intro">{texts.schemesFailed}</p>}
      <ul className="schemes">
        {schemes.map((scheme) => {
          const name = schemeName(scheme, language)
          return (
            <li key={scheme.id}>
              <h2>{name}</h2>
              <div className="choices">
                <button type="button" onClick={() => onAsk(texts.askEligible(name))}>
                  {texts.canIGetIt}
                </button>
                <button type="button" onClick={() => onAsk(texts.askWhat(name))}>
                  {texts.whatIsIt}
                </button>
              </div>
            </li>
          )
        })}
      </ul>

      <div className="promise">
        <strong>{texts.promise}</strong>
        <p>{texts.guidance}</p>
      </div>
    </section>
  )
}
