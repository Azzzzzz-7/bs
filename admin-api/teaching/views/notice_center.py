from django.db.models import F
from django.http.response import JsonResponse
from django.utils import timezone
from rest_framework.request import Request
from rest_framework.views import APIView

from teaching.models import NoticeReadLog, TeachingNotice, TeachingTask
from teaching.serializers import TeachingNoticeSerializer
from teaching.utils.notice_access import (
    annotate_notice_read_state,
    get_student_notice_queryset,
    get_teacher_created_notice_queryset,
    get_teacher_notice_queryset,
    student_can_access_notice,
    teacher_can_access_notice,
)
from utils.myResFormat import ResultJson, ResultCode
from web.models import SystemUser
from web.paginator import StandardResultsSetPagination
from web.system.views import permAuth


def _mark_notice_read(user, notice_id):
    _, created = NoticeReadLog.objects.get_or_create(notice_id=notice_id, user=user)
    if created:
        TeachingNotice.objects.filter(id=notice_id).update(read_count=F("read_count") + 1)


class TeacherNoticeView(APIView):

    @permAuth("teaching:teacher:notice:list")
    def get(self, request: Request, *args, **kwargs):
        user_info = request.headers.user_info
        user_id = user_info.get("user", {}).get("userId", "")
        teacher = SystemUser.objects.filter(userId=user_id).first()
        if not teacher:
            return JsonResponse(ResultJson(ret=(500, "教师信息不存在", None)).result)

        scope = request.GET.get("scope")
        qs = get_teacher_created_notice_queryset(teacher) if scope == "created" else get_teacher_notice_queryset(teacher)

        title = request.GET.get("title")
        if title:
            qs = qs.filter(title__contains=title)

        notice_type = request.GET.get("type")
        if notice_type:
            qs = qs.filter(type=notice_type)

        task_id = request.GET.get("taskId")
        if task_id and scope == "created":
            qs = qs.filter(target_task_id=task_id)

        paginator = StandardResultsSetPagination()
        data = paginator.paginate_queryset_count(qs, request, view=self, serializer=TeachingNoticeSerializer)
        if scope != "created":
            annotate_notice_read_state(data.get("data", []), teacher)
        return JsonResponse(ResultJson(ResultCode.SUCCESS, data=data).result)

    @permAuth("teaching:teacher:notice:add")
    def post(self, request: Request, *args, **kwargs):
        user_info = request.headers.user_info
        user_id = user_info.get("user", {}).get("userId", "")
        teacher = SystemUser.objects.filter(userId=user_id).first()
        if not teacher:
            return JsonResponse(ResultJson(ret=(500, "教师信息不存在", None)).result)

        data: dict = request.data
        task_id = data.get("target_task")
        if not task_id:
            return JsonResponse(ResultJson(ret=(500, "请选择关联的教学任务", None)).result)

        task = TeachingTask.objects.filter(id=task_id, teacher=teacher).first()
        if not task:
            return JsonResponse(ResultJson(ret=(500, "该教学任务不存在或不属于您", None)).result)

        TeachingNotice.objects.create(
            title=data.get("title", ""),
            content=data.get("content", ""),
            type=data.get("type", "1"),
            priority=data.get("priority", "L"),
            creator=teacher,
            target_task=task,
            status="1",
            publish_time=timezone.now(),
            createBy=teacher.username,
        )
        return JsonResponse(ResultJson(ResultCode.SUCCESS).result)


class StudentNoticeView(APIView):

    @permAuth("teaching:student:notice:list")
    def get(self, request: Request, *args, **kwargs):
        user_info = request.headers.user_info
        user_id = user_info.get("user", {}).get("userId", "")
        student = SystemUser.objects.filter(userId=user_id).first()
        if not student:
            return JsonResponse(ResultJson(ret=(500, "学生信息不存在", None)).result)

        qs = get_student_notice_queryset(student)

        title = request.GET.get("title")
        if title:
            qs = qs.filter(title__contains=title)

        notice_type = request.GET.get("type")
        if notice_type:
            qs = qs.filter(type=notice_type)

        task_id = request.GET.get("taskId")
        if task_id:
            qs = qs.filter(target_task_id=task_id)

        paginator = StandardResultsSetPagination()
        data = paginator.paginate_queryset_count(qs, request, view=self, serializer=TeachingNoticeSerializer)
        annotate_notice_read_state(data.get("data", []), student)
        return JsonResponse(ResultJson(ResultCode.SUCCESS, data=data).result)


class TeacherNoticeReadView(APIView):

    @permAuth("teaching:teacher:notice:list")
    def post(self, request: Request, *args, **kwargs):
        user_info = request.headers.user_info
        user_id = user_info.get("user", {}).get("userId", "")
        teacher = SystemUser.objects.filter(userId=user_id).first()
        if not teacher:
            return JsonResponse(ResultJson(ret=(500, "教师信息不存在", None)).result)

        notice_id = request.data.get("noticeId")
        if not notice_id:
            return JsonResponse(ResultJson(ret=(500, "缺少 noticeId", None)).result)

        if not teacher_can_access_notice(teacher, notice_id):
            return JsonResponse(ResultJson(ret=(500, "通知不存在或无权访问", None)).result)

        _mark_notice_read(teacher, notice_id)
        return JsonResponse(ResultJson(ResultCode.SUCCESS).result)


class StudentNoticeReadView(APIView):

    @permAuth("teaching:student:notice:list")
    def post(self, request: Request, *args, **kwargs):
        user_info = request.headers.user_info
        user_id = user_info.get("user", {}).get("userId", "")
        student = SystemUser.objects.filter(userId=user_id).first()
        if not student:
            return JsonResponse(ResultJson(ret=(500, "学生信息不存在", None)).result)

        notice_id = request.data.get("noticeId")
        if not notice_id:
            return JsonResponse(ResultJson(ret=(500, "缺少 noticeId", None)).result)

        if not student_can_access_notice(student, notice_id):
            return JsonResponse(ResultJson(ret=(500, "通知不存在或无权访问", None)).result)

        _mark_notice_read(student, notice_id)
        return JsonResponse(ResultJson(ResultCode.SUCCESS).result)
