import assert from 'node:assert/strict'
import { test } from 'node:test'
import {
  buildPalette,
  contrast,
  extractColors,
  fromOklch,
  normalizeHex,
  suggestThemes,
  toOklch,
} from './palette.js'

test('normalizeHex menerima bentuk umum dan menolak yang lain', () => {
  assert.equal(normalizeHex(' #1F8A4C '), '#1f8a4c')
  assert.equal(normalizeHex('1f8a4c'), '#1f8a4c')
  assert.equal(normalizeHex('#abc'), '#aabbcc')
  for (const bad of ['', null, '#12345', 'merah', 'red;}']) assert.equal(normalizeHex(bad), null)
})

test('hex -> OKLCH -> hex kembali sama', () => {
  for (const hex of ['#1f8a4c', '#ff7801', '#36bcba', '#122e54', '#ffffff', '#000000']) {
    const { L, C, H } = toOklch(hex)
    assert.equal(fromOklch(L, C, H), hex)
  }
})

test('palet dari warna apa pun tetap terbaca dan urut dari terang ke gelap', () => {
  const steps = ['00', '33', '66', '99', 'cc', 'ff']
  const colors = steps.flatMap((r) => steps.flatMap((g) => steps.map((b) => `#${r}${g}${b}`)))
  for (const primary of colors) {
    for (const accent of ['', '#ff7801', '#122e54', '#ffff00', '#000000', primary]) {
      const p = buildPalette(primary, accent)
      const pairs = [
        ['#ffffff', p['brand-600'], 4.5],
        ['#ffffff', p['brand-700'], 4.5],
        [p['brand-700'], p['brand-50'], 4.5],
        [p['brand-800'], p['brand-100'], 4.5],
        [p['brand-200'], p['brand-900'], 4.5],
        [p['sas-gold'], p['sas-forest'], 4.5],
        [p['sas-ink'], p['sas-gold'], 4.5],
        [p['sas-muted'], '#ffffff', 4.5],
        [p['accent-light'], p['brand-600'], 3],
      ]
      for (const [a, b, min] of pairs) {
        assert.ok(contrast(a, b) >= min, `${primary}/${accent}: ${a} di ${b} = ${contrast(a, b)}`)
      }
      const shades = [50, 100, 200, 300, 400, 500, 600, 700, 800, 900]
      const lights = shades.map((shade) => toOklch(p[`brand-${shade}`]).L)
      lights.slice(1).forEach((L, i) => assert.ok(L <= lights[i] + 0.005, `${primary}: ${lights}`))
    }
  }
})

test('warna utama yang sudah terbaca tidak diubah, yang terlalu terang digelapkan', () => {
  assert.equal(buildPalette('#1d4ed8')['brand-600'], '#1d4ed8')
  assert.notEqual(buildPalette('#36bcba')['brand-600'], '#36bcba')
})

// Gambar buatan: [[warna RGBA, jumlah piksel], ...]
const image = (parts) =>
  Uint8ClampedArray.from(parts.flatMap(([rgba, count]) => Array(count).fill(rgba).flat()))

test('warna logo: latar diabaikan, rona berdekatan digabung, bercak kecil dibuang', () => {
  const colors = extractColors(
    image([
      [[255, 255, 255, 255], 900],
      [[20, 20, 20, 255], 200],
      [[255, 0, 0, 0], 500], // transparan
      [[255, 120, 1, 255], 300],
      [[250, 130, 20, 255], 60],
      [[54, 188, 186, 255], 120],
      [[120, 40, 200, 255], 4],
    ]),
  )
  assert.deepEqual(colors, ['#ff7801', '#36bcba'])
  assert.deepEqual(extractColors(image([[[0, 0, 0, 255], 50]])), [])
})

test('tawaran kombinasi mengikuti jumlah warna logo', () => {
  assert.deepEqual(suggestThemes([]), [])
  const [green, blue, orange] = ['#1f8a4c', '#1d4ed8', '#ff7801']
  assert.deepEqual(suggestThemes([green]), [{ primary: green, accent: '' }])
  assert.deepEqual(suggestThemes([green, blue]), [
    { primary: green, accent: blue },
    { primary: blue, accent: green },
    { primary: green, accent: '' },
  ])
  // Oranye terluas pun disarankan sebagai aksen (digelapkan = cokelat).
  assert.deepEqual(suggestThemes([orange, '#36bcba'])[0], { primary: '#36bcba', accent: orange })
})
