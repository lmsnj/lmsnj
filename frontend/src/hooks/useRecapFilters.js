import { useState } from 'react'
import { EMPTY_RECAP_FILTERS } from '../utils/examRecap'

// Tingkat yang ikut ujian (mis. X & XI saat XII prakerin) diingat di browser, dipakai kedua halaman rekap.
const GRADES_KEY = 'examRecapGrades'

function storedGrades() {
  try {
    const value = JSON.parse(localStorage.getItem(GRADES_KEY))
    return Array.isArray(value) ? value : []
  } catch {
    return []
  }
}

/** Penyaring halaman rekap ujian; pilihan tingkat tersimpan. */
export default function useRecapFilters() {
  const [filters, setState] = useState(() => ({ ...EMPTY_RECAP_FILTERS, grades: storedGrades() }))
  const setFilters = (next) => {
    setState(next)
    localStorage.setItem(GRADES_KEY, JSON.stringify(next.grades))
  }
  return [filters, setFilters]
}
