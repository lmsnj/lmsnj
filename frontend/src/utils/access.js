// Fungsi murni Hak Akses & Mode Admin (lihat apps/access di backend).

/** Halaman admin -> kode fitur di Hak Akses. Kode wajib sama dengan backend apps/access/modules.py. */
export const PAGE_MODULES = {
  '/admin/pengguna': 'pengguna',
  '/admin/masuk-sebagai': 'masuk_sebagai',
  '/admin/kelas': 'kelas',
  '/admin/pengampu': 'kelas',
  '/admin/mapel': 'mapel',
  '/admin/tahun-ajaran': 'tahun_ajaran',
  '/admin/media-interaktif': 'media',
  '/admin/media': 'media',
  '/admin/jadwal': 'jadwal',
  '/admin/presensi': 'presensi',
  '/admin/jadwal-ujian': 'ujian',
  '/admin/rekap-soal': 'ujian',
  '/admin/rekap-peserta-ujian': 'ujian',
  '/admin/bank-soal': 'ujian',
  '/admin/pengawasan': 'ujian',
  '/admin/ujian': 'kartu_ujian',
  '/rapor': 'rapor',
  '/buku-induk': 'rapor',
  '/admin/laporan': 'laporan',
  '/admin/statistik': 'statistik',
  '/admin/pembayaran': 'pembayaran',
  '/pengumuman': 'pengumuman',
  '/admin/identitas': 'identitas',
  '/admin/pengaturan-pembelajaran': 'pengaturan',
}

/** Kode fitur untuk satu alamat halaman, atau null jika halamannya bukan bagian Hak Akses. */
export function moduleForPath(to) {
  const path = to.split(/[?#]/)[0]
  const parts = path.split('/').filter(Boolean)
  const base = `/${parts.slice(0, parts[0] === 'admin' ? 2 : 1).join('/')}`
  return PAGE_MODULES[base] ?? null
}

/** Bolehkah halaman ini dibuka? `modules` null = tidak dibatasi (admin asli, atau Mode Guru). */
export function canOpen(to, modules) {
  const code = moduleForPath(to)
  return !modules || !code || modules.includes(code)
}

/** Menu Mode Admin: hanya fitur yang dicentang. Kelompok yang kosong ikut hilang. */
export function filterNavByModules(nav, modules) {
  if (!modules) return nav
  const groups = nav.groups
    .map((group) => ({ ...group, items: group.items.filter((item) => canOpen(item.to, modules)) }))
    .filter((group) => group.items.length > 0)
  return { ...nav, groups }
}

/**
 * User yang dipakai seluruh aplikasi. Di Mode Admin `role` menjadi admin; `acting` = true dan `modules` = fitur
 * yang boleh dibuka (null = semua). Admin yang dibatasi Super Admin juga punya `modules`. `limited` = hak
 * adminnya tidak penuh, jadi tidak boleh membuat admin atau memberi jabatan. `can_impersonate` terpisah karena
 * Masuk sebagai Pengguna tidak ikut "Semua fitur admin". Peran asli tetap ada di `base_role`.
 */
export function effectiveUser(user, access, mode) {
  if (!user) return null
  const canSwitch = user.role === 'teacher' && Boolean(access?.modules?.length)
  const acting = canSwitch && mode === 'admin'
  const isAdmin = acting || user.role === 'admin'
  const modules = isAdmin && access && !access.is_full ? access.modules : null
  return {
    ...user,
    base_role: user.role,
    role: acting ? 'admin' : user.role,
    can_switch: canSwitch,
    acting,
    modules,
    limited: acting || Boolean(modules),
    can_impersonate:
      user.role === 'foundation' || Boolean(isAdmin && access?.modules.includes('masuk_sebagai')),
  }
}

/** Centang / lepas satu fitur. Fitur `explicit` tidak memengaruhi "Semua fitur admin". */
export function toggleModule(grant, module, all) {
  const { code } = module
  const checked = grant.modules.includes(code)
  const modules = all
    .map((item) => item.code)
    .filter((item) => (item === code ? !checked : grant.modules.includes(item)))
  return { modules, is_full: Boolean(module.explicit && grant.is_full) }
}

/** Centang / lepas "Semua fitur admin"; fitur `explicit` tetap seperti semula. */
export function toggleFull(grant, isFull, all) {
  const modules = all
    .filter((item) => (item.explicit ? grant.modules.includes(item.code) : isFull))
    .map((item) => item.code)
  return { modules, is_full: isFull }
}

/** Fitur dikelompokkan menurut `group`, urutan dari server. */
export function groupModules(modules) {
  const groups = []
  for (const module of modules) {
    const last = groups.at(-1)
    if (last?.label === module.group) last.modules.push(module)
    else groups.push({ label: module.group, modules: [module] })
  }
  return groups
}
