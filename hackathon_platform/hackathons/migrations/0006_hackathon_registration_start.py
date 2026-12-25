from datetime import timedelta

from django.db import migrations, models


def populate_registration_start(apps, schema_editor):
    Hackathon = apps.get_model("hackathons", "Hackathon")
    for hackathon in Hackathon.objects.all().iterator():
        hackathon.registration_start = (
            hackathon.registration_deadline - timedelta(days=1)
        )
        hackathon.save(update_fields=["registration_start"])


class Migration(migrations.Migration):
    dependencies = [
        ("hackathons", "0005_team_place"),
    ]

    operations = [
        migrations.AddField(
            model_name="hackathon",
            name="registration_start",
            field=models.DateTimeField(null=True),
        ),
        migrations.RunPython(
            populate_registration_start,
            migrations.RunPython.noop,
        ),
        migrations.AlterField(
            model_name="hackathon",
            name="registration_start",
            field=models.DateTimeField(),
        ),
    ]
