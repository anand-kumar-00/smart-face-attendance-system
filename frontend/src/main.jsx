import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import { BrowserRouter, HashRouter } from 'react-router-dom'

import App from './App'
import { AuthProvider } from './context/AuthContext'
import { AttendanceDataProvider } from './context/AttendanceDataContext'
import { ToastProvider } from './context/ToastContext'
import './styles/variables.css'
import './styles/global.css'
import './styles/components.css'
import './styles/layout.css'
import './styles/pages.css'

const Router = import.meta.env.MODE === 'live' ? HashRouter : BrowserRouter

createRoot(document.getElementById('root')).render(
  <StrictMode>
    <Router>
      <ToastProvider>
        <AuthProvider>
          <AttendanceDataProvider>
            <App />
          </AttendanceDataProvider>
        </AuthProvider>
      </ToastProvider>
    </Router>
  </StrictMode>,
)
