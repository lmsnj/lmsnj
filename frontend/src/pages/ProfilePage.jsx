import { Pencil } from 'lucide-react'
import { useState } from 'react'
import { authApi } from '../api/auth'
import Alert from '../components/Alert'
import Button from '../components/Button'
import FormModal from '../components/FormModal'
import PageHeader from '../components/PageHeader'
import WhatsAppCard from '../components/monitoring/WhatsAppCard'
import TextField from '../components/TextField'
import useAuth from '../hooks/useAuth'
import useFeature from '../hooks/useFeature'
import useFormSubmit from '../hooks/useFormSubmit'
import useScrollToHash from '../hooks/useScrollToHash'
import { isAdminRole, ROLE_LABELS, ROLES } from '../utils/constants'
import { getErrorMessage, getFieldErrors } from '../utils/errors'

// Ubah data akun sendiri (admin & Super Admin).
function AccountFormModal({ user, onClose, onSaved }) {
  const [form, setForm] = useState({
    full_name: user.full_name,
    username: user.username,
    email: user.email ?? '',
    current_password: '',
  })
  const { submit, submitting, errors, generalError } = useFormSubmit(async () => {
    onSaved(await authApi.updateMe(form))
  })
  const field = (name) => ({
    name,
    value: form[name],
    onChange: (event) => setForm({ ...form, [name]: event.target.value }),
    error: errors[name],
  })
  return (
    <FormModal
      title="Ubah Data Akun"
      onClose={onClose}
      onSubmit={submit}
      submitting={submitting}
      error={generalError}
    >
      <TextField label="Nama lengkap" required {...field('full_name')} />
      <TextField
        label="Username"
        autoComplete="off"
        hint="Dipakai untuk login. Tanpa spasi; boleh huruf, angka, dan @ . + - _"
        required
        {...field('username')}
      />
      <TextField label="Email" type="email" {...field('email')} />
      <TextField
        label="Password akun ini"
        type="password"
        autoComplete="current-password"
        hint="Untuk memastikan perubahan ini dari Anda."
        required
        {...field('current_password')}
      />
    </FormModal>
  )
}

const EMPTY_FORM = { old_password: '', new_password: '', confirm_password: '' }

export default function ProfilePage() {
  const { user, updateUser } = useAuth()
  const [editing, setEditing] = useState(false)
  const [saved, setSaved] = useState('')
  const canEdit = isAdminRole(user.role) && !user.acting && !user.impersonator
  // Nomor WA untuk surat resmi (fitur Monitoring); tidak tampil saat "masuk sebagai".
  const showWhatsapp =
    useFeature('monitoring') && user.base_role === ROLES.TEACHER && !user.impersonator
  // Menu "Ganti Password" di header membuka /profil#ganti-password.
  useScrollToHash()
  const [form, setForm] = useState(EMPTY_FORM)
  const [errors, setErrors] = useState({})
  const [message, setMessage] = useState({ type: '', text: '' })
  const [submitting, setSubmitting] = useState(false)

  const details = [
    ['Nama lengkap', user.full_name],
    ['Username', user.username],
    ['Email', user.email || '-'],
    ['Peran', ROLE_LABELS[user.base_role]],
    user.role === ROLES.STUDENT && ['NIS', user.nis || '-'],
    user.base_role === ROLES.TEACHER && ['NIP', user.nip || '-'],
  ].filter(Boolean)

  const handleChange = (event) => setForm({ ...form, [event.target.name]: event.target.value })

  const handleSubmit = async (event) => {
    event.preventDefault()
    setMessage({ type: '', text: '' })
    if (form.new_password !== form.confirm_password) {
      setErrors({ confirm_password: 'Konfirmasi password tidak sama.' })
      return
    }
    setErrors({})
    setSubmitting(true)
    try {
      const data = await authApi.changePassword(form.old_password, form.new_password)
      setMessage({ type: 'success', text: data.detail })
      setForm(EMPTY_FORM)
    } catch (err) {
      setErrors(getFieldErrors(err))
      setMessage({ type: 'error', text: getErrorMessage(err) })
    } finally {
      setSubmitting(false)
    }
  }

  return (
    <>
      <PageHeader title="Profil Saya" />
      <div className="grid gap-6 lg:grid-cols-2">
        <section className="rounded-xl bg-white p-6 shadow-sm ring-1 ring-slate-200">
          <div className="mb-4 flex items-center justify-between gap-2">
            <h2 className="font-semibold text-slate-900">Data Akun</h2>
            {canEdit && (
              <Button variant="secondary" size="sm" onClick={() => setEditing(true)}>
                <Pencil className="size-4" aria-hidden="true" /> Ubah
              </Button>
            )}
          </div>
          <Alert type="success" className="mb-4">
            {saved}
          </Alert>
          <dl className="space-y-3 text-sm">
            {details.map(([label, value]) => (
              <div key={label} className="flex justify-between gap-4">
                <dt className="text-slate-500">{label}</dt>
                <dd className="text-right font-medium text-slate-900">{value}</dd>
              </div>
            ))}
          </dl>
          {!canEdit && (
            <p className="mt-4 text-xs text-slate-500">
              Perubahan data akun dilakukan oleh admin sekolah.
            </p>
          )}
        </section>

        {showWhatsapp && <WhatsAppCard userId={user.id} />}

        <section
          id="ganti-password"
          className="scroll-mt-24 rounded-xl bg-white p-6 shadow-sm ring-1 ring-slate-200"
        >
          <h2 className="mb-4 font-semibold text-slate-900">Ganti Password</h2>
          <form onSubmit={handleSubmit} className="space-y-4">
            <Alert type={message.type || 'info'}>{message.text}</Alert>
            <TextField
              label="Password lama"
              name="old_password"
              type="password"
              autoComplete="current-password"
              value={form.old_password}
              onChange={handleChange}
              error={errors.old_password}
              required
            />
            <TextField
              label="Password baru"
              name="new_password"
              type="password"
              autoComplete="new-password"
              value={form.new_password}
              onChange={handleChange}
              error={errors.new_password}
              hint="Minimal 8 karakter, tidak boleh hanya angka."
              required
            />
            <TextField
              label="Ulangi password baru"
              name="confirm_password"
              type="password"
              autoComplete="new-password"
              value={form.confirm_password}
              onChange={handleChange}
              error={errors.confirm_password}
              required
            />
            <Button type="submit" loading={submitting}>
              Simpan Password
            </Button>
          </form>
        </section>
      </div>
      {editing && (
        <AccountFormModal
          user={user}
          onClose={() => setEditing(false)}
          onSaved={(me) => {
            updateUser(me)
            setEditing(false)
            setSaved(`Data akun disimpan. Login berikutnya memakai username "${me.username}".`)
          }}
        />
      )}
    </>
  )
}
