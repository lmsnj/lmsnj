from django.db import migrations

KEY = "rapor.softskill"
# Aspek yang selama ini tertulis di Form Nilai Guru, sebelum aspeknya bisa diatur per sekolah.
ASPECTS = [
    {"label": "Karakter Moral", "text": "religius, rendah hati, sopan santun, hormat, peduli, toleransi"},
    {
        "label": "Karakter Kerja",
        "text": "rajin, tekun, teliti, inovatif, bersungguh-sungguh, memiliki kualitas kerja atau berjiwa wirausaha",
    },
    {
        "label": "Trilogi Santri",
        "text": "memperhatikan kewajiban fardhu 'ain, mawas diri dengan meninggalkan dosa-dosa besar, "
        "berbudi luhur kepada Allah dan sesama",
    },
    {
        "label": "Panca Kesadaran Santri",
        "text": "kesadaran beragama, berilmu, bermasyarakat, berbangsa dan bernegara, serta berorganisasi",
    },
]


def keep_current_aspects(apps, schema_editor):
    """Sekolah yang sudah memakai Rapor tetap mendapat form yang sama; sekolah lain memakai bawaan umum."""
    SchoolFeature = apps.get_model("school_settings", "SchoolFeature")
    SchoolSetting = apps.get_model("school_settings", "SchoolSetting")
    for feature in SchoolFeature.objects.filter(code="rapor", is_active=True):
        SchoolSetting.objects.get_or_create(
            school_id=feature.school_id, scope="school", scope_id=None, key=KEY, defaults={"value": ASPECTS}
        )


def remove_aspects(apps, schema_editor):
    apps.get_model("school_settings", "SchoolSetting").objects.filter(key=KEY).delete()


class Migration(migrations.Migration):

    dependencies = [
        ("school_settings", "0003_seed_class_modes"),
    ]

    operations = [migrations.RunPython(keep_current_aspects, remove_aspects)]
