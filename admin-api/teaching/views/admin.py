import io
import logging
from decimal import Decimal, InvalidOperation

from django.db.models import Q
from django.http import HttpResponse
from django.http.response import JsonResponse
from django.conf import settings
from django.utils.dateparse import parse_datetime
from django.utils.html import strip_tags
from django.utils import timezone
from openpyxl import Workbook, load_workbook
from rest_framework.request import Request
from rest_framework.views import APIView

from config import config
from teaching.models import Course, CourseCategory, NoticeReadLog, StudentCourse, TeachingTask, TeachingNotice
from teaching.serializers import (
    AdminCourseSerializer,
    AdminTaskSerializer,
    AdminUserSerializer,
    CourseCategorySerializer,
    TeachingNoticeSerializer,
)
from utils.myEncrypt import HashCipher
from utils.myResFormat import ResultJson, ResultCode
from utils.mySnowflake import Sf
from web.auth_utils import ensure_default_role_binding
from web.models import SystemDept, SystemRole, SystemUser, SystemUserRole
from web.paginator import StandardResultsSetPagination
from web.system.views import permAuth

logger = logging.getLogger("django")

ACCOUNT_STATUS_LABELS = {
    "0": "启用",
    "1": "禁用",
}

SEX_VALUE_MAP = {
    "0": "0",
    "1": "1",
    "2": "2",
    "男": "0",
    "女": "1",
    "未知": "2",
}

SEX_LABEL_MAP = {
    "0": "男",
    "1": "女",
    "2": "未知",
}

COURSE_STATUS_VALUES = {"0", "1"}
CATEGORY_STATUS_VALUES = {"0", "1"}
NOTICE_TYPE_VALUES = {"1", "2", "3"}
NOTICE_PRIORITY_VALUES = {"L", "M", "H"}
NOTICE_AUDIENCE_ALL_TEACHERS = "ALL_TEACHERS"
NOTICE_AUDIENCE_DEPT_TEACHERS = "DEPT_TEACHERS"
NOTICE_AUDIENCE_ALL_USERS = "ALL_USERS"
NOTICE_AUDIENCE_VALUES = {
    NOTICE_AUDIENCE_ALL_TEACHERS,
    NOTICE_AUDIENCE_DEPT_TEACHERS,
    NOTICE_AUDIENCE_ALL_USERS,
}


def error_response(message: str, code: int = 500) -> JsonResponse:
    return JsonResponse(ResultJson(ret=(code, message, None)).result)


def clean_cell(value) -> str:
    if value is None:
        return ""
    return str(value).strip()


def get_request_username(request: Request) -> str:
    return request.headers.user_info.get("user", {}).get("username", "")


def get_request_param(request: Request, key: str):
    if request.method.upper() == "POST":
        return request.data.get(key)
    return request.GET.get(key)


def build_dept_maps():
    dept_id_to_name = {}
    dept_name_to_id = {}

    for dept in SystemDept.objects.filter(delFlag="0"):
        dept_id = clean_cell(dept.deptId)
        dept_name = clean_cell(dept.deptName)
        if dept_id:
            dept_id_to_name[dept_id] = dept_name
        if dept_name:
            dept_name_to_id[dept_name] = dept_id

    return dept_id_to_name, dept_name_to_id


def resolve_query_dept_ids(dept_id: str):
    dept_id = clean_cell(dept_id)
    if not dept_id:
        return []

    dept_ids = {dept_id}
    child_ids = SystemDept.objects.filter(
        Q(ancestors__contains=dept_id) | Q(parentId=dept_id),
        delFlag="0",
    ).values_list("deptId", flat=True)
    dept_ids.update(child_ids)
    return list(dept_ids)


def normalize_sex(value) -> str:
    return SEX_VALUE_MAP.get(clean_cell(value), "2")


def parse_positive_int(value, default=0):
    text = clean_cell(value)
    if not text:
        return default, None
    try:
        number = int(text)
    except ValueError:
        return None, "数字格式不正确"
    if number < 0:
        return None, "数字不能小于0"
    return number, None


def parse_credit(value):
    text = clean_cell(value)
    if not text:
        return Decimal("0"), None
    try:
        credit = Decimal(text)
    except InvalidOperation:
        return None, "学分格式不正确"
    if credit < 0:
        return None, "学分不能小于0"
    return credit, None


def parse_course_payload(data: dict):
    code = clean_cell(data.get("code"))
    name = clean_cell(data.get("name"))
    status = clean_cell(data.get("status")) or "1"
    prerequisite = clean_cell(data.get("prerequisite"))
    major = clean_cell(data.get("major"))
    dept_id = clean_cell(data.get("dept") or data.get("dept_id"))
    category_id = clean_cell(data.get("category_id") or data.get("category_ref"))
    raw_category = clean_cell(data.get("category"))
    remark = clean_cell(data.get("remark"))

    if not code:
        return None, "课程代码不能为空"
    if not name:
        return None, "课程名称不能为空"
    if status not in COURSE_STATUS_VALUES:
        return None, "课程状态不合法"
    if not dept_id:
        return None, "开课院系不能为空"

    dept = SystemDept.objects.filter(id=dept_id).first()
    if not dept:
        return None, "开课院系不存在"

    credit, credit_error = parse_credit(data.get("credit"))
    if credit_error:
        return None, credit_error

    hours, hours_error = parse_positive_int(data.get("hours"), default=0)
    if hours_error:
        return None, "学时格式不正确"

    category_ref = None
    if category_id:
        category_ref = CourseCategory.objects.filter(id=category_id).first()
        if not category_ref:
            return None, "课程分类不存在"
        raw_category = category_ref.name
    elif raw_category:
        category_ref = CourseCategory.objects.filter(name=raw_category).first()

    payload = {
        "code": code,
        "name": name,
        "credit": credit,
        "dept": dept,
        "status": status,
        "category": raw_category,
        "category_ref": category_ref,
        "hours": hours,
        "prerequisite": prerequisite,
        "major": major,
        "remark": remark,
    }
    return payload, None


def parse_category_payload(data: dict, category_id=None):
    code = clean_cell(data.get("code"))
    name = clean_cell(data.get("name"))
    status = clean_cell(data.get("status")) or "1"
    remark = clean_cell(data.get("remark"))
    parent_id = clean_cell(data.get("parent_id") or data.get("parent"))

    if not code:
        return None, "分类编码不能为空"
    if not name:
        return None, "分类名称不能为空"
    if status not in CATEGORY_STATUS_VALUES:
        return None, "分类状态不合法"

    code_qs = CourseCategory.objects.filter(code=code)
    name_qs = CourseCategory.objects.filter(name=name)
    if category_id:
        code_qs = code_qs.exclude(id=category_id)
        name_qs = name_qs.exclude(id=category_id)
    if code_qs.exists():
        return None, "分类编码已存在"
    if name_qs.exists():
        return None, "分类名称已存在"

    sort, sort_error = parse_positive_int(data.get("sort"), default=0)
    if sort_error:
        return None, "排序值不合法"

    parent = None
    if parent_id:
        parent = CourseCategory.objects.filter(id=parent_id).first()
        if not parent:
            return None, "父级分类不存在"
        if category_id and parent.id == category_id:
            return None, "父级分类不能是自己"

        # 防止形成环：父节点不能挂在当前节点的子树下
        if category_id:
            cursor = parent
            while cursor:
                if cursor.id == category_id:
                    return None, "父级分类选择不合法"
                cursor = cursor.parent

    payload = {
        "code": code,
        "name": name,
        "parent": parent,
        "status": status,
        "sort": sort,
        "remark": remark,
    }
    return payload, None


class BaseAdminAccountManageView(APIView):
    user_type = ""
    user_label = "用户"
    username_label = "账号"
    export_filename = "users.xlsx"

    def get_queryset(self, request: Request):
        qs = SystemUser.objects.filter(userType=self.user_type, delFlag="0").order_by("-create_time", "-id")
        if self.user_type == "01":
            qs = qs.exclude(username="superAdmin")
            admin_role_ids = SystemRole.objects.filter(
                roleAdmin=True,
                delFlag="0",
            ).values_list("roleId", flat=True)
            admin_user_ids = SystemUserRole.objects.filter(
                roleId__in=admin_role_ids
            ).values_list("userId", flat=True)
            qs = qs.exclude(userId__in=admin_user_ids)

        username = clean_cell(get_request_param(request, "username"))
        if username:
            qs = qs.filter(username__icontains=username)

        nick_name = clean_cell(get_request_param(request, "nickName"))
        if nick_name:
            qs = qs.filter(nickName__icontains=nick_name)

        phone = clean_cell(get_request_param(request, "phone"))
        if phone:
            qs = qs.filter(phone__icontains=phone)

        status = clean_cell(get_request_param(request, "status"))
        if status in ACCOUNT_STATUS_LABELS:
            qs = qs.filter(status=status)

        dept_id = clean_cell(get_request_param(request, "deptId"))
        if dept_id:
            qs = qs.filter(deptId__in=resolve_query_dept_ids(dept_id))

        major = clean_cell(get_request_param(request, "major"))
        if major:
            qs = qs.filter(major__icontains=major)

        return qs

    def build_response_data(self, queryset, request: Request):
        paginator = StandardResultsSetPagination()
        data = paginator.paginate_queryset_count(
            queryset,
            request,
            view=self,
            serializer=AdminUserSerializer,
        )

        dept_id_to_name, _ = build_dept_maps()
        for item in data.get("data", []):
            item["deptName"] = dept_id_to_name.get(clean_cell(item.get("deptId")), "")

        return data

    def build_write_payload(self, data: dict):
        username = clean_cell(data.get("username"))
        nick_name = clean_cell(data.get("nickName"))
        dept_id = clean_cell(data.get("deptId"))
        major = clean_cell(data.get("major"))

        if not username:
            return None, f"{self.username_label}不能为空"
        if not nick_name:
            return None, f"{self.user_label}姓名不能为空"
        if not dept_id:
            return None, "所属院系不能为空"

        dept_exists = SystemDept.objects.filter(deptId=dept_id, delFlag="0").exists()
        if not dept_exists:
            return None, "所属院系不存在"

        payload = {
            "username": username,
            "nickName": nick_name,
            "deptId": dept_id,
            "major": major,
            "phone": clean_cell(data.get("phone")),
            "email": clean_cell(data.get("email")),
            "sex": normalize_sex(data.get("sex")),
            "status": clean_cell(data.get("status")) if clean_cell(data.get("status")) in ACCOUNT_STATUS_LABELS else "0",
            "remark": clean_cell(data.get("remark")),
        }
        return payload, None

    def create_user(self, request: Request):
        payload, error = self.build_write_payload(request.data)
        if error:
            return error_response(error)

        username = payload["username"]
        if SystemUser.objects.filter(username=username, delFlag="0").exists():
            return JsonResponse(ResultJson(ret=ResultCode.USER_ERROR).result)

        password = clean_cell(request.data.get("password")) or "123456"
        payload.update({
            "userId": Sf.generate(),
            "userType": self.user_type,
            "password": HashCipher.md5(config.ENCRYPT_STRING + password),
            "createBy": get_request_username(request),
        })

        user = SystemUser.objects.create(**payload)
        ensure_default_role_binding(user)
        return JsonResponse(ResultJson(ResultCode.SUCCESS).result)

    def update_user(self, request: Request):
        user_id = clean_cell(request.data.get("userId"))
        if not user_id:
            return error_response("缺少userId")

        user = SystemUser.objects.filter(
            userId=user_id,
            userType=self.user_type,
            delFlag="0",
        ).first()
        if not user:
            return JsonResponse(ResultJson(ret=ResultCode.USER_NOT_EXIST).result)

        payload, error = self.build_write_payload(request.data)
        if error:
            return error_response(error)

        username = payload["username"]
        if username != user.username and SystemUser.objects.filter(username=username, delFlag="0").exists():
            return JsonResponse(ResultJson(ret=ResultCode.USER_ERROR).result)

        SystemUser.objects.filter(userId=user_id).update(**payload)
        return JsonResponse(ResultJson(ResultCode.SUCCESS).result)

    def delete_user(self, user_id: str):
        user_ids = [clean_cell(item) for item in user_id.split(",") if clean_cell(item)]
        if not user_ids:
            return error_response("缺少userId")

        SystemUser.objects.filter(
            userId__in=user_ids,
            userType=self.user_type,
            delFlag="0",
        ).update(delFlag="2")
        return JsonResponse(ResultJson(ResultCode.SUCCESS).result)

    def change_status(self, request: Request):
        user_id = clean_cell(request.data.get("userId"))
        status = clean_cell(request.data.get("status"))

        if not user_id:
            return error_response("缺少userId")
        if status not in ACCOUNT_STATUS_LABELS:
            return error_response("状态值不合法")

        updated = SystemUser.objects.filter(
            userId=user_id,
            userType=self.user_type,
            delFlag="0",
        ).update(status=status)
        if not updated:
            return JsonResponse(ResultJson(ret=ResultCode.USER_NOT_EXIST).result)

        return JsonResponse(ResultJson(ResultCode.SUCCESS).result)

    def reset_password(self, request: Request):
        user_id = clean_cell(request.data.get("userId"))
        password = clean_cell(request.data.get("password")) or "123456"

        if not user_id:
            return error_response("缺少userId")

        updated = SystemUser.objects.filter(
            userId=user_id,
            userType=self.user_type,
            delFlag="0",
        ).update(password=HashCipher.md5(config.ENCRYPT_STRING + password))
        if not updated:
            return JsonResponse(ResultJson(ret=ResultCode.USER_NOT_EXIST).result)

        return JsonResponse(ResultJson(ResultCode.SUCCESS).result)

    def build_import_result(self, success_count: int, error_list: list[str]):
        return JsonResponse(ResultJson(ResultCode.SUCCESS, data={
            "success": success_count,
            "fail": len(error_list),
            "failDetail": error_list,
        }).result)

    def resolve_import_dept_id(self, raw_dept_value, dept_id_to_name, dept_name_to_id):
        dept_value = clean_cell(raw_dept_value)
        if not dept_value:
            return "", "所属院系不能为空"

        if dept_value in dept_id_to_name:
            return dept_value, None
        if dept_value in dept_name_to_id:
            return dept_name_to_id[dept_value], None

        return "", f"所属院系“{dept_value}”不存在"

    def import_users(self, request: Request):
        file = request.FILES.get("file")
        if not file:
            return error_response("请上传Excel文件")

        try:
            workbook = load_workbook(file, read_only=True, data_only=True)
            sheet = workbook.active
        except Exception:
            logger.exception("Failed to parse excel file for %s import", self.user_label)
            return error_response("Excel解析失败，请上传.xlsx文件")

        dept_id_to_name, dept_name_to_id = build_dept_maps()
        existing_usernames = set(
            SystemUser.objects.filter(delFlag="0").values_list("username", flat=True)
        )

        success_count = 0
        error_list = []
        default_password = HashCipher.md5(config.ENCRYPT_STRING + "123456")
        create_by = get_request_username(request)

        for row_index, row in enumerate(sheet.iter_rows(min_row=2, values_only=True), start=2):
            if not any(value not in (None, "") for value in row):
                continue

            try:
                username = clean_cell(row[0] if len(row) > 0 else "")
                nick_name = clean_cell(row[1] if len(row) > 1 else "")
                dept_raw = row[2] if len(row) > 2 else ""
                sex_raw = row[3] if len(row) > 3 else "2"
                phone = clean_cell(row[4] if len(row) > 4 else "")
                major = clean_cell(row[5] if len(row) > 5 else "")

                if not username:
                    error_list.append(f"第{row_index}行：{self.username_label}不能为空")
                    continue
                if not nick_name:
                    error_list.append(f"第{row_index}行：姓名不能为空")
                    continue
                if username in existing_usernames:
                    error_list.append(f"第{row_index}行：{self.username_label}{username}已存在")
                    continue

                dept_id, dept_error = self.resolve_import_dept_id(
                    dept_raw,
                    dept_id_to_name,
                    dept_name_to_id,
                )
                if dept_error:
                    error_list.append(f"第{row_index}行：{dept_error}")
                    continue

                user = SystemUser.objects.create(
                    userId=Sf.generate(),
                    username=username,
                    nickName=nick_name,
                    deptId=dept_id,
                    phone=phone,
                    major=major,
                    userType=self.user_type,
                    password=default_password,
                    sex=normalize_sex(sex_raw),
                    createBy=create_by,
                )
                ensure_default_role_binding(user)
                existing_usernames.add(username)
                success_count += 1
            except Exception as exc:
                logger.exception("Import row %s failed for %s", row_index, self.user_label)
                error_list.append(f"第{row_index}行：{exc}")

        workbook.close()
        return self.build_import_result(success_count, error_list)

    def build_export_rows(self, queryset):
        dept_id_to_name, _ = build_dept_maps()
        rows = []

        for user in queryset:
            rows.append([
                user.username,
                user.nickName,
                dept_id_to_name.get(clean_cell(user.deptId), ""),
                user.phone or "",
                user.major or "",
                ACCOUNT_STATUS_LABELS.get(clean_cell(user.status), "启用"),
                SEX_LABEL_MAP.get(clean_cell(user.sex), "未知"),
                user.create_time.strftime("%Y-%m-%d %H:%M:%S") if user.create_time else "",
            ])

        return rows

    def export_users(self, request: Request):
        workbook = Workbook()
        sheet = workbook.active
        sheet.title = f"{self.user_label}列表"
        sheet.append([
            self.username_label,
            "姓名",
            "院系",
            "手机号",
            "专业",
            "状态",
            "性别",
            "创建时间",
        ])

        for row in self.build_export_rows(self.get_queryset(request)):
            sheet.append(row)

        buffer = io.BytesIO()
        workbook.save(buffer)
        buffer.seek(0)

        response = HttpResponse(
            buffer.getvalue(),
            content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        )
        response["Content-Disposition"] = f'attachment; filename="{self.export_filename}"'
        return response


class TeacherManageView(BaseAdminAccountManageView):
    user_type = "01"
    user_label = "教师"
    username_label = "工号"
    export_filename = "teacher_accounts.xlsx"

    @permAuth("teaching:admin:teacher:list")
    def get(self, request: Request, *args, **kwargs):
        data = self.build_response_data(self.get_queryset(request), request)
        return JsonResponse(ResultJson(ResultCode.SUCCESS, data=data).result)

    @permAuth("teaching:admin:teacher:add")
    def post(self, request: Request, *args, **kwargs):
        return self.create_user(request)

    @permAuth("teaching:admin:teacher:edit")
    def put(self, request: Request, *args, **kwargs):
        return self.update_user(request)


class TeacherDetailView(TeacherManageView):

    @permAuth("teaching:admin:teacher:list")
    def get(self, request: Request, userId: str, *args, **kwargs):
        user = SystemUser.objects.filter(
            userId=userId,
            userType=self.user_type,
            delFlag="0",
        ).first()
        if not user:
            return JsonResponse(ResultJson(ret=ResultCode.USER_NOT_EXIST).result)

        data = AdminUserSerializer(instance=user).data
        dept = SystemDept.objects.filter(deptId=clean_cell(data.get("deptId")), delFlag="0").first()
        data["deptName"] = dept.deptName if dept else ""
        return JsonResponse(ResultJson(ResultCode.SUCCESS, data=data).result)

    @permAuth("teaching:admin:teacher:remove")
    def delete(self, request: Request, userId: str, *args, **kwargs):
        return self.delete_user(userId)


class TeacherStatusView(TeacherManageView):

    @permAuth("teaching:admin:teacher:edit")
    def put(self, request: Request, *args, **kwargs):
        return self.change_status(request)


class TeacherResetPwdView(TeacherManageView):

    @permAuth("teaching:admin:teacher:resetPwd")
    def put(self, request: Request, *args, **kwargs):
        return self.reset_password(request)


class TeacherImportView(TeacherManageView):

    @permAuth("teaching:admin:teacher:import")
    def post(self, request: Request, *args, **kwargs):
        return self.import_users(request)


class TeacherExportView(TeacherManageView):

    @permAuth("teaching:admin:teacher:export")
    def get(self, request: Request, *args, **kwargs):
        return self.export_users(request)

    @permAuth("teaching:admin:teacher:export")
    def post(self, request: Request, *args, **kwargs):
        return self.export_users(request)


class StudentManageView(BaseAdminAccountManageView):
    user_type = "02"
    user_label = "学生"
    username_label = "学号"
    export_filename = "student_accounts.xlsx"

    @permAuth("teaching:admin:student:list")
    def get(self, request: Request, *args, **kwargs):
        data = self.build_response_data(self.get_queryset(request), request)
        return JsonResponse(ResultJson(ResultCode.SUCCESS, data=data).result)

    @permAuth("teaching:admin:student:add")
    def post(self, request: Request, *args, **kwargs):
        return self.create_user(request)

    @permAuth("teaching:admin:student:edit")
    def put(self, request: Request, *args, **kwargs):
        return self.update_user(request)


class StudentDetailView(StudentManageView):

    @permAuth("teaching:admin:student:list")
    def get(self, request: Request, userId: str, *args, **kwargs):
        user = SystemUser.objects.filter(
            userId=userId,
            userType=self.user_type,
            delFlag="0",
        ).first()
        if not user:
            return JsonResponse(ResultJson(ret=ResultCode.USER_NOT_EXIST).result)

        data = AdminUserSerializer(instance=user).data
        dept = SystemDept.objects.filter(deptId=clean_cell(data.get("deptId")), delFlag="0").first()
        data["deptName"] = dept.deptName if dept else ""
        return JsonResponse(ResultJson(ResultCode.SUCCESS, data=data).result)

    @permAuth("teaching:admin:student:remove")
    def delete(self, request: Request, userId: str, *args, **kwargs):
        return self.delete_user(userId)


class StudentStatusView(StudentManageView):

    @permAuth("teaching:admin:student:edit")
    def put(self, request: Request, *args, **kwargs):
        return self.change_status(request)


class StudentResetPwdView(StudentManageView):

    @permAuth("teaching:admin:student:resetPwd")
    def put(self, request: Request, *args, **kwargs):
        return self.reset_password(request)


class StudentImportView(StudentManageView):

    @permAuth("teaching:admin:student:import")
    def post(self, request: Request, *args, **kwargs):
        return self.import_users(request)


class StudentExportView(StudentManageView):

    @permAuth("teaching:admin:student:export")
    def get(self, request: Request, *args, **kwargs):
        return self.export_users(request)

    @permAuth("teaching:admin:student:export")
    def post(self, request: Request, *args, **kwargs):
        return self.export_users(request)


class CourseManageView(APIView):

    @permAuth("teaching:admin:course:list")
    def get(self, request: Request, *args, **kwargs):
        qs = Course.objects.select_related("dept", "category_ref").all().order_by("-create_time", "-id")

        name = clean_cell(request.GET.get("name"))
        if name:
            qs = qs.filter(name__icontains=name)

        code = clean_cell(request.GET.get("code"))
        if code:
            qs = qs.filter(code__icontains=code)

        status = clean_cell(request.GET.get("status"))
        if status in COURSE_STATUS_VALUES:
            qs = qs.filter(status=status)

        category_id = clean_cell(request.GET.get("category_id"))
        if category_id:
            qs = qs.filter(category_ref_id=category_id)

        category = clean_cell(request.GET.get("category"))
        if category:
            qs = qs.filter(Q(category__icontains=category) | Q(category_ref__name__icontains=category))

        paginator = StandardResultsSetPagination()
        data = paginator.paginate_queryset_count(qs, request, view=self, serializer=AdminCourseSerializer)
        return JsonResponse(ResultJson(ResultCode.SUCCESS, data=data).result)

    @permAuth("teaching:admin:course:add")
    def post(self, request: Request, *args, **kwargs):
        data = request.data.copy() if hasattr(request.data, "copy") else dict(request.data)

        payload, error = parse_course_payload(data)
        if error:
            return error_response(error)

        if Course.objects.filter(code=payload.get("code")).exists():
            return JsonResponse(ResultJson(ret=(500, "课程代码已存在", None)).result)

        payload["createBy"] = get_request_username(request)
        Course.objects.create(**payload)
        return JsonResponse(ResultJson(ResultCode.SUCCESS).result)

    @permAuth("teaching:admin:course:edit")
    def put(self, request: Request, *args, **kwargs):
        data = request.data.copy() if hasattr(request.data, "copy") else dict(request.data)
        course_id = clean_cell(data.pop("id", None))
        if not course_id:
            return error_response("缺少id")
        if not course_id.isdigit():
            return error_response("id不合法")

        payload, error = parse_course_payload(data)
        if error:
            return error_response(error)

        code = payload.get("code")
        if Course.objects.filter(code=code).exclude(id=course_id).exists():
            return JsonResponse(ResultJson(ret=(500, "课程代码已存在", None)).result)

        updated = Course.objects.filter(id=course_id).update(**payload)
        if not updated:
            return error_response("课程不存在")
        return JsonResponse(ResultJson(ResultCode.SUCCESS).result)


class CourseDetailView(APIView):

    @permAuth("teaching:admin:course:remove")
    def delete(self, request: Request, pk: str, *args, **kwargs):
        ids = pk.split(",")
        Course.objects.filter(id__in=ids).delete()
        return JsonResponse(ResultJson(ResultCode.SUCCESS).result)


class CourseCategoryTreeView(APIView):

    @permAuth("teaching:admin:course:list")
    def get(self, request: Request, *args, **kwargs):
        include_disabled = clean_cell(request.GET.get("include_disabled")) == "1"
        queryset = CourseCategory.objects.select_related("parent").all().order_by("sort", "id")
        if not include_disabled:
            queryset = queryset.filter(status="1")

        data = CourseCategorySerializer(instance=queryset, many=True).data
        return JsonResponse(ResultJson(ResultCode.SUCCESS, data=data).result)


class CourseCategoryManageView(APIView):

    @permAuth("teaching:admin:courseCategory:list")
    def get(self, request: Request, *args, **kwargs):
        queryset = CourseCategory.objects.select_related("parent").all().order_by("sort", "id")

        name = clean_cell(request.GET.get("name"))
        if name:
            queryset = queryset.filter(name__icontains=name)

        status = clean_cell(request.GET.get("status"))
        if status in CATEGORY_STATUS_VALUES:
            queryset = queryset.filter(status=status)

        paginator = StandardResultsSetPagination()
        data = paginator.paginate_queryset_count(queryset, request, view=self, serializer=CourseCategorySerializer)
        return JsonResponse(ResultJson(ResultCode.SUCCESS, data=data).result)

    @permAuth("teaching:admin:courseCategory:add")
    def post(self, request: Request, *args, **kwargs):
        data = request.data.copy() if hasattr(request.data, "copy") else dict(request.data)
        payload, error = parse_category_payload(data)
        if error:
            return error_response(error)

        payload["createBy"] = get_request_username(request)
        category = CourseCategory.objects.create(**payload)
        return JsonResponse(ResultJson(ResultCode.SUCCESS, data={"id": category.id}).result)

    @permAuth("teaching:admin:courseCategory:edit")
    def put(self, request: Request, *args, **kwargs):
        data = request.data.copy() if hasattr(request.data, "copy") else dict(request.data)
        category_id = clean_cell(data.pop("id", None))
        if not category_id:
            return error_response("缺少id")
        if not category_id.isdigit():
            return error_response("id不合法")

        exists = CourseCategory.objects.filter(id=category_id).exists()
        if not exists:
            return error_response("课程分类不存在")

        payload, error = parse_category_payload(data, category_id=int(category_id))
        if error:
            return error_response(error)

        updated = CourseCategory.objects.filter(id=category_id).update(**payload)
        if not updated:
            return error_response("课程分类不存在")

        # 同步课程冗余分类名称，兼容历史 category 文本字段
        Course.objects.filter(category_ref_id=category_id).update(category=payload["name"])
        return JsonResponse(ResultJson(ResultCode.SUCCESS).result)


class CourseCategoryDetailView(APIView):

    @permAuth("teaching:admin:courseCategory:remove")
    def delete(self, request: Request, pk: str, *args, **kwargs):
        ids = [clean_cell(item) for item in pk.split(",") if clean_cell(item)]
        if not ids:
            return error_response("缺少id")

        categories = list(CourseCategory.objects.filter(id__in=ids))
        if not categories:
            return error_response("课程分类不存在")

        for category in categories:
            if CourseCategory.objects.filter(parent_id=category.id).exists():
                return error_response(f"分类【{category.name}】存在子分类，不能删除")
            if Course.objects.filter(category_ref_id=category.id).exists():
                return error_response(f"分类【{category.name}】已被课程使用，不能删除")

        CourseCategory.objects.filter(id__in=ids).delete()
        return JsonResponse(ResultJson(ResultCode.SUCCESS).result)


class TaskAllocView(APIView):

    @permAuth("teaching:admin:task:list")
    def get(self, request: Request, *args, **kwargs):
        qs = TeachingTask.objects.select_related("course", "teacher").all()

        semester = request.GET.get("semester")
        if semester:
            qs = qs.filter(semester=semester)

        course_name = request.GET.get("courseName")
        if course_name:
            qs = qs.filter(course__name__contains=course_name)

        paginator = StandardResultsSetPagination()
        data = paginator.paginate_queryset_count(qs, request, view=self, serializer=AdminTaskSerializer)
        return JsonResponse(ResultJson(ResultCode.SUCCESS, data=data).result)

    @permAuth("teaching:admin:task:add")
    def post(self, request: Request, *args, **kwargs):
        data: dict = request.data

        semester = data.get("semester", "")
        teacher_id = data.get("teacher")
        time_slot = data.get("timeSlot", "")

        if time_slot and TeachingTask.objects.filter(
            semester=semester,
            teacher_id=teacher_id,
            timeSlot=time_slot,
        ).exists():
            return JsonResponse(ResultJson(ret=(500, "排课冲突：该教师在此时间段已有课程", None)).result)

        TeachingTask.objects.create(**data)
        return JsonResponse(ResultJson(ResultCode.SUCCESS).result)

    @permAuth("teaching:admin:task:edit")
    def put(self, request: Request, *args, **kwargs):
        data: dict = request.data
        task_id = data.pop("id", None)
        if not task_id:
            return error_response("缺少id")

        semester = data.get("semester", "")
        teacher_id = data.get("teacher")
        time_slot = data.get("timeSlot", "")

        if time_slot and TeachingTask.objects.filter(
            semester=semester,
            teacher_id=teacher_id,
            timeSlot=time_slot,
        ).exclude(id=task_id).exists():
            return JsonResponse(ResultJson(ret=(500, "排课冲突：该教师在此时间段已有课程", None)).result)

        TeachingTask.objects.filter(id=task_id).update(**data)
        return JsonResponse(ResultJson(ResultCode.SUCCESS).result)


class TaskDetailView(APIView):

    @permAuth("teaching:admin:task:remove")
    def delete(self, request: Request, pk: str, *args, **kwargs):
        ids = pk.split(",")
        TeachingTask.objects.filter(id__in=ids).delete()
        return JsonResponse(ResultJson(ResultCode.SUCCESS).result)


def parse_notice_datetime(value):
    text = clean_cell(value)
    if not text:
        return None, None

    parsed = parse_datetime(text)
    if not parsed:
        return None, "有效期格式不正确，请使用 YYYY-MM-DD HH:mm:ss"
    if settings.USE_TZ:
        if timezone.is_naive(parsed):
            parsed = timezone.make_aware(parsed, timezone.get_current_timezone())
    else:
        if timezone.is_aware(parsed):
            parsed = timezone.make_naive(parsed, timezone.get_current_timezone())
    return parsed, None


def parse_notice_payload(data: dict):
    title = clean_cell(data.get("title"))
    content = data.get("content", "") or ""
    plain_text = strip_tags(str(content)).replace("&nbsp;", " ").strip()
    notice_type = clean_cell(data.get("type")) or "1"
    priority = clean_cell(data.get("priority")).upper() or "L"
    audience = clean_cell(data.get("audience")) or NOTICE_AUDIENCE_ALL_USERS
    target_dept_ref = clean_cell(data.get("target_dept"))

    if not title:
        return None, "请输入通知标题"
    if not plain_text:
        return None, "请输入通知内容"
    if notice_type not in NOTICE_TYPE_VALUES:
        return None, "通知类型不合法"
    if priority not in NOTICE_PRIORITY_VALUES:
        return None, "通知优先级不合法"
    if audience not in NOTICE_AUDIENCE_VALUES:
        return None, "发布对象不合法"

    target_dept = None
    if target_dept_ref:
        # 前端院系列表传的是 deptId，优先按业务主键查询
        target_dept = SystemDept.objects.filter(deptId=target_dept_ref, delFlag="0").first()
        # 兼容旧数据或旧前端传系统主键 id 的情况
        if not target_dept and str(target_dept_ref).isdigit():
            target_dept = SystemDept.objects.filter(id=int(target_dept_ref), delFlag="0").first()
        if not target_dept:
            return None, "目标院系不存在"

    if audience == NOTICE_AUDIENCE_DEPT_TEACHERS and not target_dept:
        return None, "发布对象为特定院系教师时，必须选择目标院系"

    if audience in {NOTICE_AUDIENCE_ALL_TEACHERS, NOTICE_AUDIENCE_ALL_USERS}:
        target_dept = None

    expire_time, expire_error = parse_notice_datetime(data.get("expire_time"))
    if expire_error:
        return None, expire_error
    if expire_time and expire_time <= timezone.now():
        return None, "有效期必须晚于当前时间"

    payload = {
        "title": title,
        "content": content,
        "type": notice_type,
        "priority": priority,
        "audience": audience,
        "target_dept": target_dept,
        "expire_time": expire_time,
    }
    return payload, None


def get_notice_target_user_queryset(notice: TeachingNotice):
    user_qs = SystemUser.objects.filter(delFlag="0")
    if notice.target_task_id:
        target_user_ids = StudentCourse.objects.filter(task_id=notice.target_task_id).values_list("student_id", flat=True)
        return user_qs.filter(id__in=target_user_ids)

    audience = clean_cell(getattr(notice, "audience", "")) or NOTICE_AUDIENCE_ALL_USERS
    dept_id = clean_cell(getattr(getattr(notice, "target_dept", None), "deptId", ""))

    if audience == NOTICE_AUDIENCE_ALL_TEACHERS:
        teacher_qs = user_qs.filter(userType="01")
        if dept_id:
            teacher_qs = teacher_qs.filter(deptId=dept_id)
        return teacher_qs

    if audience == NOTICE_AUDIENCE_DEPT_TEACHERS:
        if not dept_id:
            return user_qs.none()
        return user_qs.filter(userType="01", deptId=dept_id)

    all_user_qs = user_qs.filter(userType__in=["01", "02"])
    if dept_id:
        all_user_qs = all_user_qs.filter(deptId=dept_id)
    return all_user_qs


def build_notice_read_stats(notice: TeachingNotice):
    target_user_qs = get_notice_target_user_queryset(notice)
    read_log_qs = NoticeReadLog.objects.filter(
        notice=notice,
        user_id__in=target_user_qs.values("id"),
    )

    target_total = target_user_qs.count()
    read_count = read_log_qs.count()
    unread_count = max(target_total - read_count, 0)

    teacher_total = target_user_qs.filter(userType="01").count()
    teacher_read_count = read_log_qs.filter(user__userType="01").count()
    teacher_unread_count = max(teacher_total - teacher_read_count, 0)

    student_total = target_user_qs.filter(userType="02").count()
    student_read_count = read_log_qs.filter(user__userType="02").count()
    student_unread_count = max(student_total - student_read_count, 0)

    read_rate = round(read_count * 100 / target_total, 2) if target_total else 0

    return {
        "target_total": target_total,
        "read_count": read_count,
        "unread_count": unread_count,
        "read_rate": read_rate,
        "teacher_total": teacher_total,
        "teacher_read_count": teacher_read_count,
        "teacher_unread_count": teacher_unread_count,
        "student_total": student_total,
        "student_read_count": student_read_count,
        "student_unread_count": student_unread_count,
    }


def append_notice_stats(items: list):
    if not items:
        return

    notice_ids = [item.get("id") for item in items if item.get("id") is not None]
    if not notice_ids:
        return

    notice_map = {
        notice.id: notice
        for notice in TeachingNotice.objects.select_related("target_dept").filter(id__in=notice_ids)
    }

    for item in items:
        notice = notice_map.get(item.get("id"))
        if notice:
            item.update(build_notice_read_stats(notice))


class NoticeManageView(APIView):

    @permAuth("teaching:admin:notice:list")
    def get(self, request: Request, *args, **kwargs):
        qs = TeachingNotice.objects.select_related("target_dept", "creator").all().order_by("-create_time")

        title = request.GET.get("title")
        if title:
            qs = qs.filter(title__icontains=title)

        notice_type = request.GET.get("type")
        if notice_type:
            qs = qs.filter(type=notice_type)

        status = request.GET.get("status")
        if status:
            qs = qs.filter(status=status)

        priority = request.GET.get("priority")
        if priority:
            if priority == "M":
                qs = qs.filter(priority__in=["M", "H"])
            else:
                qs = qs.filter(priority=priority)

        audience = request.GET.get("audience")
        if audience:
            qs = qs.filter(audience=audience)

        expire_status = request.GET.get("expireStatus")
        now = timezone.now()
        if expire_status == "active":
            qs = qs.filter(Q(expire_time__isnull=True) | Q(expire_time__gt=now))
        elif expire_status == "expired":
            qs = qs.filter(expire_time__isnull=False, expire_time__lte=now)

        paginator = StandardResultsSetPagination()
        data = paginator.paginate_queryset_count(qs, request, view=self, serializer=TeachingNoticeSerializer)
        append_notice_stats(data.get("data", []))
        return JsonResponse(ResultJson(ResultCode.SUCCESS, data=data).result)

    @permAuth("teaching:admin:notice:add")
    def post(self, request: Request, *args, **kwargs):
        data: dict = request.data or {}
        payload, error = parse_notice_payload(data)
        if error:
            return error_response(error)

        user_info = request.headers.user_info
        creator_id = user_info.get("user", {}).get("userId", "")
        payload["createBy"] = user_info.get("user", {}).get("username", "")

        creator = SystemUser.objects.filter(userId=creator_id).first()
        if creator:
            payload["creator"] = creator

        TeachingNotice.objects.create(**payload)
        return JsonResponse(ResultJson(ResultCode.SUCCESS).result)

    @permAuth("teaching:admin:notice:edit")
    def put(self, request: Request, *args, **kwargs):
        data: dict = request.data or {}
        notice_id = clean_cell(data.get("id"))
        if not notice_id:
            return error_response("缺少id")

        notice = TeachingNotice.objects.select_related("target_dept").filter(id=notice_id).first()
        if not notice:
            return error_response("通知不存在")

        payload, error = parse_notice_payload(data)
        if error:
            return error_response(error)

        if notice.status == "1" and payload.get("expire_time") and notice.publish_time and payload["expire_time"] <= notice.publish_time:
            return error_response("有效期必须晚于发布时间")

        TeachingNotice.objects.filter(id=notice_id).update(**payload)
        return JsonResponse(ResultJson(ResultCode.SUCCESS).result)


class NoticeDetailView(APIView):

    @permAuth("teaching:admin:notice:query")
    def get(self, request: Request, pk: str, *args, **kwargs):
        notice = TeachingNotice.objects.select_related("target_dept").filter(id=pk).first()
        if not notice:
            return JsonResponse(ResultJson(ret=(500, "通知不存在", None)).result)
        data = TeachingNoticeSerializer(instance=notice).data
        data.update(build_notice_read_stats(notice))
        return JsonResponse(ResultJson(ResultCode.SUCCESS, data=data).result)

    @permAuth("teaching:admin:notice:remove")
    def delete(self, request: Request, pk: str, *args, **kwargs):
        ids = [clean_cell(item) for item in pk.split(",") if clean_cell(item)]
        if not ids:
            return error_response("缺少id")
        TeachingNotice.objects.filter(id__in=ids).delete()
        return JsonResponse(ResultJson(ResultCode.SUCCESS).result)


class NoticePublishView(APIView):

    @permAuth("teaching:admin:notice:edit")
    def put(self, request: Request, pk: str, *args, **kwargs):
        notice = TeachingNotice.objects.filter(id=pk, status="0").first()
        if not notice:
            return JsonResponse(ResultJson(ret=(500, "发布失败，通知不存在或已发布", None)).result)

        now = timezone.now()
        if notice.expire_time and notice.expire_time <= now:
            return JsonResponse(ResultJson(ret=(500, "发布失败：有效期已过，请先调整有效期", None)).result)

        NoticeReadLog.objects.filter(notice_id=pk).delete()
        TeachingNotice.objects.filter(id=pk).update(
            status="1",
            publish_time=now,
            read_count=0,
        )
        return JsonResponse(ResultJson(ResultCode.SUCCESS).result)


class NoticeReadStatsView(APIView):

    @permAuth("teaching:admin:notice:query")
    def get(self, request: Request, pk: str, *args, **kwargs):
        notice = TeachingNotice.objects.select_related("target_dept").filter(id=pk).first()
        if not notice:
            return JsonResponse(ResultJson(ret=(500, "通知不存在", None)).result)

        data = TeachingNoticeSerializer(instance=notice).data
        data.update(build_notice_read_stats(notice))
        return JsonResponse(ResultJson(ResultCode.SUCCESS, data=data).result)
