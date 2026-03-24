from django.http.response import JsonResponse
from rest_framework.request import Request
from rest_framework.views import APIView

from teaching.models import CourseAdjustment, TeachingTask
from teaching.serializers import CourseAdjustmentSerializer
from utils.myResFormat import ResultJson, ResultCode
from web.models import SystemUser
from web.paginator import StandardResultsSetPagination
from web.system.views import permAuth


class TeacherAdjustmentView(APIView):

    @permAuth("teaching:teacher:adjustment:add")
    def post(self, request: Request, *args, **kwargs) -> JsonResponse:
        user_info = request.headers.user_info
        userId = user_info.get("user", {}).get("userId", "")

        task_id = request.data.get("taskId")
        if not task_id:
            return JsonResponse(ResultJson(ret=(500, "缺少taskId", None)).result)

        task = TeachingTask.objects.filter(id=task_id, teacher__userId=userId).first()
        if not task:
            return JsonResponse(ResultJson(ret=(500, "任务不存在或无权操作", None)).result)

        adj_type = request.data.get("type", "1")
        substitute_teacher = None
        if adj_type == "2":
            sub_teacher_id = request.data.get("substituteTeacherId")
            if not sub_teacher_id:
                return JsonResponse(ResultJson(ret=(500, "代课申请必须指定代课教师", None)).result)
            substitute_teacher = SystemUser.objects.filter(userId=sub_teacher_id, userType="01").first()
            if not substitute_teacher:
                return JsonResponse(ResultJson(ret=(500, "代课教师不存在", None)).result)

        CourseAdjustment.objects.create(
            task=task,
            type=adj_type,
            substitute_teacher=substitute_teacher,
            apply_reason=request.data.get("applyReason", ""),
            orig_time=task.timeSlot,
            new_time=request.data.get("newTime", ""),
            new_location=request.data.get("newLocation", ""),
            createBy=userId,
        )
        return JsonResponse(ResultJson(ResultCode.SUCCESS).result)

    @permAuth("teaching:teacher:adjustment:list")
    def get(self, request: Request, *args, **kwargs) -> JsonResponse:
        user_info = request.headers.user_info
        userId = user_info.get("user", {}).get("userId", "")

        qs = CourseAdjustment.objects.filter(
            task__teacher__userId=userId
        ).select_related("task", "task__course", "task__teacher").order_by("-create_time")

        status = request.GET.get("status")
        if status:
            qs = qs.filter(status=status)

        paginator = StandardResultsSetPagination()
        data = paginator.paginate_queryset_count(qs, request, view=self, serializer=CourseAdjustmentSerializer)
        return JsonResponse(ResultJson(ResultCode.SUCCESS, data=data).result)


class AdminAdjustmentListView(APIView):

    @permAuth("teaching:admin:adjustment:list")
    def get(self, request: Request, *args, **kwargs) -> JsonResponse:
        qs = CourseAdjustment.objects.select_related(
            "task", "task__course", "task__teacher"
        ).order_by("-create_time")

        status = request.GET.get("status")
        if status:
            qs = qs.filter(status=status)

        paginator = StandardResultsSetPagination()
        data = paginator.paginate_queryset_count(qs, request, view=self, serializer=CourseAdjustmentSerializer)
        return JsonResponse(ResultJson(ResultCode.SUCCESS, data=data).result)


class AdminAdjustmentAuditView(APIView):

    @permAuth("teaching:admin:adjustment:audit")
    def post(self, request: Request, *args, **kwargs) -> JsonResponse:
        pk = kwargs.get("pk")
        status = request.data.get("status")
        review_comment = request.data.get("reviewComment", "")

        if status not in ("1", "2"):
            return JsonResponse(ResultJson(ret=(500, "status必须为1(通过)或2(驳回)", None)).result)

        obj = CourseAdjustment.objects.filter(id=pk, status="0").first()
        if not obj:
            return JsonResponse(ResultJson(ret=(500, "申请不存在或已审核", None)).result)

        obj.status = status
        obj.review_comment = review_comment
        obj.save(update_fields=["status", "review_comment", "update_time"])

        if status == "1":
            task = obj.task
            task.timeSlot = obj.new_time
            if obj.new_location:
                task.location = obj.new_location
            task.save(update_fields=["timeSlot", "location", "update_time"])

        return JsonResponse(ResultJson(ResultCode.SUCCESS).result)
