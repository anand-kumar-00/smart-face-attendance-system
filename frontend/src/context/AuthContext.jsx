import { createContext, useCallback, useEffect, useMemo, useState } from 'react'

import { fetchCurrentUser, login, logout, register } from '../services/authService'

export const AuthContext = createContext(null)

export function AuthProvider({ children }) {
  const [user, setUser] = useState(null)
  const [isLoading, setIsLoading] = useState(true)

  useEffect(() => {
    // Remove credentials left by older browser-storage-based clients.
    window.localStorage.removeItem('authToken')
    window.localStorage.removeItem('authUser')
    window.sessionStorage.removeItem('authToken')
    window.sessionStorage.removeItem('authUser')
    const handleUnauthorized = () => setUser(null)
    window.addEventListener('auth:unauthorized', handleUnauthorized)
    fetchCurrentUser()
      .then(setUser)
      .catch(() => setUser(null))
      .finally(() => setIsLoading(false))
    return () => window.removeEventListener('auth:unauthorized', handleUnauthorized)
  }, [])

  const signIn = useCallback(async (email, password) => {
    const result = await login(email, password)
    setUser(result.user)
    return result.user
  }, [])

  const signUp = useCallback(async (name, email, password) => {
    const result = await register(name, email, password)
    setUser(result.user)
    return result.user
  }, [])

  const signOut = useCallback(async () => {
    await logout()
    setUser(null)
  }, [])

  const value = useMemo(
    () => ({ user, isLoading, signIn, signUp, signOut }),
    [user, isLoading, signIn, signUp, signOut],
  )
  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>
}
