import uuid

from django.db import migrations


TASK_MENU_DEF = {
    "menuName": "教学任务",
    "path": "task",
    "component": "teaching/admin/task/index",
    "icon": "list",
    "perms": "teaching:admin:task:list",
}

TASK_BUTTONS = [
    ("任务新增", "teaching:admin:task:add"),
    ("任务修改", "teaching:admin:task:edit"),
    ("任务删除", "teaching:admin:task:remove"),
]


def ensure_admin_parent_menu(SystemMenu):
    parent = SystemMenu.objects.filter(menuType="M", path="admin").first()
    if parent:
        return parent

    existing = SystemMenu.objects.filter(perms__startswith="teaching:admin:").exclude(parentId="0").first()
    if existing:
        candidate = SystemMenu.objects.filter(menuId=existing.parentId).first()
        if candidate:
            return candidate

    return SystemMenu.objects.create(
        menuId=uuid.uuid4().hex,
        menuName="教务管理",
        parentId="0",
        orderNum=21,
        path="admin",
        component="",
        query="",
        isFrame="1",
        isCache="0",
        visible="0",
        menuType="M",
        status="0",
        perms="",
        icon="education",
        createBy="migration",
    )


def next_child_order(SystemMenu, parent_menu_id):
    last_child = SystemMenu.objects.filter(parentId=parent_menu_id).order_by("-orderNum").first()
    if not last_child:
        return 1
    return int(last_child.orderNum or 0) + 1


def ensure_menu(SystemMenu, parent_menu, definition, order_num, menu_type="C"):
    defaults = {
        "menuId": uuid.uuid4().hex,
        "menuName": definition["menuName"],
        "parentId": parent_menu.menuId,
        "orderNum": order_num,
        "path": definition.get("path", ""),
        "component": definition.get("component", ""),
        "query": "",
        "isFrame": "1",
        "isCache": "0",
        "visible": "0",
        "menuType": menu_type,
        "status": "0",
        "perms": definition.get("perms", ""),
        "icon": definition.get("icon", ""),
        "createBy": "migration",
    }
    menu, created = SystemMenu.objects.get_or_create(
        perms=definition.get("perms", ""),
        defaults=defaults,
    )

    expected = {
        "menuName": definition["menuName"],
        "parentId": parent_menu.menuId,
        "path": definition.get("path", ""),
        "component": definition.get("component", ""),
        "query": "",
        "isFrame": "1",
        "isCache": "0",
        "visible": "0",
        "menuType": menu_type,
        "status": "0",
        "icon": definition.get("icon", ""),
    }
    if created:
        expected["orderNum"] = order_num

    changed_fields = []
    for field, value in expected.items():
        if getattr(menu, field) != value:
            setattr(menu, field, value)
            changed_fields.append(field)
    if changed_fields:
        menu.save(update_fields=changed_fields)
    return menu


def collect_role_ids(SystemMenu, SystemRoleMenu):
    menu_ids = list(
        SystemMenu.objects.filter(
            perms__in=[
                "teaching:admin:teacher:list",
                "teaching:admin:student:list",
                "teaching:admin:course:list",
            ]
        ).values_list("menuId", flat=True)
    )
    if not menu_ids:
        return set()
    return set(SystemRoleMenu.objects.filter(menuId__in=menu_ids).values_list("roleId", flat=True))


def bind_role_menus(SystemRoleMenu, role_ids, menu_ids):
    for role_id in role_ids:
        for menu_id in menu_ids:
            SystemRoleMenu.objects.get_or_create(roleId=role_id, menuId=menu_id)


def seed_admin_task_menu(apps, schema_editor):
    SystemMenu = apps.get_model("web", "SystemMenu")
    SystemRoleMenu = apps.get_model("web", "SystemRoleMenu")

    parent = ensure_admin_parent_menu(SystemMenu)
    role_ids = collect_role_ids(SystemMenu, SystemRoleMenu)

    task_menu = ensure_menu(
        SystemMenu,
        parent,
        TASK_MENU_DEF,
        order_num=next_child_order(SystemMenu, parent.menuId),
        menu_type="C",
    )

    button_ids = []
    for index, (name, perm) in enumerate(TASK_BUTTONS, start=1):
        button_menu = ensure_menu(
            SystemMenu,
            task_menu,
            {
                "menuName": name,
                "path": "",
                "component": "",
                "icon": "",
                "perms": perm,
            },
            order_num=index,
            menu_type="F",
        )
        button_ids.append(button_menu.menuId)

    if role_ids:
        bind_role_menus(
            SystemRoleMenu,
            role_ids,
            [parent.menuId, task_menu.menuId] + button_ids,
        )


class Migration(migrations.Migration):

    dependencies = [
        ("web", "0008_remove_system_menu"),
        ("teaching", "0020_task_assignment_enhancements"),
    ]

    operations = [
        migrations.RunPython(seed_admin_task_menu, migrations.RunPython.noop),
    ]
