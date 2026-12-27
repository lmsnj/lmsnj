// Fungsi murni Dasbor Progres (RPT-J04): peta mapel per rombel dan hal yang perlu ditindaklanjuti.

/** { idRombel: [{ curriculum, subject, filled, expected, teachers }] }; mapel dengan beberapa guru digabung. */
export function subjectsByGroup(data) {
  const groups = {}
  for (const teacher of data?.teachers ?? [])
    for (const item of teacher.items) {
      const list = (groups[item.class_group] ??= new Map())
      const cell = list.get(item.curriculum) ?? { ...item, teachers: [] }
      if (teacher.id) cell.teachers.push(teacher.name)
      list.set(item.curriculum, cell)
    }
  return Object.fromEntries(
    Object.entries(groups).map(([id, cells]) => [
      id,
      [...cells.values()].sort((a, b) => a.subject.localeCompare(b.subject)),
    ]),
  )
}

/** Keadaan satu kotak: done | partial | empty | none (tanpa siswa). */
export function cellState({ filled, expected }) {
  if (!expected) return 'none'
  if (filled >= expected) return 'done'
  return filled ? 'partial' : 'empty'
}

// Warna kotak; keterangannya selalu ditulis di atas peta dan di rincian.
export const CELL_TONES = {
  done: 'bg-brand-600',
  partial: 'bg-amber-400',
  empty: 'bg-slate-200',
  none: 'bg-slate-100',
}

/** Hal terpenting untuk pimpinan, yang paling menghambat dulu. `filter` = penyaring rombel terkait (bila ada). */
export function nextActions(data) {
  if (!data) return []
  const orphan = data.teachers.find((t) => !t.id && t.items.length)
  const idle = data.teachers.filter((t) => t.id && t.expected && !t.filled)
  const noHomeroom = data.class_groups.filter((g) => !g.homeroom_teacher)
  const ready = data.class_groups.filter(
    (g) => g.state === 'draft' && g.grades.percent >= 100 && g.homeroom.percent >= 100,
  )
  const waiting = data.class_groups.filter((g) => g.state === 'submitted')
  const unreleased = data.class_groups.filter((g) => g.state === 'final' && !g.released)
  return [
    orphan && {
      id: 'orphan',
      count: orphan.items.length,
      text: 'mapel-rombel belum punya guru',
      hint: 'Isi guru di Pengaturan > Struktur Kurikulum',
    },
    noHomeroom.length && {
      id: 'homeroom',
      count: noHomeroom.length,
      text: 'rombel belum punya wali kelas',
      hint: noHomeroom.map((g) => g.name).join(', '),
    },
    idle.length && {
      id: 'idle',
      count: idle.length,
      text: 'guru belum mengisi nilai sama sekali',
      hint: 'Pilih namanya di daftar guru, lalu Ingatkan',
    },
    waiting.length && {
      id: 'waiting',
      count: waiting.length,
      text: 'rombel menunggu validasi',
      hint: waiting.map((g) => g.name).join(', '),
    },
    ready.length && {
      id: 'ready',
      count: ready.length,
      text: 'rombel lengkap dan siap diajukan',
      hint: ready.map((g) => g.name).join(', '),
    },
    unreleased.length && {
      id: 'unreleased',
      count: unreleased.length,
      text: 'rombel Final belum dirilis ke siswa',
      hint: unreleased.map((g) => g.name).join(', '),
    },
  ].filter(Boolean)
}
