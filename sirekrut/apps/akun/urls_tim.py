from django.urls import path

from . import views_tim as v

app_name = "tim"

urlpatterns = [
    path("", v.TimListView.as_view(), name="list"),
    path("tambah/", v.TambahAnggotaView.as_view(), name="tambah"),
    path("aksi/", v.TimAksiView.as_view(), name="aksi"),
    path("<int:pk>/ubah/", v.UbahAnggotaView.as_view(), name="ubah"),
    path("<int:pk>/sandi/", v.SandiAnggotaView.as_view(), name="sandi"),
]
