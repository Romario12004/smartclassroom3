import django.utils.timezone
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('web_apis', '0006_add_talking_sleeping_status'),
    ]

    operations = [
        # Remove old TimeField column
        migrations.RemoveField(
            model_name='studentquestion',
            name='asked_at',
        ),
        # Add new DateTimeField column, using timezone.now as one-time default
        # for existing rows (preserve_default=False removes the default afterward)
        migrations.AddField(
            model_name='studentquestion',
            name='asked_at',
            field=models.DateTimeField(auto_now_add=True, default=django.utils.timezone.now),
            preserve_default=False,
        ),
    ]
