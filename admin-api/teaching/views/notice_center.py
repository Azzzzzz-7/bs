from django.db import transaction
from django.db.models import DateTimeField, F, OuterRef, Q, Subquery
from django.http.response import JsonResponse
from django.utils import timezone
from django.utils.html import strip_tags
from rest_framework.request import Request
from rest_framework.views import APIView

from teaching.models import NoticeReadLog, TeachingNotice, TeachingTask
from teaching.serializers import NoticeRecipientSerializer, TeachingNoticeSerializer
from teaching.utils.notice_access import (
    annotate_created_notice_stats,
    annotate_notice_read_state,
    get_notice_target_students_queryset,
    get_student_notice_queryset,
    get_teacher_created_notice_queryset,
    get_teacher_notice_queryset,
    student_can_access_notice,
    teacher_can_access_notice,
)
from utils.myResFormat import ResultCode, ResultJson
from web.models import SystemUser
from web.paginator import StandardResultsSetPagination
from web.system.views import permAuth


def _get_teacher(request: Request):
    user_info = request.headers.user_info
    user_id = user_info.get("user", {}).get("userId", "")
    return SystemUser.objects.filter(userId=user_id).first()


def _get_student(request: Request):
    user_info = request.headers.user_info
    user_id = user_info.get("user", {}).get("userId", "")
    return SystemUser.objects.filter(userId=user_id).first()


def _mark_notice_read(user, notice_id):
    _, created = NoticeReadLog.objects.get_or_create(notice_id=notice_id, user=user)
    if created:
        TeachingNotice.objects.filter(id=notice_id).update(read_count=F("read_count") + 1)


def _validate_notice_payload(data: dict):
    task_id = data.get("target_task")
    if not task_id:
        return "请选择关联的教学任务"

    title = str(data.get("title", "")).strip()
    content = data.get("content", "") or ""
    plain_text = strip_tags(str(content)).replace("&nbsp;", " ").strip()

    if not title:
        return "请输入通知标题"
    if not plain_text:
        return "请输入通知内容"

    return ""


class TeacherNoticeView(APIView):

    @permAuth("teaching:teacher:notice:list")
    def get(self, request: Request, *args, **kwargs):
        teacher = _get_teacher(request)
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

        if scope == "created":
            task_id = request.GET.get("taskId")
            if task_id:
                qs = qs.filter(target_task_id=task_id)

            status = request.GET.get("status")
            if status:
                qs = qs.filter(status=status)

        paginator = StandardResultsSetPagination()
        data = paginator.paginate_queryset_count(qs, request, view=self, serializer=TeachingNoticeSerializer)
        if scope == "created":
            annotate_created_notice_stats(data.get("data", []))
        else:
            annotate_notice_read_state(data.get("data", []), teacher)
        return JsonResponse(ResultJson(ResultCode.SUCCESS, data=data).result)

    @permAuth("teaching:teacher:notice:list")
    def post(self, request: Request, *args, **kwargs):
        teacher = _get_teacher(request)
        if not teacher:
            return JsonResponse(ResultJson(ret=(500, "教师信息不存在", None)).result)

        data: dict = request.data
        error_message = _validate_notice_payload(data)
        if error_message:
            return JsonResponse(ResultJson(ret=(500, error_message, None)).result)

        task = TeachingTask.objects.filter(id=data.get("target_task"), teacher=teacher).first()
        if not task:
            return JsonResponse(ResultJson(ret=(500, "该教学任务不存在或不属于您", None)).result)

        TeachingNotice.objects.create(
            title=str(data.get("title", "")).strip(),
            content=data.get("content", "") or "",
            type=data.get("type", "1"),
            priority=data.get("priority", "L"),
            creator=teacher,
            target_task=task,
            status="1",
            publish_time=timezone.now(),
            createBy=teacher.username,
        )
        return JsonResponse(ResultJson(ResultCode.SUCCESS).result)


class TeacherNoticeRevokeView(APIView):

    @permAuth("teaching:teacher:notice:list")
    def post(self, request: Request, noticeId: str, *args, **kwargs):
        teacher = _get_teacher(request)
        if not teacher:
            return JsonResponse(ResultJson(ret=(500, "教师信息不存在", None)).result)

        notice = TeachingNotice.objects.filter(id=noticeId, creator=teacher).first()
        if not notice:
            return JsonResponse(ResultJson(ret=(500, "通知不存在或无权操作", None)).result)
        if notice.status != "1":
            return JsonResponse(ResultJson(ret=(500, "仅已发送通知支持撤回", None)).result)

        TeachingNotice.objects.filter(id=notice.id).update(status="2")
        return JsonResponse(ResultJson(ResultCode.SUCCESS).result)


class TeacherNoticeResendView(APIView):

    @permAuth("teaching:teacher:notice:list")
    def post(self, request: Request, noticeId: str, *args, **kwargs):
        teacher = _get_teacher(request)
        if not teacher:
            return JsonResponse(ResultJson(ret=(500, "教师信息不存在", None)).result)

        notice = TeachingNotice.objects.filter(id=noticeId, creator=teacher).first()
        if not notice:
            return JsonResponse(ResultJson(ret=(500, "通知不存在或无权操作", None)).result)
        if notice.status == "1":
            return JsonResponse(ResultJson(ret=(500, "通知已处于发送状态，无需再次发送", None)).result)
        if not notice.target_task_id:
            return JsonResponse(ResultJson(ret=(500, "通知缺少关联课程，无法再次发送", None)).result)

        with transaction.atomic():
            NoticeReadLog.objects.filter(notice=notice).delete()
            TeachingNotice.objects.filter(id=notice.id).update(
                status="1",
                publish_time=timezone.now(),
                read_count=0,
            )

        return JsonResponse(ResultJson(ResultCode.SUCCESS).result)


class TeacherNoticeReadStatusView(APIView):

    @permAuth("teaching:teacher:notice:list")
    def get(self, request: Request, noticeId: str, *args, **kwargs):
        teacher = _get_teacher(request)
        if not teacher:
            return JsonResponse(ResultJson(ret=(500, "教师信息不存在", None)).result)

        notice = TeachingNotice.objects.select_related(
            "target_task", "target_task__course"
        ).filter(id=noticeId, creator=teacher).first()
        if not notice:
            return JsonResponse(ResultJson(ret=(500, "通知不存在或无权访问", None)).result)

        read_time_subquery = NoticeReadLog.objects.filter(
            notice_id=notice.id,
            user_id=OuterRef("student_id"),
        ).values("read_time")[:1]

        qs = get_notice_target_students_queryset(notice).annotate(
            read_time=Subquery(read_time_subquery, output_field=DateTimeField())
        )

        keyword = request.GET.get("keyword")
        if keyword:
            qs = qs.filter(
                Q(student__nickName__icontains=keyword) |
                Q(student__username__icontains=keyword) |
                Q(student__phone__icontains=keyword) |
                Q(student__email__icontains=keyword)
            )

        read_status = request.GET.get("readStatus")
        if read_status == "1":
            qs = qs.filter(read_time__isnull=False)
        elif read_status == "0":
            qs = qs.filter(read_time__isnull=True)

        paginator = StandardResultsSetPagination()
        data = paginator.paginate_queryset_count(qs, request, view=self, serializer=NoticeRecipientSerializer)

        summary = TeachingNoticeSerializer(instance=notice).data
        annotate_created_notice_stats([summary])
        data["summary"] = summary
        return JsonResponse(ResultJson(ResultCode.SUCCESS, data=data).result)


class StudentNoticeView(APIView):

    @permAuth("teaching:student:notice:list")
    def get(self, request: Request, *args, **kwargs):
        student = _get_student(request)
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


class StudentNoticeSummaryView(APIView):

    @permAuth("teaching:student:notice:list")
    def get(self, request: Request, *args, **kwargs):
        student = _get_student(request)
        if not student:
            return JsonResponse(ResultJson(ret=(500, "学生信息不存在", None)).result)

        notice_qs = get_student_notice_queryset(student)
        unread_qs = notice_qs.exclude(noticereadlog__user=student).distinct()

        recent_unread = TeachingNoticeSerializer(list(unread_qs[:5]), many=True).data
        recent = TeachingNoticeSerializer(list(notice_qs[:5]), many=True).data
        annotate_notice_read_state(recent_unread, student)
        annotate_notice_read_state(recent, student)

        return JsonResponse(ResultJson(ResultCode.SUCCESS, data={
            "unread_count": unread_qs.count(),
            "recent_unread": recent_unread,
            "recent": recent,
        }).result)


class TeacherNoticeReadView(APIView):

    @permAuth("teaching:teacher:notice:list")
    def post(self, request: Request, *args, **kwargs):
        teacher = _get_teacher(request)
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
        student = _get_student(request)
        if not student:
            return JsonResponse(ResultJson(ret=(500, "学生信息不存在", None)).result)

        notice_id = request.data.get("noticeId")
        if not notice_id:
            return JsonResponse(ResultJson(ret=(500, "缺少 noticeId", None)).result)

        if not student_can_access_notice(student, notice_id):
            return JsonResponse(ResultJson(ret=(500, "通知不存在或无权访问", None)).result)

        _mark_notice_read(student, notice_id)
        return JsonResponse(ResultJson(ResultCode.SUCCESS).result)
