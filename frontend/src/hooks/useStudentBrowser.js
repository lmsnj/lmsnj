import { useEffect, useState } from 'react'
import { classGroupsApi, studentsApi } from '../api/rapor'
import { getErrorMessage } from '../utils/errors'
import { neighbour } from '../utils/studentProfile'
import useDebounce from './useDebounce'
import useFetch from './useFetch'

const EMPTY = { search: '', academic_year: '', class_group: '', status: '' }

/**
 * Daftar siswa buku induk + penyaring + siswa yang dibuka; dipakai halaman Buku Induk dan Rapor Siswa.
 * `openId` (opsional) = siswa yang langsung dibuka dari tautan; `onOpened(student)` dipanggil setelah dimuat.
 */
export default function useStudentBrowser(openId, onOpened) {
  const [filters, setFilters] = useState(EMPTY)
  const [page, setPageNumber] = useState(1)
  const [selected, setSelected] = useState(null)
  const [problem, setProblem] = useState('')
  const search = useDebounce(filters.search)
  const list = useFetch(studentsApi.list, { ...filters, search, page })
  const groups = useFetch(classGroupsApi.list)

  useEffect(() => {
    if (!openId) return
    studentsApi
      .get(openId)
      .then((student) => {
        setFilters({ ...EMPTY, search: student.full_name })
        setSelected(student)
        onOpened?.(student)
      })
      .catch((err) => setProblem(getErrorMessage(err)))
    // onOpened sengaja tidak dipantau: tautan hanya dibuka sekali
    // oxlint-disable-next-line react-hooks/exhaustive-deps
  }, [openId])

  const rows = list.data?.results ?? []
  // Baris terbaru dari server; di layar lebar siswa pertama langsung tampil agar panel tidak kosong.
  const shown = selected ? (rows.find((r) => r.id === selected.id) ?? selected) : rows[0]

  return {
    filters,
    // Ganti tahun ajaran = pilihan rombel dikosongkan, karena rombel hanya milik satu tahun ajaran.
    setFilter: (name, value) => {
      setFilters({
        ...filters,
        [name]: value,
        ...(name === 'academic_year' ? { class_group: '' } : {}),
      })
      setPageNumber(1)
      setSelected(null)
    },
    page,
    setPage: (value) => {
      setPageNumber(value)
      setSelected(null)
    },
    list,
    rows,
    groups: groups.data ?? [],
    group: (groups.data ?? []).find((g) => String(g.id) === filters.class_group),
    selected,
    shown,
    select: (row) => row && setSelected(row),
    close: () => setSelected(null),
    previous: shown ? neighbour(rows, shown.id, -1) : null,
    next: shown ? neighbour(rows, shown.id, 1) : null,
    error: problem || list.error || groups.error,
  }
}
