import django.core.validators
import django.db.models.deletion
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('web_apis', '0007_alter_studentquestion_asked_at'),
    ]

    operations = [
        migrations.CreateModel(
            name='DoctorPerformanceRecord',
            fields=[
                ('id', models.AutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('motion_score', models.FloatField(
                    help_text='Body language motion score 0-100',
                    validators=[
                        django.core.validators.MinValueValidator(0),
                        django.core.validators.MaxValueValidator(100),
                    ],
                )),
                ('vocal_energy', models.FloatField(
                    help_text='Vocal/audio energy score 0-100',
                    validators=[
                        django.core.validators.MinValueValidator(0),
                        django.core.validators.MaxValueValidator(100),
                    ],
                )),
                ('charisma_score', models.FloatField(
                    help_text='Combined charisma score 0-100',
                    validators=[
                        django.core.validators.MinValueValidator(0),
                        django.core.validators.MaxValueValidator(100),
                    ],
                )),
                ('status', models.CharField(
                    choices=[
                        ('highly_active', 'Highly Active'),
                        ('good_presence', 'Good Presence'),
                        ('low_energy', 'Low Energy'),
                    ],
                    default='low_energy',
                    max_length=20,
                )),
                ('recorded_at', models.DateTimeField(auto_now_add=True, db_index=True)),
                ('lecture', models.ForeignKey(
                    blank=True,
                    null=True,
                    on_delete=django.db.models.deletion.SET_NULL,
                    related_name='doctor_performance_records',
                    to='web_apis.lecture',
                )),
            ],
            options={
                'ordering': ['-recorded_at'],
            },
        ),
    ]
