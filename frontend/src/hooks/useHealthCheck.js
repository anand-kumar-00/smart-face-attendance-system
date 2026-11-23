import { useCallback, useEffect, useState } from 'react'
import { fetchHealth } from '../services/healthService'

export default function useHealthCheck() {
  const [health, setHealth] = useState(null)
  const [isLoading, setIsLoading] = useState(true)
  const [error, setError] = useState(null)

  const refresh = useCallback(async () => {
    setIsLoading(true)
    setError(null)
    try {
      const data = await fetchHealth()
      setHealth(data)
    } catch (err) {
      setHealth(null)
      setError(err.response?.data?.detail || err.message || 'Unable to reach the backend')
    } finally {
      setIsLoading(false)
    }
  }, [])

  useEffect(() => {
    refresh()
  }, [refresh])

  return { health, isLoading, error, refresh }
}
