from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("teaching", "0012_new_fields"),
    ]

    operations = [
        migrations.AddField(
            model_name="homeworksubmission",
            name="review_annotations",
            field=models.JSONField(blank=True, default=list, help_text="老师在线批注标记", verbose_name="批注数据"),
        ),
        migrations.AddField(
            model_name="homeworksubmission",
            name="review_comment",
            field=models.TextField(blank=True, default="", help_text="老师在线批注或评语", verbose_name="批改意见"),
        ),
        migrations.AddField(
            model_name="homeworksubmission",
            name="review_time",
            field=models.DateTimeField(blank=True, help_text="最近一次批改时间", null=True, verbose_name="批改时间"),
        ),
    ]
