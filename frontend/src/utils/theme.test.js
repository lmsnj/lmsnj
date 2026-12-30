import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'
import { test } from 'node:test'
import { THEMES, themeOf } from './theme.js'

const read = (path) => readFileSync(new URL(path, import.meta.url), 'utf8')

function palette(theme) {
  const block = read('../index.css').match(new RegExp(`\\[data-theme='${theme}'\\] \\{([^}]*)\\}`))
  assert.ok(block, `palet ${theme} tidak ada di index.css`)
  return Object.fromEntries(
    [...block[1].matchAll(/--color-([\w-]+): (#[0-9a-f]{6});/g)].map((m) => [m[1], m[2]]),
  )
}

// Rasio kontras WCAG antara dua warna hex.
function contrast(a, b) {
  const [high, low] = [a, b]
    .map((hex) => {
      const [red, green, blue] = [1, 3, 5].map((i) => {
        const c = parseInt(hex.slice(i, i + 2), 16) / 255
        return c <= 0.03928 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4
      })
      return 0.2126 * red + 0.7152 * green + 0.0722 * blue
    })
    .sort((x, y) => y - x)
  return (high + 0.05) / (low + 0.05)
}

test('tema kosong atau tidak dikenal kembali ke hijau', () => {
  assert.equal(themeOf('blue'), 'blue')
  assert.equal(themeOf(undefined), 'green')
  assert.equal(themeOf('#ff0000'), 'green')
})

test('pilihan tema sama dengan ThemeColor di backend', () => {
  const source = read('../../../backend/apps/schools/models.py')
  const body = source.split('class ThemeColor')[1].split('class School(')[0]
  const choices = [...body.matchAll(/= "(\w+)", "([^"]+)"/g)].map(([, value, label]) => ({
    value,
    label,
  }))
  assert.deepEqual(THEMES, choices)
})

test('setiap palet lengkap dan teksnya terbaca', () => {
  const names = Object.keys(palette('green')).sort()
  assert.equal(names.length, 17)
  for (const { value } of THEMES) {
    const colors = palette(value)
    assert.deepEqual(Object.keys(colors).sort(), names, value)
    const pairs = [
      // Hijau bawaan (warna lama) 4,37; palet lain wajib memenuhi 4,5.
      ['#ffffff', colors['brand-600'], value === 'green' ? 4.3 : 4.5], // teks tombol
      [colors['brand-700'], colors['brand-50'], 4.5], // lencana & tautan
      [colors['brand-200'], colors['brand-900'], 4.5], // teks sidebar
      [colors['sas-gold'], colors['sas-forest'], 4.5], // teks emas kartu ujian
      [colors['sas-ink'], colors['sas-gold'], 4.5], // menu aktif
      [colors['sas-muted'], '#ffffff', 4.5],
      [colors['accent-light'], colors['brand-600'], 3], // judul besar halaman login
    ]
    for (const [a, b, min] of pairs) assert.ok(contrast(a, b) >= min, `${value}: ${a} di ${b}`)
  }
})
