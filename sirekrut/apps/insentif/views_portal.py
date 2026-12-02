"""Portal "Siswa Bawaan Saya" untuk akun perekrut (peran Perekrut, guru wajib rekrut, atau staf ber-akun perekrut)."""
from django import forms
from django.contrib import messages
from django.core.exceptions import ValidationError
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.views import View

from apps.calon.models import Calon
from apps.core.forms import KELAS_INPUT
from apps.core.mixins import PeriodeAktifMixin, SekolahScopedMixin
from apps.core.utils import normalisasi_wa, url_absolut, validasi_no_wa
from apps.sekolah.models import Jurusan

from .kewajiban import alasan_belum_sah, rekap_kewajiban
from .models import KlaimInsentif, SkemaInsentif
from .portal import cara_hapus, hapus_siswa_bawaan, normalisasi_nisn, perekrut_akun, tambah_siswa_bawaan


class SiswaBawaanForm(forms.Form):
    nama = forms.CharField(label="Nama lengkap siswa", max_length=150)
    nisn = forms.CharField(label="NISN (10 digit)", max_length=14, required=False,
                           help_text="Isi NISN atau NIK (minimal salah satu). Ada di rapor/kartu pelajar.")
    nik = forms.CharField(label="NIK siswa (16 digit)", max_length=20, required=False,
                          help_text="Dari Kartu Keluarga. Dipakai bila NISN belum ada/tidak diketahui.")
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
        if n and len(n) != 10:
            raise forms.ValidationError("NISN harus 10 digit angka.")
        return n

    def clean_nik(self):
        n = normalisasi_nisn(self.cleaned_data["nik"])
        if n and len(n) != 16:
            raise forms.ValidationError("NIK harus 16 digit angka.")
        return n

    def clean(self):
        data = super().clean()
        if not data.get("nisn") and not data.get("nik") and "nisn" not in self.errors and "nik" not in self.errors:
            raise forms.ValidationError("Isi NISN atau NIK siswa (minimal salah satu) agar siswa yang sama tidak "
                                        "diklaim dua orang.")
        return data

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
            siswa.append({"calon": c, "klaim": k, "alasan": alasan_belum_sah(skema, k) if (k and skema) else "",
                          "bisa_hapus": not (k and k.is_terkunci)})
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


class BawaanHapusView(_PortalMixin, View):
    """Perekrut menghapus siswa yang salah input (data sendiri dihapus; data yang sudah diproses dilepas)."""

    def ambil(self):
        prk = self.ambil_perekrut()
        calon = get_object_or_404(Calon.objects.select_related("sekolah_asal"), pk=self.kwargs["pk"], perekrut=prk)
        return prk, calon

    def get(self, request, pk):
        prk, calon = self.ambil()
        cara, ket = cara_hapus(prk, calon)
        return render(request, "insentif/bawaan_hapus.html", {"calon": calon, "cara": cara, "keterangan": ket,
                                                               "sekolah": self.sekolah, "periode": self.periode})

    def post(self, request, pk):
        prk, calon = self.ambil()
        nama = calon.nama
        try:
            cara = hapus_siswa_bawaan(prk, calon, request.user, alasan=request.POST.get("alasan", "").strip()[:500])
        except ValidationError as e:
            messages.error(request, " ".join(e.messages))
            return redirect("insentif:bawaan")
        if cara == "hapus":
            messages.success(request, f"{nama} dihapus dari daftar siswa bawaan Anda.")
        else:
            messages.success(request, f"Klaim Anda atas {nama} dilepas. Data siswa tetap tersimpan di panitia.")
        return redirect("insentif:bawaan")
