"""Panel admin sekolah: konten halaman promosi publik (Tahap 5)."""
from django.contrib import messages
from django.shortcuts import redirect
from django.urls import reverse_lazy
from django.views.generic import CreateView, DeleteView, FormView, ListView, UpdateView

from apps.core.mixins import PesanSuksesMixin, SekolahScopedMixin

from .forms_konten import (
    FAQForm, FotoGaleriForm, KontenPromosiForm, ProfilSekolahForm, TestimoniForm, UnggahGaleriForm,
)
from .models import FAQ, FotoGaleri, KontenPromosi, Testimoni


class KontenTabMixin:
    tab_konten = ""

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx["tab_konten"] = self.tab_konten
        return ctx


class KontenUtamaView(SekolahScopedMixin, KontenTabMixin, UpdateView):
    model = KontenPromosi
    form_class = KontenPromosiForm
    permission_required = "promosi.change_kontenpromosi"
    template_name = "promosi/konten/utama.html"
    tab_konten = "utama"
    success_url = reverse_lazy("promosi:konten_utama")

    def get_object(self, queryset=None):
        obj, _ = KontenPromosi.objects.get_or_create(sekolah=self.sekolah)
        return obj

    def form_valid(self, form):
        messages.success(self.request, "Konten halaman promosi disimpan.")
        return super().form_valid(form)


class ProfilSekolahView(SekolahScopedMixin, KontenTabMixin, UpdateView):
    form_class = ProfilSekolahForm
    permission_required = "promosi.change_kontenpromosi"
    template_name = "promosi/konten/form.html"
    tab_konten = "profil"
    success_url = reverse_lazy("promosi:konten_profil")
    extra_context = {"judul_form": "Profil & tampilan sekolah"}

    def get_object(self, queryset=None):
        return self.sekolah

    def form_valid(self, form):
        messages.success(self.request, "Profil sekolah disimpan.")
        return super().form_valid(form)


# ---------------------------------------------------------------- Galeri


class GaleriView(SekolahScopedMixin, KontenTabMixin, FormView):
    form_class = UnggahGaleriForm
    permission_required = "promosi.view_fotogaleri"
    template_name = "promosi/konten/galeri.html"
    tab_konten = "galeri"

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx["foto_list"] = FotoGaleri.objects.for_sekolah(self.sekolah)
        return ctx

    def post(self, request, *args, **kwargs):
        if not request.user.has_perm("promosi.add_fotogaleri"):
            from django.core.exceptions import PermissionDenied

            raise PermissionDenied
        return super().post(request, *args, **kwargs)

    def form_valid(self, form):
        ket = form.cleaned_data.get("keterangan", "")
        for f in form.cleaned_data["foto"]:
            FotoGaleri.objects.create(sekolah=self.sekolah, gambar=f, keterangan=ket)
        messages.success(self.request, f"{len(form.cleaned_data['foto'])} foto ditambahkan ke galeri.")
        return redirect("promosi:konten_galeri")


class FotoGaleriUpdateView(SekolahScopedMixin, KontenTabMixin, PesanSuksesMixin, UpdateView):
    model = FotoGaleri
    form_class = FotoGaleriForm
    permission_required = "promosi.change_fotogaleri"
    template_name = "promosi/konten/form.html"
    tab_konten = "galeri"
    success_url = reverse_lazy("promosi:konten_galeri")
    pesan_sukses = "Foto diperbarui."
    extra_context = {"judul_form": "Ubah keterangan foto", "kembali_url": reverse_lazy("promosi:konten_galeri")}


class FotoGaleriDeleteView(SekolahScopedMixin, DeleteView):
    model = FotoGaleri
    permission_required = "promosi.delete_fotogaleri"
    template_name = "core/konfirmasi_hapus.html"
    success_url = reverse_lazy("promosi:konten_galeri")
    extra_context = {"kembali_url": reverse_lazy("promosi:konten_galeri")}

    def form_valid(self, form):
        self.object.gambar.delete(save=False)
        messages.success(self.request, "Foto dihapus.")
        return super().form_valid(form)


# ---------------------------------------------------------------- Testimoni & FAQ (CRUD generik)


def buat_crud(model, form_class, nama, label, tab):
    """Buat 4 view list/tambah/ubah/hapus untuk model konten sederhana."""
    perm = f"promosi.%s_{model._meta.model_name}"
    url_list = reverse_lazy(f"promosi:konten_{nama}")

    class Daftar(SekolahScopedMixin, KontenTabMixin, ListView):
        permission_required = perm % "view"
        template_name = f"promosi/konten/{nama}.html"
        tab_konten = tab

    Daftar.model = model

    class Tambah(SekolahScopedMixin, KontenTabMixin, PesanSuksesMixin, CreateView):
        permission_required = perm % "add"
        template_name = "promosi/konten/form.html"
        tab_konten = tab
        success_url = url_list
        pesan_sukses = f"{label} ditambahkan."
        extra_context = {"judul_form": f"Tambah {label.lower()}", "kembali_url": url_list}

    Tambah.model, Tambah.form_class = model, form_class

    class Ubah(SekolahScopedMixin, KontenTabMixin, PesanSuksesMixin, UpdateView):
        permission_required = perm % "change"
        template_name = "promosi/konten/form.html"
        tab_konten = tab
        success_url = url_list
        pesan_sukses = f"{label} diperbarui."
        extra_context = {"judul_form": f"Ubah {label.lower()}", "kembali_url": url_list}

    Ubah.model, Ubah.form_class = model, form_class

    class Hapus(SekolahScopedMixin, DeleteView):
        permission_required = perm % "delete"
        template_name = "core/konfirmasi_hapus.html"
        success_url = url_list
        extra_context = {"kembali_url": url_list}

        def form_valid(self, form):
            messages.success(self.request, f"{label} dihapus.")
            return super().form_valid(form)

    Hapus.model = model
    return Daftar, Tambah, Ubah, Hapus


TestimoniList, TestimoniCreate, TestimoniUpdate, TestimoniDelete = buat_crud(
    Testimoni, TestimoniForm, "testimoni", "Testimoni", "testimoni")
FAQList, FAQCreate, FAQUpdate, FAQDelete = buat_crud(FAQ, FAQForm, "faq", "FAQ", "faq")
