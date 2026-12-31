import { useCallback, useEffect, useMemo, useState } from 'react'
import { flushSync } from 'react-dom'
import { accessApi } from '../api/access'
import { authApi } from '../api/auth'
import {
  impersonatorStore,
  modeStore,
  refreshAccessToken,
  schoolStore,
  TENANT,
  setSessionExpiredHandler,
  tokenStore,
} from '../api/client'
import { schoolsApi } from '../api/schools'
import { ROLES } from '../utils/constants'
import { effectiveUser } from '../utils/access'
import { pickSchool } from '../utils/schools'
import { AuthContext } from './auth-context'
import { isInvalidSession } from '../utils/retry'

// Daftar sekolah yang boleh dibuka + sekolah aktif (yang tersimpan, atau sekolah pertama).
// Super Admin tidak otomatis membuka sekolah: tanpa pilihan ia berada di "mode Super Admin".
// Di subdomain sekolah backend hanya mengembalikan sekolah itu, dan sekolah itu langsung dibuka.
async function loadSchools(user) {
  const schools = await schoolsApi.list()
  const school = pickSchool(schools, schoolStore.get(), {
    firstAsDefault: user.role !== ROLES.FOUNDATION || TENANT.mode === 'school',
  })
  if (school) schoolStore.set(school.id)
  else schoolStore.clear()
  const access = await loadAccess(user, school)
  // Tanpa hak akses tampilan kembali ke Mode Guru, jadi header X-Mode juga tidak boleh ikut terkirim.
  if (!access?.modules.length) modeStore.set(null)
  return { schools, school, access }
}

// Fitur admin milik guru / admin ini di sekolah aktif (Hak Akses). Gagal dimuat = guru tanpa Mode Admin; menu
// admin tampil lengkap, tetapi backend tetap memeriksa.
function loadAccess(user, school) {
  if (![ROLES.TEACHER, ROLES.ADMIN].includes(user.role) || !school) return Promise.resolve(null)
  return accessApi.mine().catch(() => null)
}

export default function AuthProvider({ children }) {
  const [account, setUser] = useState(null)
  // Sekolah yang boleh dibuka user dan sekolah yang sedang dibuka (dikirim lewat header X-School).
  const [schoolState, setSchoolState] = useState({ schools: [], school: null, access: null })
  const [mode, setMode] = useState(modeStore.get)
  // Hanya perlu memulihkan sesi jika ada refresh token tersimpan dari kunjungan sebelumnya.
  const [initializing, setInitializing] = useState(() => Boolean(tokenStore.getRefresh()))

  useEffect(() => {
    setSessionExpiredHandler(() => {
      tokenStore.clear()
      impersonatorStore.clear()
      setUser(null)
    })

    if (!tokenStore.getRefresh()) return
    refreshAccessToken()
      .then(() => authApi.me())
      .then(async (me) => {
        setSchoolState(await loadSchools(me))
        setUser(me)
      })
      // Hapus sesi hanya jika token memang ditolak. Server sibuk = sesi disimpan, cukup muat ulang
      // halaman nanti (siswa yang sedang ujian tidak perlu login ulang).
      .catch((error) => isInvalidSession(error) && tokenStore.clear())
      .finally(() => setInitializing(false))
  }, [])

  // Mode Guru (null) / Mode Admin ('admin'). Halaman dimuat ulang oleh DashboardLayout (key = mode).
  const selectMode = useCallback((next) => {
    modeStore.set(next)
    setMode(next)
  }, [])

  const login = useCallback(
    async (username, password) => {
      const data = await authApi.login(username, password)
      selectMode(null)
      impersonatorStore.clear() // sisa sesi "masuk sebagai" yang terputus
      tokenStore.set(data)
      setSchoolState(await loadSchools(data.user))
      setUser(data.user)
      return data.user
    },
    [selectMode],
  )

  // Batalkan refresh token yang sedang dipakai di server (sekali jalan, kegagalan diabaikan).
  const endCurrentSession = async () => {
    const refresh = tokenStore.getRefresh()
    try {
      if (refresh) await authApi.logout(refresh)
    } catch {
      // Tetap keluar di sisi frontend walaupun request logout gagal.
    }
    tokenStore.clear()
  }

  const clearSession = useCallback(() => {
    impersonatorStore.clear()
    schoolStore.clear()
    selectMode(null)
    setSchoolState({ schools: [], school: null, access: null })
    setUser(null)
  }, [selectMode])

  // Ganti akun, sekolah, dan mode SEKALIGUS setelah semua datanya siap. Jika satu per satu, halaman lama sempat
  // tampil dengan sesi akun baru dan permintaannya ditolak. flushSync: pengalihan halaman akibat pergantian peran
  // selesai dulu, jadi navigate() pemanggil yang berlaku.
  const switchAccount = useCallback((nextUser, state, nextMode = null) => {
    modeStore.set(nextMode)
    flushSync(() => {
      setMode(nextMode)
      setSchoolState(state)
      setUser(nextUser)
    })
  }, [])

  // Masuk ke akun lain (Super Admin / pemegang fiturnya). Sesinya sendiri disimpan dulu agar bisa kembali.
  const impersonate = useCallback(
    async (userId) => {
      const data = await authApi.impersonate(userId)
      const saved = {
        refresh: tokenStore.getRefresh(),
        school: schoolStore.get(),
        mode: modeStore.get(),
      }
      impersonatorStore.set(saved)
      tokenStore.set(data)
      schoolStore.clear()
      modeStore.set(null)
      try {
        switchAccount(data.user, await loadSchools(data.user))
      } catch (error) {
        // Gagal di tengah jalan (mis. jaringan putus): tetap di akun sendiri.
        tokenStore.set({ refresh: saved.refresh })
        if (saved.school) schoolStore.set(saved.school)
        modeStore.set(saved.mode)
        impersonatorStore.clear()
        throw error
      }
      return data.user
    },
    [switchAccount],
  )

  // Kembali ke akun sendiri: token akun yang dimasuki dibatalkan, sesi asli dipulihkan.
  // Jika sesi asli sudah kedaluwarsa, pengguna diarahkan ke halaman login (user = null).
  const stopImpersonating = useCallback(async () => {
    const saved = impersonatorStore.get()
    await endCurrentSession()
    impersonatorStore.clear()
    modeStore.set(null)
    if (!saved?.refresh) {
      clearSession()
      return null
    }
    try {
      tokenStore.set({ refresh: saved.refresh })
      if (saved.school) schoolStore.set(saved.school)
      else schoolStore.clear()
      await refreshAccessToken()
      const me = await authApi.me()
      const state = await loadSchools(me)
      // Guru yang tadi di Mode Admin kembali ke Mode Admin (jika haknya masih ada).
      switchAccount(me, state, state.access?.modules.length ? (saved.mode ?? null) : null)
      return me
    } catch {
      tokenStore.clear()
      clearSession()
      return null
    }
  }, [clearSession, switchAccount])

  // Keluar saat sedang masuk ke akun lain = keluar dari kedua sesi (akun itu & admin yayasan).
  const logout = useCallback(async () => {
    if (impersonatorStore.get()) await stopImpersonating()
    await endCurrentSession()
    clearSession()
  }, [clearSession, stopImpersonating])

  // Pindah sekolah: request berikutnya memakai sekolah baru. Halaman dimuat ulang oleh
  // DashboardLayout (key = id sekolah) agar tidak ada data sekolah lama yang tertinggal.
  // `null` = admin yayasan kembali ke mode yayasan (tanpa header X-School).
  const selectSchool = useCallback(
    (school) => {
      if (school) schoolStore.set(school.id)
      else schoolStore.clear()
      // Hak Akses berbeda per sekolah: kembali ke Mode Guru, lalu muat hak di sekolah yang baru.
      selectMode(null)
      setSchoolState((state) => ({ ...state, school, access: null }))
      loadAccess(account, school).then((access) =>
        setSchoolState((state) => (state.school?.id === school?.id ? { ...state, access } : state)),
      )
    },
    [account, selectMode],
  )

  // Muat ulang daftar sekolah (mis. setelah identitas sekolah diubah atau sekolah baru dibuat).
  const reloadSchools = useCallback(
    async () => setSchoolState(await loadSchools(account)),
    [account],
  )

  const user = useMemo(
    () => effectiveUser(account, schoolState.access, mode),
    [account, schoolState.access, mode],
  )

  const value = useMemo(
    () => ({
      user,
      initializing,
      login,
      logout,
      impersonate,
      stopImpersonating,
      schools: schoolState.schools.filter((school) => school.is_active !== false),
      school: schoolState.school,
      selectSchool,
      reloadSchools,
      selectMode,
      updateUser: setUser, // setelah data akun sendiri diubah di Profil
    }),
    [
      user,
      initializing,
      login,
      logout,
      impersonate,
      stopImpersonating,
      schoolState,
      selectSchool,
      reloadSchools,
      selectMode,
    ],
  )

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>
}
