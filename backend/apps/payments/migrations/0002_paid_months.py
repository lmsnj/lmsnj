"""Pelunasan disimpan dalam bulan agar periode tagihan bisa bulanan, triwulan, dst. (1 triwulan = 3 bulan)."""

import django.core.validators
from django.db import migrations, models
from django.db.models import F


def to_months(apps, schema_editor):
    apps.get_model("payments", "PaymentStatus").objects.update(paid_months=F("paid_months") * 3)


def to_quarters(apps, schema_editor):
    # Pembulatan ke bawah: triwulan yang baru terbayar sebagian belum lunas.
    apps.get_model("payments", "PaymentStatus").objects.update(paid_months=F("paid_months") / 3)


class Migration(migrations.Migration):

    dependencies = [("payments", "0001_initial")]

    operations = [
        migrations.RenameField("paymentstatus", "paid_quarter", "paid_months"),
        migrations.AlterField(
            "paymentstatus",
            "paid_months",
            models.PositiveSmallIntegerField(
                default=0,
                validators=[django.core.validators.MaxValueValidator(12)],
                verbose_name="lunas sampai bulan ke-",
            ),
        ),
        migrations.RunPython(to_months, to_quarters),
    ]
