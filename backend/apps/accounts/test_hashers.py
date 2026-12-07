"""Hash password ringan: hash lama (1,5 juta putaran / impor 100.000) tetap bisa login lalu disimpan ulang."""

from django.contrib.auth.hashers import PBKDF2PasswordHasher, identify_hasher
from django.test import TestCase

from apps.accounts.models import Role, User

from .hashers import SchoolPBKDF2PasswordHasher


def iterations(user):
    return identify_hasher(user.password).decode(user.password)["iterations"]


class PasswordHasherTests(TestCase):
    def test_new_password_uses_light_hash(self):
        user = User.objects.create_user(username="ani", password="rahasia-123", role=Role.STUDENT)
        self.assertEqual(iterations(user), SchoolPBKDF2PasswordHasher.iterations)

    def test_old_hashes_still_work_and_are_rehashed(self):
        for old in (1_500_000, 100_000):
            hasher = PBKDF2PasswordHasher()
            user = User.objects.create(
                username=f"lama{old}",
                role=Role.STUDENT,
                password=hasher.encode("rahasia-123", hasher.salt(), iterations=old),
            )
            self.assertTrue(self.client.login(username=user.username, password="rahasia-123"))
            user.refresh_from_db()
            self.assertEqual(iterations(user), SchoolPBKDF2PasswordHasher.iterations)
            self.assertFalse(user.check_password("salah"))
