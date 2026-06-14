from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):

    dependencies = [
        ('accounts', '0013_quizquestion_quizlock'),
    ]

    operations = [
        migrations.AlterField(
            model_name='quizscore',
            name='subject',
            field=models.ForeignKey(
                blank=True,
                null=True,
                on_delete=django.db.models.deletion.CASCADE,
                related_name='quiz_scores',
                to='accounts.subject',
            ),
        ),
    ]
