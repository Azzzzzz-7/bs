from django.db import migrations


def _collect_descendant_ids(SystemMenu, root_ids):
    collected = set(root_ids)
    frontier = list(root_ids)
    while frontier:
        child_ids = list(
            SystemMenu.objects.filter(parentId__in=frontier).values_list("menuId", flat=True)
        )
        child_ids = [item for item in child_ids if item not in collected]
        if not child_ids:
            break
        collected.update(child_ids)
        frontier = child_ids
    return collected


def remove_system_menu_tree(apps, schema_editor):
    SystemMenu = apps.get_model("web", "SystemMenu")
    SystemRoleMenu = apps.get_model("web", "SystemRoleMenu")

    root_ids = list(
        SystemMenu.objects.filter(path="system", menuType="M").values_list("menuId", flat=True)
    )
    if not root_ids:
        return

    all_menu_ids = _collect_descendant_ids(SystemMenu, root_ids)
    SystemRoleMenu.objects.filter(menuId__in=all_menu_ids).delete()
    SystemMenu.objects.filter(menuId__in=all_menu_ids).delete()


class Migration(migrations.Migration):

    dependencies = [
        ("web", "0007_systemuser_major"),
    ]

    operations = [
        migrations.RunPython(remove_system_menu_tree, migrations.RunPython.noop),
    ]
