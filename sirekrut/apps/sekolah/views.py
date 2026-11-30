from django import forms
from django.contrib import messages
from django.db import transaction
from django.http import HttpResponseRedirect
from django.shortcuts import get_object_or_404, redirect
from django.urls import reverse, reverse_lazy
from django.views import View
from django.views.generic import CreateView, DeleteView, DetailView, FormView, ListView, UpdateView

from apps.core.mixins import PesanSuksesMixin, SekolahScopedMixin, SuperAdminRequiredMixin
from apps.core.tenant import set_sekolah_aktif

from .forms import GelombangForm, JurusanForm, KuotaForm, PeriodeForm, SekolahForm
from .models import Gelombang, Jurusan, KuotaJurusan, PeriodeRekrutmen, Sekolah


class HapusDenganPesanMixin:
    pesan_hapus = "Data berhasil dihapus."
    template_name = "core/konfirmasi_hapus.html"

    def form_valid(self, form):
        response = super().form_valid(form)
        messages.success(self.request, self.pesan_hapus)
        return response


# ---------------------------------------------------------------- Sekolah (Super Admin)


class SekolahListView(SuperAdminRequiredMixin, ListView):
    model = Sekolah
    template_name = "sekolah/sekolah_list.html"
    paginate_by = 25

    def get_queryset(self):
        qs = super().get_queryset()
        q = self.request.GET.get("q", "").strip()
        if q:
            qs = qs.filter(nama__icontains=q)
        return qs


class SekolahCreateView(SuperAdminRequiredMixin, PesanSuksesMixin, CreateView):
    model = Sekolah
    form_class = SekolahForm
    template_name = "core/form.html"
    success_url = reverse_lazy("sekolah:sekolah_list")
    pesan_sukses = "Sekolah berhasil ditambahkan."
    extra_context = {"judul": "Tambah Sekolah", "kembali_url": reverse_lazy("sekolah:sekolah_list")}


class SekolahUpdateView(SuperAdminRequiredMixin, PesanSuksesMixin, UpdateView):
    model = Sekolah
    form_class = SekolahForm
    template_name = "core/form.html"
    success_url = reverse_lazy("sekolah:sekolah_list")
    pesan_sukses = "Data sekolah berhasil diperbarui."
    extra_context = {"judul": "Ubah Sekolah", "kembali_url": reverse_lazy("sekolah:sekolah_list")}


class KonfirmasiHapusSekolahForm(forms.Form):
    konfirmasi = forms.CharField(
        label="Ketik slug sekolah untuk konfirmasi",
        widget=forms.TextInput(attrs={"class": "block w-full rounded-lg border border-gray-300 px-3 py-2 text-sm"}),
    )

    def __init__(self, *args, slug="", **kwargs):
        self.slug = slug
        super().__init__(*args, **kwargs)

    def clean_konfirmasi(self):
        if self.cleaned_data["konfirmasi"].strip() != self.slug:
            raise forms.ValidationError("Slug tidak cocok.")
        return self.cleaned_data["konfirmasi"]


class SekolahDeleteView(SuperAdminRequiredMixin, HapusDenganPesanMixin, DeleteView):
    model = Sekolah
    form_class = KonfirmasiHapusSekolahForm
    success_url = reverse_lazy("sekolah:sekolah_list")
    pesan_hapus = "Sekolah beserta seluruh datanya telah dihapus."
    extra_context = {
        "peringatan": "Semua data milik sekolah ini (periode, jurusan, kuota, gelombang, akun terkait) ikut terhapus permanen.",
        "kembali_url": reverse_lazy("sekolah:sekolah_list"),
    }

    def get_form_kwargs(self):
        kwargs = super().get_form_kwargs()
        kwargs["slug"] = self.object.slug
        return kwargs

    def form_valid(self, form):
        if self.request.session.get("sekolah_aktif_id") == self.object.pk:
            set_sekolah_aktif(self.request, None)
        return super().form_valid(form)


class PilihSekolahView(SuperAdminRequiredMixin, View):
    """Super Admin memilih sekolah yang sedang dikelola."""

    def post(self, request):
        sid = request.POST.get("sekolah_id")
        if not sid:
            set_sekolah_aktif(request, None)
            return redirect("sekolah:sekolah_list")
        sekolah = get_object_or_404(Sekolah, pk=sid)
        set_sekolah_aktif(request, sekolah)
        messages.info(request, f"Sekarang mengelola: {sekolah.nama}")
        return redirect("core:beranda")


# ---------------------------------------------------------------- Periode


class PeriodeListView(SekolahScopedMixin, ListView):
    model = PeriodeRekrutmen
    permission_required = "sekolah.view_perioderekrutmen"
    template_name = "sekolah/periode_list.html"


class PeriodeDetailView(SekolahScopedMixin, DetailView):
    model = PeriodeRekrutmen
    permission_required = "sekolah.view_perioderekrutmen"
    template_name = "sekolah/periode_detail.html"

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        kuota = {k.jurusan_id: k.kuota for k in self.object.kuotajurusan_set.all()}
        jurusan = Jurusan.objects.for_sekolah(self.sekolah).filter(is_aktif=True)
        ctx["baris_kuota"] = [(j, kuota.get(j.pk, 0)) for j in jurusan]
        ctx["total_kuota"] = sum(kuota.values())
        ctx["gelombang_list"] = self.object.gelombang_set.all()
        return ctx


class PeriodeCreateView(SekolahScopedMixin, PesanSuksesMixin, CreateView):
    model = PeriodeRekrutmen
    form_class = PeriodeForm
    permission_required = "sekolah.add_perioderekrutmen"
    template_name = "core/form.html"
    pesan_sukses = "Periode rekrutmen berhasil dibuat."
    extra_context = {"judul": "Tambah Periode Rekrutmen", "kembali_url": reverse_lazy("sekolah:periode_list")}

    def get_success_url(self):
        return reverse("sekolah:periode_detail", args=[self.object.pk])


class PeriodeUpdateView(SekolahScopedMixin, PesanSuksesMixin, UpdateView):
    model = PeriodeRekrutmen
    form_class = PeriodeForm
    permission_required = "sekolah.change_perioderekrutmen"
    template_name = "core/form.html"
    pesan_sukses = "Periode rekrutmen berhasil diperbarui."
    extra_context = {"judul": "Ubah Periode Rekrutmen", "kembali_url": reverse_lazy("sekolah:periode_list")}

    def get_success_url(self):
        return reverse("sekolah:periode_detail", args=[self.object.pk])


class PeriodeDeleteView(SekolahScopedMixin, HapusDenganPesanMixin, DeleteView):
    model = PeriodeRekrutmen
    permission_required = "sekolah.delete_perioderekrutmen"
    success_url = reverse_lazy("sekolah:periode_list")
    pesan_hapus = "Periode rekrutmen telah dihapus."
    extra_context = {
        "peringatan": "Kuota jurusan dan gelombang pada periode ini ikut terhapus.",
        "kembali_url": reverse_lazy("sekolah:periode_list"),
    }


class AktifkanPeriodeView(SekolahScopedMixin, View):
    permission_required = "sekolah.change_perioderekrutmen"

    def post(self, request, pk):
        periode = get_object_or_404(PeriodeRekrutmen.objects.for_sekolah(self.sekolah), pk=pk)
        periode.is_aktif = True
        periode.save()
        messages.success(request, f"{periode.nama} sekarang menjadi periode aktif.")
        return redirect("sekolah:periode_list")


class KuotaUpdateView(SekolahScopedMixin, FormView):
    """Atur kuota semua jurusan aktif untuk satu periode sekaligus."""

    permission_required = ("sekolah.add_kuotajurusan", "sekolah.change_kuotajurusan")
    form_class = KuotaForm
    template_name = "sekolah/kuota_form.html"

    def get_periode(self):
        if not hasattr(self, "_periode"):
            self._periode = get_object_or_404(PeriodeRekrutmen.objects.for_sekolah(self.sekolah), pk=self.kwargs["pk"])
        return self._periode

    def get_form_kwargs(self):
        kwargs = super().get_form_kwargs()
        periode = self.get_periode()
        kwargs["jurusan_list"] = Jurusan.objects.for_sekolah(self.sekolah).filter(is_aktif=True)
        kwargs["kuota_awal"] = {k.jurusan_id: k.kuota for k in periode.kuotajurusan_set.all()}
        return kwargs

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx["periode"] = self.get_periode()
        return ctx

    def form_valid(self, form):
        periode = self.get_periode()
        with transaction.atomic():
            for jurusan_id, kuota in form.nilai_kuota().items():
                KuotaJurusan.objects.update_or_create(
                    periode=periode, jurusan_id=jurusan_id, defaults={"kuota": kuota, "sekolah": self.sekolah}
                )
        total = sum(form.nilai_kuota().values())
        messages.success(self.request, f"Kuota jurusan disimpan (total {total:,}).".replace(",", "."))
        if periode.target_total and total != periode.target_total:
            messages.warning(
                self.request,
                f"Total kuota ({total}) belum sama dengan target periode ({periode.target_total}).",
            )
        return HttpResponseRedirect(reverse("sekolah:periode_detail", args=[periode.pk]))


# ---------------------------------------------------------------- Jurusan


class JurusanListView(SekolahScopedMixin, ListView):
    model = Jurusan
    permission_required = "sekolah.view_jurusan"
    template_name = "sekolah/jurusan_list.html"


class JurusanCreateView(SekolahScopedMixin, PesanSuksesMixin, CreateView):
    model = Jurusan
    form_class = JurusanForm
    permission_required = "sekolah.add_jurusan"
    template_name = "core/form.html"
    success_url = reverse_lazy("sekolah:jurusan_list")
    pesan_sukses = "Jurusan berhasil ditambahkan."
    extra_context = {"judul": "Tambah Jurusan", "kembali_url": reverse_lazy("sekolah:jurusan_list")}


class JurusanUpdateView(SekolahScopedMixin, PesanSuksesMixin, UpdateView):
    model = Jurusan
    form_class = JurusanForm
    permission_required = "sekolah.change_jurusan"
    template_name = "core/form.html"
    success_url = reverse_lazy("sekolah:jurusan_list")
    pesan_sukses = "Jurusan berhasil diperbarui."
    extra_context = {"judul": "Ubah Jurusan", "kembali_url": reverse_lazy("sekolah:jurusan_list")}


class JurusanDeleteView(SekolahScopedMixin, HapusDenganPesanMixin, DeleteView):
    model = Jurusan
    permission_required = "sekolah.delete_jurusan"
    success_url = reverse_lazy("sekolah:jurusan_list")
    pesan_hapus = "Jurusan telah dihapus."
    extra_context = {
        "peringatan": "Kuota jurusan ini di semua periode ikut terhapus. Pertimbangkan menonaktifkan saja.",
        "kembali_url": reverse_lazy("sekolah:jurusan_list"),
    }

    def form_valid(self, form):
        from django.db.models import ProtectedError

        try:
            return super().form_valid(form)
        except ProtectedError:
            messages.error(self.request, "Jurusan ini sudah dipilih pendaftar sehingga tidak bisa dihapus. "
                                         "Nonaktifkan saja agar tidak tampil lagi.")
            return redirect("sekolah:jurusan_list")


# ---------------------------------------------------------------- Gelombang


class GelombangCreateView(SekolahScopedMixin, PesanSuksesMixin, CreateView):
    model = Gelombang
    form_class = GelombangForm
    permission_required = "sekolah.add_gelombang"
    template_name = "core/form.html"
    pesan_sukses = "Gelombang berhasil ditambahkan."

    def get_periode(self):
        if not hasattr(self, "_periode"):
            self._periode = get_object_or_404(
                PeriodeRekrutmen.objects.for_sekolah(self.sekolah), pk=self.kwargs["periode_pk"]
            )
        return self._periode

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        periode = self.get_periode()
        ctx["judul"] = f"Tambah Gelombang – {periode.nama}"
        ctx["kembali_url"] = reverse("sekolah:periode_detail", args=[periode.pk])
        return ctx

    def form_valid(self, form):
        form.instance.periode = self.get_periode()
        return super().form_valid(form)

    def get_success_url(self):
        return reverse("sekolah:periode_detail", args=[self.object.periode_id])


class GelombangUpdateView(SekolahScopedMixin, PesanSuksesMixin, UpdateView):
    model = Gelombang
    form_class = GelombangForm
    permission_required = "sekolah.change_gelombang"
    template_name = "core/form.html"
    pesan_sukses = "Gelombang berhasil diperbarui."

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx["judul"] = f"Ubah {self.object.nama} – {self.object.periode.nama}"
        ctx["kembali_url"] = reverse("sekolah:periode_detail", args=[self.object.periode_id])
        return ctx

    def get_success_url(self):
        return reverse("sekolah:periode_detail", args=[self.object.periode_id])


class GelombangDeleteView(SekolahScopedMixin, HapusDenganPesanMixin, DeleteView):
    model = Gelombang
    permission_required = "sekolah.delete_gelombang"
    pesan_hapus = "Gelombang telah dihapus."

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx["kembali_url"] = reverse("sekolah:periode_detail", args=[self.object.periode_id])
        return ctx

    def get_success_url(self):
        return reverse("sekolah:periode_detail", args=[self.object.periode_id])


# ---------------------------------------------------------------- Publik


class HalamanSekolahView(DetailView):
    """Landing page promosi publik /s/<slug>/ (SPEC 7.3, gaya LMS Sigma)."""

    model = Sekolah
    template_name = "sekolah/publik/halaman.html"
    context_object_name = "sekolah"

    def get_context_data(self, **kwargs):
        from django.utils import timezone

        from apps.acara.models import Acara
        from apps.core.utils import url_absolut
        from apps.promosi.models import FAQ, FotoGaleri, KontenPromosi, Testimoni

        ctx = super().get_context_data(**kwargs)
        s = self.object
        hari_ini = timezone.localdate()
        periode = s.periode_aktif
        konten = KontenPromosi.objects.filter(sekolah=s).first() or KontenPromosi(sekolah=s)

        kuota = {}
        if periode:
            kuota = dict(periode.kuotajurusan_set.values_list("jurusan_id", "kuota"))
        jurusan = list(Jurusan.objects.for_sekolah(s).filter(is_aktif=True))
        for j in jurusan:
            j.kuota_periode = kuota.get(j.pk)

        gelombang = list(periode.gelombang_set.all()) if periode else []
        for g in gelombang:
            g.status_buka = "dibuka" if g.tgl_buka <= hari_ini <= g.tgl_tutup else (
                "akan" if g.tgl_buka > hari_ini else "selesai")
        gelombang_dibuka = next((g for g in gelombang if g.status_buka == "dibuka"), None)

        judul_meta = konten.meta_judul or (
            f"Penerimaan Murid Baru {periode.nama} – {s.nama}" if periode else s.nama)
        deskripsi_meta = konten.meta_deskripsi or (konten.hero_subjudul or s.deskripsi_singkat or
                                                   f"Info pendaftaran murid baru {s.nama}.")[:160]
        gambar_meta = konten.og_gambar or konten.hero_gambar or s.logo

        ctx.update(
            konten=konten,
            periode=periode,
            jurusan_list=jurusan,
            gelombang_list=gelombang,
            gelombang_dibuka=gelombang_dibuka,
            galeri=FotoGaleri.objects.for_sekolah(s)[:12],
            testimoni_list=Testimoni.objects.for_sekolah(s).filter(is_tampil=True)[:6],
            faq_list=FAQ.objects.for_sekolah(s),
            acara_list=(Acara.objects.filter(sekolah=s, periode=periode, is_publik=True, tanggal__gte=hari_ini)
                        .order_by("tanggal")[:3] if periode else []),
            total_kuota=sum(v for v in kuota.values() if v),
            meta_judul=judul_meta,
            meta_deskripsi=deskripsi_meta,
            meta_gambar=url_absolut(self.request, gambar_meta.url) if gambar_meta else "",
            meta_url=url_absolut(self.request, self.request.path),
        )
        return ctx
