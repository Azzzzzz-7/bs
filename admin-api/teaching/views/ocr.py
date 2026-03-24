import re
from django.http.response import JsonResponse
from rest_framework.request import Request
from rest_framework.views import APIView

from teaching.models import Homework, HomeworkSubmission
from utils.myResFormat import ResultJson, ResultCode
from web.system.views import permAuth


def _ocr_extract_text(image_file) -> str:
    try:
        from paddleocr import PaddleOCR
        import numpy as np
        from PIL import Image
        import io

        ocr = PaddleOCR(use_angle_cls=True, lang='ch', show_log=False)
        img = Image.open(io.BytesIO(image_file.read())).convert('RGB')
        result = ocr.ocr(np.array(img), cls=True)
        lines = []
        for line in (result or []):
            for item in (line or []):
                if isinstance(item, list) and len(item) == 2:
                    text, conf = item[1] if isinstance(item[1], tuple) else (item[1], 1.0)
                    lines.append(str(text))
        return "\n".join(lines)
    except Exception as e:
        raise RuntimeError(f"OCR识别失败: {e}")


def _parse_answers(text: str) -> dict[str, str]:
    pattern = re.compile(r'第?\s*(\d+)\s*[题题目]?\s*[：:。.]\s*([A-Da-d√×TtFf对错是否]{1,3})', re.MULTILINE)
    answers = {}
    for m in pattern.finditer(text):
        num = m.group(1)
        ans = m.group(2).strip().upper()
        ans = ans.replace('√', 'T').replace('×', 'F').replace('对', 'T').replace('错', 'F')
        answers[num] = ans
    return answers


def _grade(student_answers: dict[str, str], standard_answers: dict[str, str]) -> dict:
    total = len(standard_answers)
    correct = 0
    details = {}
    for num, std in standard_answers.items():
        stu = student_answers.get(num, '')
        is_correct = stu.upper() == std.upper()
        if is_correct:
            correct += 1
        details[num] = {'standard': std, 'student': stu, 'correct': is_correct}
    score = round(correct / total * 100, 2) if total > 0 else 0
    return {'total': total, 'correct': correct, 'score': score, 'details': details}


class OCRGradeView(APIView):

    @permAuth("teaching:teacher:homework:edit")
    def post(self, request: Request, *args, **kwargs):
        user_info = request.headers.user_info
        userId = user_info.get('user', {}).get('userId', '')

        submission_id = request.POST.get('submissionId') or request.data.get('submissionId')
        standard_raw = request.POST.get('standardAnswers') or request.data.get('standardAnswers', '')

        if not submission_id or not standard_raw:
            return JsonResponse(ResultJson(ret=(500, '缺少submissionId或standardAnswers', None)).result)

        sub = HomeworkSubmission.objects.filter(
            id=submission_id, homework__task__teacher__userId=userId
        ).first()
        if not sub:
            return JsonResponse(ResultJson(ret=(500, '提交记录不存在或无权操作', None)).result)

        image_file = request.FILES.get('image')
        if not image_file:
            return JsonResponse(ResultJson(ret=(500, '请上传答题图片', None)).result)

        try:
            text = _ocr_extract_text(image_file)
        except RuntimeError as e:
            return JsonResponse(ResultJson(ret=(500, str(e), None)).result)

        if isinstance(standard_raw, str):
            try:
                import json
                standard_answers = json.loads(standard_raw)
            except Exception:
                standard_answers = _parse_answers(standard_raw)
        else:
            standard_answers = standard_raw

        student_answers = _parse_answers(text)
        result = _grade(student_answers, standard_answers)

        HomeworkSubmission.objects.filter(id=submission_id).update(
            score=result['score'], status='1'
        )

        return JsonResponse(ResultJson(ResultCode.SUCCESS, data={
            'ocr_text': text,
            'grading': result,
        }).result)
