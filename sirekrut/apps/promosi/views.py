from django.contrib import messages
from django.db.models import Count, Q
from django.http import HttpResponse
from django.urls import reverse, reverse_lazy
from django.views.generic import CreateView, DeleteView, DetailView, ListView, UpdateView

from apps.calon.models import STATUS_PENDAFTAR
from apps.core.choices import JenisSumber
from apps.core.mixins import PeriodeAktifMixin, PesanSuksesMixin, SekolahScopedMixin
from apps.core.qr import qr_data_uri, qr_png
from apps.core.utils import url_absolut

from .forms import SekolahAsalForm, SumberForm
from .models import SekolahAsal, Sumber


class HapusMixin:
    template_name = "core/konfirmasi_hapus.html"
    pesan_hapus = "Data telah dihapus."

    def form_valid(self, form):
        messages.success(self.request, self.pesan_hapus)
        return super().form_valid(form)


# ---------------------------------------------------------------- Sumber & QR


class SumberListView(SekolahScopedMixin, PeriodeAktifMixin, ListView):
    model = Sumber
    permission_required = "promosi.view_sumber"
    template_name = "promosi/sumber_list.html"
    paginate_by = 30

    def get_queryset(self):
        qs = (
            super().get_queryset()
            .filter(periode=self.periode)
            .select_related("sekolah_asal")
            .annotate(
                jml_calon=Count("calon_set", distinct=True),
                jml_pendaftar=Count("calon_set", filter=Q(calon_set__status__in=STATUS_PENDAFTAR), distinct=True),
            )
            .order_by("-tanggal", "-created_at")  # Meta.ordering diabaikan pada query ber-annotate
        )
        jenis = self.request.GET.get("jenis")
        if jenis in JenisSumber.values:
            qs = qs.filter(jenis=jenis)
        q = self.request.GET.get("q", "").strip()
        if q:
            qs = qs.filter(nama__icontains=q)
        return qs

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx["jenis_choices"] = JenisSumber.choices
        for s in ctx["object_list"]:
            s.biaya_per_calon = round(s.biaya / s.jml_calon) if s.biaya and s.jml_calon else None
        return ctx


class SumberDetailView(SekolahScopedMixin, DetailView):
    model = Sumber
    permission_required = "promosi.view_sumber"
    template_name = "promosi/sumber_detail.html"

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        url = url_absolut(self.request, self.object.path_pelacakan)
        ctx["url_pelacakan"] = url
        ctx["qr_uri"] = qr_data_uri(url, box_size=8)
        calon = self.object.calon_set.all()
        ctx["jml_calon"] = calon.count()
        ctx["jml_pendaftar"] = calon.filter(status__in=STATUS_PENDAFTAR).count()
        ctx["calon_terbaru"] = calon.select_related("sekolah_asal")[:10]
        ctx["pakai_localhost"] = "127.0.0.1" in url or "localhost" in url
        return ctx


class SumberQRView(SekolahScopedMixin, DetailView):
    """Unduh QR Code PNG."""

    model = Sumber
    permission_required = "promosi.view_sumber"

    def render_to_response(self, context, **kwargs):
        png = qr_png(url_absolut(self.request, self.object.path_pelacakan), box_size=20)
        resp = HttpResponse(png, content_type="image/png")
        resp["Content-Disposition"] = f'attachment; filename="qr-{self.object.kode_unik}.png"'
        return resp


class SumberCetakView(SekolahScopedMixin, DetailView):
    """Halaman cetak A4: QR besar, logo sekolah, ajakan scan."""

    model = Sumber
    permission_required = "promosi.view_sumber"
    template_name = "promosi/sumber_cetak.html"

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        url = url_absolut(self.request, self.object.path_pelacakan)
        ctx["url_pelacakan"] = url
        ctx["qr_uri"] = qr_data_uri(url, box_size=16)
        return ctx


class SumberCreateView(SekolahScopedMixin, PeriodeAktifMixin, PesanSuksesMixin, CreateView):
    model = Sumber
    form_class = SumberForm
    permission_required = "promosi.add_sumber"
    template_name = "core/form.html"
    pesan_sukses = "Sumber promosi dibuat. QR Code siap diunduh/dicetak."
    extra_context = {"judul": "Tambah Sumber Promosi", "kembali_url": reverse_lazy("promosi:sumber_list")}

    def get_initial(self):
        initial = super().get_initial()
        if self.request.GET.get("sekolah_asal"):
            initial["sekolah_asal"] = self.request.GET["sekolah_asal"]
            initial["jenis"] = JenisSumber.KUNJUNGAN
        return initial

    def form_valid(self, form):
        form.instance.periode = self.periode
        return super().form_valid(form)

    def get_success_url(self):
        return reverse("promosi:sumber_detail", args=[self.object.pk])


class SumberUpdateView(SekolahScopedMixin, PesanSuksesMixin, UpdateView):
    model = Sumber
    form_class = SumberForm
    permission_required = "promosi.change_sumber"
    template_name = "core/form.html"
    pesan_sukses = "Sumber promosi diperbarui."
    extra_context = {"judul": "Ubah Sumber Promosi", "kembali_url": reverse_lazy("promosi:sumber_list")}

    def get_success_url(self):
        return reverse("promosi:sumber_detail", args=[self.object.pk])


class SumberDeleteView(SekolahScopedMixin, HapusMixin, DeleteView):
    model = Sumber
    permission_required = "promosi.delete_sumber"
    success_url = reverse_lazy("promosi:sumber_list")
    pesan_hapus = "Sumber promosi dihapus. Calon yang tercatat tetap ada (tanpa sumber)."
    extra_context = {
        "peringatan": "QR Code yang sudah tersebar tidak lagi mencatat sumber. Pertimbangkan menonaktifkan saja.",
        "kembali_url": reverse_lazy("promosi:sumber_list"),
    }


# ---------------------------------------------------------------- Sekolah asal


class SekolahAsalListView(SekolahScopedMixin, ListView):
    model = SekolahAsal
    permission_required = "promosi.view_sekolahasal"
    template_name = "promosi/sekolahasal_list.html"
    paginate_by = 30

    def get_queryset(self):
        periode = self.sekolah.periode_aktif
        qs = super().get_queryset().annotate(
            jml_calon=Count("calon_set", filter=Q(calon_set__periode=periode), distinct=True),
            jml_pendaftar=Count(
                "calon_set", filter=Q(calon_set__periode=periode, calon_set__status__in=STATUS_PENDAFTAR), distinct=True
            ),
        )
        q = self.request.GET.get("q", "").strip()
        if q:
            qs = qs.filter(Q(nama__icontains=q) | Q(kecamatan__icontains=q))
        prioritas = self.request.GET.get("prioritas")
        if prioritas in SekolahAsal.Prioritas.values:
            qs = qs.filter(prioritas=prioritas)
        urut = self.request.GET.get("urut")
        return qs.order_by("-jml_calon", "nama") if urut == "calon" else qs.order_by("nama")

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx["prioritas_choices"] = SekolahAsal.Prioritas.choices
        return ctx


class SekolahAsalCreateView(SekolahScopedMixin, PesanSuksesMixin, CreateView):
    model = SekolahAsal
    form_class = SekolahAsalForm
    permission_required = "promosi.add_sekolahasal"
    template_name = "core/form.html"
    success_url = reverse_lazy("promosi:sekolahasal_list")
    pesan_sukses = "Sekolah asal ditambahkan."
    extra_context = {"judul": "Tambah Sekolah Asal (MTs/SMP)", "kembali_url": reverse_lazy("promosi:sekolahasal_list")}


class SekolahAsalUpdateView(SekolahScopedMixin, PesanSuksesMixin, UpdateView):
    model = SekolahAsal
    form_class = SekolahAsalForm
    permission_required = "promosi.change_sekolahasal"
    template_name = "core/form.html"
    success_url = reverse_lazy("promosi:sekolahasal_list")
    pesan_sukses = "Sekolah asal diperbarui."
    extra_context = {"judul": "Ubah Sekolah Asal", "kembali_url": reverse_lazy("promosi:sekolahasal_list")}


class SekolahAsalDeleteView(SekolahScopedMixin, HapusMixin, DeleteView):
    model = SekolahAsal
    permission_required = "promosi.delete_sekolahasal"
    success_url = reverse_lazy("promosi:sekolahasal_list")
    pesan_hapus = "Sekolah asal dihapus."
    extra_context = {
        "peringatan": "Calon dari sekolah ini tetap ada, tetapi tidak lagi terhubung ke sekolah asal.",
        "kembali_url": reverse_lazy("promosi:sekolahasal_list"),
    }
