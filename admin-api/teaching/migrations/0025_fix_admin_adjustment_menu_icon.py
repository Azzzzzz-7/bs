from django.db import migrations


def fix_admin_adjustment_menu_icon(apps, schema_editor):
    SystemMenu = apps.get_model("web", "SystemMenu")
    SystemMenu.objects.filter(
        menuType="C",
        perms="teaching:admin:adjustment:list",
    ).update(icon="date")


class Migration(migrations.Migration):

    dependencies = [
        ("teaching", "0024_admin_adjustment_menu_seed"),
    ]

    operations = [
        migrations.RunPython(fix_admin_adjustment_menu_icon, migrations.RunPython.noop),
    ]
