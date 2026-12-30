import { extractColors } from './palette'

const SIZE = 120 // cukup untuk mengenali warna, ringan di HP

/** Warna utama logo dari File (belum diunggah) atau alamat logo tersimpan. */
export async function colorsFromLogo(source) {
  // 'reload': gambar yang tersimpan di cache dari <img> tidak membawa izin CORS untuk canvas.
  const blob =
    source instanceof Blob ? source : await (await fetch(source, { cache: 'reload' })).blob()
  const image = await createImageBitmap(blob)
  const scale = Math.min(1, SIZE / Math.max(image.width, image.height))
  const canvas = document.createElement('canvas')
  canvas.width = Math.max(1, Math.round(image.width * scale))
  canvas.height = Math.max(1, Math.round(image.height * scale))
  const context = canvas.getContext('2d')
  context.drawImage(image, 0, 0, canvas.width, canvas.height)
  image.close()
  return extractColors(context.getImageData(0, 0, canvas.width, canvas.height).data)
}
