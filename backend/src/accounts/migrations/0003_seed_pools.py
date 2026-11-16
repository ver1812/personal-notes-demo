from django.db import migrations


def seed(apps, schema_editor):
    pool = apps.get_model("accounts", "AdmissionPool")
    for name in ("registered", "guest"):
        pool.objects.get_or_create(name=name)


class Migration(migrations.Migration):
    dependencies = [("accounts", "0002_admissionpool_throttlecache")]
    operations = [migrations.RunPython(seed, migrations.RunPython.noop)]
