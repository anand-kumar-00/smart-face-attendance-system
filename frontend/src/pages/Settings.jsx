import { useState } from 'react'

import FormField from '../components/common/FormField'
import PageHeader from '../components/layout/PageHeader'
import useLocalStorage from '../hooks/useLocalStorage'
import useToast from '../hooks/useToast'
import useAuth from '../hooks/useAuth'

const DEFAULT_SETTINGS = {
  similarityThreshold: 0.45,
  requiredFrames: 3,
  minFaceSize: 80,
}

const clamp = (value, min, max) => Math.min(max, Math.max(min, value))

export default function Settings() {
  const toast = useToast()
  const { user } = useAuth()
  const [savedSettings, setSavedSettings] = useLocalStorage('recognitionSettings', DEFAULT_SETTINGS)
  const [draft, setDraft] = useState(savedSettings)

  const handleChange = (field) => (event) => {
    setDraft((current) => ({ ...current, [field]: Number(event.target.value) }))
  }

  const handleSave = (event) => {
    event.preventDefault()
    const cleaned = {
      similarityThreshold: clamp(draft.similarityThreshold, 0.3, 0.8),
      requiredFrames: Math.round(clamp(draft.requiredFrames, 1, 10)),
      minFaceSize: Math.round(clamp(draft.minFaceSize, 40, 300)),
    }
    setDraft(cleaned)
    setSavedSettings(cleaned)
    toast.success('Recognition settings saved in this browser')
  }

  const handleReset = () => {
    setDraft(DEFAULT_SETTINGS)
    setSavedSettings(DEFAULT_SETTINGS)
    toast.info('Default settings restored')
  }

  return (
    <>
      <PageHeader
        title="Settings"
        description="Account details and face recognition preferences."
      />

      <div className="settings-grid">
        <section className="card">
          <div className="card__header">
            <h2>Account</h2>
          </div>
          <div className="form-stack">
            <FormField label="Name" htmlFor="account-name">
              <input id="account-name" className="input" value={user?.name || ''} disabled readOnly />
            </FormField>
            <FormField
              label="Role"
              htmlFor="account-role"
              hint="Details are supplied by the signed-in account."
            >
              <input
                id="account-role"
                className="input"
                value={user?.role === 'admin' ? 'Administrator' : 'Staff'}
                disabled
                readOnly
              />
            </FormField>
          </div>
        </section>

        <section className="card">
          <div className="card__header">
            <h2>Face recognition</h2>
          </div>
          <form className="form-stack" onSubmit={handleSave}>
            <FormField
              label="Similarity threshold"
              htmlFor="setting-threshold"
              hint="Higher is stricter: fewer wrong matches, but more students missed."
            >
              <div className="range-row">
                <input
                  id="setting-threshold"
                  type="range"
                  min="0.3"
                  max="0.8"
                  step="0.01"
                  value={draft.similarityThreshold}
                  onChange={handleChange('similarityThreshold')}
                />
                <output htmlFor="setting-threshold">{draft.similarityThreshold.toFixed(2)}</output>
              </div>
            </FormField>

            <FormField
              label="Frames that must agree"
              htmlFor="setting-frames"
              hint="Attendance is marked only after this many consecutive frames match the same student (1 to 10)."
            >
              <input
                id="setting-frames"
                type="number"
                min="1"
                max="10"
                className="input"
                value={draft.requiredFrames}
                onChange={handleChange('requiredFrames')}
              />
            </FormField>

            <FormField
              label="Minimum face size (pixels)"
              htmlFor="setting-face-size"
              hint="Smaller faces are ignored because they are unreliable (40 to 300)."
            >
              <input
                id="setting-face-size"
                type="number"
                min="40"
                max="300"
                className="input"
                value={draft.minFaceSize}
                onChange={handleChange('minFaceSize')}
              />
            </FormField>

            <p className="form-note">
              These values are saved in this browser for this installation.
            </p>

            <div className="form-actions">
              <button type="button" className="button button--secondary" onClick={handleReset}>
                Reset to defaults
              </button>
              <button type="submit" className="button button--primary">
                Save settings
              </button>
            </div>
          </form>
        </section>

        <section className="card">
          <div className="card__header">
            <h2>Biometric data</h2>
          </div>
          <ul className="plain-list">
            <li>Face registration stores a normalised face template, not the original photo.</li>
            <li>Deleting a student also deletes their face data.</li>
            <li>Face data is never returned by the API and is limited to authorised staff.</li>
          </ul>
        </section>
      </div>
    </>
  )
}
