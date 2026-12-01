import datetime

from django.test import TestCase
from django.urls import reverse

from apps.acara.models import Acara
from apps.akun.models import Peran
from apps.referensi.models import Perekrut

from .testing import PASSWORD, buat_periode, buat_sekolah, buat_user


class PencarianDaftarTest(TestCase):
    def setUp(self):
        self.s = buat_sekolah()
        self.p = buat_periode(self.s)
        self.humas = buat_user("humas", Peran.ADMIN_SEKOLAH, self.s)
        self.client.login(username="humas", password=PASSWORD)

    def test_cari_tim_nama_dan_no_wa(self):
        u = buat_user("budi_humas", Peran.ANGGOTA, self.s, first_name="Budi")
        u.profil.no_wa = "6281399998888"
        u.profil.save()
        buat_user("siti", Peran.ANGGOTA, self.s, first_name="Siti")
        url = reverse("tim:list")
        r = self.client.get(url, {"q": "budi"})
        self.assertContains(r, "budi_humas")
        self.assertNotContains(r, ">siti<")
        r = self.client.get(url, {"q": "0813 9999"})  # format 08… cocok dengan 62…
        self.assertEqual([x.username for x in r.context["object_list"]], ["budi_humas"])
        self.assertEqual(len(self.client.get(url).context["object_list"]), 3)

    def test_cari_perekrut(self):
        Perekrut.objects.create(periode=self.p, nama="Pak Ahmad", no_wa="6281200001111")
        Perekrut.objects.create(periode=self.p, nama="Bu Rina")
        r = self.client.get(reverse("referensi:list"), {"q": "ahmad"})
        self.assertEqual([x.nama for x in r.context["object_list"]], ["Pak Ahmad"])
        r = self.client.get(reverse("referensi:list"), {"q": "081200001111"})
        self.assertEqual([x.nama for x in r.context["object_list"]], ["Pak Ahmad"])

    def test_cari_acara(self):
        besok = datetime.date.today() + datetime.timedelta(days=3)
        Acara.objects.create(periode=self.p, nama="Lomba Coding", tanggal=besok, lokasi="Lab RPL")
        Acara.objects.create(periode=self.p, nama="Open House", tanggal=besok)
        r = self.client.get(reverse("acara:list"), {"q": "lab rpl"})
        self.assertEqual([x.nama for x in r.context["object_list"]], ["Lomba Coding"])

    def test_halaman_lain_tetap_jalan_dengan_q(self):
        for nama in ("referensi:pengajuan", "insentif:daftar"):
            self.assertEqual(self.client.get(reverse(nama), {"q": "apa saja"}).status_code, 200, nama)
