from django import forms
from django.contrib.auth.forms import AuthenticationForm

from apps.core.forms import KELAS_INPUT


class MasukForm(AuthenticationForm):
    username = forms.CharField(
        label="Username atau email",
        widget=forms.TextInput(attrs={"autofocus": True, "class": KELAS_INPUT, "autocomplete": "username"}),
    )
    password = forms.CharField(
        label="Kata sandi",
        strip=False,
        widget=forms.PasswordInput(attrs={"class": KELAS_INPUT, "autocomplete": "current-password"}),
    )

    error_messages = {
        "invalid_login": "Username/email atau kata sandi salah.",
        "inactive": "Akun ini tidak aktif. Hubungi admin sekolah.",
    }
