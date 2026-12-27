import { Navigate, Outlet, Route, Routes } from 'react-router'
import { useAuth } from './auth/AuthContext'
import { Header } from './components/Header'
import { InboxPage } from './pages/InboxPage'
import { LoginPage } from './pages/LoginPage'
import { NewMessagePage } from './pages/NewMessagePage'
import { RegisterPage } from './pages/RegisterPage'

function OnlyLoggedIn() {
  return useAuth().user ? <Outlet /> : <Navigate to="/login" replace />
}

function OnlyLoggedOut() {
  const { user, isNew } = useAuth()
  return user ? <Navigate to="/inbox" replace state={{ welcome: isNew }} /> : <Outlet />
}

export function App() {
  return (
    <>
      <Header />
      <Routes>
        <Route element={<OnlyLoggedOut />}>
          <Route path="/login" element={<LoginPage />} />
          <Route path="/register" element={<RegisterPage />} />
        </Route>
        <Route element={<OnlyLoggedIn />}>
          <Route path="/inbox" element={<InboxPage />} />
          <Route path="/new" element={<NewMessagePage />} />
        </Route>
        <Route path="*" element={<Navigate to="/inbox" replace />} />
      </Routes>
    </>
  )
}
