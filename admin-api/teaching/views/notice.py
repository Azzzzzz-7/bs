from datetime import datetime

from django.db.models import Q, F
from django.http.response import JsonResponse
from django.utils import timezone
from rest_framework.request import Request
from rest_framework.views import APIView

from teaching.models import TeachingNotice, TeachingTask, StudentCourse, NoticeReadLog
from teaching.serializers import TeachingNoticeSerializer
from utils.myResFormat import ResultJson, ResultCode
from web.models import SystemUser
from web.paginator import StandardResultsSetPagination
from web.system.views import permAuth


class TeacherNoticeView(APIView):

    @permAuth("teaching:teacher:notice:list")
    def get(self, request: Request, *args, **kwargs):
        user_info = request.headers.user_info
        userId = user_info.get('user', {}).get('userId', '')
        teacher = SystemUser.objects.filter(userId=userId).first()
        if not teacher:
            return JsonResponse(ResultJson(ret=(500, '教师信息不存在', None)).result)

        qs = TeachingNotice.objects.filter(creator=teacher).select_related(
            'target_dept', 'creator', 'target_task', 'target_task__course'
        ).filter(
            Q(expire_time__isnull=True) | Q(expire_time__gt=datetime.now())
        ).order_by('-create_time')

        taskId = request.GET.get('taskId')
        if taskId:
            qs = qs.filter(target_task_id=taskId)

        paginator = StandardResultsSetPagination()
        data = paginator.paginate_queryset_count(qs, request, view=self, serializer=TeachingNoticeSerializer)
        return JsonResponse(ResultJson(ResultCode.SUCCESS, data=data).result)

    @permAuth("teaching:teacher:notice:add")
    def post(self, request: Request, *args, **kwargs):
        user_info = request.headers.user_info
        userId = user_info.get('user', {}).get('userId', '')
        teacher = SystemUser.objects.filter(userId=userId).first()
        if not teacher:
            return JsonResponse(ResultJson(ret=(500, '教师信息不存在', None)).result)

        data: dict = request.data
        task_id = data.get("target_task")
        if not task_id:
            return JsonResponse(ResultJson(ret=(500, '请选择关联的教学任务', None)).result)

        task = TeachingTask.objects.filter(id=task_id, teacher=teacher).first()
        if not task:
            return JsonResponse(ResultJson(ret=(500, '该教学任务不存在或不属于您', None)).result)

        TeachingNotice.objects.create(
            title=data.get("title", ""),
            content=data.get("content", ""),
            type=data.get("type", "1"),
            priority=data.get("priority", "L"),
            creator=teacher,
            target_task=task,
            status="1",
            publish_time=datetime.now(),
            createBy=teacher.username,
        )
        return JsonResponse(ResultJson(ResultCode.SUCCESS).result)


class StudentNoticeView(APIView):

    @permAuth("teaching:student:notice:list")
    def get(self, request: Request, *args, **kwargs):
        user_info = request.headers.user_info
        userId = user_info.get('user', {}).get('userId', '')
        student = SystemUser.objects.filter(userId=userId).first()
        if not student:
            return JsonResponse(ResultJson(ret=(500, '学生信息不存在', None)).result)

        my_task_ids = list(
            StudentCourse.objects.filter(student=student).values_list('task_id', flat=True)
        )

        qs = TeachingNotice.objects.filter(
            Q(target_task__isnull=True, status="1") |
            Q(target_task_id__in=my_task_ids, status="1")
        ).filter(
            Q(expire_time__isnull=True) | Q(expire_time__gt=datetime.now())
        ).select_related(
            'target_dept', 'creator', 'target_task', 'target_task__course'
        ).order_by('-publish_time')

        taskId = request.GET.get('taskId')
        if taskId:
            qs = qs.filter(target_task_id=taskId)

        paginator = StandardResultsSetPagination()
        data = paginator.paginate_queryset_count(qs, request, view=self, serializer=TeachingNoticeSerializer)

        notice_ids = [item['id'] for item in data.get('data', [])]
        read_ids = set(
            NoticeReadLog.objects.filter(user=student, notice_id__in=notice_ids).values_list('notice_id', flat=True)
        )
        for item in data.get('data', []):
            item['is_read'] = item['id'] in read_ids

        return JsonResponse(ResultJson(ResultCode.SUCCESS, data=data).result)


class NoticeReadView(APIView):

    @permAuth("teaching:student:notice:list")
    def post(self, request: Request, *args, **kwargs):
        user_info = request.headers.user_info
        userId = user_info.get('user', {}).get('userId', '')
        user = SystemUser.objects.filter(userId=userId).first()
        if not user:
            return JsonResponse(ResultJson(ret=(500, '用户不存在', None)).result)

        noticeId = request.data.get('noticeId')
        if not noticeId:
            return JsonResponse(ResultJson(ret=(500, '缺少noticeId', None)).result)

        _, created = NoticeReadLog.objects.get_or_create(notice_id=noticeId, user=user)
        if created:
            TeachingNotice.objects.filter(id=noticeId).update(read_count=F('read_count') + 1)

        return JsonResponse(ResultJson(ResultCode.SUCCESS).result)
