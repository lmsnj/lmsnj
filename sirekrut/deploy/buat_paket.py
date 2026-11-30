"""
Membuat paket ZIP siap unggah ke cPanel:  python deploy/buat_paket.py

Isi paket = kode aplikasi saja. TIDAK ikut: venv, .env, database lokal, media,
berkas pendaftaran privat, log, cache Python. Juga mencetak SECRET_KEY baru
untuk diisi di .env server.
"""
import secrets
import zipfile
from datetime import datetime
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
DIST = BASE / "dist"

FOLDER_DIABAIKAN = {"venv", ".venv", "__pycache__", "media", "private_media", "staticfiles",
                    "dist", "logs", "tmp", ".git", ".idea", ".vscode", "node_modules", ".claude"}
FILE_DIABAIKAN = {".env", "db.sqlite3", "db.sqlite3-journal"}
EKSTENSI_DIABAIKAN = {".pyc", ".pyo", ".log", ".sqlite3"}


def ikut(path: Path) -> bool:
    rel = path.relative_to(BASE)
    if any(bagian in FOLDER_DIABAIKAN for bagian in rel.parts[:-1]):
        return False
    return path.name not in FILE_DIABAIKAN and path.suffix not in EKSTENSI_DIABAIKAN


def buat_paket() -> Path:
    DIST.mkdir(exist_ok=True)
    tujuan = DIST / f"sirekrut-{datetime.now():%Y%m%d-%H%M}.zip"
    jumlah = 0
    with zipfile.ZipFile(tujuan, "w", zipfile.ZIP_DEFLATED) as z:
        for f in sorted(BASE.rglob("*")):
            if f.is_file() and ikut(f):
                rel = f.relative_to(BASE).as_posix()
                if f.suffix == ".sh":  # skrip shell wajib LF agar jalan di server Linux
                    z.writestr(rel, f.read_bytes().replace(b"\r\n", b"\n"))
                else:
                    z.write(f, rel)
                jumlah += 1
        z.writestr("media/.gitkeep", "")
    print(f"Paket dibuat: {tujuan}  ({jumlah} file, {tujuan.stat().st_size // 1024} KB)")
    return tujuan


if __name__ == "__main__":
    paket = buat_paket()
    # token_urlsafe: tanpa karakter $ dan # yang bisa disalahartikan oleh parser .env
    print("\nSECRET_KEY baru untuk .env server (simpan, jangan dibagikan):")
    print(secrets.token_urlsafe(50))
    print("\nLangkah berikutnya: lihat README bagian 'Deploy ke cPanel'.")
