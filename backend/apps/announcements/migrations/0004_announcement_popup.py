import django.db.models.deletion
from django.conf import settings
from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("announcements", "0003_announcement_school_data"),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.AddField(
            model_name="announcement",
            name="level",
            field=models.CharField(
                choices=[("info", "Info"), ("important", "Penting"), ("warning", "Peringatan")],
                default="info",
                max_length=10,
                verbose_name="tingkat",
            ),
        ),
        migrations.AddField(
            model_name="announcement",
            name="popup_until",
            field=models.DateField(blank=True, null=True, verbose_name="pop-up sampai tanggal"),
        ),
        # Pengumuman lama diisi False agar siswa tidak dibanjiri pop-up lama; yang baru bawaannya True.
        migrations.AddField(
            model_name="announcement",
            name="show_popup",
            field=models.BooleanField(default=False, verbose_name="pop-up untuk siswa"),
        ),
        migrations.AlterField(
            model_name="announcement",
            name="show_popup",
            field=models.BooleanField(default=True, verbose_name="pop-up untuk siswa"),
        ),
        migrations.CreateModel(
            name="AnnouncementRead",
            fields=[
                (
                    "id",
                    models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID"),
                ),
                ("read_at", models.DateTimeField(auto_now_add=True, verbose_name="dibaca")),
                (
                    "announcement",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.CASCADE,
                        related_name="reads",
                        to="announcements.announcement",
                        verbose_name="pengumuman",
                    ),
                ),
                (
                    "user",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.CASCADE,
                        related_name="+",
                        to=settings.AUTH_USER_MODEL,
                        verbose_name="pengguna",
                    ),
                ),
            ],
            options={
                "verbose_name": "pengumuman dibaca",
                "verbose_name_plural": "pengumuman dibaca",
                "constraints": [
                    models.UniqueConstraint(
                        fields=("announcement", "user"), name="unique_announcement_read"
                    )
                ],
            },
        ),
    ]
