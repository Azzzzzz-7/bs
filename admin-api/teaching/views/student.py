from django.http.response import JsonResponse
from rest_framework.request import Request
from rest_framework.views import APIView

from teaching.models import StudentCourse, Score, TeachingTask, Homework, HomeworkSubmission
from web.models import SystemUser
from teaching.serializers import StudentCourseSerializer, ScoreSerializer, TeachingTaskSerializer, StudentHomeworkListSerializer
from utils.myResFormat import ResultJson, ResultCode
from web.paginator import StandardResultsSetPagination
from web.system.views import permAuth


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

        qs = Score.objects.filter(student__userId=userId).select_related('task', 'task__course')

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

    @permAuth("teaching:student:homework:submit")
    def post(self, request: Request, *args, **kwargs):
        user_info = request.headers.user_info
        userId = user_info.get('user', {}).get('userId', '')

        student = SystemUser.objects.filter(userId=userId).first()
        if not student:
            return JsonResponse(ResultJson(ret=(500, '学生信息不存在', None)).result)

        homeworkId = request.data.get('homeworkId')
        content = request.data.get('content', '')
        file_url = request.data.get('file_url', '')

        if not homeworkId:
            return JsonResponse(ResultJson(ret=(500, '缺少homeworkId', None)).result)

        hw = Homework.objects.filter(id=homeworkId).first()
        if not hw:
            return JsonResponse(ResultJson(ret=(500, '作业不存在', None)).result)

        if not StudentCourse.objects.filter(task=hw.task, student=student).exists():
            return JsonResponse(ResultJson(ret=(500, '您未选修该课程', None)).result)

        sub, created = HomeworkSubmission.objects.update_or_create(
            homework=hw, student=student,
            defaults={'content': content, 'file_url': file_url}
        )

        return JsonResponse(ResultJson(ResultCode.SUCCESS).result)
