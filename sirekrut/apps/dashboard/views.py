import datetime

from django.http import HttpResponse
from django.utils import timezone
from django.utils.formats import date_format
from django.views import View
from django.views.generic import TemplateView

from apps.core.mixins import PeriodeAktifMixin, SekolahScopedMixin

from . import excel
from .statistik import hitung

XLSX = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"


def data_grafik(st):
    """Data untuk Chart.js (dikirim lewat json_script)."""
    label = [date_format(b["bulan"], "M Y") for b in st.bulanan]
    return {
        "bulan": label,
        "target_calon": [b["target_calon"] for b in st.bulanan],
        "aktual_calon": [b["aktual_calon"] for b in st.bulanan],
        "target_pendaftar": [b["target_pendaftar"] for b in st.bulanan],
        "aktual_pendaftar": [b["aktual_pendaftar"] for b in st.bulanan],
        "sekolah_asal": {"label": [d["nama"] for d in st.per_sekolah_asal],
                         "calon": [d["calon"] for d in st.per_sekolah_asal]},
    }


class DashboardView(SekolahScopedMixin, TemplateView):
    """Beranda panel = dashboard Kepala Sekolah / Humas."""

    template_name = "dashboard/dashboard.html"

    def get(self, request, *args, **kwargs):
        from django.shortcuts import redirect

        from apps.akun.models import Peran

        if getattr(getattr(request.user, "profil", None), "peran", "") == Peran.PEREKRUT:
            return redirect("insentif:bawaan")
        return super().get(request, *args, **kwargs)

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        periode = self.sekolah.periode_aktif
        ctx["periode"] = periode
        ctx["boleh_lihat"] = self.request.user.has_perm("calon.view_calon")
        if periode and ctx["boleh_lihat"]:
            st = hitung(periode)
            ctx["st"] = st
            ctx["grafik"] = data_grafik(st)
        return ctx


class LaporanView(SekolahScopedMixin, PeriodeAktifMixin, TemplateView):
    permission_required = "calon.lihat_laporan"
    template_name = "dashboard/laporan.html"

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        st = hitung(self.periode)
        ctx.update(st=st, grafik=data_grafik(st), pilihan_bulan=[b["bulan"] for b in st.bulanan]
                   or [timezone.localdate().replace(day=1)])
        return ctx


def bulan_dari_param(nilai):
    try:
        return datetime.datetime.strptime(nilai or "", "%Y-%m").date()
    except ValueError:
        return timezone.localdate().replace(day=1)


class LaporanCetakView(SekolahScopedMixin, PeriodeAktifMixin, TemplateView):
    """Halaman cetak laporan bulanan untuk rapat."""

    permission_required = "calon.lihat_laporan"
    template_name = "dashboard/laporan_cetak.html"

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        bulan = bulan_dari_param(self.request.GET.get("bulan"))
        st = hitung(self.periode, bulan_laporan=bulan)
        ctx.update(st=st, grafik=data_grafik(st), bulan=bulan,
                   baris_bulan=next((b for b in st.bulanan if b["bulan"] == bulan), None))
        return ctx


class LaporanExcelView(SekolahScopedMixin, PeriodeAktifMixin, View):
    permission_required = "calon.lihat_laporan"

    def get(self, request):
        st = hitung(self.periode)
        resp = HttpResponse(excel.buat_laporan(st, self.sekolah), content_type=XLSX)
        resp["Content-Disposition"] = (f'attachment; filename="laporan-{self.sekolah.slug}-'
                                       f'{timezone.localdate():%Y%m%d}.xlsx"')
        return resp
