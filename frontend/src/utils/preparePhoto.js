import { fitPhoto } from './chatFiles'

/**
 * Memperkecil foto di HP sebelum dikirim (foto kamera 5 MB menjadi sekitar 300 KB) agar hemat kuota.
 * GIF dibiarkan supaya tetap bergerak; file yang tidak bisa dibaca dikirim apa adanya dan diperiksa server.
 */
export async function preparePhoto(file) {
  if (file.type === 'image/gif') return { file }
  try {
    const bitmap = await createImageBitmap(file, { imageOrientation: 'from-image' })
    const size = fitPhoto(bitmap.width, bitmap.height)
    const canvas = document.createElement('canvas')
    Object.assign(canvas, size)
    const context = canvas.getContext('2d')
    // JPEG tidak mengenal transparan: tanpa alas putih, latar PNG menjadi hitam.
    context.fillStyle = 'white'
    context.fillRect(0, 0, size.width, size.height)
    context.drawImage(bitmap, 0, 0, size.width, size.height)
    bitmap.close()
    const blob = await new Promise((resolve) => canvas.toBlob(resolve, 'image/jpeg', 0.82))
    if (!blob) return { file }
    const name = `${file.name.replace(/\.[^.]+$/, '') || 'foto'}.jpg`
    return { file: new File([blob], name, { type: 'image/jpeg' }), ...size }
  } catch {
    return { file }
  }
}
