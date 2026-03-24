from django.db.models import Avg
from django.http.response import JsonResponse
from rest_framework.request import Request
from rest_framework.views import APIView

from teaching.models import CourseEvaluation, TeachingTask, StudentCourse
from teaching.serializers import CourseEvaluationSerializer
from teaching.utils.algorithm import analyze_sentiment
from utils.myResFormat import ResultJson, ResultCode
from web.models import SystemUser
from web.paginator import StandardResultsSetPagination
from web.system.views import permAuth


def _normalize_sentiment(label) -> str:
    mapping = {
        "0": "negative",
        "1": "neutral",
        "2": "positive",
        "negative": "negative",
        "neutral": "neutral",
        "positive": "positive",
    }
    if label is None:
        return "neutral"
    return mapping.get(str(label).strip().lower(), "neutral")


def _build_eval_summary(qs) -> dict:
    total = qs.count()
    avg_score = qs.aggregate(avg=Avg("score")).get("avg")
    summary = {
        "count": total,
        "avg": round(float(avg_score), 1) if avg_score is not None else 0,
        "positive_count": 0,
        "negative_count": 0,
        "neutral_count": 0,
    }
    if total == 0:
        return summary

    for raw in qs.values_list("sentiment_label", flat=True):
        normalized = _normalize_sentiment(raw)
        if normalized == "positive":
            summary["positive_count"] += 1
        elif normalized == "negative":
            summary["negative_count"] += 1
        else:
            summary["neutral_count"] += 1
    return summary


class StudentEvaluationView(APIView):

    @permAuth("teaching:student:evaluation:add")
    def post(self, request: Request, *args, **kwargs) -> JsonResponse:
        user_info = request.headers.user_info
        userId = user_info.get("user", {}).get("userId", "")

        task_id = request.data.get("taskId")
        score = request.data.get("score")
        comment = request.data.get("comment", "")
        is_anonymous = request.data.get("isAnonymous", True)

        if not task_id or score is None:
            return JsonResponse(ResultJson(ret=(500, "参数不完整", None)).result)

        student = SystemUser.objects.filter(userId=userId).first()
        if not student:
            return JsonResponse(ResultJson(ret=(500, "学生信息不存在", None)).result)

        if not StudentCourse.objects.filter(task_id=task_id, student=student).exists():
            return JsonResponse(ResultJson(ret=(500, "您未选修该课程", None)).result)

        if CourseEvaluation.objects.filter(task_id=task_id, student=student).exists():
            return JsonResponse(ResultJson(ret=(500, "请勿重复评价", None)).result)

        sentiment_label = analyze_sentiment(comment)

        CourseEvaluation.objects.create(
            task_id=task_id,
            student=student,
            score=score,
            comment=comment,
            sentiment_label=sentiment_label,
            is_anonymous=is_anonymous,
            createBy=userId,
        )
        return JsonResponse(ResultJson(ResultCode.SUCCESS).result)

    @permAuth("teaching:student:evaluation:list")
    def get(self, request: Request, *args, **kwargs) -> JsonResponse:
        user_info = request.headers.user_info
        userId = user_info.get("user", {}).get("userId", "")

        qs = CourseEvaluation.objects.filter(
            student__userId=userId
        ).select_related("task", "task__course", "student").order_by("-create_time")

        task_id = request.GET.get("taskId")
        if task_id:
            qs = qs.filter(task_id=task_id)

        paginator = StandardResultsSetPagination()
        data = paginator.paginate_queryset_count(qs, request, view=self, serializer=CourseEvaluationSerializer)
        return JsonResponse(ResultJson(ResultCode.SUCCESS, data=data).result)


class TeacherEvaluationView(APIView):

    @permAuth("teaching:teacher:evaluation:list")
    def get(self, request: Request, *args, **kwargs) -> JsonResponse:
        user_info = request.headers.user_info
        userId = user_info.get("user", {}).get("userId", "")

        qs = CourseEvaluation.objects.filter(
            task__teacher__userId=userId
        ).select_related("task", "task__course", "student").order_by("-create_time")

        task_id = request.GET.get("taskId")
        if task_id:
            qs = qs.filter(task_id=task_id)

        summary = _build_eval_summary(qs)
        paginator = StandardResultsSetPagination()
        data = paginator.paginate_queryset_count(qs, request, view=self, serializer=CourseEvaluationSerializer)
        for item in data.get("data", []):
            item["sentiment_label"] = _normalize_sentiment(item.get("sentiment_label"))
        data["summary"] = summary
        return JsonResponse(ResultJson(ResultCode.SUCCESS, data=data).result)
