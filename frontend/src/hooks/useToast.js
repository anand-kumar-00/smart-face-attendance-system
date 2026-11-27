import { useContext } from 'react'

import { ToastContext } from '../context/ToastContext'

/** Returns { success, error, info }. Each takes a message string. */
export default function useToast() {
  const toast = useContext(ToastContext)
  if (!toast) {
    throw new Error('useToast must be used inside <ToastProvider>')
  }
  return toast
}
