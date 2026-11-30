from django.urls import path

from . import views

app_name = "calon"

urlpatterns = [
    path("", views.CalonListView.as_view(), name="list"),
    path("pipeline/", views.CalonPipelineView.as_view(), name="pipeline"),
    path("tambah/", views.CalonCreateView.as_view(), name="tambah"),
    path("import/", views.ImportView.as_view(), name="import"),
    path("import/template.xlsx", views.TemplateImportView.as_view(), name="import_template"),
    path("export.xlsx", views.ExportView.as_view(), name="export"),
    path("<int:pk>/", views.CalonDetailView.as_view(), name="detail"),
    path("<int:pk>/ubah/", views.CalonUpdateView.as_view(), name="ubah"),
    path("<int:pk>/hapus/", views.CalonDeleteView.as_view(), name="hapus"),
    path("<int:pk>/status/", views.CalonStatusView.as_view(), name="status"),
    path("<int:pk>/follow-up/", views.FollowUpCreateView.as_view(), name="followup"),
]
