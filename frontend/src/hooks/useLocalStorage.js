import { useEffect, useState } from 'react'

/** Like useState, but the value survives page refreshes (stored in this browser only). */
export default function useLocalStorage(key, initialValue) {
  const [value, setValue] = useState(() => {
    try {
      const stored = window.localStorage.getItem(key)
      return stored ? JSON.parse(stored) : initialValue
    } catch {
      return initialValue
    }
  })

  useEffect(() => {
    try {
      window.localStorage.setItem(key, JSON.stringify(value))
    } catch {
      // Storage can be blocked (private mode). The value then lives in memory only.
    }
  }, [key, value])

  return [value, setValue]
}
