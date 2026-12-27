import { Navigate, Outlet, Route, Routes } from 'react-router'
import { useAuth } from './auth/AuthContext'
import { DarkBackground } from './components/DarkBackground'
import { Header } from './components/Header'
import { EncryptPage } from './pages/EncryptPage'
import { EnterKeyPage } from './pages/EnterKeyPage'
import { InboxPage } from './pages/InboxPage'
import { LoginPage } from './pages/LoginPage'
import { NewMessagePage } from './pages/NewMessagePage'
import { RegisterPage } from './pages/RegisterPage'
import { SentPage } from './pages/SentPage'
import { StartPage } from './pages/StartPage'
import { VerifyPage } from './pages/VerifyPage'

function OnlyLoggedIn() {
  return useAuth().user ? <Outlet /> : <Navigate to="/login" replace />
}

function OnlyLoggedOut() {
  const { user, isNew } = useAuth()
  if (user) return <Navigate to="/inbox" replace state={{ welcome: isNew }} />
  return (
    <div className="dark">
      <DarkBackground />
      <Outlet />
    </div>
  )
}

export function App() {
  return (
    <>
      <Header />
      <Routes>
        <Route element={<OnlyLoggedOut />}>
          <Route path="/" element={<StartPage />} />
          <Route path="/login" element={<LoginPage />} />
          <Route path="/register" element={<RegisterPage />} />
        </Route>
        <Route element={<OnlyLoggedIn />}>
          <Route path="/inbox/:messageId?" element={<InboxPage />} />
          <Route path="/inbox/:messageId/key" element={<EnterKeyPage />} />
          <Route path="/new" element={<NewMessagePage />} />
          <Route path="/new/image" element={<EncryptPage />} />
          <Route path="/new/verify" element={<VerifyPage />} />
          <Route path="/new/sent" element={<SentPage />} />
        </Route>
        <Route path="*" element={<Navigate to="/" replace />} />
      </Routes>
    </>
  )
}
