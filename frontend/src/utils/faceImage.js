const MAX_IMAGE_BYTES = 4 * 1024 * 1024
const MAX_IMAGE_EDGE = 1200

export function captureFaceFrame(video) {
  if (!video.videoWidth || !video.videoHeight) {
    throw new Error('Wait for the camera preview before taking a photo')
  }

  const scale = Math.min(1, MAX_IMAGE_EDGE / Math.max(video.videoWidth, video.videoHeight))
  const canvas = document.createElement('canvas')
  canvas.width = Math.round(video.videoWidth * scale)
  canvas.height = Math.round(video.videoHeight * scale)
  const context = canvas.getContext('2d')
  if (!context) throw new Error('This browser cannot process the camera image')

  context.drawImage(video, 0, 0, canvas.width, canvas.height)
  const imageData = canvas.toDataURL('image/jpeg', 0.8)
  if (imageData.length > MAX_IMAGE_BYTES * 1.4) {
    throw new Error('The image is too large; please try again')
  }
  return imageData
}
