import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'
import test from 'node:test'
import { FONT_OPTIONS, fontStack } from './fonts.js'

test('pilihan huruf sama dengan backend', () => {
  const source = readFileSync(
    new URL('../../../backend/apps/common/appearance.py', import.meta.url),
    'utf8',
  )
  const block = source.slice(source.indexOf('FONT_CHOICES'))
  const choices = [...block.matchAll(/^ {4}\("(\w+)", "([^"]+)"/gm)].map((match) => ({
    value: match[1],
    label: match[2],
  }))
  assert.deepEqual(choices, FONT_OPTIONS)
})

test('huruf bawaan / tidak dikenal mengikuti gaya', () => {
  assert.equal(fontStack('bawaan'), null)
  assert.equal(fontStack('huruf-baru'), null)
  assert.match(fontStack('segoe'), /^'Segoe UI', 'Open Sans Variable'/)
})
