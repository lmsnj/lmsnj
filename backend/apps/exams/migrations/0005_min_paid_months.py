"""Syarat pembayaran kartu ujian disimpan dalam bulan (1 triwulan = 3 bulan), lihat payments 0002."""

import django.core.validators
from django.db import migrations, models
from django.db.models import F


def to_months(apps, schema_editor):
    apps.get_model("exams", "ExamEvent").objects.update(min_paid_months=F("min_paid_months") * 3)


def to_quarters(apps, schema_editor):
    apps.get_model("exams", "ExamEvent").objects.update(min_paid_months=F("min_paid_months") / 3)


class Migration(migrations.Migration):

    dependencies = [("exams", "0004_exam_committee")]

    operations = [
        migrations.RenameField("examevent", "min_paid_quarter", "min_paid_months"),
        migrations.AlterField(
            "examevent",
            "min_paid_months",
            models.PositiveSmallIntegerField(
                blank=True,
                null=True,
                validators=[django.core.validators.MaxValueValidator(12)],
                verbose_name="min. lunas sampai bulan ke-",
            ),
        ),
        migrations.RunPython(to_months, to_quarters),
    ]
