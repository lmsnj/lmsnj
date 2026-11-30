from django.urls import path
from rest_framework.routers import SimpleRouter

from . import letter_views, views

router = SimpleRouter()
router.register("monitoring/leaders", views.LeadershipAccessViewSet, basename="monitoring-leader")
router.register("monitoring/letters", letter_views.WarningLetterViewSet, basename="monitoring-letter")

urlpatterns = [
    path("monitoring/access/", views.AccessView.as_view(), name="monitoring-access"),
    path("monitoring/log/", views.ActivityLogView.as_view(), name="monitoring-log"),
    path("monitoring/options/", views.OptionsView.as_view(), name="monitoring-options"),
    path("monitoring/summary/", views.SummaryView.as_view(), name="monitoring-summary"),
    path("monitoring/teachers/", views.TeacherListView.as_view(), name="monitoring-teachers"),
    path("monitoring/teachers/<int:pk>/", views.TeacherDetailView.as_view(), name="monitoring-teacher"),
    path("monitoring/classrooms/<int:pk>/", views.ClassroomReportView.as_view(), name="monitoring-classroom"),
    path("monitoring/students/<int:pk>/", views.StudentReportView.as_view(), name="monitoring-student"),
    path("monitoring/alerts/", views.AlertsView.as_view(), name="monitoring-alerts"),
    path("monitoring/export/", views.ExportView.as_view(), name="monitoring-export"),
    path("monitoring/letterhead/", letter_views.LetterheadView.as_view(), name="monitoring-letterhead"),
    path("monitoring/contacts/<int:pk>/", letter_views.ContactView.as_view(), name="monitoring-contact"),
    *router.urls,
]
