from django.urls import path

from . import views

app_name = "rencana"

urlpatterns = [
    path("", views.PapanView.as_view(), name="papan"),
    path("tugas/tambah/", views.TugasCreateView.as_view(), name="tugas_tambah"),
    path("tugas/<int:pk>/ubah/", views.TugasUpdateView.as_view(), name="tugas_ubah"),
    path("tugas/<int:pk>/hapus/", views.TugasDeleteView.as_view(), name="tugas_hapus"),
    path("tugas/<int:pk>/status/", views.TugasStatusView.as_view(), name="tugas_status"),
    path("target/", views.TargetView.as_view(), name="target"),
    path("target/ubah/", views.TargetUbahView.as_view(), name="target_ubah"),
    path("buat-otomatis/", views.WizardLangkah1View.as_view(), name="wizard"),
    path("buat-otomatis/2/", views.WizardLangkah2View.as_view(), name="wizard_2"),
    path("buat-otomatis/3/", views.WizardLangkah3View.as_view(), name="wizard_3"),
]
