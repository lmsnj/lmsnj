import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'
import { test } from 'node:test'
import { contrast } from './palette.js'
import { CUSTOM_THEME, THEMES, themeFields, themeProps } from './theme.js'

const read = (path) => readFileSync(new URL(path, import.meta.url), 'utf8')

function palette(theme) {
  const block = read('../index.css').match(new RegExp(`\\[data-theme='${theme}'\\] \\{([^}]*)\\}`))
  assert.ok(block, `palet ${theme} tidak ada di index.css`)
  return Object.fromEntries(
    [...block[1].matchAll(/--color-([\w-]+): (#[0-9a-f]{6});/g)].map((m) => [m[1], m[2]]),
  )
}

test('tema kosong atau tidak dikenal kembali ke hijau', () => {
  const colorOf = (theme_color) => themeFields({ theme_color }).theme_color
  assert.equal(colorOf('blue'), 'blue')
  assert.equal(colorOf(undefined), 'green')
  assert.equal(colorOf('#ff0000'), 'green')
  assert.equal(colorOf('custom'), 'green') // warna sendiri tanpa warna utama
  assert.equal(themeFields(null).theme_color, 'green')
})

test('warna sendiri menghasilkan variabel yang sama dengan palet di index.css', () => {
  const custom = themeProps({ theme_color: 'custom', theme_primary: '#ff7801', theme_accent: '' })
  assert.equal(custom['data-theme'], 'custom')
  assert.deepEqual(
    Object.keys(custom.style).sort(),
    Object.keys(palette('green'))
      .map((name) => `--color-${name}`)
      .sort(),
  )
  assert.deepEqual(themeProps({ theme_color: 'blue' }).style, {})
})

test('pilihan tema sama dengan ThemeColor di backend', () => {
  const source = read('../../../backend/apps/schools/models.py')
  const body = source.split('class ThemeColor')[1].split('class School(')[0]
  const choices = [...body.matchAll(/= "(\w+)", "([^"]+)"/g)].map(([, value, label]) => ({
    value,
    label,
  }))
  assert.deepEqual([...THEMES, CUSTOM_THEME], choices)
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
