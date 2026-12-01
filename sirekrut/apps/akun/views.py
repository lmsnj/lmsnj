from django.conf import settings
from django.contrib.auth import views as auth_views
from django.core.cache import cache

from apps.core.utils import ip_klien

from .forms import MasukForm


def kunci_login(request, username):
    return f"login_gagal:{ip_klien(request)}:{(username or '').strip().lower()}"


class MasukView(auth_views.LoginView):
    """Login staf dengan penguncian sementara setelah beberapa kali gagal (cegah tebak sandi)."""

    template_name = "akun/masuk.html"
    authentication_form = MasukForm
    redirect_authenticated_user = True

    def post(self, request, *args, **kwargs):
        kunci = kunci_login(request, request.POST.get("username"))
        if cache.get(kunci, 0) >= settings.LOGIN_MAKS_GAGAL:
            form = self.get_form()
            form.errors.clear()
            form.add_error(None, f"Terlalu banyak percobaan gagal. Coba lagi dalam "
                                 f"{settings.LOGIN_KUNCI_DETIK // 60} menit atau hubungi admin sekolah.")
            return self.render_to_response(self.get_context_data(form=form), status=429)
        return super().post(request, *args, **kwargs)

    def form_invalid(self, form):
        kunci = kunci_login(self.request, self.request.POST.get("username"))
        cache.set(kunci, cache.get(kunci, 0) + 1, settings.LOGIN_KUNCI_DETIK)
        return super().form_invalid(form)

    def form_valid(self, form):
        cache.delete(kunci_login(self.request, self.request.POST.get("username")))
        return super().form_valid(form)


class KeluarView(auth_views.LogoutView):
    """Logout hanya lewat POST (Django 5)."""


class GantiSandiView(auth_views.PasswordChangeView):
    """Setiap pengguna (staf maupun perekrut) bisa mengganti sandinya sendiri."""

    template_name = "akun/ganti_sandi.html"

    def get_form(self, form_class=None):
        from apps.core.forms import KELAS_INPUT

        form = super().get_form(form_class)
        for f in form.fields.values():
            f.widget.attrs["class"] = KELAS_INPUT
        return form

    def get_success_url(self):
        from django.contrib import messages
        from django.urls import reverse

        messages.success(self.request, "Sandi berhasil diganti.")
        return reverse("root")
