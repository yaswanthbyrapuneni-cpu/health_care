import { createContext, useContext, useEffect, useState } from 'react'

const AuthContext = createContext(null)

export function AuthProvider({ children }) {
  const [user, setUser] = useState(() => {
    try { return JSON.parse(localStorage.getItem('aarogya_user')) } catch { return null }
  })

  const login = ({ role, name, facility, token, id, district, email }) => {
    const u = { role, name, facility, token, id, district, email, loginAt: Date.now() }
    localStorage.setItem('aarogya_user', JSON.stringify(u))
    setUser(u)
  }

  const logout = () => {
    localStorage.removeItem('aarogya_user')
    setUser(null)
  }

  useEffect(() => {
    const onUnauthorized = () => setUser(null)
    window.addEventListener('aarogya:unauthorized', onUnauthorized)
    return () => window.removeEventListener('aarogya:unauthorized', onUnauthorized)
  }, [])

  return (
    <AuthContext.Provider value={{ user, login, logout }}>
      {children}
    </AuthContext.Provider>
  )
}

export function useAuth() {
  return useContext(AuthContext)
}
