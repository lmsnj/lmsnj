import datetime

from django.contrib import messages
from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.http import HttpResponseRedirect
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse, reverse_lazy
from django.utils import timezone
from django.views import View
from django.views.generic import CreateView, DeleteView, FormView, TemplateView, UpdateView

from apps.core.choices import JenisSumber
from apps.core.mixins import PeriodeAktifMixin, PesanSuksesMixin, SekolahScopedMixin
from apps.sekolah.models import Jurusan

from .forms import (
    FilterTugasForm, TargetBulananFormSet, TargetSumberFormSet, TugasForm, TugasPJForm,
    WizardLangkah1Form, WizardLangkah2Form, WizardLangkah3Form, staf_sekolah,
)
from .generator import buat_rencana, susun_pratinjau, total_calon_rencana
from .models import TemplatePetaJalan, Tugas


def bisa_ubah_status(user, tugas):
    return user.has_perm("rencana.change_tugas") or tugas.penanggung_jawab_id == user.pk


# ---------------------------------------------------------------- Papan tugas


class PapanView(SekolahScopedMixin, PeriodeAktifMixin, TemplateView):
    permission_required = "rencana.view_tugas"
    template_name = "rencana/papan.html"

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        semua = list(
            self.periode.tugas.select_related("penanggung_jawab__profil", "sekolah").order_by("bulan", "tgl_tenggat", "pk")
        )
        filter_form = FilterTugasForm(self.request.GET or None)
        terfilter = semua
        if filter_form.is_valid():
            f = filter_form.cleaned_data
            pj = f.get("pj")
            if pj == "saya":
                terfilter = [t for t in terfilter if t.penanggung_jawab_id == self.request.user.pk]
            elif pj == "kosong":
                terfilter = [t for t in terfilter if not t.penanggung_jawab_id]
            elif pj and pj.isdigit():
                terfilter = [t for t in terfilter if t.penanggung_jawab_id == int(pj)]
            if f.get("kategori"):
                terfilter = [t for t in terfilter if t.kategori == f["kategori"]]
            if f.get("status"):
                terfilter = [t for t in terfilter if t.status == f["status"]]

        target = {tb.bulan: tb for tb in self.periode.target_bulanan.all()}
        bulan_list = sorted({t.bulan for t in semua} | set(target))
        bulan_ini = timezone.localdate().replace(day=1)
        kolom = []
        for b in bulan_list:
            semua_bulan = [t for t in semua if t.bulan == b]
            selesai = sum(1 for t in semua_bulan if t.status == Tugas.Status.SELESAI)
            kolom.append({
                "bulan": b,
                "tugas": [t for t in terfilter if t.bulan == b],
                "total": len(semua_bulan),
                "selesai": selesai,
                "persen": round(selesai * 100 / len(semua_bulan)) if semua_bulan else 0,
                "target": target.get(b),
                "bulan_ini": b == bulan_ini,
            })

        total = len(semua)
        selesai = sum(1 for t in semua if t.status == Tugas.Status.SELESAI)
        ctx.update(
            kolom=kolom,
            filter_form=filter_form,
            tampilan="daftar" if self.request.GET.get("tampilan") == "daftar" else "papan",
            staf=staf_sekolah(self.sekolah),
            ringkasan={
                "total": total,
                "selesai": selesai,
                "persen": round(selesai * 100 / total) if total else 0,
                "terlambat": sum(1 for t in semua if t.indikator == "terlambat"),
                "mendekati": sum(1 for t in semua if t.indikator == "mendekati"),
                "saya": sum(1 for t in semua if t.penanggung_jawab_id == self.request.user.pk and t.status != "selesai"),
            },
            perlu_perhatian=[t for t in semua if t.perlu_diingatkan],
            status_choices=Tugas.Status.choices,
        )
        return ctx


class TugasStatusView(SekolahScopedMixin, View):
    """Ubah status tugas (dipanggil HTMX dari kartu/baris)."""

    permission_required = "rencana.view_tugas"

    def post(self, request, pk):
        tugas = get_object_or_404(Tugas.objects.for_sekolah(self.sekolah).select_related("penanggung_jawab__profil"), pk=pk)
        if not bisa_ubah_status(request.user, tugas):
            raise PermissionDenied("Hanya penanggung jawab atau admin yang boleh mengubah status.")
        status = request.POST.get("status")
        if status not in Tugas.Status.values:
            return render(request, "rencana/_kartu_tugas.html", {"t": tugas}, status=400)
        tugas.status = status
        tugas.save()
        if request.headers.get("HX-Request"):
            partial = "rencana/_baris_tugas.html" if request.POST.get("tampilan") == "daftar" else "rencana/_kartu_tugas.html"
            return render(request, partial, {"t": tugas, "status_choices": Tugas.Status.choices})
        messages.success(request, f'Status "{tugas.judul}" menjadi {tugas.get_status_display()}.')
        return redirect(request.POST.get("next") or reverse("rencana:papan"))


class TugasCreateView(SekolahScopedMixin, PeriodeAktifMixin, PesanSuksesMixin, CreateView):
    model = Tugas
    form_class = TugasForm
    permission_required = "rencana.add_tugas"
    template_name = "core/form.html"
    success_url = reverse_lazy("rencana:papan")
    pesan_sukses = "Tugas berhasil ditambahkan."
    extra_context = {"judul": "Tambah Tugas", "kembali_url": reverse_lazy("rencana:papan")}

    def get_initial(self):
        initial = super().get_initial()
        try:
            initial["bulan"] = datetime.datetime.strptime(self.request.GET.get("bulan", ""), "%Y-%m").date()
        except ValueError:
            initial["bulan"] = timezone.localdate().replace(day=1)
        return initial

    def form_valid(self, form):
        form.instance.periode = self.periode
        return super().form_valid(form)


class TugasUpdateView(SekolahScopedMixin, PesanSuksesMixin, UpdateView):
    """Admin: form lengkap. Penanggung jawab: hanya status, catatan, bukti."""

    model = Tugas
    permission_required = "rencana.view_tugas"
    template_name = "core/form.html"
    success_url = reverse_lazy("rencana:papan")
    pesan_sukses = "Tugas berhasil diperbarui."

    def get_object(self, queryset=None):
        obj = super().get_object(queryset)
        if not bisa_ubah_status(self.request.user, obj):
            raise PermissionDenied("Anda tidak boleh mengubah tugas ini.")
        return obj

    def get_form_class(self):
        return TugasForm if self.request.user.has_perm("rencana.change_tugas") else TugasPJForm

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx["judul"] = f"Tugas: {self.object.judul}"
        ctx["kembali_url"] = reverse("rencana:papan")
        return ctx


class TugasDeleteView(SekolahScopedMixin, DeleteView):
    model = Tugas
    permission_required = "rencana.delete_tugas"
    template_name = "core/konfirmasi_hapus.html"
    success_url = reverse_lazy("rencana:papan")
    extra_context = {"kembali_url": reverse_lazy("rencana:papan")}

    def form_valid(self, form):
        messages.success(self.request, "Tugas telah dihapus.")
        return super().form_valid(form)


# ---------------------------------------------------------------- Target


class TargetView(SekolahScopedMixin, PeriodeAktifMixin, TemplateView):
    permission_required = "rencana.view_targetbulanan"
    template_name = "rencana/target.html"

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx["target_bulanan"] = self.periode.target_bulanan.all()
        ctx["target_sumber"] = self.periode.target_sumber.all()
        ctx["total_target_sumber"] = sum(t.target_calon for t in ctx["target_sumber"])
        return ctx


class TargetUbahView(SekolahScopedMixin, PeriodeAktifMixin, TemplateView):
    permission_required = ("rencana.change_targetbulanan", "rencana.change_targetsumber")
    template_name = "rencana/target_form.html"

    def get_formsets(self, data=None):
        return (
            TargetBulananFormSet(data, queryset=self.periode.target_bulanan.all(), prefix="bulanan"),
            TargetSumberFormSet(data, queryset=self.periode.target_sumber.all(), prefix="sumber"),
        )

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        if "fs_bulanan" not in ctx:
            ctx["fs_bulanan"], ctx["fs_sumber"] = self.get_formsets()
        return ctx

    def post(self, request):
        fs_bulanan, fs_sumber = self.get_formsets(request.POST)
        if fs_bulanan.is_valid() and fs_sumber.is_valid():
            with transaction.atomic():
                fs_bulanan.save()
                fs_sumber.save()
            messages.success(request, "Target berhasil diperbarui.")
            return redirect("rencana:target")
        return self.render_to_response(self.get_context_data(fs_bulanan=fs_bulanan, fs_sumber=fs_sumber))


# ---------------------------------------------------------------- Wizard "Buat Rencana Otomatis"

SESSION_WIZARD = "wizard_rencana"


class WizardMixin(SekolahScopedMixin, PeriodeAktifMixin):
    permission_required = ("rencana.add_tugas", "rencana.add_targetbulanan", "sekolah.change_perioderekrutmen")

    def data_wizard(self):
        data = self.request.session.get(SESSION_WIZARD) or {}
        return data if data.get("periode_id") == self.periode.pk else {"periode_id": self.periode.pk}

    def simpan_wizard(self, **nilai):
        data = self.data_wizard()
        data.update(nilai)
        self.request.session[SESSION_WIZARD] = data

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx["langkah"] = self.langkah
        ctx["wizard_langkah"] = [(1, "Target & kuota"), (2, "Bulan rekrutmen"), (3, "Pratinjau & buat")]
        return ctx


class WizardLangkah1View(WizardMixin, FormView):
    langkah = 1
    form_class = WizardLangkah1Form
    template_name = "rencana/wizard_1.html"

    def jurusan_list(self):
        return Jurusan.objects.for_sekolah(self.sekolah).filter(is_aktif=True)

    def get_form_kwargs(self):
        kwargs = super().get_form_kwargs()
        kwargs["jurusan_list"] = self.jurusan_list()
        return kwargs

    def get_initial(self):
        data = self.data_wizard()
        kuota_db = {str(k.jurusan_id): k.kuota for k in self.periode.kuotajurusan_set.all()}
        kuota = data.get("kuota") or kuota_db
        initial = {"target_total": data.get("target_total") or self.periode.target_total or None,
                   "total_calon": data.get("total_calon")}
        for j in self.jurusan_list():
            initial[f"jurusan_{j.pk}"] = kuota.get(str(j.pk), 0)
        return initial

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        p = self.periode
        ctx["contoh_calon"] = total_calon_rencana(p.target_total, p.rasio_daftar, p.rasio_daftar_ulang)
        return ctx

    def form_valid(self, form):
        self.simpan_wizard(
            target_total=form.cleaned_data["target_total"],
            total_calon=form.cleaned_data.get("total_calon"),
            kuota=form.kuota(),
        )
        return redirect("rencana:wizard_2")


class WizardLangkah2View(WizardMixin, FormView):
    langkah = 2
    form_class = WizardLangkah2Form
    template_name = "rencana/wizard_2.html"

    def get(self, request, *args, **kwargs):
        if "target_total" not in self.data_wizard():
            return redirect("rencana:wizard")
        return super().get(request, *args, **kwargs)

    def get_initial(self):
        data = self.data_wizard()
        bulan = lambda k, d: datetime.date.fromisoformat(data[k]) if data.get(k) else d.replace(day=1)  # noqa: E731
        return {
            "bulan_mulai": bulan("bulan_mulai", self.periode.tgl_mulai),
            "bulan_selesai": bulan("bulan_selesai", self.periode.tgl_selesai),
            "template": data.get("template_id")
            or TemplatePetaJalan.objects.filter(is_aktif=True, is_default=True).values_list("pk", flat=True).first(),
        }

    def form_valid(self, form):
        if "target_total" not in self.data_wizard():
            return redirect("rencana:wizard")
        self.simpan_wizard(
            bulan_mulai=form.cleaned_data["bulan_mulai"].replace(day=1).isoformat(),
            bulan_selesai=form.cleaned_data["bulan_selesai"].replace(day=1).isoformat(),
            template_id=form.cleaned_data["template"].pk,
        )
        return redirect("rencana:wizard_3")


class WizardLangkah3View(WizardMixin, FormView):
    langkah = 3
    form_class = WizardLangkah3Form
    template_name = "rencana/wizard_3.html"

    def get_pratinjau(self):
        data = self.data_wizard()
        if not all(k in data for k in ("target_total", "bulan_mulai", "bulan_selesai", "template_id")):
            return None
        template = TemplatePetaJalan.objects.filter(pk=data["template_id"]).first()
        return susun_pratinjau(
            self.periode,
            data["target_total"],
            data.get("total_calon"),
            datetime.date.fromisoformat(data["bulan_mulai"]),
            datetime.date.fromisoformat(data["bulan_selesai"]),
            template,
        )

    def get(self, request, *args, **kwargs):
        if self.get_pratinjau() is None:
            return redirect("rencana:wizard")
        return super().get(request, *args, **kwargs)

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        pratinjau = self.get_pratinjau()
        data = self.data_wizard()
        ctx["pratinjau"] = pratinjau
        label = dict(JenisSumber.choices)
        ctx["target_sumber_label"] = [(label[k], n) for k, n in pratinjau.target_sumber.items()]
        ctx["total_kuota"] = sum((data.get("kuota") or {}).values())
        ctx["template"] = TemplatePetaJalan.objects.filter(pk=data.get("template_id")).first()
        ctx["sudah_ada_rencana"] = self.periode.tugas.exists() or self.periode.target_bulanan.exists()
        sudah = set(self.periode.tugas.filter(template_tugas__isnull=False).values_list("template_tugas_id", flat=True))
        ctx["jumlah_tugas_baru"] = sum(1 for j in pratinjau.jadwal_tugas if j.template_tugas.pk not in sudah)
        ctx["jadwal_per_bulan"] = {}
        for j in pratinjau.jadwal_tugas:
            ctx["jadwal_per_bulan"].setdefault(j.bulan, []).append(j)
        return ctx

    def form_valid(self, form):
        pratinjau = self.get_pratinjau()
        if pratinjau is None:
            return redirect("rencana:wizard")
        jumlah = buat_rencana(
            self.periode, pratinjau, kuota=self.data_wizard().get("kuota"),
            ganti_tugas=form.cleaned_data["ganti_tugas"],
        )
        self.request.session.pop(SESSION_WIZARD, None)
        messages.success(
            self.request,
            f"Rencana kerja dibuat: {len(pratinjau.target_bulanan)} target bulanan, "
            f"{len(pratinjau.target_sumber)} target sumber, {jumlah} tugas baru.",
        )
        return HttpResponseRedirect(reverse("rencana:papan"))
