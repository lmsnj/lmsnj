import assert from 'node:assert/strict'
import { test } from 'node:test'
import {
  letterBlocks,
  letterDate,
  letterheadContact,
  letterMessage,
  letterStatus,
} from './letters.js'

test('letterDate memakai nama bulan Indonesia', () => {
  assert.equal(letterDate('2026-11-30'), '30 November 2026')
  assert.equal(letterDate(''), '')
})

test('letterBlocks memisahkan paragraf dan daftar bernomor', () => {
  const body =
    'Berdasarkan hasil monitoring\nperiode ini:\n\n1. JP kurang.\n2. Presensi kosong.\n\nDemikian.'
  assert.deepEqual(letterBlocks(body), [
    { type: 'paragraph', text: 'Berdasarkan hasil monitoring periode ini:' },
    { type: 'list', items: ['JP kurang.', 'Presensi kosong.'] },
    { type: 'paragraph', text: 'Demikian.' },
  ])
})

test('letterheadContact menyusun satu baris & melewati isian kosong', () => {
  assert.equal(
    letterheadContact({ address: 'Jl. A', phone: '0335', fax: '', email: 'a@b.id' }),
    'Alamat : Jl. A  Telp : 0335  Email : a@b.id',
  )
  assert.equal(letterheadContact(null), '')
})

test('letterMessage berisi nomor, perihal, dan tautan', () => {
  const text = letterMessage(
    {
      teacher_name: 'Budi',
      level_label: 'Teguran I',
      signer_title: 'Kepala Sekolah',
      number: '001/ST/XI/2026',
      subject: 'Surat Teguran I',
      issued_on: '2026-11-30',
    },
    'https://smknj.contoh.id/surat?id=1',
  )
  assert.match(text, /001\/ST\/XI\/2026/)
  assert.match(text, /30 November 2026/)
  assert.match(text, /https:\/\/smknj\.contoh\.id\/surat\?id=1/)
})

test('letterStatus', () => {
  assert.equal(letterStatus({ status: 'cancelled', read_at: 'x' }).label, 'Dibatalkan')
  assert.equal(letterStatus({ status: 'sent', read_at: 'x' }).label, 'Sudah dibaca')
  assert.equal(letterStatus({ status: 'sent', read_at: null }).label, 'Belum dibaca')
})
