from django.urls import path
from rest_framework.routers import SimpleRouter

from . import (
    conversion_views,
    document_views,
    grade_views,
    graduation_views,
    homeroom_views,
    my_report_views,
    pkl_views,
    progress_views,
    promotion_views,
    signature_views,
    status_views,
    student_views,
    sync_views,
    views,
)

router = SimpleRouter()
router.register("rapor/students", student_views.StudentViewSet, basename="rpt-student")
router.register("rapor/signatories", views.SignatoryViewSet, basename="rpt-signatory")
router.register("rapor/terms", views.AcademicTermViewSet, basename="rpt-term")
router.register("rapor/programs", views.ProgramViewSet, basename="rpt-program")
router.register("rapor/class-groups", views.ClassGroupViewSet, basename="rpt-class-group")
router.register("rapor/subject-groups", views.SubjectGroupViewSet, basename="rpt-subject-group")
router.register("rapor/curricula", views.CurriculumViewSet, basename="rpt-curriculum")
router.register("rapor/predicates", views.PredicateViewSet, basename="rpt-predicate")
router.register("rapor/extracurriculars", views.ExtracurricularViewSet, basename="rpt-extracurricular")
router.register("rapor/descriptions", views.DescriptionBankViewSet, basename="rpt-description")

urlpatterns = [
    path("rapor/my-reports/", my_report_views.MyReportsView.as_view(), name="rpt-my-reports"),
    path("rapor/my-reports/print/", my_report_views.MyReportPrintView.as_view(), name="rpt-my-report-print"),
    path("rapor/my-reports/trend/", my_report_views.MyTrendView.as_view(), name="rpt-my-trend"),
    path("rapor/documents/", document_views.DocumentListView.as_view(), name="rpt-documents"),
    path(
        "rapor/documents/<int:pk>/revoke/",
        document_views.DocumentRevokeView.as_view(),
        name="rpt-document-revoke",
    ),
    path("rapor/verify/<str:code>/", document_views.VerifyView.as_view(), name="rpt-verify"),
    path("rapor/access/", views.AccessView.as_view(), name="rpt-access"),
    path(
        "rapor/conversion-rules/", conversion_views.ConversionRulesView.as_view(), name="rpt-conversion-rules"
    ),
    path(
        "rapor/conversion-rules/delete/",
        conversion_views.ConversionRuleDeleteView.as_view(),
        name="rpt-conversion-rules-delete",
    ),
    path(
        "rapor/conversion-rules/preview/",
        conversion_views.ConversionPreviewView.as_view(),
        name="rpt-conversion-rules-preview",
    ),
    path(
        "rapor/conversion-rules/recompute/",
        conversion_views.ConversionRecomputeView.as_view(),
        name="rpt-conversion-rules-recompute",
    ),
    path("rapor/official-grades/", conversion_views.OfficialGradeView.as_view(), name="rpt-official-grades"),
    path("rapor/grades/", grade_views.GradeSheetView.as_view(), name="rpt-grades"),
    path("rapor/grades/pull/", grade_views.GradePullView.as_view(), name="rpt-grades-pull"),
    path("rapor/grade-form/", grade_views.GradeFormView.as_view(), name="rpt-grade-form"),
    path(
        "rapor/grade-form/download/",
        grade_views.GradeFormDownloadView.as_view(),
        name="rpt-grade-form-download",
    ),
    path("rapor/grade-form/import/", grade_views.GradeFormImportView.as_view(), name="rpt-grade-form-import"),
    path("rapor/grades/class-groups/", grade_views.GradeClassGroupsView.as_view(), name="rpt-grades-groups"),
    path("rapor/grades/template/", grade_views.GradeTemplateView.as_view(), name="rpt-grades-template"),
    path("rapor/grades/import/", grade_views.GradeImportView.as_view(), name="rpt-grades-import"),
    path("rapor/leger/", grade_views.LegerView.as_view(), name="rpt-leger"),
    path("rapor/leger/export/", grade_views.LegerExportView.as_view(), name="rpt-leger-export"),
    path("rapor/analysis/", grade_views.AnalysisView.as_view(), name="rpt-analysis"),
    path("rapor/analysis/export/", grade_views.AnalysisExportView.as_view(), name="rpt-analysis-export"),
    path("rapor/remedial/", grade_views.RemedialView.as_view(), name="rpt-remedial"),
    path("rapor/homeroom/", homeroom_views.HomeroomSheetView.as_view(), name="rpt-homeroom"),
    path(
        "rapor/homeroom/attendance/",
        homeroom_views.HomeroomAttendanceView.as_view(),
        name="rpt-homeroom-attendance",
    ),
    path("rapor/pkl/", pkl_views.PklSheetView.as_view(), name="rpt-pkl"),
    path("rapor/pkl/class-groups/", pkl_views.PklClassGroupsView.as_view(), name="rpt-pkl-groups"),
    path("rapor/pkl/copy/", pkl_views.PklCopyView.as_view(), name="rpt-pkl-copy"),
    path("rapor/pkl/export/", pkl_views.PklExportView.as_view(), name="rpt-pkl-export"),
    path("rapor/pkl/import/", pkl_views.PklImportView.as_view(), name="rpt-pkl-import"),
    path("rapor/pkl/print/", pkl_views.PklPrintView.as_view(), name="rpt-pkl-print"),
    path("rapor/pkl-objectives/", pkl_views.PklObjectivesView.as_view(), name="rpt-pkl-objectives"),
    path("rapor/graduation/", graduation_views.GraduationSheetView.as_view(), name="rpt-graduation"),
    path(
        "rapor/graduation/class-groups/",
        graduation_views.GraduationClassGroupsView.as_view(),
        name="rpt-graduation-groups",
    ),
    path(
        "rapor/graduation/numbers/",
        graduation_views.GraduationNumbersView.as_view(),
        name="rpt-graduation-numbers",
    ),
    path(
        "rapor/graduation/export/",
        graduation_views.GraduationExportView.as_view(),
        name="rpt-graduation-export",
    ),
    path(
        "rapor/graduation/import/",
        graduation_views.GraduationImportView.as_view(),
        name="rpt-graduation-import",
    ),
    path(
        "rapor/graduation/print/", graduation_views.GraduationPrintView.as_view(), name="rpt-graduation-print"
    ),
    path(
        "rapor/buku-induk/print/", graduation_views.BukuIndukPrintView.as_view(), name="rpt-buku-induk-print"
    ),
    path(
        "rapor/graduation/alumni/",
        graduation_views.GraduationAlumniView.as_view(),
        name="rpt-graduation-alumni",
    ),
    path("rapor/promotion/", promotion_views.PromotionSheetView.as_view(), name="rpt-promotion"),
    path(
        "rapor/promotion/suggest/",
        promotion_views.PromotionSuggestView.as_view(),
        name="rpt-promotion-suggest",
    ),
    path(
        "rapor/promotion/process/",
        promotion_views.PromotionProcessView.as_view(),
        name="rpt-promotion-process",
    ),
    path(
        "rapor/promotion/hold-back/",
        promotion_views.PromotionHoldBackView.as_view(),
        name="rpt-promotion-hold-back",
    ),
    path("rapor/report-status/", status_views.ReportStatusView.as_view(), name="rpt-report-status"),
    path(
        "rapor/report-status/all/", status_views.ReportStatusListView.as_view(), name="rpt-report-status-all"
    ),
    path(
        "rapor/signature-images/", signature_views.SignatureImagesView.as_view(), name="rpt-signature-images"
    ),
    path(
        "rapor/signature-images/<int:pk>/",
        signature_views.SignatureImageDetailView.as_view(),
        name="rpt-signature-image",
    ),
    path(
        "rapor/signature-images/<int:pk>/image/",
        signature_views.SignatureImageFileView.as_view(),
        name="rpt-signature-image-file",
    ),
    path("rapor/progress/", progress_views.ProgressView.as_view(), name="rpt-progress"),
    path("rapor/collection/", progress_views.CollectionView.as_view(), name="rpt-collection"),
    path(
        "rapor/collection/remind/",
        progress_views.CollectionRemindView.as_view(),
        name="rpt-collection-remind",
    ),
    path(
        "rapor/homeroom-progress/",
        progress_views.HomeroomProgressView.as_view(),
        name="rpt-homeroom-progress",
    ),
    path(
        "rapor/homeroom-progress/remind/",
        progress_views.HomeroomProgressRemindView.as_view(),
        name="rpt-homeroom-progress-remind",
    ),
    path("rapor/progress/remind/", progress_views.ProgressRemindView.as_view(), name="rpt-progress-remind"),
    path("rapor/report-print/", status_views.ReportPrintView.as_view(), name="rpt-report-print"),
    path("rapor/print-template/", status_views.PrintTemplateView.as_view(), name="rpt-print-template"),
    path("rapor/lms-sync/", sync_views.LmsSyncView.as_view(), name="rpt-lms-sync"),
    path("rapor/history-import/", sync_views.HistoryImportView.as_view(), name="rpt-history-import"),
    path("rapor/options/", views.OptionsView.as_view(), name="rpt-options"),
    path("rapor/profile/", views.SchoolProfileView.as_view(), name="rpt-profile"),
    path("rapor/profile/logo/", views.SchoolProfileLogoView.as_view(), name="rpt-profile-logo"),
    *router.urls,
]
