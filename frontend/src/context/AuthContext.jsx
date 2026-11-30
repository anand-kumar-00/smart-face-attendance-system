import { createContext, useCallback, useEffect, useMemo, useState } from 'react'

import { fetchCurrentUser, login, register } from '../services/authService'

export const AuthContext = createContext(null)

export function AuthProvider({ children }) {
  const [user, setUser] = useState(null)
  const [isLoading, setIsLoading] = useState(true)

  useEffect(() => {
    const token = window.localStorage.getItem('authToken')
    if (!token) {
      setIsLoading(false)
      return
    }
    fetchCurrentUser()
      .then(setUser)
      .catch(() => {
        window.localStorage.removeItem('authToken')
        window.localStorage.removeItem('authUser')
      })
      .finally(() => setIsLoading(false))
  }, [])

  const signIn = useCallback(async (email, password) => {
    const result = await login(email, password)
    window.localStorage.setItem('authToken', result.access_token)
    window.localStorage.setItem('authUser', JSON.stringify(result.user))
    setUser(result.user)
    return result.user
  }, [])

  const signUp = useCallback(async (name, email, password) => {
    const result = await register(name, email, password)
    window.localStorage.setItem('authToken', result.access_token)
    window.localStorage.setItem('authUser', JSON.stringify(result.user))
    setUser(result.user)
    return result.user
  }, [])

  const signOut = useCallback(() => {
    window.localStorage.removeItem('authToken')
    window.localStorage.removeItem('authUser')
    setUser(null)
  }, [])

  const value = useMemo(
    () => ({ user, isLoading, signIn, signUp, signOut }),
    [user, isLoading, signIn, signUp, signOut],
  )
  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>
}
