import React, {createContext, useContext, useEffect, useState} from 'react'
import api from './api'
const Auth = createContext(null)

export function AuthProvider({children}) {
  const [user, setUser] = useState(null)
  const [ready, setReady] = useState(false)
  useEffect(() => {
    localStorage.removeItem('hm_token')
    localStorage.removeItem('hm_user')
    const end = () => setUser(null)
    window.addEventListener('hm-session-ended', end)
    if (sessionStorage.getItem('hm_session')) {
      api.get('/api/auth/me').then(r => setUser(r.data)).catch(end).finally(() => setReady(true))
    } else setReady(true)
    return () => window.removeEventListener('hm-session-ended', end)
  }, [])
  async function save(path, payload) {
    const {data} = await api.post(path, payload)
    sessionStorage.setItem('hm_session', data.access_token)
    setUser(data.user)
    return data.user
  }
  async function logout() {
    try { await api.post('/api/auth/logout') }
    finally { sessionStorage.removeItem('hm_session'); setUser(null) }
  }
  const login = payload => save('/api/auth/login', payload)
  const register = payload => save('/api/auth/register', payload)
  return <Auth.Provider value={{user, login, register, logout}}>{ready ? children : <main>Loading account…</main>}</Auth.Provider>
}
export const useAuth = () => useContext(Auth)
