from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("notes", "0002_folder_note_folder")]

    operations = [
        migrations.AddField(
            model_name="note",
            name="is_favourite",
            field=models.BooleanField(default=False, db_default=False),
        ),
    ]
