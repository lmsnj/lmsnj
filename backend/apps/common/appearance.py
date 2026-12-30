"""Pilihan gaya & huruf tampilan. Dipakai pengaturan sekolah (school_settings/registry.py) dan mode
Super Admin (branding.SiteSettings). Kode huruf = kunci FONTS di frontend/src/utils/fonts.js."""

DEFAULT_STYLE = "standar"
STYLE_CHOICES = (("standar", "Standar"), ("ringan", "Ringan"))

DEFAULT_FONT = "bawaan"
FONT_CHOICES = (
    ("bawaan", "Ikut gaya tampilan"),
    ("segoe", "Segoe UI"),
    ("jakarta", "Plus Jakarta Sans"),
    ("inter", "Inter"),
    ("poppins", "Poppins"),
    ("nunito", "Nunito"),
    ("roboto", "Roboto"),
    ("opensans", "Open Sans"),
    ("lexend", "Lexend"),
)
