from django.urls import path

from . import views, views_konten as k

app_name = "promosi"

urlpatterns = [
    path("sumber/", views.SumberListView.as_view(), name="sumber_list"),
    path("sumber/tambah/", views.SumberCreateView.as_view(), name="sumber_tambah"),
    path("sumber/<int:pk>/", views.SumberDetailView.as_view(), name="sumber_detail"),
    path("sumber/<int:pk>/ubah/", views.SumberUpdateView.as_view(), name="sumber_ubah"),
    path("sumber/<int:pk>/hapus/", views.SumberDeleteView.as_view(), name="sumber_hapus"),
    path("sumber/<int:pk>/qr.png", views.SumberQRView.as_view(), name="sumber_qr"),
    path("sumber/<int:pk>/cetak/", views.SumberCetakView.as_view(), name="sumber_cetak"),
    path("sekolah-asal/", views.SekolahAsalListView.as_view(), name="sekolahasal_list"),
    path("sekolah-asal/tambah/", views.SekolahAsalCreateView.as_view(), name="sekolahasal_tambah"),
    path("sekolah-asal/<int:pk>/ubah/", views.SekolahAsalUpdateView.as_view(), name="sekolahasal_ubah"),
    path("sekolah-asal/<int:pk>/hapus/", views.SekolahAsalDeleteView.as_view(), name="sekolahasal_hapus"),
    # Konten halaman promosi publik
    path("konten/", k.KontenUtamaView.as_view(), name="konten_utama"),
    path("konten/profil/", k.ProfilSekolahView.as_view(), name="konten_profil"),
    path("konten/galeri/", k.GaleriView.as_view(), name="konten_galeri"),
    path("konten/galeri/<int:pk>/ubah/", k.FotoGaleriUpdateView.as_view(), name="konten_galeri_ubah"),
    path("konten/galeri/<int:pk>/hapus/", k.FotoGaleriDeleteView.as_view(), name="konten_galeri_hapus"),
    path("konten/testimoni/", k.TestimoniList.as_view(), name="konten_testimoni"),
    path("konten/testimoni/tambah/", k.TestimoniCreate.as_view(), name="konten_testimoni_tambah"),
    path("konten/testimoni/<int:pk>/ubah/", k.TestimoniUpdate.as_view(), name="konten_testimoni_ubah"),
    path("konten/testimoni/<int:pk>/hapus/", k.TestimoniDelete.as_view(), name="konten_testimoni_hapus"),
    path("konten/faq/", k.FAQList.as_view(), name="konten_faq"),
    path("konten/faq/tambah/", k.FAQCreate.as_view(), name="konten_faq_tambah"),
    path("konten/faq/<int:pk>/ubah/", k.FAQUpdate.as_view(), name="konten_faq_ubah"),
    path("konten/faq/<int:pk>/hapus/", k.FAQDelete.as_view(), name="konten_faq_hapus"),
]
