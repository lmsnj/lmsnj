import assert from 'node:assert/strict'
import { test } from 'node:test'
import { mergeBranding, pickSchool, schoolInitials } from './schools.js'

const schools = [
  { id: 1, name: 'MI Nurul Jadid', is_active: true },
  { id: 2, name: 'SMKS Nurul Jadid', is_active: true },
  { id: 3, name: 'Sekolah Lama', is_active: false },
]

test('memilih sekolah tersimpan jika masih boleh dibuka', () => {
  assert.equal(pickSchool(schools, '2').id, 2)
  assert.equal(pickSchool(schools, 2).id, 2)
})

test('kembali ke sekolah pertama jika tersimpan tidak valid atau nonaktif', () => {
  assert.equal(pickSchool(schools, '99').id, 1)
  assert.equal(pickSchool(schools, '3').id, 1)
  assert.equal(pickSchool(schools, null).id, 1)
  assert.equal(pickSchool([], '1'), null)
})

test('admin yayasan tanpa pilihan tersimpan berada di mode yayasan', () => {
  const options = { firstAsDefault: false }
  assert.equal(pickSchool(schools, null, options), null)
  assert.equal(pickSchool(schools, '99', options), null)
  assert.equal(pickSchool(schools, '2', options).id, 2)
})

test('identitas sekolah menimpa identitas yayasan', () => {
  const app = { school_name: 'Yayasan', slogan: 'A', app_name: 'LMS', logo_url: '/logo-yayasan' }
  assert.deepEqual(mergeBranding(app, null), app)
  const smk = {
    name: 'SMK',
    slogan: 'B',
    logo_url: null,
    theme_color: 'custom',
    theme_primary: '#ff7801',
    theme_accent: '',
  }
  assert.deepEqual(mergeBranding(app, smk), {
    school_name: 'SMK',
    slogan: 'B',
    app_name: 'LMS',
    logo_url: '/logo-yayasan',
    theme_color: 'custom',
    theme_primary: '#ff7801',
    theme_accent: '',
  })
  assert.equal(mergeBranding(app, { ...smk, logo_url: '/logo-smk' }).logo_url, '/logo-smk')
})

test('inisial logo bawaan mengikuti nama sekolah tanpa jenjang', () => {
  assert.equal(schoolInitials('SMKS Nurul Jadid'), 'NJ')
  assert.equal(schoolInitials('SMK Insan Terpadu'), 'IT')
  assert.equal(schoolInitials('SMP Negeri 1 Paiton'), '1P')
  assert.equal(schoolInitials('SMK'), 'S')
  assert.equal(schoolInitials(undefined), '')
})
