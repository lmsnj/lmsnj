from django.urls import path
from rest_framework.routers import DefaultRouter

from . import recap_views, views

router = DefaultRouter()
router.register("assessments", views.AssessmentViewSet, basename="assessment")
router.register("assessment-questions", views.QuestionViewSet, basename="assessment-question")
router.register("assessment-attempts", views.AttemptViewSet, basename="assessment-attempt")

urlpatterns = router.urls + [
    path("assessment-images/<int:pk>/", views.AssessmentImageView.as_view(), name="assessment-image"),
    path("assessment-videos/<int:pk>/", views.AssessmentVideoView.as_view(), name="assessment-video"),
    path(
        "reports/classrooms/<int:classroom_id>/assessments/",
        recap_views.ClassroomAssessmentRecapView.as_view(),
        name="classroom-assessment-recap",
    ),
    path(
        "reports/classrooms/<int:classroom_id>/assessments/export/",
        recap_views.ClassroomAssessmentRecapView.as_view(export=True),
        name="classroom-assessment-recap-export",
    ),
    path("reports/assessments/", recap_views.AssessmentGroupsView.as_view(), name="assessment-groups"),
    path(
        "reports/assessments/<int:pk>/",
        recap_views.AssessmentGroupRecapView.as_view(),
        name="assessment-group-recap",
    ),
    path(
        "reports/assessments/<int:pk>/export/",
        recap_views.AssessmentGroupRecapView.as_view(export=True),
        name="assessment-group-recap-export",
    ),
]
