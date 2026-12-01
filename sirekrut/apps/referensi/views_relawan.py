"""Formulir publik "Jadi Relawan Perekrut" + halaman persetujuan Humas (satu per satu atau sekaligus)."""
import re
from urllib.parse import quote

from django import forms
from django.contrib import messages
from django.contrib.auth import get_user_model
from django.contrib.auth.hashers import make_password
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.views import View

from apps.core.forms import KELAS_INPUT
from apps.core.mixins import PeriodeAktifMixin, SekolahScopedMixin
from apps.core.qr import qr_data_uri
from apps.core.utils import lewat_batas, link_wa, normalisasi_wa, saring_cari, url_absolut, validasi_no_wa
from apps.promosi.models import SekolahAsal
from apps.sekolah.models import Sekolah

from . import relawan
from .models import PendaftaranPerekrut, Perekrut

User = get_user_model()


class DaftarRelawanForm(forms.Form):
    nama = forms.CharField(label="Nama lengkap", max_length=150)
    no_wa = forms.CharField(label="No. WhatsApp", max_length=20)
    kategori = forms.ChoiceField(label="Saya adalah", choices=Perekrut.Kategori.choices)
    keterangan = forms.CharField(label="Keterangan singkat", max_length=200, required=False,
                                 help_text="Mis. alumni RPL 2018, guru BK MTs Al-Hikmah, wali santri kelas XI.")
    sekolah_asal = forms.ModelChoiceField(SekolahAsal.objects.none(), required=False,
                                          label="Saya guru/penanggung jawab di MTs/SMP (opsional)",
                                          empty_label="— Tidak —")
    alamat = forms.CharField(label="Desa/kecamatan", max_length=150, required=False)
    username = forms.CharField(label="Buat username", max_length=30, help_text="Huruf kecil/angka/garis bawah.")
    password = forms.CharField(label="Buat kata sandi", widget=forms.PasswordInput(attrs={"autocomplete": "new-password"}))
    setuju = forms.BooleanField(label="Saya bersedia mengajak calon murid secara jujur dan memahami bahwa insentif "
                                      "hanya diberikan untuk siswa yang benar-benar saya bawa (dikonfirmasi orang tua).")
    website = forms.CharField(required=False, widget=forms.TextInput(attrs={"tabindex": "-1", "autocomplete": "off"}))

    def __init__(self, *args, periode=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.periode = periode
        self.fields["sekolah_asal"].queryset = SekolahAsal.objects.for_sekolah(periode.sekolah) if periode else \
            SekolahAsal.objects.none()
        for nama, f in self.fields.items():
            if isinstance(f.widget, forms.CheckboxInput):
                f.widget.attrs["class"] = "h-4 w-4 rounded border-gray-300 text-utama"
            elif nama != "website":
                f.widget.attrs.setdefault("class", KELAS_INPUT)

    def clean_no_wa(self):
        no = self.cleaned_data["no_wa"]
        validasi_no_wa(no)
        no = normalisasi_wa(no)
        if Perekrut.objects.filter(periode=self.periode, no_wa=no).exists() or PendaftaranPerekrut.objects.filter(
                periode=self.periode, no_wa=no, status=PendaftaranPerekrut.Status.MENUNGGU).exists():
            raise forms.ValidationError("No. WA ini sudah terdaftar / sedang menunggu persetujuan.")
        return no

    def clean_username(self):
        u = self.cleaned_data["username"].strip().lower()
        if not re.fullmatch(r"[a-z0-9_]{4,30}", u):
            raise forms.ValidationError("4–30 karakter: huruf kecil, angka, atau garis bawah.")
        if User.objects.filter(username__iexact=u).exists() or PendaftaranPerekrut.objects.filter(
                username__iexact=u, status=PendaftaranPerekrut.Status.MENUNGGU).exists():
            raise forms.ValidationError("Username sudah dipakai. Coba yang lain.")
        return u

    def clean_password(self):
        p = self.cleaned_data["password"]
        validate_password(p)
        return p


class DaftarRelawanView(View):
    """/s/<slug>/jadi-perekrut/"""

    def siapkan(self, slug):
        self.sekolah = get_object_or_404(Sekolah, slug=slug)
        self.periode = self.sekolah.periode_aktif if self.sekolah.status_efektif != "nonaktif" else None
        return self.periode is not None and self.sekolah.buka_daftar_perekrut

    def tampil(self, form, status=200):
        return render(self.request, "referensi/publik/daftar_relawan.html",
                      {"sekolah": self.sekolah, "form": form, "buka": form is not None}, status=status)

    def get(self, request, slug):
        if not self.siapkan(slug):
            return self.tampil(None)
        return self.tampil(DaftarRelawanForm(periode=self.periode))

    def post(self, request, slug):
        if not self.siapkan(slug):
            return self.tampil(None)
        form = DaftarRelawanForm(request.POST, periode=self.periode)
        if request.POST.get("website"):
            return redirect("publik:relawan_terima_kasih", slug=slug)
        if lewat_batas(request, f"relawan:{self.sekolah.pk}", 10, 3600):
            form.add_error(None, "Terlalu banyak pendaftaran dari perangkat ini. Coba lagi nanti.")
            return self.tampil(form, status=429)
        if not form.is_valid():
            return self.tampil(form)
        d = form.cleaned_data
        PendaftaranPerekrut.objects.create(
            periode=self.periode, nama=d["nama"], no_wa=d["no_wa"], kategori=d["kategori"], keterangan=d["keterangan"],
            sekolah_asal=d["sekolah_asal"], alamat=d["alamat"], username=d["username"],
            password_hash=make_password(d["password"]))
        return redirect("publik:relawan_terima_kasih", slug=slug)


class TerimaKasihRelawanView(View):
    def get(self, request, slug):
        sekolah = get_object_or_404(Sekolah, slug=slug)
        return render(request, "referensi/publik/relawan_terima_kasih.html", {"sekolah": sekolah})


# ------------------------------------------------------------------ panel Humas


class PengajuanListView(SekolahScopedMixin, PeriodeAktifMixin, View):
    permission_required = ("referensi.add_perekrut", "akun.add_profil")

    def get(self, request):
        status = request.GET.get("status", PendaftaranPerekrut.Status.MENUNGGU)
        qs = PendaftaranPerekrut.objects.for_sekolah(self.sekolah).filter(periode=self.periode)
        jumlah = {s: qs.filter(status=s).count() for s in PendaftaranPerekrut.Status.values}
        if status in PendaftaranPerekrut.Status.values:
            qs = qs.filter(status=status)
        qs = saring_cari(qs, request.GET.get("q"), ["nama", "sekolah_asal__nama"], ["no_wa"])
        qs = list(qs.select_related("sekolah_asal", "perekrut"))
        for p in qs:
            p.wa_info = link_wa_disetujui(request, p) if p.status == PendaftaranPerekrut.Status.DISETUJUI else ""
        link = url_absolut(request, reverse("publik:jadi_perekrut", args=[self.sekolah.slug]))
        return render(request, "referensi/pengajuan_list.html", {
            "sekolah": self.sekolah, "periode": self.periode, "pengajuan_list": qs,
            "status": status, "jumlah": jumlah, "status_choices": PendaftaranPerekrut.Status.choices,
            "kategori_choices": Perekrut.Kategori.choices, "link_daftar": link, "qr_uri": qr_data_uri(link, box_size=5),
            "link_bagikan": "https://wa.me/?text=" + quote(f"Ayo jadi relawan perekrut {self.sekolah.nama}! "
                                                           f"Daftar di sini: {link}"),
        })


class PengajuanAksiView(SekolahScopedMixin, PeriodeAktifMixin, View):
    permission_required = ("referensi.add_perekrut", "akun.add_profil")

    def post(self, request):
        aksi = request.POST.get("aksi")
        ids = request.POST.getlist("pilih") or [request.POST.get("pk")]
        qs = PendaftaranPerekrut.objects.for_sekolah(self.sekolah).filter(pk__in=[i for i in ids if i and i.isdigit()])
        berhasil, gagal = 0, []
        for p in qs:
            try:
                if aksi == "setujui":
                    relawan.setujui(p, request.user, kategori=request.POST.get(f"kategori_{p.pk}") or None,
                                    jadikan_pj=request.POST.get(f"pj_{p.pk}", "1") == "1")
                elif aksi == "tolak":
                    relawan.tolak(p, request.user, request.POST.get("catatan", ""))
                else:
                    continue
                berhasil += 1
            except ValidationError as e:
                gagal.append(" ".join(e.messages))
        if berhasil:
            messages.success(request, f"{berhasil} pengajuan {'disetujui' if aksi == 'setujui' else 'ditolak'}."
                             + (" Kirim info akun lewat tombol WA di tab Disetujui." if aksi == "setujui" else ""))
        for g in gagal:
            messages.error(request, g)
        return redirect(reverse("referensi:pengajuan") + ("?status=disetujui" if aksi == "setujui" and berhasil else ""))


def link_wa_disetujui(request, p):
    masuk = url_absolut(request, reverse("akun:masuk"))
    dash = url_absolut(request, p.perekrut.path_dashboard) if p.perekrut_id else ""
    return link_wa(p.no_wa, relawan.pesan_disetujui(p, masuk, dash))
