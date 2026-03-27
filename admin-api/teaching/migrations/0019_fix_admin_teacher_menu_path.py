from django.db import migrations


def fix_admin_teacher_menu_path(apps, schema_editor):
    SystemMenu = apps.get_model("web", "SystemMenu")
    SystemMenu.objects.filter(
        perms="teaching:admin:teacher:list",
        menuType="C",
    ).update(path="teacher-manage")


class Migration(migrations.Migration):

    dependencies = [
        ("teaching", "0018_course_category_system"),
    ]

    operations = [
        migrations.RunPython(fix_admin_teacher_menu_path, migrations.RunPython.noop),
    ]
