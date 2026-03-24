import os
import uuid
from datetime import datetime

from django.conf import settings
from django.http.response import JsonResponse
from rest_framework.request import Request
from rest_framework.views import APIView

from teaching.models import StudentCourse, Score, TeachingTask, Homework, HomeworkSubmission
from web.models import SystemUser
from teaching.serializers import StudentCourseSerializer, ScoreSerializer, TeachingTaskSerializer, StudentHomeworkListSerializer
from teaching.utils.score_records import ensure_student_score_records
from utils.myResFormat import ResultJson, ResultCode
from web.paginator import StandardResultsSetPagination
from web.system.views import permAuth

HOMEWORK_UPLOAD_DIR = os.path.join(settings.MEDIA_ROOT, 'homework')
os.makedirs(HOMEWORK_UPLOAD_DIR, exist_ok=True)


class MyCourseView(APIView):

    @permAuth("teaching:student:course:list")
    def get(self, request: Request, *args, **kwargs):
        user_info = request.headers.user_info
        userId = user_info.get('user', {}).get('userId', '')

        qs = StudentCourse.objects.filter(student__userId=userId).select_related(
            'task', 'task__course', 'task__teacher'
        )

        semester = request.GET.get('semester')
        if semester:
            qs = qs.filter(task__semester=semester)

        paginator = StandardResultsSetPagination()
        data = paginator.paginate_queryset_count(qs, request, view=self, serializer=StudentCourseSerializer)
        return JsonResponse(ResultJson(ResultCode.SUCCESS, data=data).result)


class MyScoreView(APIView):

    @permAuth("teaching:student:score:list")
    def get(self, request: Request, *args, **kwargs):
        user_info = request.headers.user_info
        userId = user_info.get('user', {}).get('userId', '')

        student = SystemUser.objects.filter(userId=userId).first()
        if not student:
            return JsonResponse(ResultJson(ret=(500, '瀛︾敓淇℃伅涓嶅瓨鍦?, None)).result)

        ensure_student_score_records(student)

        qs = Score.objects.filter(student=student).select_related('task', 'task__course').order_by('-task__semester', 'task__course__code')

        semester = request.GET.get('semester')
        if semester:
            qs = qs.filter(task__semester=semester)

        paginator = StandardResultsSetPagination()
        data = paginator.paginate_queryset_count(qs, request, view=self, serializer=ScoreSerializer)
        return JsonResponse(ResultJson(ResultCode.SUCCESS, data=data).result)


class AvailableCourseView(APIView):

    @permAuth("teaching:student:course:select")
    def get(self, request: Request, *args, **kwargs):
        qs = TeachingTask.objects.select_related('course', 'teacher').all()

        semester = request.GET.get('semester')
        if semester:
            qs = qs.filter(semester=semester)

        course_name = request.GET.get('courseName')
        if course_name:
            qs = qs.filter(course__name__contains=course_name)

        paginator = StandardResultsSetPagination()
        data = paginator.paginate_queryset_count(qs, request, view=self, serializer=TeachingTaskSerializer)
        return JsonResponse(ResultJson(ResultCode.SUCCESS, data=data).result)


class StudentSelectCourseView(APIView):

    @permAuth("teaching:student:course:select")
    def post(self, request: Request, *args, **kwargs):
        user_info = request.headers.user_info
        userId = user_info.get('user', {}).get('userId', '')

        taskId = request.data.get('taskId')
        if not taskId:
            return JsonResponse(ResultJson(ret=(500, '缺少参数taskId', None)).result)

        task = TeachingTask.objects.filter(id=taskId).first()
        if not task:
            return JsonResponse(ResultJson(ret=(500, '教学任务不存在', None)).result)

        student = SystemUser.objects.filter(userId=userId).first()
        if not student:
            return JsonResponse(ResultJson(ret=(500, '学生信息不存在', None)).result)

        if StudentCourse.objects.filter(task=task, student=student).exists():
            return JsonResponse(ResultJson(ret=(500, '您已选修过该课程', None)).result)

        StudentCourse.objects.create(task=task, student=student)
        Score.objects.create(task=task, student=student)

        return JsonResponse(ResultJson(ResultCode.SUCCESS).result)


class StudentHomeworkView(APIView):

    @permAuth("teaching:student:homework:list")
    def get(self, request: Request, *args, **kwargs):
        user_info = request.headers.user_info
        userId = user_info.get('user', {}).get('userId', '')

        student = SystemUser.objects.filter(userId=userId).first()
        if not student:
            return JsonResponse(ResultJson(ret=(500, '学生信息不存在', None)).result)

        task_ids = StudentCourse.objects.filter(student=student).values_list('task_id', flat=True)
        qs = Homework.objects.filter(task_id__in=task_ids).select_related('task', 'task__course').order_by('-deadline')

        taskId = request.GET.get('taskId')
        if taskId:
            qs = qs.filter(task_id=taskId)

        paginator = StandardResultsSetPagination()
        page_qs = paginator.paginate_queryset(qs, request, view=self)
        ser = StudentHomeworkListSerializer(page_qs, many=True, context={'student': student})
        data = {"data": ser.data, "total": paginator.page.paginator.count}
        return JsonResponse(ResultJson(ResultCode.SUCCESS, data=data).result)


class StudentSubmitHomeworkView(APIView):

    @staticmethod
    def _save_homework_file(upload_file) -> str:
        ext = os.path.splitext(upload_file.name)[1]
        filename = f"{uuid.uuid4().hex}{ext}"
        date_dir = datetime.now().strftime('%Y%m%d')
        save_dir = os.path.join(HOMEWORK_UPLOAD_DIR, date_dir)
        os.makedirs(save_dir, exist_ok=True)
        save_path = os.path.join(save_dir, filename)

        with open(save_path, 'wb') as f:
            for chunk in upload_file.chunks():
                f.write(chunk)

        return f'/media/homework/{date_dir}/{filename}'

    @staticmethod
    def _delete_homework_file(file_url: str) -> None:
        if not file_url or not file_url.startswith('/media/homework/'):
            return

        media_root = os.path.abspath(settings.MEDIA_ROOT)
        relative_path = file_url[len('/media/'):]
        file_path = os.path.abspath(os.path.join(media_root, relative_path))
        if os.path.commonpath([media_root, file_path]) != media_root:
            return
        if os.path.isfile(file_path):
            os.remove(file_path)

    @permAuth("teaching:student:homework:submit")
    def post(self, request: Request, *args, **kwargs):
        user_info = request.headers.user_info
        userId = user_info.get('user', {}).get('userId', '')

        student = SystemUser.objects.filter(userId=userId).first()
        if not student:
            return JsonResponse(ResultJson(ret=(500, '学生信息不存在', None)).result)

        homeworkId = request.data.get('homeworkId')
        content = request.data.get('content', '')

        if not homeworkId:
            return JsonResponse(ResultJson(ret=(500, '缺少homeworkId', None)).result)

        hw = Homework.objects.filter(id=homeworkId).first()
        if not hw:
            return JsonResponse(ResultJson(ret=(500, '作业不存在', None)).result)

        if not StudentCourse.objects.filter(task=hw.task, student=student).exists():
            return JsonResponse(ResultJson(ret=(500, '您未选修该课程', None)).result)

        old_submission = HomeworkSubmission.objects.filter(homework=hw, student=student).first()
        old_file_url = old_submission.file_url if old_submission else ''
        file_url = request.data.get('file_url', old_file_url)
        upload_file = request.FILES.get('file')

        if upload_file:
            file_url = self._save_homework_file(upload_file)

        HomeworkSubmission.objects.update_or_create(
            homework=hw, student=student,
            defaults={'content': content, 'file_url': file_url}
        )

        if old_file_url and old_file_url != file_url:
            self._delete_homework_file(old_file_url)

        return JsonResponse(ResultJson(ResultCode.SUCCESS).result)
