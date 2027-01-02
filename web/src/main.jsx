// The starting point: loads the fonts and the styles, and puts the App on the page.
import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'

import '@fontsource/mukta/400.css'
import '@fontsource/mukta/600.css'
import '@fontsource/mukta/700.css'
import '@fontsource/martel/800.css'
import './styles.css'

import App from './App.jsx'

createRoot(document.getElementById('root')).render(
  <StrictMode>
    <App />
  </StrictMode>,
)
