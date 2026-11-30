"""
Mixin view untuk panel staf.

`SekolahScopedMixin` WAJIB dipakai oleh semua view yang menampilkan / mengubah
data operasional. Mixin ini:
  1. memastikan user login,
  2. menentukan sekolah aktif (tenant),
  3. memeriksa izin (`permission_required`),
  4. menyaring queryset ke sekolah aktif (objek sekolah lain → 404),
  5. mengisi `instance.sekolah` otomatis saat menyimpan form.
"""
from django.contrib import messages
from django.contrib.auth.mixins import AccessMixin
from django.core.exceptions import PermissionDenied
from django.shortcuts import redirect

from .tenant import get_sekolah_aktif, is_super_admin


class StafRequiredMixin(AccessMixin):
    """Login wajib + cek izin opsional lewat `permission_required`."""

    permission_required = None  # str atau iterable str

    def get_permission_required(self):
        perms = self.permission_required
        if perms is None:
            return ()
        if isinstance(perms, str):
            return (perms,)
        return tuple(perms)

    def has_permission(self):
        return self.request.user.has_perms(self.get_permission_required())

    def dispatch(self, request, *args, **kwargs):
        if not request.user.is_authenticated:
            return self.handle_no_permission()
        if not self.has_permission():
            raise PermissionDenied("Anda tidak memiliki izin untuk halaman ini.")
        return super().dispatch(request, *args, **kwargs)


class SuperAdminRequiredMixin(AccessMixin):
    def dispatch(self, request, *args, **kwargs):
        if not request.user.is_authenticated:
            return self.handle_no_permission()
        if not is_super_admin(request.user):
            raise PermissionDenied("Halaman ini khusus Super Admin.")
        return super().dispatch(request, *args, **kwargs)


class SekolahScopedMixin(StafRequiredMixin):
    def dispatch(self, request, *args, **kwargs):
        if not request.user.is_authenticated:
            return self.handle_no_permission()
        self.sekolah = get_sekolah_aktif(request)
        if self.sekolah is None:
            if is_super_admin(request.user):
                messages.info(request, "Pilih sekolah yang ingin dikelola terlebih dahulu.")
                return redirect("sekolah:sekolah_list")
            raise PermissionDenied("Akun Anda belum terhubung ke sekolah mana pun.")
        return super().dispatch(request, *args, **kwargs)

    def get_queryset(self):
        return super().get_queryset().for_sekolah(self.sekolah)

    def get_form_kwargs(self):
        from .forms import SekolahFormMixin

        kwargs = super().get_form_kwargs()
        if issubclass(self.get_form_class(), SekolahFormMixin):
            kwargs["sekolah"] = self.sekolah
        return kwargs

    def form_valid(self, form):
        instance = getattr(form, "instance", None)  # form hapus tidak punya instance
        if instance is not None and hasattr(instance, "sekolah_id") and not instance.sekolah_id:
            instance.sekolah = self.sekolah
        return super().form_valid(form)

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx["sekolah"] = self.sekolah
        return ctx


class PesanSuksesMixin:
    """Tampilkan pesan sukses setelah form disimpan / objek dihapus."""

    pesan_sukses = "Data berhasil disimpan."

    def form_valid(self, form):
        response = super().form_valid(form)
        if self.pesan_sukses:
            messages.success(self.request, self.pesan_sukses)
        return response


class PeriodeAktifMixin:
    """
    Halaman yang bekerja pada periode aktif sekolah. Pasang SETELAH
    SekolahScopedMixin: class V(SekolahScopedMixin, PeriodeAktifMixin, View).
    """

    def dispatch(self, request, *args, **kwargs):
        self.periode = self.sekolah.periode_aktif
        if self.periode is None:
            messages.warning(request, "Aktifkan atau buat periode rekrutmen terlebih dahulu.")
            return redirect("sekolah:periode_list")
        return super().dispatch(request, *args, **kwargs)

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx["periode"] = self.periode
        return ctx
