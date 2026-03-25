from decimal import Decimal

from django.http.response import JsonResponse
from django.utils import timezone
from rest_framework.request import Request
from rest_framework.views import APIView

from teaching.models import Homework, HomeworkSubmission
from teaching.serializers import HomeworkSubmissionSerializer
from utils.myResFormat import ResultCode, ResultJson
from web.paginator import StandardResultsSetPagination
from web.system.views import permAuth


def _to_bool(value) -> bool:
    if isinstance(value, bool):
        return value
    if isinstance(value, (int, float)):
        return value != 0
    if isinstance(value, str):
        return value.strip().lower() in {"1", "true", "yes", "y", "on"}
    return False


class HomeworkSubmissionListView(APIView):

    @permAuth("teaching:teacher:homework:list")
    def get(self, request: Request, pk: str, *args, **kwargs):
        user_info = request.headers.user_info
        user_id = user_info.get("user", {}).get("userId", "")

        homework = Homework.objects.filter(id=pk, task__teacher__userId=user_id).first()
        if not homework:
            return JsonResponse(ResultJson(ret=(500, "作业不存在或无权访问", None)).result)

        queryset = (
            HomeworkSubmission.objects.filter(homework=homework)
            .select_related("student", "homework")
            .order_by("-create_time")
        )

        paginator = StandardResultsSetPagination()
        data = paginator.paginate_queryset_count(
            queryset, request, view=self, serializer=HomeworkSubmissionSerializer
        )
        return JsonResponse(ResultJson(ResultCode.SUCCESS, data=data).result)


class HomeworkGradeView(APIView):

    @permAuth("teaching:teacher:homework:edit")
    def post(self, request: Request, *args, **kwargs):
        user_info = request.headers.user_info
        user_id = user_info.get("user", {}).get("userId", "")

        submission_id = request.data.get("submissionId")
        score = request.data.get("score")
        review_comment = request.data.get("reviewComment", "")
        review_annotations = request.data.get("reviewAnnotations", [])
        is_excellent = _to_bool(request.data.get("isExcellent", False))

        if not submission_id or score in (None, ""):
            return JsonResponse(ResultJson(ret=(500, "参数不完整", None)).result)

        if not isinstance(review_annotations, list):
            review_annotations = []

        submission = HomeworkSubmission.objects.filter(
            id=submission_id,
            homework__task__teacher__userId=user_id,
        ).first()
        if not submission:
            return JsonResponse(ResultJson(ret=(500, "提交记录不存在或无权操作", None)).result)

        submission.score = Decimal(str(score))
        submission.status = "1"
        submission.review_comment = review_comment or ""
        submission.review_annotations = review_annotations
        submission.review_time = timezone.now()
        submission.is_excellent = is_excellent
        submission.save(
            update_fields=[
                "score",
                "status",
                "review_comment",
                "review_annotations",
                "review_time",
                "is_excellent",
                "update_time",
            ]
        )

        Homework.objects.filter(id=submission.homework_id).update(
            is_excellent=HomeworkSubmission.objects.filter(
                homework_id=submission.homework_id,
                is_excellent=True,
            ).exists()
        )

        return JsonResponse(ResultJson(ResultCode.SUCCESS).result)
