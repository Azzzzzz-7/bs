from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("teaching", "0025_fix_admin_adjustment_menu_icon"),
    ]

    operations = [
        migrations.AddField(
            model_name="teachingmaterial",
            name="is_external_link",
            field=models.BooleanField(default=False, help_text="是否为外部资源链接", verbose_name="外部链接"),
        ),
        migrations.AddField(
            model_name="teachingmaterial",
            name="is_recommended_share",
            field=models.BooleanField(default=False, help_text="是否来自教师推荐分享", verbose_name="推荐分享"),
        ),
        migrations.AddField(
            model_name="teachingmaterial",
            name="knowledge_points",
            field=models.CharField(
                blank=True,
                default="",
                help_text="知识点标签(逗号分隔)",
                max_length=255,
                verbose_name="知识点标签",
            ),
        ),
    ]
