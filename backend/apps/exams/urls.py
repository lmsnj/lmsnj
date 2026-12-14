from rest_framework.routers import DefaultRouter

from . import views

router = DefaultRouter()
router.register("exam-events", views.ExamEventViewSet, basename="exam-event")
router.register("exam-committee", views.ExamCommitteeViewSet, basename="exam-committee")
router.register("exam-requirements", views.ExamRequirementViewSet, basename="exam-requirement")

urlpatterns = router.urls
