#!/bin/bash
# Dipanggil oleh .cpanel.yml di akar repo lmsnj SETELAH folder sirekrut/ disalin ke ~/sirekrut.
# Bila Python App / .env SIREKRUT belum disiapkan, deploy SIREKRUT dilewati tanpa
# menggagalkan deploy LMS. Log: ~/sirekrut/logs/deploy.log
APP="$HOME/sirekrut"
PY="$(ls -d "$HOME"/virtualenv/sirekrut/*/bin/python 2>/dev/null | sort -V | tail -1)"
mkdir -p "$APP/logs"
exec >>"$APP/logs/deploy.log" 2>&1
echo "===== Deploy SIREKRUT $(date '+%Y-%m-%d %H:%M:%S') ====="

if [ -z "$PY" ] || [ ! -f "$APP/.env" ]; then
  echo "Dilewati: buat dulu Python App 'sirekrut' di Setup Python App dan isi $APP/.env"
  exit 0
fi

set -e
cd "$APP"
export DJANGO_SETTINGS_MODULE=config.settings.prod

# Cadangkan database SQLite (bila dipakai) sebelum migrasi
if [ -f db.sqlite3 ]; then
  mkdir -p "$HOME/backup"
  cp db.sqlite3 "$HOME/backup/sirekrut-sebelum-deploy-$(date +%Y-%m-%d-%H%M).sqlite3"
fi

"$PY" -m pip install -q -r requirements-produksi.txt
"$PY" - <<'PYCODE'
import os, django
django.setup()
from django.conf import settings
for d in (settings.MEDIA_ROOT, settings.PRIVATE_MEDIA_ROOT):
    os.makedirs(d, exist_ok=True)
PYCODE
"$PY" manage.py migrate --noinput
"$PY" manage.py createcachetable
"$PY" manage.py collectstatic --noinput -v 0
"$PY" manage.py check --deploy || true
mkdir -p tmp && touch tmp/restart.txt
echo "===== Deploy SIREKRUT selesai ====="
