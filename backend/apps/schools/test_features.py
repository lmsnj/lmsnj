from importlib import import_module

from django.apps import apps as django_apps
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APITestCase

from apps.accounts.models import Role, User
from apps.common.testing import default_school
from apps.school_settings.models import SchoolFeature, SettingChange
from apps.school_settings.registry import FEATURES, get_definition
from apps.school_settings.services import feature_enabled, get_setting

from .models import School


def make_user(username, role):
    user = User.objects.create_user(username, password="Rahasia-123", full_name=username, role=role)
    if role != Role.FOUNDATION:
        user.schools.add(default_school())
    return user


class SchoolFeatureTests(APITestCase):
    """Super Admin memilih fitur saat menambah sekolah dan dari Daftar Sekolah."""

    def setUp(self):
        self.school = default_school()
        self.foundation = make_user("yayasan", Role.FOUNDATION)
        self.url = reverse("school-features", args=[self.school.id])
        self.client.force_authenticate(self.foundation)

    def create(self, **extra):
        return self.client.post(
            reverse("school-list"), {"code": "tunas", "name": "SMK Tunas", "level": "smk", **extra}
        )

    def test_new_school_with_features(self):
        res = self.create(features="monitoring,rapor")
        self.assertEqual(res.status_code, status.HTTP_201_CREATED, res.data)
        school = School.objects.get(code="tunas")
        self.assertTrue(feature_enabled(school, "rapor"))
        self.assertFalse(feature_enabled(school, "kuis_qr"))
        self.assertFalse(feature_enabled(self.school, "rapor"))
        self.assertEqual(SettingChange.objects.filter(school=school, changed_by=self.foundation).count(), 2)

    def test_new_school_without_or_with_wrong_features(self):
        self.assertEqual(self.create(features="lkpd_foto").status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(self.create(features="ngawur").status_code, status.HTTP_400_BAD_REQUEST)
        self.assertFalse(School.objects.filter(code="tunas").exists())
        self.assertEqual(self.create().status_code, status.HTTP_201_CREATED)
        self.assertFalse(SchoolFeature.objects.exists())

    def test_change_features_from_school_list(self):
        res = self.client.put(self.url, {"features": {"rapor": True, "kuis_qr": True}}, format="json")
        self.assertEqual(res.status_code, status.HTTP_200_OK, res.data)
        self.client.put(self.url, {"features": {"kuis_qr": False}}, format="json")
        self.assertTrue(feature_enabled(self.school, "rapor"))
        self.assertFalse(feature_enabled(self.school, "kuis_qr"))
        rows = self.client.get(reverse("school-summary")).data
        row = next(r for r in rows if r["id"] == self.school.id)
        self.assertEqual(row["features"], ["Rapor & Buku Induk"])

    def test_wrong_input_changes_nothing(self):
        for features in ({"rapor": True, "lkpd_foto": True}, {"rapor": True, "x": True}, {"rapor": "ya"}, []):
            res = self.client.put(self.url, {"features": features}, format="json")
            self.assertEqual(res.status_code, status.HTTP_400_BAD_REQUEST, features)
        self.assertFalse(feature_enabled(self.school, "rapor"))

    def test_only_foundation(self):
        self.client.force_authenticate(make_user("admin1", Role.ADMIN))
        for res in (
            self.client.get(self.url),
            self.client.put(self.url, {"features": {"rapor": True}}, format="json"),
            self.client.get(reverse("school-feature-catalog")),
        ):
            self.assertEqual(res.status_code, status.HTTP_403_FORBIDDEN)
        self.client.force_authenticate(self.foundation)
        self.assertEqual(len(self.client.get(reverse("school-feature-catalog")).data), len(FEATURES))


class SoftskillSettingTests(APITestCase):
    def test_existing_rapor_school_keeps_pesantren_aspects(self):
        school = default_school()
        other = School.objects.create(code="tunas", name="SMK Tunas", level="smk")
        SchoolFeature.objects.create(school=school, code="rapor", is_active=True)
        migration = import_module("apps.school_settings.migrations.0004_softskill_pesantren")
        migration.keep_current_aspects(django_apps, None)
        self.assertEqual(get_setting(school, "rapor.softskill")[2]["label"], "Trilogi Santri")
        self.assertNotIn("Santri", str(get_setting(other, "rapor.softskill")))

    def test_aspects_are_checked(self):
        from rest_framework.exceptions import ValidationError

        from apps.school_settings.registry import clean_value

        setting = get_definition("rapor.softskill")
        good = [{"label": f"Aspek {n}", "text": ""} for n in range(4)]
        self.assertEqual(clean_value(setting, good), good)
        for bad in (good[:3], [good[0]] * 4, [{**good[0], "label": " "}, *good[1:]], "x"):
            with self.assertRaises(ValidationError):
                clean_value(setting, bad)
