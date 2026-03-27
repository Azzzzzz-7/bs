import uuid

from django.db import migrations, models
import django.db.models.deletion


DEFAULT_CATEGORY_DEFINITIONS = [
    ("PUB_BASIC", "公共基础课", 10),
    ("MAJOR_CORE", "专业核心课", 20),
    ("ELECTIVE", "选修课", 30),
]


def ensure_menu(SystemMenu, parent_menu, definition, order_num):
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
        "menuType": definition.get("menuType", "F"),
        "status": "0",
        "perms": definition.get("perms", ""),
        "icon": definition.get("icon", ""),
        "createBy": "migration",
    }
    menu, created = SystemMenu.objects.get_or_create(perms=definition.get("perms", ""), defaults=defaults)

    expected = {
        "menuName": definition["menuName"],
        "parentId": parent_menu.menuId,
        "path": definition.get("path", ""),
        "component": definition.get("component", ""),
        "query": "",
        "isFrame": "1",
        "isCache": "0",
        "visible": "0",
        "menuType": definition.get("menuType", "F"),
        "status": "0",
        "icon": definition.get("icon", ""),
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


def ensure_admin_parent_menu(SystemMenu):
    parent_menu = SystemMenu.objects.filter(menuType="M", path="admin").first()
    if parent_menu:
        return parent_menu

    existing_admin_child = SystemMenu.objects.filter(perms__startswith="teaching:admin:").exclude(parentId="0").first()
    if existing_admin_child:
        parent_menu = SystemMenu.objects.filter(menuId=existing_admin_child.parentId).first()
        if parent_menu:
            return parent_menu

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


def bind_role_menus(SystemRoleMenu, role_ids, menu_ids):
    for role_id in role_ids:
        for menu_id in menu_ids:
            SystemRoleMenu.objects.get_or_create(roleId=role_id, menuId=menu_id)


def seed_course_categories(apps, schema_editor):
    Course = apps.get_model("teaching", "Course")
    CourseCategory = apps.get_model("teaching", "CourseCategory")
    SystemMenu = apps.get_model("web", "SystemMenu")
    SystemRoleMenu = apps.get_model("web", "SystemRoleMenu")

    # 初始化课程分类体系
    category_map = {}
    for code, name, sort in DEFAULT_CATEGORY_DEFINITIONS:
        category, created = CourseCategory.objects.get_or_create(
            code=code,
            defaults={
                "name": name,
                "status": "1",
                "sort": sort,
                "createBy": "migration",
            },
        )

        update_fields = []
        if category.name != name:
            category.name = name
            update_fields.append("name")
        if category.status != "1":
            category.status = "1"
            update_fields.append("status")
        if category.sort != sort:
            category.sort = sort
            update_fields.append("sort")
        if update_fields:
            category.save(update_fields=update_fields)

        category_map[code] = category

    public_category = category_map.get("PUB_BASIC")
    core_category = category_map.get("MAJOR_CORE")
    elective_category = category_map.get("ELECTIVE")

    for course in Course.objects.all():
        category_text = (course.category or "").strip()
        target_category = None

        if "公共" in category_text:
            target_category = public_category
        elif "核心" in category_text or "专业" in category_text:
            target_category = core_category
        elif "选修" in category_text:
            target_category = elective_category
        elif not category_text:
            target_category = core_category

        if not target_category:
            continue

        update_fields = []
        if course.category_ref_id != target_category.id:
            course.category_ref_id = target_category.id
            update_fields.append("category_ref")
        if course.category != target_category.name:
            course.category = target_category.name
            update_fields.append("category")
        if update_fields:
            course.save(update_fields=update_fields)

    # 补齐课程菜单与课程分类权限按钮
    parent_menu = ensure_admin_parent_menu(SystemMenu)

    course_menu = ensure_menu(
        SystemMenu,
        parent_menu,
        {
            "menuName": "课程管理",
            "path": "course",
            "component": "teaching/admin/course/index",
            "perms": "teaching:admin:course:list",
            "menuType": "C",
            "icon": "education",
        },
        order_num=3,
    )

    button_defs = [
        ("课程新增", "teaching:admin:course:add"),
        ("课程修改", "teaching:admin:course:edit"),
        ("课程删除", "teaching:admin:course:remove"),
        ("课程分类查看", "teaching:admin:courseCategory:list"),
        ("课程分类新增", "teaching:admin:courseCategory:add"),
        ("课程分类修改", "teaching:admin:courseCategory:edit"),
        ("课程分类删除", "teaching:admin:courseCategory:remove"),
    ]

    button_ids = []
    for index, (name, perm) in enumerate(button_defs, start=1):
        button = ensure_menu(
            SystemMenu,
            course_menu,
            {
                "menuName": name,
                "path": "",
                "component": "",
                "perms": perm,
                "menuType": "F",
                "icon": "",
            },
            order_num=index,
        )
        button_ids.append(button.menuId)

    source_menu_ids = list(
        SystemMenu.objects.filter(
            perms__in=[
                "teaching:admin:course:list",
                "teaching:admin:teacher:list",
                "teaching:admin:student:list",
                "teaching:admin:task:list",
                "teaching:admin:notice:list",
            ]
        ).values_list("menuId", flat=True)
    )
    role_ids = set(SystemRoleMenu.objects.filter(menuId__in=source_menu_ids).values_list("roleId", flat=True))

    if role_ids:
        bind_role_menus(
            SystemRoleMenu,
            role_ids,
            [parent_menu.menuId, course_menu.menuId] + button_ids,
        )


def reverse_seed_course_categories(apps, schema_editor):
    # 仅做幂等初始化，不做反向删除
    pass


class Migration(migrations.Migration):

    dependencies = [
        ("web", "0006_systemuser_sex"),
        ("teaching", "0017_admin_user_manage_menu"),
    ]

    operations = [
        migrations.CreateModel(
            name="CourseCategory",
            fields=[
                ("id", models.BigAutoField(help_text="Id", primary_key=True, serialize=False, verbose_name="Id")),
                ("update_time", models.DateTimeField(auto_now=True, blank=True, help_text="修改时间", null=True, verbose_name="修改时间")),
                ("create_time", models.DateTimeField(auto_now_add=True, blank=True, help_text="创建时间", null=True, verbose_name="创建时间")),
                ("remark", models.CharField(blank=True, help_text="备注信息", max_length=64, verbose_name="备注信息")),
                ("createBy", models.CharField(blank=True, help_text="创建者", max_length=64, verbose_name="创建者")),
                ("code", models.CharField(help_text="分类编码", max_length=32, unique=True, verbose_name="分类编码")),
                ("name", models.CharField(help_text="分类名称", max_length=64, unique=True, verbose_name="分类名称")),
                ("status", models.CharField(default="1", help_text="0停用 1启用", max_length=4, verbose_name="状态")),
                ("sort", models.IntegerField(default=0, help_text="排序", verbose_name="排序")),
                (
                    "parent",
                    models.ForeignKey(
                        blank=True,
                        help_text="父级分类",
                        null=True,
                        on_delete=django.db.models.deletion.SET_NULL,
                        related_name="children",
                        to="teaching.coursecategory",
                        verbose_name="父级分类",
                    ),
                ),
            ],
            options={
                "db_table": "teaching_course_category",
                "verbose_name": "课程分类",
            },
        ),
        migrations.AddField(
            model_name="course",
            name="category_ref",
            field=models.ForeignKey(
                blank=True,
                help_text="课程分类关联",
                null=True,
                on_delete=django.db.models.deletion.SET_NULL,
                related_name="courses",
                to="teaching.coursecategory",
                verbose_name="课程分类关联",
            ),
        ),
        migrations.RunPython(seed_course_categories, reverse_seed_course_categories),
    ]
