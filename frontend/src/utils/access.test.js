import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'
import { test } from 'node:test'
import {
  canOpen,
  effectiveUser,
  filterNavByModules,
  groupModules,
  moduleForPath,
  PAGE_MODULES,
  toggleModule,
} from './access.js'

const read = (path) => readFileSync(new URL(path, import.meta.url), 'utf8')

test('kode fitur sama dengan backend', () => {
  const source = read('../../../backend/apps/access/modules.py')
  const codes = [...source.matchAll(/^ {4}Module\(\s*"(\w+)"/gm)].map((match) => match[1])
  assert.ok(codes.length > 10)
  assert.deepEqual([...new Set(Object.values(PAGE_MODULES))].sort(), codes.sort())
})

test('setiap halaman sekolah di menu admin punya kode fitur', () => {
  const source = read('../layouts/navigation.js')
  const pages = [...source.matchAll(/to: '(\/admin\/[^']+)'/g)].map((match) => match[1])
  const superAdminOnly = ['/admin/sekolah', '/admin/masuk-sebagai', '/admin/hak-akses']
  for (const page of pages) {
    if (!superAdminOnly.includes(page)) assert.ok(moduleForPath(page), page)
  }
})

test('alamat halaman -> fitur', () => {
  assert.equal(moduleForPath('/admin/kelas/12?tab=siswa'), 'kelas')
  assert.equal(moduleForPath('/pengumuman?baru=1'), 'pengumuman')
  assert.equal(moduleForPath('/admin'), null)
  assert.equal(moduleForPath('/obrolan'), null)
})

test('halaman & menu dibatasi hanya di Mode Admin sebagian', () => {
  assert.equal(canOpen('/admin/pengguna', null), true)
  assert.equal(canOpen('/admin/pengguna', ['kelas']), false)
  assert.equal(canOpen('/obrolan', ['kelas']), true)
  const nav = {
    groups: [
      { id: 'a', items: [{ to: '/admin/kelas' }, { to: '/admin/pengguna' }] },
      { id: 'b', items: [{ to: '/admin/statistik' }] },
    ],
  }
  assert.equal(filterNavByModules(nav, null), nav)
  assert.deepEqual(filterNavByModules(nav, ['kelas']).groups, [
    { id: 'a', items: [{ to: '/admin/kelas' }] },
  ])
})

test('user efektif', () => {
  const teacher = { id: 1, role: 'teacher' }
  const some = { modules: ['kelas'], is_full: false }
  assert.equal(effectiveUser(null, some, 'admin'), null)
  const acting = effectiveUser(teacher, some, 'admin')
  assert.deepEqual(
    [acting.role, acting.base_role, acting.acting, acting.modules],
    ['admin', 'teacher', true, ['kelas']],
  )
  assert.equal(effectiveUser(teacher, { ...some, is_full: true }, 'admin').modules, null)
  const normal = effectiveUser(teacher, some, null)
  assert.deepEqual([normal.role, normal.can_switch, normal.acting], ['teacher', true, false])
  // Hak sudah dicabut, atau peran lain: mode tersimpan diabaikan.
  assert.equal(effectiveUser(teacher, { modules: [] }, 'admin').role, 'teacher')
  // Admin: dibatasi hanya jika ceklisnya tidak penuh.
  const admin = effectiveUser({ role: 'admin' }, some, null)
  assert.deepEqual(
    [admin.role, admin.acting, admin.limited, admin.modules],
    ['admin', false, true, ['kelas']],
  )
  assert.deepEqual(
    effectiveUser({ role: 'admin' }, { modules: [], is_full: false }, null).modules,
    [],
  )
  assert.equal(
    effectiveUser({ role: 'admin' }, { modules: ['kelas'], is_full: true }, null).limited,
    false,
  )
  assert.equal(effectiveUser({ role: 'student' }, some, 'admin').role, 'student')
})

test('mencentang fitur', () => {
  const all = ['a', 'b', 'c']
  assert.deepEqual(toggleModule({ modules: ['c'] }, 'a', all), {
    modules: ['a', 'c'],
    is_full: false,
  })
  assert.deepEqual(toggleModule({ modules: ['a'] }, 'a', all), { modules: [], is_full: false })
  assert.deepEqual(toggleModule({ modules: all, is_full: true }, 'b', all), {
    modules: ['a', 'c'],
    is_full: false,
  })
})

test('kelompok fitur', () => {
  const rows = [
    { group: 'X', code: 1 },
    { group: 'X', code: 2 },
    { group: 'Y', code: 3 },
  ]
  assert.deepEqual(
    groupModules(rows).map((group) => group.modules.length),
    [2, 1],
  )
})
