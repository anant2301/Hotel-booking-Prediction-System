import React, { createContext, useContext, useEffect, useState } from 'react'
import api from '../api/client'

const AuthContext = createContext(null)

export function AuthProvider({ children }) {
  const [user, setUser] = useState(() => {
    try {
      const cached = localStorage.getItem('staysense_user')
      return cached ? JSON.parse(cached) : null
    } catch {
      return null
    }
  })
  const [loading, setLoading] = useState(Boolean(localStorage.getItem('staysense_token')))

  useEffect(() => {
    const token = localStorage.getItem('staysense_token')
    if (!token) {
      setLoading(false)
      return
    }
    api
      .get('/auth/me')
      .then((res) => {
        setUser(res.data)
        localStorage.setItem('staysense_user', JSON.stringify(res.data))
      })
      .catch(() => {
        localStorage.removeItem('staysense_token')
        localStorage.removeItem('staysense_user')
        setUser(null)
      })
      .finally(() => setLoading(false))
  }, [])

  const login = async (email, password) => {
    const res = await api.post('/auth/login', { email, password })
    localStorage.setItem('staysense_token', res.data.access_token)
    localStorage.setItem('staysense_user', JSON.stringify(res.data.user))
    setUser(res.data.user)
    return res.data.user
  }

  const logout = () => {
    localStorage.removeItem('staysense_token')
    localStorage.removeItem('staysense_user')
    setUser(null)
  }

  const roleName = user?.role?.name || ''
  const hasRole = (...roles) => roles.includes(roleName)

  return (
    <AuthContext.Provider value={{ user, loading, login, logout, roleName, hasRole }}>
      {children}
    </AuthContext.Provider>
  )
}

export function useAuth() {
  const ctx = useContext(AuthContext)
  if (!ctx) throw new Error('useAuth must be used inside AuthProvider')
  return ctx
}
