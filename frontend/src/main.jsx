import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import { BrowserRouter } from 'react-router-dom'
import './theme.css'
import './site.css'
import App from './App.jsx'
import { installPressOrigin, installScrollGlow } from './motion.js'

installPressOrigin()
installScrollGlow()

createRoot(document.getElementById('root')).render(
  <StrictMode>
    <BrowserRouter>
      <App />
    </BrowserRouter>
  </StrictMode>,
)
