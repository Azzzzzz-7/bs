import os
import uuid
from datetime import datetime

from django.conf import settings
from django.db.models import F, Q
from django.http.response import JsonResponse
from rest_framework.request import Request
from rest_framework.views import APIView

from teaching.models import TeachingMaterial, TeachingTask, StudentCourse, MaterialLog
from teaching.serializers import MaterialSerializer
from teaching.utils.algorithm import UserCF
from utils.myResFormat import ResultJson, ResultCode
from web.paginator import StandardResultsSetPagination
from web.system.views import permAuth

UPLOAD_DIR = os.path.join(settings.BASE_DIR, 'media', 'material')
os.makedirs(UPLOAD_DIR, exist_ok=True)


class TeacherMaterialView(APIView):

    @permAuth("teaching:teacher:material:list")
    def get(self, request: Request, *args, **kwargs):
        user_info = request.headers.user_info
        userId = user_info.get('user', {}).get('userId', '')

        qs = TeachingMaterial.objects.filter(
            task__teacher__userId=userId
        ).select_related('task', 'task__course', 'task__teacher')

        taskId = request.GET.get('taskId')
        if taskId:
            qs = qs.filter(task_id=taskId)

        mat_type = request.GET.get('type')
        if mat_type:
            qs = qs.filter(type=mat_type)

        paginator = StandardResultsSetPagination()
        data = paginator.paginate_queryset_count(qs, request, view=self, serializer=MaterialSerializer)
        return JsonResponse(ResultJson(ResultCode.SUCCESS, data=data).result)

    @permAuth("teaching:teacher:material:add")
    def post(self, request: Request, *args, **kwargs):
        user_info = request.headers.user_info
        userId = user_info.get('user', {}).get('userId', '')

        taskId = request.POST.get('taskId') or request.data.get('taskId')
        title = request.POST.get('title') or request.data.get('title', '')
        mat_type = request.POST.get('type') or request.data.get('type', '1')

        task = TeachingTask.objects.filter(id=taskId, teacher__userId=userId).first()
        if not task:
            return JsonResponse(ResultJson(ret=(500, '任务不存在或无权操作', None)).result)

        file = request.FILES.get('file')
        if not file:
            return JsonResponse(ResultJson(ret=(500, '请上传文件', None)).result)

        size = file.size
        if size < 1024:
            file_size = f"{size}B"
        elif size < 1024 * 1024:
            file_size = f"{size / 1024:.1f}KB"
        else:
            file_size = f"{size / (1024 * 1024):.1f}MB"

        ext = os.path.splitext(file.name)[1]
        filename = f"{uuid.uuid4().hex}{ext}"
        date_dir = datetime.now().strftime('%Y%m%d')
        save_dir = os.path.join(UPLOAD_DIR, date_dir)
        os.makedirs(save_dir, exist_ok=True)
        save_path = os.path.join(save_dir, filename)

        with open(save_path, 'wb') as f:
            for chunk in file.chunks():
                f.write(chunk)

        file_url = f'/media/material/{date_dir}/{filename}'

        permission_type = request.POST.get('permission_type') or request.data.get('permission_type', '1')

        TeachingMaterial.objects.create(
            task=task, title=title or file.name,
            file_url=file_url, file_size=file_size, type=mat_type,
            permission_type=permission_type
        )
        return JsonResponse(ResultJson(ResultCode.SUCCESS).result)

    @permAuth("teaching:teacher:material:add")
    def put(self, request: Request, *args, **kwargs):
        user_info = request.headers.user_info
        userId = user_info.get('user', {}).get('userId', '')

        data: dict = request.data
        pk = data.get('id')
        if not pk:
            return JsonResponse(ResultJson(ret=(500, '缺少id', None)).result)

        mat = TeachingMaterial.objects.filter(id=pk, task__teacher__userId=userId).first()
        if not mat:
            return JsonResponse(ResultJson(ret=(500, '资料不存在或无权操作', None)).result)

        update_fields = {}
        for k in ('title', 'type', 'permission_type'):
            if k in data:
                update_fields[k] = data[k]
        if update_fields:
            TeachingMaterial.objects.filter(id=pk).update(**update_fields)
        return JsonResponse(ResultJson(ResultCode.SUCCESS).result)


class TeacherMaterialDetailView(APIView):

    @permAuth("teaching:teacher:material:remove")
    def delete(self, request: Request, pk: str, *args, **kwargs):
        user_info = request.headers.user_info
        userId = user_info.get('user', {}).get('userId', '')
        ids = pk.split(',')
        TeachingMaterial.objects.filter(id__in=ids, task__teacher__userId=userId).delete()
        return JsonResponse(ResultJson(ResultCode.SUCCESS).result)


class StudentMaterialView(APIView):

    @permAuth("teaching:student:material:list")
    def get(self, request: Request, *args, **kwargs):
        user_info = request.headers.user_info
        userId = user_info.get('user', {}).get('userId', '')

        my_task_ids = StudentCourse.objects.filter(
            student__userId=userId
        ).values_list('task_id', flat=True)

        qs = TeachingMaterial.objects.filter(
            Q(task_id__in=my_task_ids) | Q(permission_type='0')
        ).select_related('task', 'task__course', 'task__teacher').distinct()

        taskId = request.GET.get('taskId')
        if taskId:
            qs = qs.filter(task_id=taskId)

        mat_type = request.GET.get('type')
        if mat_type:
            qs = qs.filter(type=mat_type)

        paginator = StandardResultsSetPagination()
        data = paginator.paginate_queryset_count(qs, request, view=self, serializer=MaterialSerializer)
        return JsonResponse(ResultJson(ResultCode.SUCCESS, data=data).result)


class StudentMaterialDownloadView(APIView):

    @permAuth("teaching:student:material:list")
    def put(self, request: Request, pk: str, *args, **kwargs):
        user_info = request.headers.user_info
        userId = user_info.get('user', {}).get('userId', '')

        material = TeachingMaterial.objects.filter(id=pk).first()
        if not material:
            return JsonResponse(ResultJson(ret=(500, '资料不存在', None)).result)

        if material.permission_type == '1':
            if not StudentCourse.objects.filter(task=material.task, student__userId=userId).exists():
                return JsonResponse(ResultJson(ret=(500, '无权下载该资料', None)).result)

        TeachingMaterial.objects.filter(id=pk).update(download_count=F('download_count') + 1)
        from web.models import SystemUser
        student = SystemUser.objects.filter(userId=userId).first()
        if student:
            MaterialLog.objects.create(material_id=pk, student=student)
        return JsonResponse(ResultJson(ResultCode.SUCCESS).result)


class RecommendMaterialView(APIView):

    @permAuth("teaching:student:material:list")
    def get(self, request: Request, *args, **kwargs):
        user_info = request.headers.user_info
        userId = user_info.get('user', {}).get('userId', '')

        rec_ids = UserCF().recommend(userId)

        if not rec_ids:
            qs = TeachingMaterial.objects.order_by('-download_count')[:5]
        else:
            qs = TeachingMaterial.objects.filter(id__in=rec_ids).select_related('task', 'task__course', 'task__teacher')

        data = MaterialSerializer(qs, many=True).data
        return JsonResponse(ResultJson(ResultCode.SUCCESS, data=data).result)
