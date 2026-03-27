import uuid

from django.db import migrations


TEACHER_MENU = {
    "menuName": "教师管理",
    "path": "teacher",
    "component": "teaching/admin/teacher/index",
    "icon": "user",
    "perms": "teaching:admin:teacher:list",
    "buttons": [
        ("教师新增", "teaching:admin:teacher:add"),
        ("教师修改", "teaching:admin:teacher:edit"),
        ("教师删除", "teaching:admin:teacher:remove"),
        ("教师导入", "teaching:admin:teacher:import"),
        ("教师导出", "teaching:admin:teacher:export"),
        ("教师重置密码", "teaching:admin:teacher:resetPwd"),
    ],
}

STUDENT_MENU = {
    "menuName": "学生管理",
    "path": "student",
    "component": "teaching/admin/student/index",
    "icon": "peoples",
    "perms": "teaching:admin:student:list",
    "buttons": [
        ("学生新增", "teaching:admin:student:add"),
        ("学生修改", "teaching:admin:student:edit"),
        ("学生删除", "teaching:admin:student:remove"),
        ("学生导入", "teaching:admin:student:import"),
        ("学生导出", "teaching:admin:student:export"),
        ("学生重置密码", "teaching:admin:student:resetPwd"),
    ],
}


def ensure_parent_menu(SystemMenu):
    teacher_menu = SystemMenu.objects.filter(perms=TEACHER_MENU["perms"]).first()
    if teacher_menu and teacher_menu.parentId:
        parent = SystemMenu.objects.filter(menuId=teacher_menu.parentId).first()
        if parent:
            return parent, False

    existing_child = SystemMenu.objects.filter(perms__startswith="teaching:admin:").exclude(parentId="0").first()
    if existing_child:
        parent = SystemMenu.objects.filter(menuId=existing_child.parentId).first()
        if parent:
            return parent, False

    parent = SystemMenu.objects.filter(menuType="M", path="admin").first()
    if parent:
        return parent, False

    parent = SystemMenu.objects.create(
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
    return parent, True


def next_child_order(SystemMenu, parent_menu_id):
    last_child = SystemMenu.objects.filter(parentId=parent_menu_id).order_by("-orderNum").first()
    if not last_child:
        return 1
    return int(last_child.orderNum or 0) + 1


def ensure_menu(SystemMenu, parent_menu, definition, order_num):
    defaults = {
        "menuId": uuid.uuid4().hex,
        "menuName": definition["menuName"],
        "parentId": parent_menu.menuId,
        "orderNum": order_num,
        "path": definition["path"],
        "component": definition["component"],
        "query": "",
        "isFrame": "1",
        "isCache": "0",
        "visible": "0",
        "menuType": "C",
        "status": "0",
        "perms": definition["perms"],
        "icon": definition["icon"],
        "createBy": "migration",
    }
    menu, created = SystemMenu.objects.get_or_create(perms=definition["perms"], defaults=defaults)

    expected = {
        "menuName": definition["menuName"],
        "parentId": parent_menu.menuId,
        "path": definition["path"],
        "component": definition["component"],
        "query": "",
        "isFrame": "1",
        "isCache": "0",
        "visible": "0",
        "menuType": "C",
        "status": "0",
        "icon": definition["icon"],
    }
    if created:
        expected["orderNum"] = order_num

    update_fields = []
    for field, value in expected.items():
        if getattr(menu, field) != value:
            setattr(menu, field, value)
            update_fields.append(field)

    if update_fields:
        menu.save(update_fields=update_fields)

    return menu


def ensure_button(SystemMenu, parent_menu, button_name, button_perm):
    defaults = {
        "menuId": uuid.uuid4().hex,
        "menuName": button_name,
        "parentId": parent_menu.menuId,
        "orderNum": 1,
        "path": "",
        "component": "",
        "query": "",
        "isFrame": "1",
        "isCache": "0",
        "visible": "0",
        "menuType": "F",
        "status": "0",
        "perms": button_perm,
        "icon": "",
        "createBy": "migration",
    }
    button, created = SystemMenu.objects.get_or_create(perms=button_perm, defaults=defaults)

    expected = {
        "menuName": button_name,
        "parentId": parent_menu.menuId,
        "menuType": "F",
        "status": "0",
        "visible": "0",
        "path": "",
        "component": "",
        "query": "",
        "icon": "",
    }
    update_fields = []
    for field, value in expected.items():
        if getattr(button, field) != value:
            setattr(button, field, value)
            update_fields.append(field)

    if created:
        button.orderNum = 1
        update_fields.append("orderNum")

    if update_fields:
        button.save(update_fields=list(dict.fromkeys(update_fields)))

    return button


def collect_role_ids(SystemMenu, SystemRoleMenu):
    menu_ids = list(
        SystemMenu.objects.filter(
            perms__in=[
                "teaching:admin:teacher:list",
                "teaching:admin:course:list",
                "teaching:admin:task:list",
                "teaching:admin:notice:list",
            ]
        ).values_list("menuId", flat=True)
    )
    if not menu_ids:
        return set()

    return set(
        SystemRoleMenu.objects.filter(menuId__in=menu_ids).values_list("roleId", flat=True)
    )


def bind_role_menus(SystemRoleMenu, role_ids, menu_ids):
    for role_id in role_ids:
        for menu_id in menu_ids:
            SystemRoleMenu.objects.get_or_create(roleId=role_id, menuId=menu_id)


def add_admin_user_manage_menu(apps, schema_editor):
    SystemMenu = apps.get_model("web", "SystemMenu")
    SystemRoleMenu = apps.get_model("web", "SystemRoleMenu")

    parent_menu, parent_created = ensure_parent_menu(SystemMenu)
    role_ids = collect_role_ids(SystemMenu, SystemRoleMenu)

    teacher_menu = ensure_menu(
        SystemMenu,
        parent_menu,
        TEACHER_MENU,
        order_num=1,
    )

    student_menu = ensure_menu(
        SystemMenu,
        parent_menu,
        STUDENT_MENU,
        order_num=next_child_order(SystemMenu, parent_menu.menuId),
    )

    teacher_button_ids = [
        ensure_button(SystemMenu, teacher_menu, button_name, button_perm).menuId
        for button_name, button_perm in TEACHER_MENU["buttons"]
    ]
    student_button_ids = [
        ensure_button(SystemMenu, student_menu, button_name, button_perm).menuId
        for button_name, button_perm in STUDENT_MENU["buttons"]
    ]

    menu_ids_to_bind = [parent_menu.menuId, teacher_menu.menuId, student_menu.menuId] + teacher_button_ids + student_button_ids

    bind_role_menus(SystemRoleMenu, role_ids, menu_ids_to_bind)


class Migration(migrations.Migration):

    dependencies = [
        ("web", "0006_systemuser_sex"),
        ("teaching", "0016_teacher_notice_menu"),
    ]

    operations = [
        migrations.RunPython(add_admin_user_manage_menu, migrations.RunPython.noop),
    ]
