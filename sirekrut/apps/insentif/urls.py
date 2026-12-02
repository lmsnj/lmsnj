from django.urls import path

from . import views as v
from . import views_portal as portal

app_name = "insentif"

urlpatterns = [
    path("", v.KlaimListView.as_view(), name="daftar"),
    path("pengaturan/", v.PengaturanView.as_view(), name="pengaturan"),
    path("rekap/", v.RekapView.as_view(), name="rekap"),
    path("kewajiban/", v.KewajibanView.as_view(), name="kewajiban"),
    path("kewajiban/saya/", v.KewajibanSayaView.as_view(), name="kewajiban_saya"),
    path("bawaan/", portal.BawaanView.as_view(), name="bawaan"),
    path("bawaan/tambah/", portal.BawaanTambahView.as_view(), name="bawaan_tambah"),
    path("bawaan/<int:pk>/hapus/", portal.BawaanHapusView.as_view(), name="bawaan_hapus"),
    path("rekap/ekspor.xlsx", v.EksporView.as_view(), name="ekspor"),
    path("perekrut/<int:pk>/cairkan/", v.PencairanView.as_view(), name="cairkan"),
    path("pencairan/<int:pk>/bukti/", v.PencairanFileView.as_view(), name="pencairan_file"),
    path("klaim/<int:pk>/", v.KlaimDetailView.as_view(), name="detail"),
    path("klaim/<int:pk>/aksi/", v.KlaimAksiView.as_view(), name="aksi"),
    path("klaim/<int:pk>/bukti/", v.BuktiUnggahView.as_view(), name="unggah_bukti"),
    path("bukti/<int:pk>/", v.BuktiFileView.as_view(), name="bukti_file"),
]
