import { useEffect, useRef, useState } from 'react'

import { recognizeFaces } from '../../services/faceService'
import useLocalStorage from '../../hooks/useLocalStorage'

const SCAN_INTERVAL_MS = 2500

export default function FaceCamera({ status, onResults, classId, activeSessionId }) {
  const videoRef = useRef(null)
  const onResultsRef = useRef(onResults)
  const [recognitionSettings] = useLocalStorage('recognitionSettings', {
    similarityThreshold: 0.35,
    requiredFrames: 3,
    minFaceSize: 80,
  })
  const [cameraError, setCameraError] = useState('')

  onResultsRef.current = onResults

  useEffect(() => {
    if (status !== 'running') return undefined

    let stream
    let timer
    let scanning = false
    let active = true
    setCameraError('')

    const startCamera = async () => {
      try {
        stream = await navigator.mediaDevices.getUserMedia({
          video: { facingMode: 'environment' },
          audio: false,
        })
        if (!active) {
          stream.getTracks().forEach((track) => track.stop())
          return
        }

        const video = videoRef.current
        if (!video) {
          stream.getTracks().forEach((track) => track.stop())
          return
        }

        video.srcObject = stream
        await video.play()
        if (!active) return
        timer = window.setInterval(async () => {
          const video = videoRef.current
          if (!active || scanning || !video?.videoWidth) return

          scanning = true
          const canvas = document.createElement('canvas')
          const scale = Math.min(1, 640 / video.videoWidth)
          canvas.width = Math.round(video.videoWidth * scale)
          canvas.height = Math.round(video.videoHeight * scale)
          const context = canvas.getContext('2d')
          if (!context) {
            setCameraError('This browser cannot process camera frames.')
            window.clearInterval(timer)
            scanning = false
            return
          }
          context.drawImage(video, 0, 0, canvas.width, canvas.height)

          try {
            const result = await recognizeFaces(
              canvas.toDataURL('image/jpeg', 0.75),
              recognitionSettings,
              classId,
              activeSessionId,
            )
            if (active) onResultsRef.current(result)
          } catch (error) {
            if (active) {
              setCameraError(
                error.response?.data?.detail || 'Face recognition is unavailable. Check the backend.',
              )
              window.clearInterval(timer)
            }
          } finally {
            scanning = false
          }
        }, SCAN_INTERVAL_MS)
      } catch (error) {
        if (active) {
          setCameraError(
            error.name === 'NotAllowedError'
              ? 'Allow camera access to start recognition.'
              : 'Unable to start the camera. Use HTTPS and check the camera connection.',
          )
        }
      }
    }

    startCamera()
    return () => {
      active = false
      window.clearInterval(timer)
      stream?.getTracks().forEach((track) => track.stop())
    }
  }, [status, classId, activeSessionId])

  return (
    <div className="face-camera">
      {status === 'running' ? (
        <>
          <video ref={videoRef} className="face-camera__video" autoPlay playsInline muted />
          {cameraError && <p className="face-camera__error" role="alert">{cameraError}</p>}
          <p className="form-field__hint">Scanning every 2.5 seconds. Review attendance marks manually.</p>
        </>
      ) : (
        <div className="camera-placeholder">
          <h3>{status === 'paused' ? 'Camera paused' : 'Camera off'}</h3>
          <p>Start an attendance session to use this device's camera.</p>
        </div>
      )}
    </div>
  )
}
