import { useState } from 'react'
import useDebounce from './useDebounce'

// Kata judul asesmen terakhir (mis. "SAS") diingat di browser dan dipakai kedua halaman rekap.
const KEYWORD_KEY = 'examRecapKeyword'

/** Kata judul + tahun ajaran (dikirim ke server). Mengembalikan params untuk useFetch. */
export default function useRecapQuery() {
  const [keyword, setKeywordState] = useState(() => localStorage.getItem(KEYWORD_KEY) ?? '')
  const [year, setYear] = useState('')
  const setKeyword = (value) => {
    setKeywordState(value)
    localStorage.setItem(KEYWORD_KEY, value)
  }
  const q = useDebounce(keyword.trim())
  return { keyword, setKeyword, year, setYear, params: { q, ...(year ? { year } : {}) } }
}
