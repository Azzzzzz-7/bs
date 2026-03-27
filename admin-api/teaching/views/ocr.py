import os
from decimal import Decimal

from django.conf import settings
from django.http.response import JsonResponse
from django.utils import timezone
from rest_framework.request import Request
from rest_framework.views import APIView

from teaching.models import HomeworkSubmission
from teaching.utils.objective_grading import (
    extract_answers_from_text,
    grade_objective_questions,
    normalize_homework_questions,
)
from utils.myResFormat import ResultCode, ResultJson
from web.system.views import permAuth

SUPPORTED_IMAGE_EXTENSIONS = {".png", ".jpg", ".jpeg", ".bmp", ".webp", ".gif"}


def _ocr_extract_text(image_bytes) -> str:
    try:
        from paddleocr import PaddleOCR
        import numpy as np
        from PIL import Image
        import io

        ocr = PaddleOCR(use_angle_cls=True, lang="ch", show_log=False)
        image = Image.open(io.BytesIO(image_bytes)).convert("RGB")
        result = ocr.ocr(np.array(image), cls=True)
        lines = []
        for line in (result or []):
            for item in (line or []):
                if isinstance(item, list) and len(item) == 2:
                    text, _ = item[1] if isinstance(item[1], tuple) else (item[1], 1.0)
                    lines.append(str(text))
        return "\n".join(lines)
    except Exception as exc:
        raise RuntimeError(f"OCR识别失败: {exc}")


def _resolve_media_file(file_url: str) -> str:
    if not file_url or not file_url.startswith("/media/"):
        return ""

    media_root = os.path.abspath(settings.MEDIA_ROOT)
    relative_path = file_url[len("/media/") :]
    file_path = os.path.abspath(os.path.join(media_root, relative_path))
    if os.path.commonpath([media_root, file_path]) != media_root:
        return ""
    if not os.path.isfile(file_path):
        return ""
    return file_path


def _extract_text_for_submission(request: Request, submission: HomeworkSubmission):
    image_file = request.FILES.get("image")
    if image_file:
        return _ocr_extract_text(image_file.read()), "upload_image"

    local_file = _resolve_media_file(submission.file_url or "")
    if local_file:
        ext = os.path.splitext(local_file)[1].lower()
        if ext in SUPPORTED_IMAGE_EXTENSIONS:
            with open(local_file, "rb") as file_obj:
                return _ocr_extract_text(file_obj.read()), "submission_attachment"

    if isinstance(submission.objective_answers, dict):
        def _sort_key(raw_key):
            try:
                return int(str(raw_key))
            except (TypeError, ValueError):
                return 9999

        answer_lines = []
        for key in sorted(submission.objective_answers.keys(), key=_sort_key):
            value = str(submission.objective_answers.get(key) or "").strip()
            if not value:
                continue
            answer_lines.append(f"{key}. {value}")
        if answer_lines:
            return "\n".join(answer_lines), "submission_objective_answers"

    content_text = (submission.content or "").strip()
    if content_text:
        return content_text, "submission_text"

    raise RuntimeError("No recognizable answer content found. Upload an answer image or ask the student to submit readable text.")


class OCRGradeView(APIView):

    @permAuth("teaching:teacher:homework:edit")
    def post(self, request: Request, *args, **kwargs):
        user_info = request.headers.user_info
        user_id = user_info.get("user", {}).get("userId", "")

        submission_id = request.POST.get("submissionId") or request.data.get("submissionId")
        if not submission_id:
            return JsonResponse(ResultJson(ret=(500, "缺少 submissionId", None)).result)

        submission = (
            HomeworkSubmission.objects.filter(
                id=submission_id,
                homework__task__teacher__userId=user_id,
            )
            .select_related("homework")
            .first()
        )
        if not submission:
            return JsonResponse(ResultJson(ret=(500, "提交记录不存在或无权操作", None)).result)

        try:
            objective_questions, _ = normalize_homework_questions(
                submission.homework.objective_questions or []
            )
        except ValueError as exc:
            return JsonResponse(ResultJson(ret=(500, str(exc), None)).result)

        if not objective_questions:
            return JsonResponse(ResultJson(ret=(500, "当前作业未配置客观题，无法进行OCR批改", None)).result)

        try:
            recognized_text, source = _extract_text_for_submission(request, submission)
        except RuntimeError as exc:
            return JsonResponse(ResultJson(ret=(500, str(exc), None)).result)

        student_answers = extract_answers_from_text(recognized_text)
        grading = grade_objective_questions(objective_questions, student_answers)
        objective_score = Decimal(str(grading.get("earned_score", 0))).quantize(Decimal("0.01"))

        HomeworkSubmission.objects.filter(id=submission.id).update(
            score=objective_score,
            objective_score=objective_score,
            status="1",
            objective_answers=student_answers,
            objective_grading=grading,
            ocr_text=recognized_text,
            ocr_time=timezone.now(),
            review_time=timezone.now(),
        )

        return JsonResponse(
            ResultJson(
                ResultCode.SUCCESS,
                data={
                    "recognition_source": source,
                    "ocr_text": recognized_text,
                    "objective_answers": student_answers,
                    "grading": grading,
                },
            ).result
        )
