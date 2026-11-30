from django.urls import path

from . import views

app_name = "langganan"

urlpatterns = [
    path("", views.LanggananListView.as_view(), name="daftar"),
    path("<int:pk>/perpanjang/", views.PerpanjangView.as_view(), name="perpanjang"),
    path("<int:pk>/<str:aksi>/", views.UbahStatusLanggananView.as_view(), name="ubah_status"),
]
