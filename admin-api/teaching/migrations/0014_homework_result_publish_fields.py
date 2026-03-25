from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("teaching", "0013_homeworksubmission_review_fields"),
    ]

    operations = [
        migrations.AddField(
            model_name="homework",
            name="result_publish_time",
            field=models.DateTimeField(blank=True, help_text="批改结果发布时间", null=True, verbose_name="结果发布时间"),
        ),
        migrations.AddField(
            model_name="homework",
            name="result_published",
            field=models.BooleanField(default=False, help_text="是否已发布批改结果", verbose_name="结果已发布"),
        ),
    ]
