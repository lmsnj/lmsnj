import assert from 'node:assert/strict'
import { test } from 'node:test'
import {
  clock,
  documentError,
  fileSize,
  fitPhoto,
  messageSummary,
  recordingFormat,
} from './chatFiles.js'

test('ukuran file dan durasi', () => {
  assert.equal(fileSize(10), '1 KB')
  assert.equal(fileSize(820 * 1024), '820 KB')
  assert.equal(fileSize(1.4 * 1024 * 1024), '1,4 MB')
  assert.equal(clock(7.9), '0:07')
  assert.equal(clock(125), '2:05')
  assert.equal(clock(undefined), '0:00')
})

test('dokumen yang boleh dikirim', () => {
  assert.equal(documentError({ name: 'Modul.PDF', size: 100 }), '')
  assert.match(documentError({ name: 'game.exe', size: 100 }), /tidak bisa dikirim/)
  assert.match(documentError({ name: 'a.zip', size: 11 * 1024 * 1024 }), /maksimal 10 MB/)
})

test('foto diperkecil tanpa mengubah perbandingan, foto kecil dibiarkan', () => {
  assert.deepEqual(fitPhoto(4000, 3000), { width: 1600, height: 1200 })
  assert.deepEqual(fitPhoto(640, 480), { width: 640, height: 480 })
})

test('format rekaman mengikuti dukungan browser', () => {
  assert.equal(recordingFormat(() => true).ext, 'm4a')
  assert.equal(recordingFormat((type) => type.includes('webm')).ext, 'webm')
  assert.equal(
    recordingFormat(() => false),
    null,
  )
})

test('ringkasan pesan berlampiran', () => {
  assert.equal(messageSummary({ body: 'halo', attachment: null }), 'halo')
  assert.equal(messageSummary({ body: '', attachment: { kind: 'image' } }), '📷 Foto')
  assert.equal(
    messageSummary({ body: '', attachment: { kind: 'document', name: 'a.pdf' } }),
    '📄 a.pdf',
  )
  assert.equal(messageSummary({ body: '', attachment: { kind: 'audio' } }), '🎤 Pesan suara')
})
