import { useContext } from 'react'

import { DemoDataContext } from '../context/DemoDataContext'

export default function useDemoData() {
  const data = useContext(DemoDataContext)
  if (!data) {
    throw new Error('useDemoData must be used inside <DemoDataProvider>')
  }
  return data
}
