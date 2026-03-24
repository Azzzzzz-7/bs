import os
import uuid
from datetime import datetime

from django.conf import settings
from django.http.response import JsonResponse
from rest_framework.request import Request
from rest_framework.views import APIView

from teaching.models import TeachingPlan, TeachingTask
from teaching.serializers import TeachingPlanSerializer
from utils.myResFormat import ResultJson, ResultCode
from web.paginator import StandardResultsSetPagination
from web.system.views import permAuth

PLAN_UPLOAD_DIR = os.path.join(settings.BASE_DIR, "media", "plan")
os.makedirs(PLAN_UPLOAD_DIR, exist_ok=True)


class TeacherPlanUploadView(APIView):

    @permAuth("teaching:teacher:plan:add")
    def post(self, request: Request, *args, **kwargs) -> JsonResponse:
        user_info = request.headers.user_info
        user_id = user_info.get("user", {}).get("userId", "")

        task_id = request.POST.get("taskId") or request.data.get("taskId")
        file_type = request.POST.get("fileType") or request.data.get("fileType") or "1"
        task = TeachingTask.objects.filter(id=task_id, teacher__userId=user_id).first()
        if not task:
            return JsonResponse(ResultJson(ret=(500, "浠诲姟涓嶅瓨鍦ㄦ垨鏃犳潈鎿嶄綔", None)).result)

        upload_file = request.FILES.get("file")
        if not upload_file:
            return JsonResponse(ResultJson(ret=(500, "璇蜂笂浼犳枃浠?", None)).result)

        raw_name = request.POST.get("fileName") or request.data.get("fileName") or upload_file.name
        ext = os.path.splitext(upload_file.name)[1]
        filename = f"{uuid.uuid4().hex}{ext}"
        date_dir = datetime.now().strftime("%Y%m%d")
        save_dir = os.path.join(PLAN_UPLOAD_DIR, date_dir)
        os.makedirs(save_dir, exist_ok=True)
        save_path = os.path.join(save_dir, filename)

        with open(save_path, "wb") as f:
            for chunk in upload_file.chunks():
                f.write(chunk)

        file_url = f"/media/plan/{date_dir}/{filename}"
        plan, _ = TeachingPlan.objects.update_or_create(
            task=task,
            file_type=file_type,
            defaults={
                "file_url": file_url,
                "file_name": raw_name,
                "status": "1",
                "createBy": user_id,
            },
        )
        return JsonResponse(ResultJson(ResultCode.SUCCESS, data={
            "id": plan.id,
            "taskId": str(task.id),
            "fileType": file_type,
            "fileName": raw_name,
            "url": file_url,
        }).result)


class TeacherPlanView(APIView):

    @permAuth("teaching:teacher:plan:add")
    def post(self, request: Request, *args, **kwargs) -> JsonResponse:
        user_info = request.headers.user_info
        userId = user_info.get("user", {}).get("userId", "")

        task_id = request.data.get("taskId")
        file_url = request.data.get("fileUrl", "")
        file_name = request.data.get("fileName", "")
        file_type = request.data.get("fileType", "1")

        if not task_id or not file_url:
            return JsonResponse(ResultJson(ret=(500, "参数不完整", None)).result)

        task = TeachingTask.objects.filter(id=task_id, teacher__userId=userId).first()
        if not task:
            return JsonResponse(ResultJson(ret=(500, "任务不存在或无权操作", None)).result)

        TeachingPlan.objects.update_or_create(
            task=task, file_type=file_type,
            defaults={"file_url": file_url, "file_name": file_name, "status": "1", "createBy": userId},
        )
        return JsonResponse(ResultJson(ResultCode.SUCCESS).result)

    @permAuth("teaching:teacher:plan:list")
    def get(self, request: Request, *args, **kwargs) -> JsonResponse:
        user_info = request.headers.user_info
        userId = user_info.get("user", {}).get("userId", "")

        qs = TeachingPlan.objects.filter(
            task__teacher__userId=userId
        ).select_related("task", "task__course", "task__teacher").order_by("-create_time")

        task_id = request.GET.get("taskId")
        if task_id:
            qs = qs.filter(task_id=task_id)

        paginator = StandardResultsSetPagination()
        data = paginator.paginate_queryset_count(qs, request, view=self, serializer=TeachingPlanSerializer)
        return JsonResponse(ResultJson(ResultCode.SUCCESS, data=data).result)


class AdminPlanView(APIView):

    @permAuth("teaching:admin:plan:list")
    def get(self, request: Request, *args, **kwargs) -> JsonResponse:
        qs = TeachingPlan.objects.select_related(
            "task", "task__course", "task__teacher"
        ).order_by("-create_time")

        task_id = request.GET.get("taskId")
        if task_id:
            qs = qs.filter(task_id=task_id)

        file_type = request.GET.get("fileType")
        if file_type:
            qs = qs.filter(file_type=file_type)

        paginator = StandardResultsSetPagination()
        data = paginator.paginate_queryset_count(qs, request, view=self, serializer=TeachingPlanSerializer)
        return JsonResponse(ResultJson(ResultCode.SUCCESS, data=data).result)
