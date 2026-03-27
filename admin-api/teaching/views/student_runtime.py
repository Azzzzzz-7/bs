import json
import os
import uuid
from datetime import datetime

from django.conf import settings
from django.http.response import JsonResponse
from rest_framework.request import Request
from rest_framework.views import APIView

from teaching.models import Homework, HomeworkSubmission, Score, StudentCourse, TeachingTask
from teaching.serializers import (
    ScoreSerializer,
    StudentCourseSerializer,
    StudentHomeworkListSerializer,
    TeachingTaskSerializer,
)
from teaching.utils.objective_grading import (
    extract_answers_from_text,
    normalize_choice_answer,
    normalize_homework_questions,
    normalize_judge_answer,
)
from teaching.utils.score_records import ensure_student_score_records
from utils.myResFormat import ResultCode, ResultJson
from web.models import SystemUser
from web.paginator import StandardResultsSetPagination
from web.system.views import permAuth

HOMEWORK_UPLOAD_DIR = os.path.join(settings.MEDIA_ROOT, "homework")
os.makedirs(HOMEWORK_UPLOAD_DIR, exist_ok=True)


class MyCourseView(APIView):

    @permAuth("teaching:student:course:list")
    def get(self, request: Request, *args, **kwargs):
        user_info = request.headers.user_info
        user_id = user_info.get("user", {}).get("userId", "")

        qs = StudentCourse.objects.filter(student__userId=user_id).select_related(
            "task", "task__course", "task__teacher"
        )

        semester = request.GET.get("semester")
        if semester:
            qs = qs.filter(task__semester=semester)

        paginator = StandardResultsSetPagination()
        data = paginator.paginate_queryset_count(
            qs, request, view=self, serializer=StudentCourseSerializer
        )
        return JsonResponse(ResultJson(ResultCode.SUCCESS, data=data).result)


class MyScoreView(APIView):

    @permAuth("teaching:student:score:list")
    def get(self, request: Request, *args, **kwargs):
        user_info = request.headers.user_info
        user_id = user_info.get("user", {}).get("userId", "")

        student = SystemUser.objects.filter(userId=user_id).first()
        if not student:
            return JsonResponse(
                ResultJson(ret=(500, "\u5b66\u751f\u4fe1\u606f\u4e0d\u5b58\u5728", None)).result
            )

        ensure_student_score_records(student)

        qs = (
            Score.objects.filter(student=student)
            .select_related("task", "task__course")
            .order_by("-task__semester", "task__course__code")
        )

        semester = request.GET.get("semester")
        if semester:
            qs = qs.filter(task__semester=semester)

        paginator = StandardResultsSetPagination()
        data = paginator.paginate_queryset_count(
            qs, request, view=self, serializer=ScoreSerializer
        )
        return JsonResponse(ResultJson(ResultCode.SUCCESS, data=data).result)


class AvailableCourseView(APIView):

    @permAuth("teaching:student:course:select")
    def get(self, request: Request, *args, **kwargs):
        qs = TeachingTask.objects.select_related("course", "teacher").all()

        semester = request.GET.get("semester")
        if semester:
            qs = qs.filter(semester=semester)

        course_name = request.GET.get("courseName")
        if course_name:
            qs = qs.filter(course__name__contains=course_name)

        paginator = StandardResultsSetPagination()
        data = paginator.paginate_queryset_count(
            qs, request, view=self, serializer=TeachingTaskSerializer
        )
        return JsonResponse(ResultJson(ResultCode.SUCCESS, data=data).result)


class StudentSelectCourseView(APIView):

    @permAuth("teaching:student:course:select")
    def post(self, request: Request, *args, **kwargs):
        user_info = request.headers.user_info
        user_id = user_info.get("user", {}).get("userId", "")

        task_id = request.data.get("taskId")
        if not task_id:
            return JsonResponse(
                ResultJson(ret=(500, "\u7f3a\u5c11\u53c2\u6570 taskId", None)).result
            )

        task = TeachingTask.objects.filter(id=task_id).first()
        if not task:
            return JsonResponse(
                ResultJson(ret=(500, "\u6559\u5b66\u4efb\u52a1\u4e0d\u5b58\u5728", None)).result
            )

        student = SystemUser.objects.filter(userId=user_id).first()
        if not student:
            return JsonResponse(
                ResultJson(ret=(500, "\u5b66\u751f\u4fe1\u606f\u4e0d\u5b58\u5728", None)).result
            )

        if StudentCourse.objects.filter(task=task, student=student).exists():
            return JsonResponse(
                ResultJson(ret=(500, "\u4f60\u5df2\u9009\u8fc7\u8fd9\u95e8\u8bfe\u7a0b", None)).result
            )

        StudentCourse.objects.create(task=task, student=student)
        Score.objects.get_or_create(task=task, student=student)

        return JsonResponse(ResultJson(ResultCode.SUCCESS).result)


class StudentHomeworkView(APIView):

    @permAuth("teaching:student:homework:list")
    def get(self, request: Request, *args, **kwargs):
        user_info = request.headers.user_info
        user_id = user_info.get("user", {}).get("userId", "")

        student = SystemUser.objects.filter(userId=user_id).first()
        if not student:
            return JsonResponse(
                ResultJson(ret=(500, "\u5b66\u751f\u4fe1\u606f\u4e0d\u5b58\u5728", None)).result
            )

        task_ids = StudentCourse.objects.filter(student=student).values_list("task_id", flat=True)
        qs = (
            Homework.objects.filter(task_id__in=task_ids)
            .select_related("task", "task__course")
            .order_by("-deadline")
        )

        task_id = request.GET.get("taskId")
        if task_id:
            qs = qs.filter(task_id=task_id)

        paginator = StandardResultsSetPagination()
        page_qs = paginator.paginate_queryset(qs, request, view=self)
        ser = StudentHomeworkListSerializer(page_qs, many=True, context={"student": student})
        data = {"data": ser.data, "total": paginator.page.paginator.count}
        return JsonResponse(ResultJson(ResultCode.SUCCESS, data=data).result)


class StudentSubmitHomeworkView(APIView):

    @staticmethod
    def _save_homework_file(upload_file) -> str:
        ext = os.path.splitext(upload_file.name)[1]
        filename = f"{uuid.uuid4().hex}{ext}"
        date_dir = datetime.now().strftime("%Y%m%d")
        save_dir = os.path.join(HOMEWORK_UPLOAD_DIR, date_dir)
        os.makedirs(save_dir, exist_ok=True)
        save_path = os.path.join(save_dir, filename)

        with open(save_path, "wb") as file_obj:
            for chunk in upload_file.chunks():
                file_obj.write(chunk)

        return f"/media/homework/{date_dir}/{filename}"

    @staticmethod
    def _delete_homework_file(file_url: str) -> None:
        if not file_url or not file_url.startswith("/media/homework/"):
            return

        media_root = os.path.abspath(settings.MEDIA_ROOT)
        relative_path = file_url[len("/media/") :]
        file_path = os.path.abspath(os.path.join(media_root, relative_path))
        if os.path.commonpath([media_root, file_path]) != media_root:
            return
        if os.path.isfile(file_path):
            os.remove(file_path)

    @staticmethod
    def _parse_objective_answers_payload(raw_value):
        if raw_value in (None, "", {}):
            return {}
        if isinstance(raw_value, dict):
            payload = raw_value
        elif isinstance(raw_value, str):
            text = raw_value.strip()
            if not text:
                return {}
            try:
                payload = json.loads(text)
            except (TypeError, ValueError, json.JSONDecodeError):
                raise ValueError("objective_answers format is invalid")
        else:
            raise ValueError("objective_answers format is invalid")

        if not isinstance(payload, dict):
            raise ValueError("objective_answers format is invalid")

        return {
            str(key).strip(): str(value or "").strip()
            for key, value in payload.items()
            if str(key).strip()
        }

    @staticmethod
    def _normalize_submission_answers(answers, objective_questions):
        if not isinstance(answers, dict) or not objective_questions:
            return {}

        question_map = {
            str(item.get("question_no")): item
            for item in objective_questions
            if str(item.get("question_no", "")).strip()
        }

        normalized = {}
        for question_no, raw_answer in answers.items():
            question = question_map.get(str(question_no))
            if not question:
                continue

            answer_text = str(raw_answer or "").strip()
            if not answer_text:
                continue

            question_type = question.get("question_type")
            if question_type == "single_choice":
                answer_text = normalize_choice_answer(answer_text)
            elif question_type == "judge":
                answer_text = normalize_judge_answer(answer_text)
            if answer_text:
                normalized[str(question_no)] = answer_text

        return normalized

    @permAuth("teaching:student:homework:submit")
    def post(self, request: Request, *args, **kwargs):
        user_info = request.headers.user_info
        user_id = user_info.get("user", {}).get("userId", "")

        student = SystemUser.objects.filter(userId=user_id).first()
        if not student:
            return JsonResponse(
                ResultJson(ret=(500, "\u5b66\u751f\u4fe1\u606f\u4e0d\u5b58\u5728", None)).result
            )

        homework_id = request.data.get("homeworkId")
        content = request.data.get("content", "")
        objective_answers_raw = request.data.get("objective_answers", {})

        if not homework_id:
            return JsonResponse(
                ResultJson(ret=(500, "\u7f3a\u5c11 homeworkId", None)).result
            )

        homework = Homework.objects.filter(id=homework_id).first()
        if not homework:
            return JsonResponse(
                ResultJson(ret=(500, "\u4f5c\u4e1a\u4e0d\u5b58\u5728", None)).result
            )

        if not StudentCourse.objects.filter(task=homework.task, student=student).exists():
            return JsonResponse(
                ResultJson(ret=(500, "\u4f60\u672a\u9009\u4fee\u8be5\u8bfe\u7a0b", None)).result
            )

        old_submission = HomeworkSubmission.objects.filter(
            homework=homework, student=student
        ).first()
        old_file_url = old_submission.file_url if old_submission else ""
        file_url = request.data.get("file_url", old_file_url)
        upload_file = request.FILES.get("file")

        if upload_file:
            file_url = self._save_homework_file(upload_file)

        try:
            objective_questions, _ = normalize_homework_questions(homework.objective_questions or [])
        except ValueError:
            objective_questions = []

        try:
            objective_answers = self._parse_objective_answers_payload(objective_answers_raw)
        except ValueError as exc:
            return JsonResponse(ResultJson(ret=(500, str(exc), None)).result)

        if objective_questions and not objective_answers and content:
            objective_answers = extract_answers_from_text(content or "")
        objective_answers = self._normalize_submission_answers(objective_answers, objective_questions)

        if objective_questions:
            missing_questions = [
                str(question.get("question_no"))
                for question in objective_questions
                if not objective_answers.get(str(question.get("question_no")))
            ]
            if missing_questions:
                missing_text = ", ".join(missing_questions)
                return JsonResponse(
                    ResultJson(ret=(500, f"Please complete objective answers. Missing question numbers: {missing_text}", None)).result
                )

        HomeworkSubmission.objects.update_or_create(
            homework=homework,
            student=student,
            defaults={
                "content": content,
                "file_url": file_url,
                "score": None,
                "objective_score": None,
                "status": "0",
                "objective_answers": objective_answers,
                "objective_grading": {},
                "ocr_text": "",
                "ocr_time": None,
                "review_comment": "",
                "review_annotations": [],
                "review_time": None,
                "is_excellent": False,
            },
        )

        if old_file_url and old_file_url != file_url:
            self._delete_homework_file(old_file_url)

        return JsonResponse(ResultJson(ResultCode.SUCCESS).result)
