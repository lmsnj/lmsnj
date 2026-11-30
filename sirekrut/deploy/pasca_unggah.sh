#!/bin/bash
# Jalankan di Terminal cPanel SETELAH virtualenv aktif (perintah "source ..." dari Setup Python App)
# dan .env sudah diisi:   cd ~/sirekrut && bash deploy/pasca_unggah.sh
# Aman dijalankan ulang setiap kali memperbarui aplikasi.
set -e
cd "$(dirname "$0")/.."
export DJANGO_SETTINGS_MODULE=config.settings.prod

if [ ! -f .env ]; then
  echo "File .env belum ada. Salin deploy/env.produksi.contoh menjadi .env lalu isi." >&2
  exit 1
fi

echo "== Memasang paket =="
pip install -r requirements-produksi.txt

echo "== Menyiapkan folder =="
python - <<'PY'
import os, django
django.setup()
from django.conf import settings
for d in (settings.MEDIA_ROOT, settings.PRIVATE_MEDIA_ROOT, os.path.dirname(settings.LOG_FILE or "")):
    if d:
        os.makedirs(d, exist_ok=True)
        print("  ok:", d)
PY

echo "== Migrasi database =="
python manage.py migrate --noinput
python manage.py createcachetable

echo "== File statis =="
python manage.py collectstatic --noinput

echo "== Pemeriksaan keamanan =="
python manage.py check --deploy || true

mkdir -p tmp && touch tmp/restart.txt
echo
echo "Selesai. Aplikasi di-restart. Bila belum ada akun super admin:"
echo "  python manage.py createsuperuser"
