from django.db import migrations


TEACHER_MENU_ICON_FIXES = {
    "teaching:teacher:task:list": "list",
    "teaching:teacher:attendance:list": "date",
    "teaching:teacher:homework:list": "edit",
    "teaching:teacher:score:edit": "chart",
    "teaching:teacher:material:list": "documentation",
    "teaching:teacher:adjustment:list": "switch",
    "teaching:teacher:plan:list": "clipboard",
    "teaching:teacher:evaluation:list": "rate",
    "teaching:teacher:notice:list": "message",
}


def fix_teacher_menu_icons(apps, schema_editor):
    SystemMenu = apps.get_model("web", "SystemMenu")

    for perm, icon in TEACHER_MENU_ICON_FIXES.items():
        SystemMenu.objects.filter(
            menuType="C",
            perms=perm,
        ).update(icon=icon)


class Migration(migrations.Migration):

    dependencies = [
        ("teaching", "0026_material_recommendation_support"),
    ]

    operations = [
        migrations.RunPython(fix_teacher_menu_icons, migrations.RunPython.noop),
    ]
