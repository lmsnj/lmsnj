from django.urls import path

from . import views

app_name = "sekolah"

urlpatterns = [
    # Super Admin
    path("sekolah/", views.SekolahListView.as_view(), name="sekolah_list"),
    path("sekolah/tambah/", views.SekolahCreateView.as_view(), name="sekolah_tambah"),
    path("sekolah/pilih/", views.PilihSekolahView.as_view(), name="sekolah_pilih"),
    path("sekolah/<int:pk>/ubah/", views.SekolahUpdateView.as_view(), name="sekolah_ubah"),
    path("sekolah/<int:pk>/hapus/", views.SekolahDeleteView.as_view(), name="sekolah_hapus"),
    # Periode
    path("periode/", views.PeriodeListView.as_view(), name="periode_list"),
    path("periode/tambah/", views.PeriodeCreateView.as_view(), name="periode_tambah"),
    path("periode/<int:pk>/", views.PeriodeDetailView.as_view(), name="periode_detail"),
    path("periode/<int:pk>/ubah/", views.PeriodeUpdateView.as_view(), name="periode_ubah"),
    path("periode/<int:pk>/hapus/", views.PeriodeDeleteView.as_view(), name="periode_hapus"),
    path("periode/<int:pk>/aktifkan/", views.AktifkanPeriodeView.as_view(), name="periode_aktifkan"),
    path("periode/<int:pk>/kuota/", views.KuotaUpdateView.as_view(), name="kuota_ubah"),
    path("periode/<int:periode_pk>/gelombang/tambah/", views.GelombangCreateView.as_view(), name="gelombang_tambah"),
    # Gelombang
    path("gelombang/<int:pk>/ubah/", views.GelombangUpdateView.as_view(), name="gelombang_ubah"),
    path("gelombang/<int:pk>/hapus/", views.GelombangDeleteView.as_view(), name="gelombang_hapus"),
    # Jurusan
    path("jurusan/", views.JurusanListView.as_view(), name="jurusan_list"),
    path("jurusan/tambah/", views.JurusanCreateView.as_view(), name="jurusan_tambah"),
    path("jurusan/<int:pk>/ubah/", views.JurusanUpdateView.as_view(), name="jurusan_ubah"),
    path("jurusan/<int:pk>/hapus/", views.JurusanDeleteView.as_view(), name="jurusan_hapus"),
]
