import { useId } from 'react'
import Alert from './Alert'
import Button from './Button'
import Modal from './Modal'

// Modal berisi form dengan tombol Batal/Simpan. Tombol Simpan mengirim form lewat atribut `form`.
// `readOnly`: semua isian nonaktif (hanya dilihat) dan tombolnya hanya Tutup.
export default function FormModal({
  title,
  onClose,
  onSubmit,
  submitting,
  error,
  submitLabel = 'Simpan',
  size = 'md',
  readOnly = false,
  children,
}) {
  const formId = useId()

  return (
    <Modal
      open
      size={size}
      title={title}
      onClose={onClose}
      footer={
        readOnly ? (
          <Button variant="secondary" onClick={onClose}>
            Tutup
          </Button>
        ) : (
          <>
            <Button variant="secondary" onClick={onClose}>
              Batal
            </Button>
            <Button type="submit" form={formId} loading={submitting}>
              {submitLabel}
            </Button>
          </>
        )
      }
    >
      <form id={formId} onSubmit={onSubmit} className="space-y-4">
        <Alert type="error">{error}</Alert>
        {readOnly ? (
          <fieldset disabled className="space-y-4">
            {children}
          </fieldset>
        ) : (
          children
        )}
      </form>
    </Modal>
  )
}
