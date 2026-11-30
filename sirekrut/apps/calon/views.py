from django.contrib import messages
from django.core.exceptions import ValidationError
from django.db.models import Q
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, redirect
from django.urls import reverse, reverse_lazy
from django.utils import timezone
from django.views import View
from django.views.generic import CreateView, DeleteView, DetailView, FormView, ListView, TemplateView, UpdateView

from apps.core.mixins import PeriodeAktifMixin, SekolahScopedMixin
from apps.promosi.models import SekolahAsal, Sumber
from apps.rencana.forms import staf_sekolah
from apps.sekolah.models import Jurusan

from . import excel
from .forms import CalonForm, FollowUpForm, ImportForm
from .models import Calon, StatusCalon, ubah_status_calon
from .pesan import link_wa_followup, pesan_followup


def saring_calon(qs, params, user):
    """Filter tabel calon dari query string (dipakai tabel, pipeline & export)."""
    status = params.get("status")
    if status in StatusCalon.values:
        qs = qs.filter(status=status)
    sumber = params.get("sumber", "")
    if sumber == "kosong":
        qs = qs.filter(sumber__isnull=True)
    elif sumber.isdigit():
        qs = qs.filter(sumber_id=sumber)
    perekrut = params.get("perekrut", "")
    if perekrut.isdigit():
        qs = qs.filter(perekrut_id=perekrut)
    sa = params.get("sekolah_asal", "")
    if sa.isdigit():
        qs = qs.filter(sekolah_asal_id=sa)
    jurusan = params.get("jurusan", "")
    if jurusan.isdigit():
        qs = qs.filter(Q(jurusan_minat_1_id=jurusan) | Q(jurusan_minat_2_id=jurusan))
    petugas = params.get("petugas", "")
    if petugas == "saya":
        qs = qs.filter(petugas_followup=user)
    elif petugas == "kosong":
        qs = qs.filter(petugas_followup__isnull=True)
    elif petugas.isdigit():
        qs = qs.filter(petugas_followup_id=petugas)
    kecamatan = params.get("kecamatan", "").strip()
    if kecamatan:
        qs = qs.filter(kecamatan__iexact=kecamatan)
    q = params.get("q", "").strip()
    if q:
        angka = "".join(ch for ch in q if ch.isdigit())
        kondisi = Q(nama__icontains=q) | Q(nama_wali__icontains=q) | Q(sekolah_asal_lain__icontains=q) | Q(
            sekolah_asal__nama__icontains=q)
        if len(angka) >= 4:
            kondisi |= Q(no_wa_wali__contains=angka.lstrip("0")) | Q(no_wa_siswa__contains=angka.lstrip("0"))
        qs = qs.filter(kondisi)
    daftar = params.get("daftar")
    if daftar == "hari_ini":
        qs = qs.perlu_followup_hari_ini().order_by("tgl_followup_berikutnya")
    elif daftar == "belum_dihubungi":
        qs = qs.belum_dihubungi_lama().order_by("created_at")
    return qs


class CalonBaseMixin(SekolahScopedMixin, PeriodeAktifMixin):
    """Tabel & pipeline menampilkan calon pada periode aktif."""

    def calon_periode(self):
        return Calon.objects.for_sekolah(self.sekolah).filter(periode=self.periode)

    def opsi_filter(self):
        calon = self.calon_periode()
        return {
            "status_choices": StatusCalon.choices,
            "opsi_sumber": Sumber.objects.for_sekolah(self.sekolah).filter(periode=self.periode),
            "opsi_sekolah_asal": SekolahAsal.objects.for_sekolah(self.sekolah),
            "opsi_jurusan": Jurusan.objects.for_sekolah(self.sekolah).filter(is_aktif=True),
            "opsi_petugas": staf_sekolah(self.sekolah),
            "opsi_kecamatan": calon.exclude(kecamatan="").values_list("kecamatan", flat=True)
            .order_by("kecamatan").distinct(),
            "jml_hari_ini": calon.perlu_followup_hari_ini().count(),
            "jml_belum_dihubungi": calon.belum_dihubungi_lama().count(),
            "jml_semua": calon.count(),
        }


class CalonListView(CalonBaseMixin, ListView):
    model = Calon
    permission_required = "calon.view_calon"
    template_name = "calon/calon_list.html"
    paginate_by = 25

    def get_queryset(self):
        qs = self.calon_periode().select_related(
            "sekolah_asal", "sumber", "jurusan_minat_1", "petugas_followup"
        )
        return saring_calon(qs, self.request.GET, self.request.user)

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx.update(self.opsi_filter())
        params = self.request.GET.copy()
        params.pop("page", None)
        ctx["query_tanpa_page"] = params.urlencode()
        ctx["ada_filter"] = any(params.get(k) for k in ("status", "sumber", "sekolah_asal", "jurusan", "petugas",
                                                       "kecamatan", "q"))
        return ctx


class CalonPipelineView(CalonBaseMixin, TemplateView):
    permission_required = "calon.view_calon"
    template_name = "calon/calon_pipeline.html"
    BATAS_PER_KOLOM = 40

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        qs = saring_calon(
            self.calon_periode().select_related("sekolah_asal", "jurusan_minat_1", "sumber"),
            {k: v for k, v in self.request.GET.items() if k != "status"},
            self.request.user,
        )
        kolom = []
        for nilai, label in StatusCalon.choices:
            daftar = qs.filter(status=nilai)
            kolom.append({"status": nilai, "label": label, "jumlah": daftar.count(),
                          "calon": list(daftar[: self.BATAS_PER_KOLOM])})
        ctx["kolom"] = kolom
        ctx["batas"] = self.BATAS_PER_KOLOM
        ctx.update(self.opsi_filter())
        return ctx


class CalonStatusView(SekolahScopedMixin, View):
    """Ubah status dari papan pipeline (HTMX / drag)."""

    permission_required = "calon.change_calon"

    def post(self, request, pk):
        calon = get_object_or_404(Calon.objects.for_sekolah(self.sekolah), pk=pk)
        status = request.POST.get("status")
        if status not in StatusCalon.values:
            return HttpResponse("Status tidak valid.", status=400)
        if status != calon.status:
            ubah_status_calon(calon, status, petugas=request.user)
        if request.headers.get("HX-Request"):
            # Papan pipeline memuat ulang dirinya saat menerima event ini (jumlah per kolom ikut benar).
            return HttpResponse(status=204, headers={"HX-Trigger": "calonBerubah"})
        messages.success(request, f"Status {calon.nama} menjadi {calon.get_status_display()}.")
        return redirect(request.POST.get("next") or reverse("calon:detail", args=[calon.pk]))


class CalonCreateView(SekolahScopedMixin, PeriodeAktifMixin, CreateView):
    model = Calon
    form_class = CalonForm
    permission_required = "calon.add_calon"
    template_name = "calon/calon_form.html"

    def get_form_kwargs(self):
        kwargs = super().get_form_kwargs()
        kwargs["periode"] = self.periode
        kwargs["staf"] = staf_sekolah(self.sekolah)
        return kwargs

    def get_initial(self):
        initial = {"petugas_followup": self.request.user.pk, "kelas": "IX"}
        if self.request.GET.get("sumber"):
            initial["sumber"] = self.request.GET["sumber"]
        return initial

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx["judul"] = "Input Calon Murid"
        return ctx

    def form_valid(self, form):
        form.instance.periode = self.periode
        form.terapkan_sekolah_asal(self.sekolah, form.instance)
        response = super().form_valid(form)
        messages.success(self.request, f"{self.object.nama} tersimpan.")
        if "simpan_lagi" in self.request.POST:
            url = reverse("calon:tambah")
            if self.object.sumber_id:
                url += f"?sumber={self.object.sumber_id}"
            return redirect(url)
        return response

    def get_success_url(self):
        return reverse("calon:detail", args=[self.object.pk])


class CalonUpdateView(SekolahScopedMixin, UpdateView):
    model = Calon
    form_class = CalonForm
    permission_required = "calon.change_calon"
    template_name = "calon/calon_form.html"

    def get_form_kwargs(self):
        kwargs = super().get_form_kwargs()
        kwargs["staf"] = staf_sekolah(self.sekolah)
        return kwargs

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx["judul"] = f"Ubah Data: {self.object.nama}"
        return ctx

    def form_valid(self, form):
        status_lama = Calon.objects.values_list("status", flat=True).get(pk=self.object.pk)
        status_baru = form.cleaned_data.get("status")
        form.terapkan_sekolah_asal(self.sekolah, form.instance)
        form.instance.status = status_lama  # perubahan status lewat jalur audit
        self.object = form.save()
        if status_baru and status_baru != status_lama:
            ubah_status_calon(self.object, status_baru, petugas=self.request.user, catatan="Diubah lewat form data.")
        messages.success(self.request, "Data calon diperbarui.")
        return redirect(reverse("calon:detail", args=[self.object.pk]))


class CalonDetailView(SekolahScopedMixin, DetailView):
    model = Calon
    permission_required = "calon.view_calon"
    template_name = "calon/calon_detail.html"

    def get_queryset(self):
        return super().get_queryset().select_related(
            "sekolah_asal", "sumber", "perekrut", "jurusan_minat_1", "jurusan_minat_2", "petugas_followup", "periode",
            "sekolah"
        )

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        c = self.object
        ctx["riwayat"] = c.riwayat.select_related("petugas")
        ctx["form_followup"] = kwargs.get("form_followup") or FollowUpForm()
        ctx["link_wa"] = link_wa_followup(c)
        ctx["pesan_wa"] = pesan_followup(c)
        ctx["saudara"] = Calon.objects.for_sekolah(self.sekolah).filter(
            periode=c.periode, no_wa_wali=c.no_wa_wali).exclude(pk=c.pk)
        ctx["status_choices"] = StatusCalon.choices
        ctx["acara_diikuti"] = c.acara_diikuti.select_related("acara")
        return ctx


class FollowUpCreateView(SekolahScopedMixin, View):
    permission_required = ("calon.add_riwayatfollowup", "calon.change_calon")

    def post(self, request, pk):
        calon = get_object_or_404(Calon.objects.for_sekolah(self.sekolah), pk=pk)
        form = FollowUpForm(request.POST)
        if not form.is_valid():
            galat = "; ".join(f"{form.fields[k].label if k in form.fields else ''}: {' '.join(v)}"
                              for k, v in form.errors.items())
            messages.error(request, f"Follow-up belum tersimpan. {galat}")
            return redirect("calon:detail", pk=calon.pk)
        d = form.cleaned_data
        status_baru = d.get("status_baru")
        # Kontak pertama dengan calon "baru" otomatis menjadi "dihubungi"
        if not status_baru and calon.status == StatusCalon.BARU:
            status_baru = StatusCalon.DIHUBUNGI
        ubah_status_calon(
            calon, status_baru, petugas=request.user, metode=d["metode"], hasil=d["hasil"], catatan=d["catatan"],
            tgl_followup_berikutnya=d.get("tgl_followup_berikutnya"),
        )
        messages.success(request, "Follow-up tercatat.")
        return redirect("calon:detail", pk=calon.pk)


class CalonDeleteView(SekolahScopedMixin, DeleteView):
    model = Calon
    permission_required = "calon.delete_calon"
    template_name = "core/konfirmasi_hapus.html"
    success_url = reverse_lazy("calon:list")
    extra_context = {"peringatan": "Riwayat follow-up calon ini ikut terhapus.",
                     "kembali_url": reverse_lazy("calon:list")}

    def form_valid(self, form):
        messages.success(self.request, "Data calon dihapus.")
        return super().form_valid(form)


# ---------------------------------------------------------------- Import / Export


class ImportView(SekolahScopedMixin, PeriodeAktifMixin, FormView):
    permission_required = ("calon.import_calon", "calon.add_calon")
    form_class = ImportForm
    template_name = "calon/calon_import.html"

    def form_valid(self, form):
        try:
            hasil = excel.impor(form.cleaned_data["berkas"], self.sekolah, self.periode, self.request.user)
        except ValidationError as e:
            form.add_error("berkas", e)
            return self.form_invalid(form)
        if hasil.dibuat:
            messages.success(self.request, f"{hasil.dibuat} calon berhasil diimpor.")
        return self.render_to_response(self.get_context_data(form=ImportForm(), hasil=hasil))


class TemplateImportView(SekolahScopedMixin, PeriodeAktifMixin, View):
    permission_required = "calon.import_calon"

    def get(self, request):
        data = excel.buat_template(self.sekolah, self.periode)
        resp = HttpResponse(data, content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
        resp["Content-Disposition"] = 'attachment; filename="template-import-calon.xlsx"'
        return resp


class ExportView(CalonBaseMixin, View):
    permission_required = "calon.export_calon"

    def get(self, request):
        qs = saring_calon(self.calon_periode(), request.GET, request.user)
        data = excel.ekspor(qs)
        nama = f"calon-{self.sekolah.slug}-{timezone.localdate():%Y%m%d}.xlsx"
        resp = HttpResponse(data, content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
        resp["Content-Disposition"] = f'attachment; filename="{nama}"'
        return resp
