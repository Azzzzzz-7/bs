from decimal import Decimal

from django.db.models import Count, Avg, Q, OuterRef, Subquery
import io
from django.http import HttpResponse
from django.http.response import JsonResponse
from django.utils import timezone
from rest_framework.request import Request
from rest_framework.views import APIView

from teaching.models import TeachingTask, Score, ScoreLog, StudentCourse, Homework, HomeworkSubmission
from teaching.serializers import (
    TeacherTaskSerializer, TaskStudentScoreSerializer, TaskStudentClassInfoSerializer, HomeworkSerializer,
    HomeworkSubmissionSerializer
)
from teaching.utils.objective_grading import normalize_homework_questions
from teaching.utils.score_records import ensure_task_score_records
from utils.myResFormat import ResultJson, ResultCode
from web.models import SystemUser, SystemDept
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


class TeacherTaskView(APIView):

    @permAuth("teaching:teacher:task:list")
    def get(self, request: Request, *args, **kwargs):
        user_info = request.headers.user_info
        userId = user_info.get('user', {}).get('userId', '')

        qs = TeachingTask.objects.filter(
            teacher__userId=userId
        ).select_related('course', 'teacher').annotate(
            student_count=Count('studentcourse')
        )

        semester = request.GET.get('semester')
        if semester:
            qs = qs.filter(semester=semester)

        paginator = StandardResultsSetPagination()
        data = paginator.paginate_queryset_count(qs, request, view=self, serializer=TeacherTaskSerializer)
        return JsonResponse(ResultJson(ResultCode.SUCCESS, data=data).result)


class TaskStudentView(APIView):

    @permAuth("teaching:teacher:task:list")
    def get(self, request: Request, taskId: str, *args, **kwargs):
        user_info = request.headers.user_info
        userId = user_info.get('user', {}).get('userId', '')

        task = TeachingTask.objects.filter(id=taskId, teacher__userId=userId).first()
        if not task:
            return JsonResponse(ResultJson(ret=(500, '任务不存在或无权访问', None)).result)

        ensure_task_score_records(task)
        qs = Score.objects.filter(task=task).select_related('student').order_by('student__username')

        paginator = StandardResultsSetPagination()
        data = paginator.paginate_queryset_count(qs, request, view=self, serializer=TaskStudentScoreSerializer)
        return JsonResponse(ResultJson(ResultCode.SUCCESS, data=data).result)


class TaskClassInfoView(APIView):

    @permAuth("teaching:teacher:task:list")
    def get(self, request: Request, taskId: str, *args, **kwargs):
        user_info = request.headers.user_info
        userId = user_info.get('user', {}).get('userId', '')

        task = TeachingTask.objects.filter(id=taskId, teacher__userId=userId).first()
        if not task:
            return JsonResponse(ResultJson(ret=(500, '\u4efb\u52a1\u4e0d\u5b58\u5728\u6216\u65e0\u6743\u8bbf\u95ee', None)).result)

        dept_name_subquery = SystemDept.objects.filter(
            deptId=OuterRef('student__deptId')
        ).values('deptName')[:1]

        qs = StudentCourse.objects.filter(task=task).select_related('student').annotate(
            class_name=Subquery(dept_name_subquery)
        )

        keyword = request.GET.get('keyword')
        if keyword:
            qs = qs.filter(
                Q(student__nickName__icontains=keyword) |
                Q(student__username__icontains=keyword) |
                Q(student__phone__icontains=keyword) |
                Q(student__email__icontains=keyword)
            )

        paginator = StandardResultsSetPagination()
        data = paginator.paginate_queryset_count(qs, request, view=self, serializer=TaskStudentClassInfoSerializer)
        return JsonResponse(ResultJson(ResultCode.SUCCESS, data=data).result)


class SubmitScoreView(APIView):

    @permAuth("teaching:teacher:score:edit")
    def post(self, request: Request, *args, **kwargs):
        user_info = request.headers.user_info
        userId = user_info.get('user', {}).get('userId', '')

        taskId = request.data.get('taskId')
        studentScores = request.data.get('studentScores', [])

        if not taskId or not studentScores:
            return JsonResponse(ResultJson(ret=(500, '参数不完整', None)).result)

        task = TeachingTask.objects.filter(id=taskId, teacher__userId=userId).first()
        if not task:
            return JsonResponse(ResultJson(ret=(500, '任务不存在或无权操作', None)).result)

        ensure_task_score_records(task)
        operator = SystemUser.objects.filter(userId=userId).first()

        for item in studentScores:
            student_id = item.get('studentId')
            daily = item.get('dailyScore')
            midterm = item.get('midtermScore')
            exam = item.get('examScore')

            score_obj = Score.objects.filter(task=task, student__userId=student_id).first()
            if not score_obj:
                continue

            update_fields = {}
            if daily is not None:
                new_daily = Decimal(str(daily))
                if score_obj.dailyScore != new_daily:
                    ScoreLog.objects.create(score=score_obj, type='平时成绩', old_value=str(score_obj.dailyScore), new_value=str(new_daily), operator=operator)
                update_fields['dailyScore'] = new_daily
            if midterm is not None:
                new_mid = Decimal(str(midterm))
                if score_obj.midtermScore != new_mid:
                    ScoreLog.objects.create(score=score_obj, type='期中成绩', old_value=str(score_obj.midtermScore), new_value=str(new_mid), operator=operator)
                update_fields['midtermScore'] = new_mid
            if exam is not None:
                new_exam = Decimal(str(exam))
                if score_obj.examScore != new_exam:
                    ScoreLog.objects.create(score=score_obj, type='考试成绩', old_value=str(score_obj.examScore), new_value=str(new_exam), operator=operator)
                update_fields['examScore'] = new_exam

            d = update_fields.get('dailyScore', score_obj.dailyScore)
            m = update_fields.get('midtermScore', score_obj.midtermScore)
            e = update_fields.get('examScore', score_obj.examScore)
            if d is not None and m is not None and e is not None:
                new_total = (d * Decimal('0.2') + m * Decimal('0.3') + e * Decimal('0.5')).quantize(Decimal('0.01'))
                if score_obj.totalScore != new_total:
                    ScoreLog.objects.create(score=score_obj, type='总评成绩', old_value=str(score_obj.totalScore), new_value=str(new_total), operator=operator)
                update_fields['totalScore'] = new_total

            if update_fields:
                Score.objects.filter(id=score_obj.id).update(**update_fields)

        return JsonResponse(ResultJson(ResultCode.SUCCESS).result)


class ScoreExportView(APIView):

    @permAuth("teaching:teacher:score:export")
    def _build_response(self, request: Request):
        import pandas as pd
        user_info = request.headers.user_info
        userId = user_info.get('user', {}).get('userId', '')

        taskId = request.data.get('taskId') or request.GET.get('taskId')
        if not taskId:
            return JsonResponse(ResultJson(ret=(500, '缺少taskId', None)).result)

        task = TeachingTask.objects.filter(id=taskId, teacher__userId=userId).first()
        if not task:
            return JsonResponse(ResultJson(ret=(500, '任务不存在或无权操作', None)).result)

        rows = []
        for s in Score.objects.filter(task=task).select_related('student'):
            rows.append([
                s.student.username,
                s.student.nickName,
                str(s.dailyScore) if s.dailyScore is not None else '',
                str(s.midtermScore) if s.midtermScore is not None else '',
                str(s.examScore) if s.examScore is not None else '',
                str(s.totalScore) if s.totalScore is not None else '',
            ])

        df = pd.DataFrame(rows, columns=['学号', '姓名', '平时成绩', '期中成绩', '考试成绩', '总评成绩'])
        buf = io.BytesIO()
        df.to_excel(buf, index=False, engine='openpyxl')
        buf.seek(0)

        response = HttpResponse(buf.getvalue(), content_type='application/vnd.ms-excel')
        response['Content-Disposition'] = 'attachment; filename=score_report.xlsx'
        return response

    @permAuth("teaching:teacher:score:export")
    def get(self, request: Request, *args, **kwargs):
        return self._build_response(request)

    @permAuth("teaching:teacher:score:export")
    def post(self, request: Request, *args, **kwargs):
        return self._build_response(request)


class CourseHomeworkView(APIView):

    @permAuth("teaching:teacher:homework:list")
    def get(self, request: Request, *args, **kwargs):
        user_info = request.headers.user_info
        userId = user_info.get('user', {}).get('userId', '')

        qs = Homework.objects.filter(
            task__teacher__userId=userId
        ).select_related('task', 'task__course')

        taskId = request.GET.get('taskId')
        if taskId:
            qs = qs.filter(task_id=taskId)

        paginator = StandardResultsSetPagination()
        data = paginator.paginate_queryset_count(qs, request, view=self, serializer=HomeworkSerializer)
        return JsonResponse(ResultJson(ResultCode.SUCCESS, data=data).result)

    @permAuth("teaching:teacher:homework:add")
    def post(self, request: Request, *args, **kwargs):
        user_info = request.headers.user_info
        userId = user_info.get('user', {}).get('userId', '')

        data: dict = request.data
        taskId = data.get('task')

        task = TeachingTask.objects.filter(id=taskId, teacher__userId=userId).first()
        if not task:
            return JsonResponse(ResultJson(ret=(500, '任务不存在或无权操作', None)).result)

        try:
            objective_questions, objective_total_score = normalize_homework_questions(
                data.get('objective_questions', [])
            )
        except ValueError as exc:
            return JsonResponse(ResultJson(ret=(500, str(exc), None)).result)

        Homework.objects.create(
            task=task,
            title=data.get('title', ''),
            content=data.get('content', ''),
            deadline=data.get('deadline'),
            file_url=data.get('file_url', ''),
            objective_questions=objective_questions,
            objective_total_score=objective_total_score,
        )
        return JsonResponse(ResultJson(ResultCode.SUCCESS).result)

    @permAuth("teaching:teacher:homework:edit")
    def put(self, request: Request, *args, **kwargs):
        user_info = request.headers.user_info
        userId = user_info.get('user', {}).get('userId', '')

        data: dict = request.data
        hw_id = data.pop('id', None)
        if not hw_id:
            return JsonResponse(ResultJson(ret=(500, '缺少id', None)).result)

        hw = Homework.objects.filter(id=hw_id, task__teacher__userId=userId).first()
        if not hw:
            return JsonResponse(ResultJson(ret=(500, '作业不存在或无权操作', None)).result)

        update_fields = {}
        for k in ('title', 'content', 'deadline', 'file_url'):
            if k in data:
                update_fields[k] = data[k]
        if 'objective_questions' in data:
            try:
                objective_questions, objective_total_score = normalize_homework_questions(
                    data.get('objective_questions', [])
                )
            except ValueError as exc:
                return JsonResponse(ResultJson(ret=(500, str(exc), None)).result)
            update_fields['objective_questions'] = objective_questions
            update_fields['objective_total_score'] = objective_total_score
        if update_fields:
            Homework.objects.filter(id=hw_id).update(**update_fields)
        return JsonResponse(ResultJson(ResultCode.SUCCESS).result)


class HomeworkDetailView(APIView):

    @permAuth("teaching:teacher:homework:remove")
    def delete(self, request: Request, pk: str, *args, **kwargs):
        user_info = request.headers.user_info
        userId = user_info.get('user', {}).get('userId', '')
        Homework.objects.filter(id=pk, task__teacher__userId=userId).delete()
        return JsonResponse(ResultJson(ResultCode.SUCCESS).result)


class HomeworkSubmissionListView(APIView):

    @permAuth("teaching:teacher:homework:list")
    def get(self, request: Request, pk: str, *args, **kwargs):
        user_info = request.headers.user_info
        userId = user_info.get('user', {}).get('userId', '')

        hw = Homework.objects.filter(id=pk, task__teacher__userId=userId).first()
        if not hw:
            return JsonResponse(ResultJson(ret=(500, '作业不存在或无权访问', None)).result)

        qs = HomeworkSubmission.objects.filter(homework=hw).select_related('student', 'homework').order_by('-create_time')

        paginator = StandardResultsSetPagination()
        data = paginator.paginate_queryset_count(qs, request, view=self, serializer=HomeworkSubmissionSerializer)
        return JsonResponse(ResultJson(ResultCode.SUCCESS, data=data).result)


class HomeworkGradeView(APIView):

    @permAuth("teaching:teacher:homework:edit")
    def post(self, request: Request, *args, **kwargs):
        user_info = request.headers.user_info
        userId = user_info.get('user', {}).get('userId', '')

        submission_id = request.data.get('submissionId')
        score = request.data.get('score')

        if not submission_id or score is None:
            return JsonResponse(ResultJson(ret=(500, '参数不完整', None)).result)

        sub = HomeworkSubmission.objects.filter(
            id=submission_id, homework__task__teacher__userId=userId
        ).first()
        if not sub:
            return JsonResponse(ResultJson(ret=(500, '提交记录不存在或无权操作', None)).result)

        sub.score = Decimal(str(score))
        sub.status = "1"
        sub.save()

        return JsonResponse(ResultJson(ResultCode.SUCCESS).result)


class ScoreStatsView(APIView):

    @permAuth("teaching:teacher:score:edit")
    def get(self, request: Request, *args, **kwargs):
        user_info = request.headers.user_info
        userId = user_info.get('user', {}).get('userId', '')

        taskId = request.GET.get('taskId')
        if not taskId:
            return JsonResponse(ResultJson(ret=(500, '缺少taskId', None)).result)

        task = TeachingTask.objects.filter(id=taskId, teacher__userId=userId).first()
        if not task:
            return JsonResponse(ResultJson(ret=(500, '任务不存在或无权访问', None)).result)

        scores = list(Score.objects.filter(task=task, totalScore__isnull=False).values_list('totalScore', flat=True))
        total = len(scores)
        if total == 0:
            return JsonResponse(ResultJson(ResultCode.SUCCESS, data={
                'total': 0, 'avg': None, 'passRate': None, 'distribution': {}
            }).result)

        float_scores = [float(s) for s in scores]
        avg = round(sum(float_scores) / total, 2)
        pass_count = sum(1 for s in float_scores if s >= 60)
        pass_rate = round(pass_count / total * 100, 2)

        distribution = {
            '90-100': sum(1 for s in float_scores if s >= 90),
            '80-89': sum(1 for s in float_scores if 80 <= s < 90),
            '70-79': sum(1 for s in float_scores if 70 <= s < 80),
            '60-69': sum(1 for s in float_scores if 60 <= s < 70),
            '0-59': sum(1 for s in float_scores if s < 60),
        }

        return JsonResponse(ResultJson(ResultCode.SUCCESS, data={
            'total': total, 'avg': avg, 'passRate': pass_rate, 'distribution': distribution
        }).result)


class ScoreIntelligenceView(APIView):

    @permAuth("teaching:teacher:score:edit")
    def get(self, request: Request, *args, **kwargs):
        user_info = request.headers.user_info
        user_id = user_info.get("user", {}).get("userId", "")
        task_id = request.GET.get("taskId")

        if not task_id:
            return JsonResponse(ResultJson(ret=(500, "缺少 taskId", None)).result)

        task = TeachingTask.objects.filter(id=task_id, teacher__userId=user_id).first()
        if not task:
            return JsonResponse(ResultJson(ret=(500, "任务不存在或无权访问", None)).result)

        score_rows = list(
            Score.objects.filter(task=task)
            .select_related("student")
            .values("student__nickName", "student__username", "totalScore")
        )
        actual_scores = [float(item["totalScore"]) for item in score_rows if item.get("totalScore") is not None]
        sample_size = len(score_rows)
        pass_count = sum(1 for value in actual_scores if value >= 60)
        avg_score = round(sum(actual_scores) / len(actual_scores), 2) if actual_scores else None
        pass_rate = round(pass_count / len(actual_scores) * 100, 2) if actual_scores else None

        bins = {
            "90-100": {"count": sum(1 for s in actual_scores if s >= 90), "rate": 0},
            "80-89": {"count": sum(1 for s in actual_scores if 80 <= s < 90), "rate": 0},
            "70-79": {"count": sum(1 for s in actual_scores if 70 <= s < 80), "rate": 0},
            "60-69": {"count": sum(1 for s in actual_scores if 60 <= s < 70), "rate": 0},
            "0-59": {"count": sum(1 for s in actual_scores if s < 60), "rate": 0},
        }
        total_for_rate = len(actual_scores) or 1
        for value in bins.values():
            value["rate"] = round(value["count"] / total_for_rate * 100, 2) if actual_scores else 0

        data = {
            "summary": {
                "passLine": 60,
                "sampleSize": sample_size,
                "avgPassProbability": pass_rate,
                "predictedPassCount": pass_count,
                "riskStudentCount": bins["0-59"]["count"],
                "highRiskCount": bins["0-59"]["count"],
                "volatileStudentCount": 0,
            },
            "model": {
                "regressionModel": "heuristic",
                "classificationModel": "rule",
                "trainingSamples": sample_size,
                "positiveSamples": pass_count,
                "modelReady": False,
            },
            "distribution": {
                "source": "actual" if actual_scores else "none",
                "sampleSize": len(actual_scores),
                "actualScoreCount": len(actual_scores),
                "avg": avg_score,
                "passRate": pass_rate,
                "std": None,
                "bins": bins,
                "recommendations": [],
            },
            "riskStudents": [],
            "weakKnowledgePoints": [],
            "students": [
                {
                    "studentName": item.get("student__nickName") or item.get("student__username") or "",
                    "predictedScore": float(item["totalScore"]) if item.get("totalScore") is not None else None,
                    "passProbability": None,
                    "riskLevel": "low",
                    "volatility": 0,
                    "riskReasons": [],
                    "advice": "",
                }
                for item in score_rows
            ],
        }
        return JsonResponse(ResultJson(ResultCode.SUCCESS, data=data).result)


class TaskConfirmView(APIView):

    @permAuth("teaching:teacher:task:list")
    def post(self, request: Request, *args, **kwargs):
        user_info = request.headers.user_info
        userId = user_info.get('user', {}).get('userId', '')

        taskId = request.data.get('taskId')
        if not taskId:
            return JsonResponse(ResultJson(ret=(500, '缺少taskId', None)).result)

        updated = TeachingTask.objects.filter(id=taskId, teacher__userId=userId).update(confirmed=True)
        if not updated:
            return JsonResponse(ResultJson(ret=(500, '任务不存在或无权操作', None)).result)
        return JsonResponse(ResultJson(ResultCode.SUCCESS).result)


class HomeworkResultView(APIView):

    @permAuth("teaching:teacher:homework:edit")
    def post(self, request: Request, *args, **kwargs):
        user_info = request.headers.user_info
        userId = user_info.get('user', {}).get('userId', '')

        homework_id = request.data.get('homeworkId')
        submission_id = request.data.get('submissionId')
        is_excellent = _to_bool(request.data.get('isExcellent', False))

        if homework_id:
            homework = Homework.objects.filter(
                id=homework_id,
                task__teacher__userId=userId
            ).first()
            if not homework:
                return JsonResponse(ResultJson(ret=(500, '作业不存在或无权操作', None)).result)
            if timezone.now() < homework.deadline:
                return JsonResponse(ResultJson(ret=(500, '作业尚未截止，暂不能发布批改结果', None)).result)
            if not HomeworkSubmission.objects.filter(homework=homework, status='1').exists():
                return JsonResponse(ResultJson(ret=(500, '请至少完成一份作业批改后再发布', None)).result)

            Homework.objects.filter(id=homework.id).update(
                result_published=True,
                result_publish_time=timezone.now(),
                is_excellent=HomeworkSubmission.objects.filter(
                    homework=homework,
                    is_excellent=True
                ).exists()
            )
            return JsonResponse(ResultJson(ResultCode.SUCCESS).result)

        if not submission_id:
            return JsonResponse(ResultJson(ret=(500, '缺少submissionId', None)).result)

        sub = HomeworkSubmission.objects.filter(
            id=submission_id, homework__task__teacher__userId=userId
        ).first()
        if not sub:
            return JsonResponse(ResultJson(ret=(500, '提交记录不存在或无权操作', None)).result)

        HomeworkSubmission.objects.filter(id=submission_id).update(is_excellent=is_excellent)
        Homework.objects.filter(id=sub.homework_id).update(
            is_excellent=HomeworkSubmission.objects.filter(
                homework_id=sub.homework_id,
                is_excellent=True
            ).exists()
        )
        return JsonResponse(ResultJson(ResultCode.SUCCESS).result)

    @permAuth("teaching:teacher:homework:list")
    def get(self, request: Request, *args, **kwargs):
        user_info = request.headers.user_info
        userId = user_info.get('user', {}).get('userId', '')

        taskId = request.GET.get('taskId')
        homeworkId = request.GET.get('homeworkId')
        qs = HomeworkSubmission.objects.filter(
            is_excellent=True,
            homework__task__teacher__userId=userId
        ).select_related('student', 'homework')

        if taskId:
            qs = qs.filter(homework__task_id=taskId)
        if homeworkId:
            qs = qs.filter(homework_id=homeworkId)

        paginator = StandardResultsSetPagination()
        data = paginator.paginate_queryset_count(qs, request, view=self, serializer=HomeworkSubmissionSerializer)
        return JsonResponse(ResultJson(ResultCode.SUCCESS, data=data).result)
