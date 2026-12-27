// Ruang tanda tangan di dokumen cetak (RPT-K02). Kosong = tanda tangan basah. Jika data cetak membawa gambar
// tanda tangan (`person.signature`) / stempel (`stamp`, hanya di blok Kepala Sekolah), keduanya ditempel di ruang
// ini tanpa mengubah tinggi blok, jadi tata letak halaman tetap sama dengan atau tanpa gambar.
export default function SignatureSpace({ height, person, stamp }) {
  return (
    <div className="relative" style={{ height }}>
      {stamp && (
        <img
          src={stamp}
          alt=""
          aria-hidden="true"
          className="pointer-events-none absolute top-1/2 left-0 h-[26mm] max-w-none -translate-x-1/3 -translate-y-1/2 opacity-90"
        />
      )}
      {person?.signature && (
        <img
          src={person.signature}
          alt={`Tanda tangan ${person.name}`}
          className="pointer-events-none absolute top-1/2 left-1/2 max-h-[150%] max-w-full -translate-x-1/2 -translate-y-1/2 object-contain"
        />
      )}
    </div>
  )
}
