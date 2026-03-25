import uuid

from django.db import migrations


def add_teacher_notice_menu(apps, schema_editor):
    SystemMenu = apps.get_model("web", "SystemMenu")
    SystemRoleMenu = apps.get_model("web", "SystemRoleMenu")

    teacher_role_ids = list(
        SystemRoleMenu.objects.filter(
            menuId__in=SystemMenu.objects.filter(
                perms__startswith="teaching:teacher:"
            ).exclude(
                perms="teaching:teacher:notice:list"
            ).values_list("menuId", flat=True)
        ).values_list("roleId", flat=True).distinct()
    )

    parent_menu = SystemMenu.objects.filter(menuType="M", path="teacher").first()
    created_parent = False

    if not parent_menu:
        task_menu = SystemMenu.objects.filter(perms="teaching:teacher:task:list").first()
        if task_menu and task_menu.parentId:
            parent_menu = SystemMenu.objects.filter(menuId=task_menu.parentId).first()

    if not parent_menu:
        parent_menu = SystemMenu.objects.create(
            menuId=uuid.uuid4().hex,
            menuName="教师中心",
            parentId="0",
            orderNum=20,
            path="teacher",
            component="",
            query="",
            isFrame="1",
            isCache="0",
            visible="0",
            menuType="M",
            status="0",
            perms="",
            icon="peoples",
            createBy="migration",
        )
        created_parent = True

    defaults = {
        "menuId": uuid.uuid4().hex,
        "menuName": "通知公告",
        "parentId": parent_menu.menuId,
        "orderNum": 9,
        "path": "notice",
        "component": "teaching/teacher/notice/index",
        "query": "",
        "isFrame": "1",
        "isCache": "0",
        "visible": "0",
        "menuType": "C",
        "status": "0",
        "icon": "message",
        "createBy": "migration",
    }
    menu, _ = SystemMenu.objects.get_or_create(
        perms="teaching:teacher:notice:list",
        defaults=defaults,
    )

    update_fields = []
    expected_values = {
        "menuName": "通知公告",
        "parentId": parent_menu.menuId,
        "orderNum": 9,
        "path": "notice",
        "component": "teaching/teacher/notice/index",
        "query": "",
        "isFrame": "1",
        "isCache": "0",
        "visible": "0",
        "menuType": "C",
        "status": "0",
        "icon": "message",
    }
    for field, value in expected_values.items():
        if getattr(menu, field) != value:
            setattr(menu, field, value)
            update_fields.append(field)
    if update_fields:
        menu.save(update_fields=update_fields)

    for role_id in teacher_role_ids:
        SystemRoleMenu.objects.get_or_create(roleId=role_id, menuId=menu.menuId)
        if created_parent:
            SystemRoleMenu.objects.get_or_create(roleId=role_id, menuId=parent_menu.menuId)


def remove_teacher_notice_menu(apps, schema_editor):
    SystemMenu = apps.get_model("web", "SystemMenu")
    SystemRoleMenu = apps.get_model("web", "SystemRoleMenu")

    menu_ids = list(
        SystemMenu.objects.filter(perms="teaching:teacher:notice:list").values_list("menuId", flat=True)
    )
    if not menu_ids:
        return

    SystemRoleMenu.objects.filter(menuId__in=menu_ids).delete()
    SystemMenu.objects.filter(menuId__in=menu_ids).delete()


class Migration(migrations.Migration):

    dependencies = [
        ("web", "0006_systemuser_sex"),
        ("teaching", "0015_auto_20260325_1020"),
    ]

    operations = [
        migrations.RunPython(add_teacher_notice_menu, remove_teacher_notice_menu),
    ]
