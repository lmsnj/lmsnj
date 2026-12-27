import { useState } from 'react'
import Alert from '../../components/Alert'
import Button from '../../components/Button'
import Modal from '../../components/Modal'
import TextAreaField from '../../components/TextAreaField'
import { getErrorMessage } from '../../utils/errors'

// Dialog satu isian catatan wajib (Kembalikan, Buka kunci, Cabut dokumen). `onSubmit(note)` boleh melempar error.
export default function NoteModal({ title, label, confirmText, onClose, onSubmit }) {
  const [note, setNote] = useState('')
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const send = async () => {
    setBusy(true)
    setError('')
    try {
      await onSubmit(note)
    } catch (err) {
      setError(getErrorMessage(err))
      setBusy(false)
    }
  }
  return (
    <Modal
      open
      title={title}
      onClose={onClose}
      footer={
        <>
          <Button variant="secondary" onClick={onClose}>
            Batal
          </Button>
          <Button onClick={send} loading={busy} disabled={!note.trim()}>
            {confirmText}
          </Button>
        </>
      }
    >
      <TextAreaField
        label={label}
        rows={4}
        value={note}
        onChange={(e) => setNote(e.target.value)}
      />
      <Alert type="error">{error}</Alert>
    </Modal>
  )
}
