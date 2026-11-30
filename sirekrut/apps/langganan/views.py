from django import forms
from django.contrib import messages
from django.db.models import Max, Sum
from django.shortcuts import get_object_or_404, redirect, render
from django.views import View
from django.views.generic import ListView

from apps.core.forms import KELAS_INPUT
from apps.core.mixins import SuperAdminRequiredMixin
from apps.sekolah.models import Sekolah

from .layanan import perpanjang


class LanggananListView(SuperAdminRequiredMixin, ListView):
    model = Sekolah
    template_name = "langganan/daftar.html"

    def get_queryset(self):
        return Sekolah.objects.annotate(total_bayar=Sum("perpanjangan__nominal"),
                                        bayar_terakhir=Max("perpanjangan__created_at")).order_by("tgl_berakhir_langganan")

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        daftar = list(ctx["object_list"])
        for s in daftar:
            s.hari_lewat = -s.sisa_hari_langganan if (s.sisa_hari_langganan or 0) < 0 else 0
        ctx["ringkasan"] = {s: sum(1 for x in daftar if x.status_efektif == s) for s in ("trial", "aktif", "habis",
                                                                                        "nonaktif")}
        return ctx


class PerpanjangForm(forms.Form):
    jumlah_bulan = forms.TypedChoiceField(label="Lama perpanjangan", coerce=int, choices=[
        (1, "1 bulan"), (3, "3 bulan"), (6, "6 bulan"), (12, "12 bulan (1 tahun)"), (24, "24 bulan")], initial=12)
    nominal = forms.IntegerField(label="Nominal dibayar (Rp)", min_value=0, initial=0)
    catatan = forms.CharField(label="Catatan (no. invoice, dll.)", max_length=250, required=False)

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for f in self.fields.values():
            f.widget.attrs["class"] = KELAS_INPUT


class PerpanjangView(SuperAdminRequiredMixin, View):
    template_name = "langganan/perpanjang.html"

    def get(self, request, pk):
        s = get_object_or_404(Sekolah, pk=pk)
        return render(request, self.template_name, {"s": s, "form": PerpanjangForm(), "riwayat": s.perpanjangan.all()})

    def post(self, request, pk):
        s = get_object_or_404(Sekolah, pk=pk)
        form = PerpanjangForm(request.POST)
        if not form.is_valid():
            return render(request, self.template_name, {"s": s, "form": form, "riwayat": s.perpanjangan.all()})
        rec = perpanjang(s, form.cleaned_data["jumlah_bulan"], form.cleaned_data["nominal"],
                         form.cleaned_data.get("catatan", ""), oleh=request.user)
        messages.success(request, f"Langganan {s.nama} aktif s.d. {rec.berakhir:%d/%m/%Y}.")
        return redirect("langganan:daftar")


class UbahStatusLanggananView(SuperAdminRequiredMixin, View):
    def post(self, request, pk, aksi):
        s = get_object_or_404(Sekolah, pk=pk)
        if aksi == "nonaktifkan":
            s.status_langganan = Sekolah.StatusLangganan.NONAKTIF
            messages.warning(request, f"{s.nama} dinonaktifkan: panel hanya-baca & form publik ditutup.")
        elif aksi == "aktifkan":
            s.status_langganan = Sekolah.StatusLangganan.AKTIF
            messages.success(request, f"{s.nama} diaktifkan kembali (berlaku s.d. tanggal berakhir).")
        else:
            return redirect("langganan:daftar")
        s.save(update_fields=["status_langganan", "updated_at"])
        return redirect("langganan:daftar")
