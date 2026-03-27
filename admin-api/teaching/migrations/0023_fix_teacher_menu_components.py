from django.db import migrations


MENU_COMPONENT_FIXES = {
    "teaching:teacher:adjustment:list": {
        "path": "adjustment",
        "component": "teaching/teacher/adjustment/index",
    },
    "teaching:teacher:plan:list": {
        "path": "plan",
        "component": "teaching/teacher/plan/index",
    },
    "teaching:teacher:evaluation:list": {
        "path": "evaluation",
        "component": "teaching/teacher/evaluation/index",
    },
}


def fix_teacher_menu_components(apps, schema_editor):
    SystemMenu = apps.get_model("web", "SystemMenu")

    for perm, menu_config in MENU_COMPONENT_FIXES.items():
        SystemMenu.objects.filter(menuType="C", perms=perm).update(
            path=menu_config["path"],
            component=menu_config["component"],
        )


class Migration(migrations.Migration):
    dependencies = [
        ("teaching", "0022_notice_publish_manage_menu_and_audience"),
    ]

    operations = [
        migrations.RunPython(fix_teacher_menu_components, migrations.RunPython.noop),
    ]
