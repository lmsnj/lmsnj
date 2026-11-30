#!/usr/bin/env python
"""Django's command-line utility for administrative tasks."""
import os
import sys


def settings_dari_env():
    berkas = os.path.join(os.path.dirname(os.path.abspath(__file__)), '.env')
    if not os.path.exists(berkas):
        return None
    with open(berkas, encoding='utf-8') as f:
        for baris in f:
            kunci, _, nilai = baris.strip().partition('=')
            if kunci.strip() == 'DJANGO_SETTINGS_MODULE' and nilai.strip():
                return nilai.strip().strip('"\'')
    return None


def main():
    """Run administrative tasks."""
    # Server produksi cukup menulis DJANGO_SETTINGS_MODULE=config.settings.prod di .env
    # (berlaku juga untuk cron & terminal cPanel). Tanpa itu: pengaturan development.
    os.environ.setdefault('DJANGO_SETTINGS_MODULE', settings_dari_env() or 'config.settings.dev')
    try:
        from django.core.management import execute_from_command_line
    except ImportError as exc:
        raise ImportError(
            "Couldn't import Django. Are you sure it's installed and "
            "available on your PYTHONPATH environment variable? Did you "
            "forget to activate a virtual environment?"
        ) from exc
    execute_from_command_line(sys.argv)


if __name__ == '__main__':
    main()
