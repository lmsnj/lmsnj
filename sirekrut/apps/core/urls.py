from django.urls import path

from apps.dashboard.views import DashboardView

app_name = "core"

urlpatterns = [
    path("", DashboardView.as_view(), name="beranda"),
]
