"""Portal "Siswa Bawaan Saya" untuk akun perekrut (peran Perekrut, guru wajib rekrut, atau staf ber-akun perekrut)."""
from django import forms
from django.contrib import messages
from django.core.exceptions import ValidationError
from django.http import Http404
from django.shortcuts import redirect, render
from django.views import View

from apps.calon.models import Calon
from apps.core.forms import KELAS_INPUT
from apps.core.mixins import PeriodeAktifMixin, SekolahScopedMixin
from apps.core.utils import normalisasi_wa, url_absolut, validasi_no_wa
from apps.sekolah.models import Jurusan

from .kewajiban import alasan_belum_sah, rekap_kewajiban
from .models import KlaimInsentif, SkemaInsentif
from .portal import normalisasi_nisn, perekrut_akun, tambah_siswa_bawaan


class SiswaBawaanForm(forms.Form):
    nama = forms.CharField(label="Nama lengkap siswa", max_length=150)
    nisn = forms.CharField(label="NISN (10 digit)", max_length=14,
                           help_text="Wajib: memastikan satu siswa tidak diklaim dua orang. Ada di rapor/kartu pelajar.")
    jenis_kelamin = forms.ChoiceField(label="Jenis kelamin", choices=Calon.JenisKelamin.choices)
    asal_sekolah = forms.CharField(label="Asal sekolah (MTs/SMP)", max_length=150)
    kelas = forms.CharField(label="Kelas", max_length=10, initial="IX")
    jurusan_minat_1 = forms.ModelChoiceField(Jurusan.objects.none(), label="Jurusan yang diminati", required=False)
    nama_wali = forms.CharField(label="Nama orang tua/wali", max_length=150)
    no_wa_wali = forms.CharField(label="No. WA orang tua/wali", max_length=20,
                                 help_text="Panitia akan meminta orang tua membenarkan lewat WA nomor ini.")
    alamat_desa = forms.CharField(label="Desa/kelurahan", max_length=100, required=False)
    kecamatan = forms.CharField(label="Kecamatan", max_length=100, required=False)
    catatan = forms.CharField(label="Catatan (mis. kapan & di mana bertemu)", required=False,
                              widget=forms.Textarea(attrs={"rows": 2}))
    persetujuan = forms.BooleanField(label="Orang tua/wali sudah setuju datanya diberikan ke panitia SPMB")

    def __init__(self, *args, sekolah=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["jurusan_minat_1"].queryset = Jurusan.objects.for_sekolah(sekolah).filter(is_aktif=True)
        for f in self.fields.values():
            if isinstance(f.widget, forms.CheckboxInput):
                f.widget.attrs["class"] = "h-4 w-4 rounded border-gray-300 text-utama"
            else:
                f.widget.attrs.setdefault("class", KELAS_INPUT)

    def clean_nisn(self):
        n = normalisasi_nisn(self.cleaned_data["nisn"])
        if len(n) != 10:
            raise forms.ValidationError("NISN harus 10 digit angka.")
        return n

    def clean_no_wa_wali(self):
        no = self.cleaned_data["no_wa_wali"]
        validasi_no_wa(no)
        return normalisasi_wa(no)


class _PortalMixin(SekolahScopedMixin, PeriodeAktifMixin):
    def ambil_perekrut(self):
        p = perekrut_akun(self.request.user, self.periode)
        if p is None:
            raise Http404("Akun Anda belum terdaftar sebagai perekrut. Hubungi Ketua Humas.")
        return p


class BawaanView(_PortalMixin, View):
    def get(self, request):
        from apps.core.qr import qr_data_uri

        prk = self.ambil_perekrut()
        skema = SkemaInsentif.objects.filter(periode=self.periode).first()
        klaim = {k.calon_id: k for k in KlaimInsentif.objects.filter(perekrut=prk)}
        siswa = []
        for c in Calon.objects.filter(perekrut=prk).select_related("jurusan_minat_1", "sekolah_asal").order_by("-created_at"):
            k = klaim.get(c.pk)
            siswa.append({"calon": c, "klaim": k, "alasan": alasan_belum_sah(skema, k) if (k and skema) else ""})
        link = url_absolut(request, prk.path_minat)
        wajib = getattr(request.user.profil, "wajib_rekrut", False)
        return render(request, "insentif/bawaan.html", {
            "sekolah": self.sekolah, "periode": self.periode, "perekrut": prk, "siswa": siswa, "skema": skema,
            "link_ref": link, "qr_uri": qr_data_uri(link, box_size=6),
            "link_dashboard": url_absolut(request, prk.path_dashboard),
            "kewajiban": rekap_kewajiban(self.periode, skema, user=request.user)[0]
            if (wajib and skema and skema.kewajiban_aktif) else None,
        })


class BawaanTambahView(_PortalMixin, View):
    def tampil(self, form):
        return render(self.request, "insentif/bawaan_tambah.html", {"form": form, "sekolah": self.sekolah,
                                                                     "periode": self.periode})

    def get(self, request):
        self.ambil_perekrut()
        return self.tampil(SiswaBawaanForm(sekolah=self.sekolah))

    def post(self, request):
        prk = self.ambil_perekrut()
        form = SiswaBawaanForm(request.POST, sekolah=self.sekolah)
        if not form.is_valid():
            return self.tampil(form)
        try:
            calon, cara = tambah_siswa_bawaan(prk, form.cleaned_data, request.user)
        except ValidationError as e:
            form.add_error(None, e)
            return self.tampil(form)
        if cara == "diklaim":
            messages.success(request, f"{calon.nama} sudah terdata sebelumnya dan kini tercatat sebagai bawaan Anda.")
        else:
            messages.success(request, f"{calon.nama} tercatat sebagai bawaan Anda.")
        if "simpan_lagi" in request.POST:
            return redirect("insentif:bawaan_tambah")
        return redirect("insentif:bawaan")
