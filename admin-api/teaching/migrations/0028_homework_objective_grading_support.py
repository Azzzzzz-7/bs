from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("teaching", "0027_fix_teacher_menu_icons"),
    ]

    operations = [
        migrations.AddField(
            model_name="homework",
            name="objective_questions",
            field=models.JSONField(blank=True, default=list, help_text="客观题配置", verbose_name="客观题配置"),
        ),
        migrations.AddField(
            model_name="homework",
            name="objective_total_score",
            field=models.DecimalField(decimal_places=2, default=0, help_text="客观题总分", max_digits=6, verbose_name="客观题总分"),
        ),
        migrations.AddField(
            model_name="homeworksubmission",
            name="objective_answers",
            field=models.JSONField(blank=True, default=dict, help_text="OCR识别客观题答案", verbose_name="客观题识别答案"),
        ),
        migrations.AddField(
            model_name="homeworksubmission",
            name="objective_grading",
            field=models.JSONField(blank=True, default=dict, help_text="客观题批改结果", verbose_name="客观题批改结果"),
        ),
        migrations.AddField(
            model_name="homeworksubmission",
            name="objective_score",
            field=models.DecimalField(blank=True, decimal_places=2, help_text="客观题自动评分得分", max_digits=6, null=True, verbose_name="客观题得分"),
        ),
        migrations.AddField(
            model_name="homeworksubmission",
            name="ocr_text",
            field=models.TextField(blank=True, default="", help_text="OCR识别文本", verbose_name="OCR识别文本"),
        ),
        migrations.AddField(
            model_name="homeworksubmission",
            name="ocr_time",
            field=models.DateTimeField(blank=True, help_text="OCR批改时间", null=True, verbose_name="OCR批改时间"),
        ),
    ]
