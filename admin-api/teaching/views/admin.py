import io
import logging
from datetime import datetime

from django.db.models import Q
from django.http import HttpResponse
from django.http.response import JsonResponse
from django.utils import timezone
from openpyxl import load_workbook
from rest_framework.request import Request
from rest_framework.views import APIView

from config import config
from teaching.models import Course, TeachingTask, TeachingNotice
from teaching.serializers import (
    AdminTeacherSerializer, AdminCourseSerializer, AdminTaskSerializer, TeachingNoticeSerializer
)
from utils.myEncrypt import HashCipher
from utils.myResFormat import ResultJson, ResultCode
from utils.mySnowflake import Sf
from web.auth_utils import ensure_default_role_binding
from web.models import SystemUser, SystemDept
from web.paginator import StandardResultsSetPagination
from web.serializer import SystemDeptSerializer
from web.system.views import permAuth

logger = logging.getLogger("django")


class TeacherManageView(APIView):

    @permAuth("teaching:admin:teacher:list")
    def get(self, request: Request, *args, **kwargs):
        qs = SystemUser.objects.filter(userType="01", delFlag="0")

        nickName = request.GET.get('nickName')
        if nickName:
            qs = qs.filter(nickName__contains=nickName)

        deptId = request.GET.get('deptId')
        if deptId:
            qs = qs.filter(deptId=deptId)

        paginator = StandardResultsSetPagination()
        data = paginator.paginate_queryset_count(qs, request, view=self, serializer=AdminTeacherSerializer)

        for item in data.get("data", []):
            dept_id = item.get('deptId')
            if dept_id:
                dept = SystemDept.objects.filter(deptId=dept_id).first()
                item["deptName"] = dept.deptName if dept else ""
            else:
                item["deptName"] = ""

        return JsonResponse(ResultJson(ResultCode.SUCCESS, data=data).result)

    @permAuth("teaching:admin:teacher:add")
    def post(self, request: Request, *args, **kwargs):
        data: dict = request.data
        username = data.get("username", "")

        if SystemUser.objects.filter(username=username, delFlag="0").exists():
            return JsonResponse(ResultJson(ret=ResultCode.USER_ERROR).result)

        data["userId"] = Sf.generate()
        data["userType"] = "01"
        data["password"] = HashCipher.md5(config.ENCRYPT_STRING + data.get("password", "123456"))

        user = SystemUser.objects.create(**data)
        ensure_default_role_binding(user)
        return JsonResponse(ResultJson(ResultCode.SUCCESS).result)

    @permAuth("teaching:admin:teacher:edit")
    def put(self, request: Request, *args, **kwargs):
        data: dict = request.data
        userId = data.pop("userId", None)
        if not userId:
            return JsonResponse(ResultJson(ret=(500, '缺少userId', None)).result)
        data.pop("password", None)
        SystemUser.objects.filter(userId=userId).update(**data)
        return JsonResponse(ResultJson(ResultCode.SUCCESS).result)


class TeacherDetailView(APIView):

    @permAuth("teaching:admin:teacher:remove")
    def delete(self, request: Request, userId: str, *args, **kwargs):
        userIds = userId.split(',')
        SystemUser.objects.filter(userId__in=userIds).update(delFlag="2")
        return JsonResponse(ResultJson(ResultCode.SUCCESS).result)


class CourseManageView(APIView):

    @permAuth("teaching:admin:course:list")
    def get(self, request: Request, *args, **kwargs):
        qs = Course.objects.select_related('dept').all()

        name = request.GET.get('name')
        if name:
            qs = qs.filter(name__contains=name)

        code = request.GET.get('code')
        if code:
            qs = qs.filter(code__contains=code)

        paginator = StandardResultsSetPagination()
        data = paginator.paginate_queryset_count(qs, request, view=self, serializer=AdminCourseSerializer)
        return JsonResponse(ResultJson(ResultCode.SUCCESS, data=data).result)

    @permAuth("teaching:admin:course:add")
    def post(self, request: Request, *args, **kwargs):
        data: dict = request.data

        if Course.objects.filter(code=data.get("code")).exists():
            return JsonResponse(ResultJson(ret=(500, '课程代码已存在', None)).result)

        dept_id = data.pop("dept", None)
        if dept_id:
            dept = SystemDept.objects.filter(id=dept_id).first()
            if dept:
                data["dept"] = dept

        Course.objects.create(**data)
        return JsonResponse(ResultJson(ResultCode.SUCCESS).result)

    @permAuth("teaching:admin:course:edit")
    def put(self, request: Request, *args, **kwargs):
        data: dict = request.data
        course_id = data.pop("id", None)
        if not course_id:
            return JsonResponse(ResultJson(ret=(500, '缺少id', None)).result)
        Course.objects.filter(id=course_id).update(**data)
        return JsonResponse(ResultJson(ResultCode.SUCCESS).result)


class CourseDetailView(APIView):

    @permAuth("teaching:admin:course:remove")
    def delete(self, request: Request, pk: str, *args, **kwargs):
        ids = pk.split(',')
        Course.objects.filter(id__in=ids).delete()
        return JsonResponse(ResultJson(ResultCode.SUCCESS).result)


class TaskAllocView(APIView):

    @permAuth("teaching:admin:task:list")
    def get(self, request: Request, *args, **kwargs):
        qs = TeachingTask.objects.select_related('course', 'teacher').all()

        semester = request.GET.get('semester')
        if semester:
            qs = qs.filter(semester=semester)

        course_name = request.GET.get('courseName')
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
        timeSlot = data.get("timeSlot", "")

        if timeSlot and TeachingTask.objects.filter(
            semester=semester, teacher_id=teacher_id, timeSlot=timeSlot
        ).exists():
            return JsonResponse(ResultJson(ret=(500, '排课冲突：该教师在此时间段已有课程', None)).result)

        TeachingTask.objects.create(**data)
        return JsonResponse(ResultJson(ResultCode.SUCCESS).result)

    @permAuth("teaching:admin:task:edit")
    def put(self, request: Request, *args, **kwargs):
        data: dict = request.data
        task_id = data.pop("id", None)
        if not task_id:
            return JsonResponse(ResultJson(ret=(500, '缺少id', None)).result)

        semester = data.get("semester", "")
        teacher_id = data.get("teacher")
        timeSlot = data.get("timeSlot", "")

        if timeSlot and TeachingTask.objects.filter(
            semester=semester, teacher_id=teacher_id, timeSlot=timeSlot
        ).exclude(id=task_id).exists():
            return JsonResponse(ResultJson(ret=(500, '排课冲突：该教师在此时间段已有课程', None)).result)

        TeachingTask.objects.filter(id=task_id).update(**data)
        return JsonResponse(ResultJson(ResultCode.SUCCESS).result)


class TaskDetailView(APIView):

    @permAuth("teaching:admin:task:remove")
    def delete(self, request: Request, pk: str, *args, **kwargs):
        ids = pk.split(',')
        TeachingTask.objects.filter(id__in=ids).delete()
        return JsonResponse(ResultJson(ResultCode.SUCCESS).result)


class NoticeManageView(APIView):

    @permAuth("teaching:admin:notice:list")
    def get(self, request: Request, *args, **kwargs):
        qs = TeachingNotice.objects.select_related('target_dept').all().order_by('-create_time')

        title = request.GET.get('title')
        if title:
            qs = qs.filter(title__contains=title)

        notice_type = request.GET.get('type')
        if notice_type:
            qs = qs.filter(type=notice_type)

        status = request.GET.get('status')
        if status:
            qs = qs.filter(status=status)

        paginator = StandardResultsSetPagination()
        data = paginator.paginate_queryset_count(qs, request, view=self, serializer=TeachingNoticeSerializer)
        return JsonResponse(ResultJson(ResultCode.SUCCESS, data=data).result)

    @permAuth("teaching:admin:notice:add")
    def post(self, request: Request, *args, **kwargs):
        data: dict = request.data
        user_info = request.headers.user_info
        data["createBy"] = user_info.get('user', {}).get('username', '')
        creator_id = user_info.get('user', {}).get('userId', '')

        target_dept = data.pop("target_dept", None)
        if target_dept:
            dept = SystemDept.objects.filter(id=target_dept).first()
            data["target_dept"] = dept

        creator = SystemUser.objects.filter(userId=creator_id).first()
        if creator:
            data["creator"] = creator

        TeachingNotice.objects.create(**data)
        return JsonResponse(ResultJson(ResultCode.SUCCESS).result)

    @permAuth("teaching:admin:notice:edit")
    def put(self, request: Request, *args, **kwargs):
        data: dict = request.data
        notice_id = data.pop("id", None)
        if not notice_id:
            return JsonResponse(ResultJson(ret=(500, '缺少id', None)).result)
        TeachingNotice.objects.filter(id=notice_id).update(**data)
        return JsonResponse(ResultJson(ResultCode.SUCCESS).result)


class NoticeDetailView(APIView):

    @permAuth("teaching:admin:notice:query")
    def get(self, request: Request, pk: str, *args, **kwargs):
        notice = TeachingNotice.objects.select_related('target_dept').filter(id=pk).first()
        if not notice:
            return JsonResponse(ResultJson(ret=(500, '通知不存在', None)).result)
        data = TeachingNoticeSerializer(instance=notice).data
        return JsonResponse(ResultJson(ResultCode.SUCCESS, data=data).result)

    @permAuth("teaching:admin:notice:remove")
    def delete(self, request: Request, pk: str, *args, **kwargs):
        ids = pk.split(',')
        TeachingNotice.objects.filter(id__in=ids).delete()
        return JsonResponse(ResultJson(ResultCode.SUCCESS).result)


class NoticePublishView(APIView):

    @permAuth("teaching:admin:notice:edit")
    def put(self, request: Request, pk: str, *args, **kwargs):
        updated = TeachingNotice.objects.filter(id=pk, status="0").update(
            status="1", publish_time=timezone.now()
        )
        if not updated:
            return JsonResponse(ResultJson(ret=(500, '发布失败，通知不存在或已发布', None)).result)
        return JsonResponse(ResultJson(ResultCode.SUCCESS).result)


class StudentImportView(APIView):

    @permAuth("teaching:admin:student:import")
    def post(self, request: Request, *args, **kwargs) -> JsonResponse:
        file = request.FILES.get("file")
        if not file:
            return JsonResponse(ResultJson(ret=(500, "请上传文件", None)).result)

        try:
            wb = load_workbook(file, read_only=True)
            ws = wb.active
        except Exception as e:
            logger.error("Excel parse error: %s", e)
            return JsonResponse(ResultJson(ret=(500, "文件解析失败", None)).result)

        dept_ids = set(SystemDept.objects.values_list("deptId", flat=True))
        existing_usernames = set(
            SystemUser.objects.filter(delFlag="0").values_list("username", flat=True)
        )

        default_pwd = HashCipher.md5(config.ENCRYPT_STRING + "123456")
        sex_map = {"0": "0", "1": "1", "2": "2", "男": "0", "女": "1"}

        success_count = 0
        error_list: list[str] = []
        total_count = 0

        for idx, row in enumerate(ws.iter_rows(min_row=2, values_only=True), start=2):
            total_count += 1
            try:
                username = str(row[0]).strip() if row[0] else ""
                nick_name = str(row[1]).strip() if row[1] else ""
                dept_id = str(row[2]).strip() if row[2] else ""
                sex_raw = str(row[3]).strip() if row[3] else "2"

                if not username:
                    error_list.append(f"第{idx}行: 学号为空")
                    continue

                if username in existing_usernames:
                    error_list.append(f"第{idx}行: 学号{username}已存在")
                    continue

                if dept_id and dept_id not in dept_ids:
                    error_list.append(f"第{idx}行: 学院ID{dept_id}不存在")
                    continue

                sex = sex_map.get(sex_raw, "2")

                user = SystemUser.objects.create(
                    userId=Sf.generate(),
                    username=username,
                    nickName=nick_name,
                    deptId=dept_id,
                    userType="02",
                    password=default_pwd,
                    sex=sex,
                )
                ensure_default_role_binding(user)
                existing_usernames.add(username)
                success_count += 1
            except Exception as e:
                logger.error("Import row %d error: %s", idx, e)
                error_list.append(f"第{idx}行: {e}")

        wb.close()
        return JsonResponse(ResultJson(ResultCode.SUCCESS, data={
            "total_count": total_count,
            "success_count": success_count,
            "error_list": error_list,
        }).result)


class TeacherImportView(APIView):

    @permAuth("teaching:admin:teacher:import")
    def post(self, request: Request, *args, **kwargs) -> JsonResponse:
        file = request.FILES.get("file")
        if not file:
            return JsonResponse(ResultJson(ret=(500, "请上传文件", None)).result)

        try:
            wb = load_workbook(file, read_only=True)
            ws = wb.active
        except Exception as e:
            logger.error("Excel parse error: %s", e)
            return JsonResponse(ResultJson(ret=(500, "文件解析失败", None)).result)

        dept_map = {d.deptName: d.deptId for d in SystemDept.objects.all()}
        existing_usernames = set(
            SystemUser.objects.filter(delFlag="0").values_list("username", flat=True)
        )
        default_pwd = HashCipher.md5(config.ENCRYPT_STRING + "123456")
        sex_map = {"男": "0", "女": "1", "0": "0", "1": "1", "2": "2"}

        success_count = 0
        error_list: list[str] = []

        for idx, row in enumerate(ws.iter_rows(min_row=2, values_only=True), start=2):
            try:
                username = str(row[0]).strip() if row[0] else ""
                nick_name = str(row[1]).strip() if row[1] else ""
                dept_name = str(row[2]).strip() if row[2] else ""
                sex_raw = str(row[3]).strip() if len(row) > 3 and row[3] else "2"

                if not username:
                    error_list.append(f"第{idx}行: 工号为空")
                    continue
                if username in existing_usernames:
                    error_list.append(f"第{idx}行: 工号{username}已存在")
                    continue

                dept_id = dept_map.get(dept_name, "")
                sex = sex_map.get(sex_raw, "2")

                user = SystemUser.objects.create(
                    userId=Sf.generate(),
                    username=username,
                    nickName=nick_name,
                    deptId=dept_id,
                    userType="01",
                    password=default_pwd,
                    sex=sex,
                )
                ensure_default_role_binding(user)
                existing_usernames.add(username)
                success_count += 1
            except Exception as e:
                logger.error("Import row %d error: %s", idx, e)
                error_list.append(f"第{idx}行: {e}")

        wb.close()
        return JsonResponse(ResultJson(ResultCode.SUCCESS, data={
            "success": success_count,
            "fail": len(error_list),
            "failDetail": error_list,
        }).result)


class TeacherExportView(APIView):

    @permAuth("teaching:admin:teacher:export")
    def _build_response(self):
        import pandas as pd

        qs = SystemUser.objects.filter(userType="01", delFlag="0").select_related()
        dept_map = {str(d.deptId): d.deptName for d in SystemDept.objects.all()}

        rows = []
        for u in qs:
            rows.append([
                u.username,
                u.nickName,
                dept_map.get(str(u.deptId), ''),
                u.create_time.strftime('%Y-%m-%d %H:%M:%S') if u.create_time else '',
            ])

        df = pd.DataFrame(rows, columns=['工号', '姓名', '院系', '创建时间'])
        buf = io.BytesIO()
        df.to_excel(buf, index=False, engine='openpyxl')
        buf.seek(0)

        response = HttpResponse(buf.getvalue(), content_type='application/vnd.ms-excel')
        response['Content-Disposition'] = 'attachment; filename=teacher_list.xlsx'
        return response

    @permAuth("teaching:admin:teacher:export")
    def get(self, request: Request, *args, **kwargs):
        return self._build_response()

    @permAuth("teaching:admin:teacher:export")
    def post(self, request: Request, *args, **kwargs):
        return self._build_response()
