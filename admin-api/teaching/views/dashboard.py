from django.db.models import Avg, Count, Min, Q
from django.http.response import JsonResponse
from rest_framework.request import Request
from rest_framework.views import APIView

from teaching.models import (
    Attendance,
    Course,
    CourseAdjustment,
    CourseEvaluation,
    Homework,
    HomeworkSubmission,
    MaterialLog,
    Score,
    StudentAnalysis,
    StudentCourse,
    TeachingMaterial,
    TeachingNotice,
    TeachingTask,
)
from teaching.serializers import (
    AttendanceSerializer,
    CourseEvaluationSerializer,
    MaterialSerializer,
    ScoreSerializer,
    StudentCourseSerializer,
    StudentHomeworkListSerializer,
    TeachingNoticeSerializer,
    TeachingTaskSerializer,
)
from teaching.utils.algorithm import UserCF
from teaching.utils.notice_access import (
    annotate_notice_read_state,
    get_student_notice_queryset,
    get_student_task_ids,
    get_teacher_notice_queryset,
)
from utils.myResFormat import ResultJson, ResultCode
from web.models import SystemDept, SystemUser
from web.system.views import permAuth

SENTIMENT_MAP = {
    "0": "negative",
    "1": "neutral",
    "2": "positive",
    "negative": "negative",
    "neutral": "neutral",
    "positive": "positive",
}

RISK_LEVEL_META = {
    "high": {"label": "\u9ad8\u98ce\u9669", "color": "#F56C6C"},
    "medium": {"label": "\u4e2d\u98ce\u9669", "color": "#E6A23C"},
    "low": {"label": "\u4f4e\u98ce\u9669", "color": "#67C23A"},
}


def _normalize_sentiment(label) -> str:
    if label is None:
        return "neutral"
    return SENTIMENT_MAP.get(str(label).strip().lower(), "neutral")


def _build_sentiment_summary(qs) -> dict:
    summary = {
        "positive_count": 0,
        "negative_count": 0,
        "neutral_count": 0,
        "total": 0,
        "dominant": "neutral",
    }

    for raw in qs.values_list("sentiment_label", flat=True):
        normalized = _normalize_sentiment(raw)
        summary["total"] += 1
        if normalized == "positive":
            summary["positive_count"] += 1
        elif normalized == "negative":
            summary["negative_count"] += 1
        else:
            summary["neutral_count"] += 1

    if summary["total"]:
        ranked = [
            ("positive", summary["positive_count"]),
            ("negative", summary["negative_count"]),
            ("neutral", summary["neutral_count"]),
        ]
        summary["dominant"] = sorted(ranked, key=lambda item: (-item[1], item[0]))[0][0]

    return summary


def _calc_risk_student_count(task_ids: list) -> int:
    if not task_ids:
        return 0

    analysis_qs = StudentAnalysis.objects.filter(task_id__in=task_ids, is_risk=True)
    if analysis_qs.exists():
        return analysis_qs.values("student_id").distinct().count()

    risk_ids = set(
        Score.objects.filter(
            task_id__in=task_ids, totalScore__isnull=False, totalScore__lt=60
        ).values_list("student_id", flat=True)
    )

    hw_risk_ids = HomeworkSubmission.objects.filter(
        homework__task_id__in=task_ids, score__isnull=False
    ).values("student_id").annotate(avg_score=Avg("score")).filter(
        avg_score__lt=60
    ).values_list("student_id", flat=True)
    risk_ids.update(hw_risk_ids)

    attendance_rows = Attendance.objects.filter(task_id__in=task_ids).values("student_id").annotate(
        total=Count("id"),
        present=Count("id", filter=Q(status__in=["1", "2"])),
    )
    for row in attendance_rows:
        total = row.get("total") or 0
        present = row.get("present") or 0
        if total > 0 and (present / total) < 0.6:
            risk_ids.add(row["student_id"])

    return len(risk_ids)


def _build_teacher_attendance_overview(task_qs) -> dict:
    task_list = list(task_qs.select_related("course").order_by("course__name", "id"))
    if not task_list:
        return {
            "semester": "",
            "total_records": 0,
            "late": {"count": 0, "ratio": 0.0},
            "early_leave": {"count": 0, "ratio": 0.0},
            "absent": {"count": 0, "ratio": 0.0},
            "courses": [],
        }

    task_ids = [task.id for task in task_list]
    attendance_rows = Attendance.objects.filter(task_id__in=task_ids).values("task_id").annotate(
        total=Count("id"),
        late=Count("id", filter=Q(status="2")),
        early_leave=Count("id", filter=Q(status="3")),
        absent=Count("id", filter=Q(status="4")),
    )
    row_map = {row["task_id"]: row for row in attendance_rows}

    def ratio(count, total):
        if not total:
            return 0.0
        return round(count / total * 100, 1)

    total_records = 0
    total_late = 0
    total_early = 0
    total_absent = 0
    course_stats = []

    for task in task_list:
        row = row_map.get(task.id, {})
        record_total = int(row.get("total") or 0)
        late_count = int(row.get("late") or 0)
        early_count = int(row.get("early_leave") or 0)
        absent_count = int(row.get("absent") or 0)

        total_records += record_total
        total_late += late_count
        total_early += early_count
        total_absent += absent_count

        course_stats.append({
            "task_id": task.id,
            "course_name": task.course.name,
            "semester": task.semester,
            "total_records": record_total,
            "late_count": late_count,
            "late_ratio": ratio(late_count, record_total),
            "early_leave_count": early_count,
            "early_leave_ratio": ratio(early_count, record_total),
            "absent_count": absent_count,
            "absent_ratio": ratio(absent_count, record_total),
        })

    return {
        "semester": task_list[0].semester,
        "total_records": total_records,
        "late": {"count": total_late, "ratio": ratio(total_late, total_records)},
        "early_leave": {"count": total_early, "ratio": ratio(total_early, total_records)},
        "absent": {"count": total_absent, "ratio": ratio(total_absent, total_records)},
        "courses": course_stats,
    }


def _build_student_notice_payload(student: SystemUser, task_ids: list, limit: int = 5):
    notice_qs = get_student_notice_queryset(student, task_ids)
    notice_list = list(notice_qs[:limit])
    data = TeachingNoticeSerializer(notice_list, many=True).data
    annotate_notice_read_state(data, student)

    unread_count = notice_qs.exclude(noticereadlog__user=student).distinct().count()
    return {
        "unread_count": unread_count,
        "recent": data,
    }


def _build_teacher_notice_payload(teacher: SystemUser, limit: int = 5):
    notice_qs = get_teacher_notice_queryset(teacher)
    notice_list = list(notice_qs[:limit])
    data = TeachingNoticeSerializer(notice_list, many=True).data
    annotate_notice_read_state(data, teacher)

    unread_count = notice_qs.exclude(noticereadlog__user=teacher).distinct().count()
    return {
        "unread_count": unread_count,
        "recent": data,
    }


def _build_student_risk_profile(student: SystemUser, task_ids: list) -> dict:
    eval_qs = CourseEvaluation.objects.filter(student=student, task_id__in=task_ids)
    sentiment = _build_sentiment_summary(eval_qs)

    analyses = StudentAnalysis.objects.filter(student=student, task_id__in=task_ids)
    risk_course_count = analyses.filter(is_risk=True).count()
    avg_attendance = analyses.aggregate(avg=Avg("attendance_rate")).get("avg") or 0
    avg_homework = analyses.aggregate(avg=Avg("homework_score_avg")).get("avg") or 0
    predicted_score = analyses.exclude(predicted_score__isnull=True).aggregate(min=Min("predicted_score")).get("min")
    advice = analyses.filter(is_risk=True).exclude(advice="").values_list("advice", flat=True).first() or ""

    if not analyses.exists():
        total_attendance = Attendance.objects.filter(student=student, task_id__in=task_ids).count()
        present_attendance = Attendance.objects.filter(
            student=student, task_id__in=task_ids, status__in=["1", "2"]
        ).count()
        avg_attendance = present_attendance / total_attendance if total_attendance else 0

        avg_hw_score = HomeworkSubmission.objects.filter(
            student=student, homework__task_id__in=task_ids, score__isnull=False
        ).aggregate(avg=Avg("score")).get("avg")
        avg_homework = (float(avg_hw_score) / 100.0) if avg_hw_score is not None else 0

        predicted_score = Score.objects.filter(
            student=student, task_id__in=task_ids, totalScore__isnull=False
        ).aggregate(min=Min("totalScore")).get("min")

    overdue_unsubmitted = Homework.objects.filter(
        task_id__in=task_ids
    ).exclude(
        homeworksubmission__student=student
    ).count()

    risk_score = 0
    reasons = []

    if predicted_score is not None:
        predicted_score = round(float(predicted_score), 2)
        if predicted_score < 60:
            risk_score += 35
            reasons.append(f"\u5f53\u524d\u6700\u4f4e\u6210\u7ee9/\u9884\u6d4b\u6210\u7ee9 {predicted_score:.1f} \u5206")
        elif predicted_score < 75:
            risk_score += 15
            reasons.append(f"\u5f53\u524d\u6210\u7ee9\u63d0\u5347\u7a7a\u95f4\u8f83\u5927\uff08{predicted_score:.1f} \u5206\uff09")

    if avg_attendance < 0.6:
        risk_score += 20
        reasons.append(f"\u8003\u52e4\u7387\u504f\u4f4e\uff08{avg_attendance * 100:.0f}%\uff09")
    elif avg_attendance < 0.8:
        risk_score += 10
        reasons.append(f"\u8003\u52e4\u7387\u4e00\u822c\uff08{avg_attendance * 100:.0f}%\uff09")

    if avg_homework < 0.6:
        risk_score += 20
        reasons.append(f"\u4f5c\u4e1a\u5b8c\u6210\u8d28\u91cf\u504f\u4f4e\uff08{avg_homework * 100:.0f}%\uff09")
    elif avg_homework < 0.75:
        risk_score += 10
        reasons.append(f"\u4f5c\u4e1a\u8fd8\u6709\u63d0\u5347\u7a7a\u95f4\uff08{avg_homework * 100:.0f}%\uff09")

    if overdue_unsubmitted:
        risk_score += min(overdue_unsubmitted * 6, 18)
        reasons.append(f"\u4ecd\u6709 {overdue_unsubmitted} \u9879\u4f5c\u4e1a\u672a\u63d0\u4ea4")

    negative_ratio = (
        sentiment["negative_count"] / sentiment["total"]
        if sentiment["total"] else 0
    )
    if negative_ratio >= 0.5:
        risk_score += 10
        reasons.append("\u8fd1\u671f\u8bfe\u7a0b\u8bc4\u4ef7\u60c5\u7eea\u504f\u6d88\u6781")

    if risk_course_count > 0:
        risk_score = max(risk_score, 65)
        reasons.append(f"{risk_course_count} \u95e8\u8bfe\u7a0b\u5df2\u8fdb\u5165\u9884\u8b66\u533a\u95f4")

    if risk_score >= 60:
        level = "high"
    elif risk_score >= 30:
        level = "medium"
    else:
        level = "low"

    if not advice:
        if level == "high":
            advice = "\u5b66\u4e60\u72b6\u6001\u6ce2\u52a8\u8f83\u5927\uff0c\u5efa\u8bae\u4f18\u5148\u8865\u9f50\u4f5c\u4e1a\u3001\u63d0\u5347\u51fa\u52e4\uff0c\u5e76\u5c3d\u5feb\u548c\u4efb\u8bfe\u8001\u5e08\u6c9f\u901a\u3002"
        elif level == "medium":
            advice = "\u5f53\u524d\u6709\u4e00\u5b9a\u5b66\u4e1a\u538b\u529b\uff0c\u5efa\u8bae\u672c\u5468\u91cd\u70b9\u590d\u76d8\u8584\u5f31\u8bfe\u7a0b\u5e76\u4fdd\u6301\u7a33\u5b9a\u51fa\u52e4\u3002"
        else:
            advice = "\u5f53\u524d\u6574\u4f53\u5b66\u4e60\u72b6\u6001\u8f83\u7a33\u5b9a\uff0c\u7ee7\u7eed\u4fdd\u6301\u5373\u53ef\u3002"

    return {
        "level": level,
        "label": RISK_LEVEL_META[level]["label"],
        "color": RISK_LEVEL_META[level]["color"],
        "score": min(risk_score, 100),
        "attendance_rate": round(avg_attendance * 100, 1),
        "homework_score_avg": round(avg_homework * 100, 1),
        "predicted_score": predicted_score,
        "risk_course_count": risk_course_count,
        "advice": advice,
        "reasons": reasons[:4],
        "sentiment": sentiment,
    }


class AdminDashboardView(APIView):

    @permAuth("teaching:admin:dashboard")
    def get(self, request: Request, *args, **kwargs) -> JsonResponse:
        teacher_count = SystemUser.objects.filter(userType="01", delFlag="0").count()
        student_count = SystemUser.objects.filter(userType="02", delFlag="0").count()
        course_count = Course.objects.count()
        task_count = TeachingTask.objects.count()
        notice_count = TeachingNotice.objects.count()
        published_notice_count = TeachingNotice.objects.filter(status="1").count()
        adjustment_total_count = CourseAdjustment.objects.count()
        adjustment_pending_count = CourseAdjustment.objects.filter(status="0").count()

        dept_qs = (
            SystemUser.objects.filter(userType="02", delFlag="0")
            .exclude(deptId="")
            .values("deptId")
            .annotate(count=Count("id"))
        )
        dept_ids = [item["deptId"] for item in dept_qs]
        dept_map = dict(SystemDept.objects.filter(deptId__in=dept_ids).values_list("deptId", "deptName"))

        dept_distribution = [
            {"name": dept_map.get(item["deptId"], item["deptId"]), "value": item["count"]}
            for item in dept_qs
        ]

        return JsonResponse(ResultJson(ResultCode.SUCCESS, data={
            "teacher_count": teacher_count,
            "student_count": student_count,
            "course_count": course_count,
            "task_count": task_count,
            "notice_count": notice_count,
            "published_notice_count": published_notice_count,
            "adjustment_total_count": adjustment_total_count,
            "adjustment_pending_count": adjustment_pending_count,
            "dept_distribution": dept_distribution,
        }).result)


class TeacherDashboardView(APIView):

    @permAuth("teaching:teacher:dashboard")
    def get(self, request: Request, *args, **kwargs) -> JsonResponse:
        user_info = request.headers.user_info
        userId = user_info.get("user", {}).get("userId", "")

        teacher = SystemUser.objects.filter(userId=userId).first()
        if not teacher:
            return JsonResponse(ResultJson(ret=(500, "\u6559\u5e08\u4fe1\u606f\u4e0d\u5b58\u5728", None)).result)

        teacher_tasks = TeachingTask.objects.filter(teacher=teacher).select_related("course")
        task_ids = list(teacher_tasks.values_list("id", flat=True))
        task_count = len(task_ids)

        student_total = StudentCourse.objects.filter(task_id__in=task_ids).values("student").distinct().count()

        homework_ids = Homework.objects.filter(task_id__in=task_ids).values_list("id", flat=True)
        homework_pending = HomeworkSubmission.objects.filter(
            homework_id__in=homework_ids
        ).filter(
            Q(status__isnull=True) | ~Q(status="1")
        ).count()

        risk_student_count = _calc_risk_student_count(task_ids)
        current_semester = teacher_tasks.order_by("-semester").values_list("semester", flat=True).first()
        semester_tasks = teacher_tasks.filter(semester=current_semester) if current_semester else teacher_tasks.none()
        attendance_overview = _build_teacher_attendance_overview(semester_tasks)
        notice_payload = _build_teacher_notice_payload(teacher)

        return JsonResponse(ResultJson(ResultCode.SUCCESS, data={
            "task_count": task_count,
            "student_total": student_total,
            "homework_pending": homework_pending,
            "risk_student_count": risk_student_count,
            "attendance_overview": attendance_overview,
            "notice_unread": notice_payload["unread_count"],
            "notices": notice_payload,
        }).result)


class StudentDashboardView(APIView):

    @permAuth("teaching:student:dashboard")
    def get(self, request: Request, *args, **kwargs) -> JsonResponse:
        user_info = request.headers.user_info
        userId = user_info.get("user", {}).get("userId", "")

        student = SystemUser.objects.filter(userId=userId).first()
        if not student:
            return JsonResponse(ResultJson(ret=(500, "\u5b66\u751f\u4fe1\u606f\u4e0d\u5b58\u5728", None)).result)

        course_qs = StudentCourse.objects.filter(student=student).select_related(
            "task", "task__course", "task__teacher"
        ).order_by("-task__semester", "task__course__name")
        task_ids = get_student_task_ids(student)

        available_qs = TeachingTask.objects.exclude(id__in=task_ids).select_related(
            "course", "teacher"
        ).order_by("-semester", "course__name")

        attendance_qs = Attendance.objects.filter(student=student, task_id__in=task_ids).select_related(
            "task", "task__course"
        ).order_by("-date", "-id")
        total_records = attendance_qs.count()
        present_records = attendance_qs.filter(status__in=["1", "2"]).count()
        attendance_rate = round(present_records / total_records, 4) if total_records else 0.0

        score_qs = Score.objects.filter(student=student, task_id__in=task_ids).select_related(
            "task", "task__course"
        ).order_by("-update_time", "-id")
        avg_score = score_qs.exclude(totalScore__isnull=True).aggregate(avg=Avg("totalScore")).get("avg")
        avg_score = round(float(avg_score), 1) if avg_score is not None else None

        pending_homework_qs = Homework.objects.filter(task_id__in=task_ids).select_related(
            "task", "task__course"
        ).exclude(
            homeworksubmission__student=student
        ).order_by("deadline", "id")

        material_qs = TeachingMaterial.objects.filter(
            Q(task_id__in=task_ids) | Q(permission_type="0")
        ).select_related("task", "task__course", "task__teacher").distinct().order_by("-create_time", "-id")

        notice_payload = _build_student_notice_payload(student, task_ids)

        evaluation_qs = CourseEvaluation.objects.filter(student=student, task_id__in=task_ids).select_related(
            "task", "task__course", "student"
        ).order_by("-create_time", "-id")
        evaluation_summary = _build_sentiment_summary(evaluation_qs)

        evaluated_task_ids = set(evaluation_qs.values_list("task_id", flat=True))
        pending_eval_qs = TeachingTask.objects.filter(id__in=task_ids).exclude(id__in=evaluated_task_ids).select_related(
            "course", "teacher"
        ).order_by("-semester", "course__name")

        rec_ids = UserCF().recommend(userId)
        if rec_ids:
            rec_qs = TeachingMaterial.objects.filter(id__in=rec_ids).select_related(
                "task", "task__course", "task__teacher"
            )
        else:
            rec_qs = TeachingMaterial.objects.filter(
                Q(task_id__in=task_ids) | Q(permission_type="0")
            ).order_by("-download_count", "-id")

        homework_list = StudentHomeworkListSerializer(
            list(pending_homework_qs[:5]), many=True, context={"student": student}
        ).data
        attendance_list = AttendanceSerializer(list(attendance_qs[:5]), many=True).data
        score_list = ScoreSerializer(list(score_qs[:5]), many=True).data
        material_recent = MaterialSerializer(list(material_qs[:5]), many=True).data
        material_recommended = MaterialSerializer(list(rec_qs[:5]), many=True).data
        evaluation_recent = CourseEvaluationSerializer(list(evaluation_qs[:5]), many=True).data
        for item in evaluation_recent:
            item["sentiment_label"] = _normalize_sentiment(item.get("sentiment_label"))

        risk_profile = _build_student_risk_profile(student, task_ids)

        payload = {
            "summary": {
                "course_count": course_qs.count(),
                "available_count": available_qs.count(),
                "attendance_rate": round(attendance_rate * 100, 1),
                "pending_homework_count": pending_homework_qs.count(),
                "avg_score": avg_score,
                "material_count": material_qs.count(),
                "notice_unread": notice_payload["unread_count"],
                "evaluation_count": evaluation_qs.count(),
                "evaluation_pending_count": pending_eval_qs.count(),
            },
            "risk_profile": risk_profile,
            "my_courses": StudentCourseSerializer(list(course_qs[:6]), many=True).data,
            "available_courses": TeachingTaskSerializer(list(available_qs[:6]), many=True).data,
            "attendance": {
                "rate": round(attendance_rate * 100, 1),
                "recent": attendance_list,
            },
            "homework": {
                "pending_count": pending_homework_qs.count(),
                "pending": homework_list,
            },
            "scores": {
                "avg_total_score": avg_score,
                "recent": score_list,
            },
            "materials": {
                "recent": material_recent,
                "recommended": material_recommended,
                "download_count": MaterialLog.objects.filter(student=student).count(),
            },
            "evaluations": {
                "summary": evaluation_summary,
                "pending_tasks": TeachingTaskSerializer(list(pending_eval_qs[:5]), many=True).data,
                "recent": evaluation_recent,
            },
            "notices": notice_payload,
        }

        return JsonResponse(ResultJson(ResultCode.SUCCESS, data=payload).result)
