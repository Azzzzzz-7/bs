import re
from collections import defaultdict

from django.db.models import Avg, Count
from django.http.response import JsonResponse
from rest_framework.request import Request
from rest_framework.views import APIView

from teaching.models import Course, CourseEvaluation, TaskReassignLog, TeachingTask
from teaching.serializers import AdminTaskSerializer
from utils.myResFormat import ResultCode, ResultJson
from web.models import SystemUser
from web.system.views import permAuth


def _clean_text(value) -> str:
    if value is None:
        return ""
    return str(value).strip()


def _as_bool(value, default=False) -> bool:
    if value is None:
        return default
    if isinstance(value, bool):
        return value
    if isinstance(value, (int, float)):
        return bool(value)
    text = _clean_text(value).lower()
    if text in {"1", "true", "yes", "on"}:
        return True
    if text in {"0", "false", "no", "off"}:
        return False
    return default


def _as_int(value, default=None):
    text = _clean_text(value)
    if not text:
        return default
    try:
        return int(text)
    except ValueError:
        return default


def _as_int_list(value):
    if isinstance(value, list):
        container = []
        for item in value:
            parsed = _as_int(item)
            if parsed is not None:
                container.append(parsed)
        return container
    if value is None:
        return []
    text = _clean_text(value)
    if not text:
        return []
    container = []
    for item in [part for part in re.split(r"[,\s]+", text) if part]:
        parsed = _as_int(item)
        if parsed is not None:
            container.append(parsed)
    return container


def _major_token_match(course_major: str, teacher_major: str) -> bool:
    course_text = _clean_text(course_major).lower()
    teacher_text = _clean_text(teacher_major).lower()
    if not course_text or not teacher_text:
        return False
    if course_text in teacher_text or teacher_text in course_text:
        return True

    course_tokens = {
        token for token in re.split(r"[,\s;/|]+", course_text) if token
    }
    teacher_tokens = {
        token for token in re.split(r"[,\s;/|]+", teacher_text) if token
    }
    return bool(course_tokens.intersection(teacher_tokens))


def _active_teacher_queryset():
    return SystemUser.objects.filter(
        userType="01",
        delFlag="0",
        status="0",
    ).exclude(username="superAdmin")


def _resolve_teacher(value):
    if value is None or value == "":
        return None
    if isinstance(value, int) or _clean_text(value).isdigit():
        teacher = _active_teacher_queryset().filter(id=int(value)).first()
        if teacher:
            return teacher
    return _active_teacher_queryset().filter(userId=_clean_text(value)).first()


def _build_teacher_match_candidates(course: Course, semester: str, time_slot: str = "", limit: int = 10):
    teachers = list(_active_teacher_queryset())
    if not teachers:
        return []

    teacher_ids = [teacher.id for teacher in teachers]
    dept_code = course.dept.deptId if course.dept else ""
    category_ref_id = course.category_ref_id
    category_text = _clean_text(course.category)

    load_map = dict(
        TeachingTask.objects.filter(semester=semester, teacher_id__in=teacher_ids)
        .values("teacher_id")
        .annotate(task_count=Count("id"))
        .values_list("teacher_id", "task_count")
    )
    same_course_teacher_ids = set(
        TeachingTask.objects.filter(course_id=course.id, teacher_id__in=teacher_ids)
        .values_list("teacher_id", flat=True)
    )

    category_task_qs = TeachingTask.objects.filter(teacher_id__in=teacher_ids)
    if category_ref_id:
        category_task_qs = category_task_qs.filter(course__category_ref_id=category_ref_id)
    elif category_text:
        category_task_qs = category_task_qs.filter(course__category__icontains=category_text)
    else:
        category_task_qs = category_task_qs.none()
    same_category_teacher_ids = set(category_task_qs.values_list("teacher_id", flat=True))

    eval_map = dict(
        CourseEvaluation.objects.filter(task__teacher_id__in=teacher_ids)
        .values("task__teacher_id")
        .annotate(avg_score=Avg("score"))
        .values_list("task__teacher_id", "avg_score")
    )

    time_conflict_teacher_ids = set()
    if time_slot:
        time_conflict_teacher_ids = set(
            TeachingTask.objects.filter(
                semester=semester,
                teacher_id__in=teacher_ids,
                timeSlot=time_slot,
            ).values_list("teacher_id", flat=True)
        )

    candidates = []
    for teacher in teachers:
        score = 50.0
        reasons = []
        load = int(load_map.get(teacher.id, 0) or 0)
        avg_eval = eval_map.get(teacher.id)

        if dept_code and teacher.deptId == dept_code:
            score += 24
            reasons.append("院系匹配")

        if _major_token_match(course.major, teacher.major):
            score += 22
            reasons.append("专业匹配")

        if teacher.id in same_course_teacher_ids:
            score += 28
            reasons.append("有同课程历史授课")
        elif teacher.id in same_category_teacher_ids:
            score += 12
            reasons.append("有同类别课程授课经验")

        if avg_eval is not None:
            score += float(avg_eval) * 4.5
            reasons.append(f"历史反馈均分 {float(avg_eval):.1f}/5")
        else:
            score += 4

        score -= min(load * 6, 30)
        reasons.append(f"当前学期任务数 {load}")

        has_time_conflict = teacher.id in time_conflict_teacher_ids
        if has_time_conflict:
            score -= 35
            reasons.append("与该时段已有授课冲突")

        candidates.append({
            "id": teacher.id,
            "userId": teacher.userId,
            "name": teacher.nickName,
            "nickName": teacher.nickName,
            "username": teacher.username,
            "deptId": teacher.deptId,
            "major": teacher.major,
            "score": round(score, 2),
            "current_load": load,
            "has_time_conflict": has_time_conflict,
            "qualified": not has_time_conflict,
            "reasons": reasons,
        })

    candidates.sort(
        key=lambda item: (
            0 if item["qualified"] else 1,
            -item["score"],
            item["current_load"],
            item["id"],
        )
    )
    return candidates[: max(1, limit)]


def _build_progress_payload(semester: str):
    all_courses_qs = Course.objects.select_related("dept").filter(status="1")
    total_courses = all_courses_qs.count()

    task_qs = TeachingTask.objects.filter(semester=semester).select_related("course", "teacher")
    assigned_task_count = task_qs.count()
    assigned_course_ids = list(task_qs.values_list("course_id", flat=True).distinct())
    assigned_course_count = len(assigned_course_ids)
    unassigned_count = max(total_courses - assigned_course_count, 0)
    progress_rate = round(assigned_course_count / total_courses * 100, 1) if total_courses else 100.0

    teacher_load = list(
        task_qs.values("teacher_id", "teacher__nickName", "teacher__username")
        .annotate(task_count=Count("id"))
        .order_by("-task_count", "teacher_id")[:10]
    )
    teacher_load = [
        {
            "teacher_id": item["teacher_id"],
            "teacher_name": item["teacher__nickName"] or "",
            "teacher_username": item["teacher__username"] or "",
            "task_count": item["task_count"],
        }
        for item in teacher_load
    ]

    unassigned_courses = list(all_courses_qs.exclude(id__in=assigned_course_ids)[:20])
    unassigned_course_list = [
        {
            "id": course.id,
            "name": course.name,
            "code": course.code,
            "dept_name": course.dept.deptName if course.dept else "",
        }
        for course in unassigned_courses
    ]

    return {
        "semester": semester,
        "total_courses": total_courses,
        "assigned_course_count": assigned_course_count,
        "assigned_task_count": assigned_task_count,
        "unassigned_course_count": unassigned_count,
        "confirmed_task_count": task_qs.filter(confirmed=True).count(),
        "pending_confirm_task_count": task_qs.filter(confirmed=False).count(),
        "progress_rate": progress_rate,
        "teacher_load": teacher_load,
        "unassigned_courses": unassigned_course_list,
    }


class TaskAssignmentProgressView(APIView):

    @permAuth("teaching:admin:task:list")
    def get(self, request: Request, *args, **kwargs):
        semester = _clean_text(request.GET.get("semester"))
        if not semester:
            return JsonResponse(ResultJson(ret=(500, "缺少 semester", None)).result)
        return JsonResponse(
            ResultJson(ResultCode.SUCCESS, data=_build_progress_payload(semester)).result
        )


class TaskTeacherMatchView(APIView):

    @permAuth("teaching:admin:task:list")
    def get(self, request: Request, *args, **kwargs):
        course_id = _as_int(request.GET.get("courseId") or request.GET.get("course"))
        semester = _clean_text(request.GET.get("semester"))
        time_slot = _clean_text(request.GET.get("timeSlot"))
        top_n = _as_int(request.GET.get("top"), 10) or 10

        if not course_id:
            return JsonResponse(ResultJson(ret=(500, "缺少 courseId", None)).result)
        if not semester:
            return JsonResponse(ResultJson(ret=(500, "缺少 semester", None)).result)

        course = Course.objects.select_related("dept").filter(id=course_id).first()
        if not course:
            return JsonResponse(ResultJson(ret=(500, "课程不存在", None)).result)

        candidates = _build_teacher_match_candidates(
            course=course,
            semester=semester,
            time_slot=time_slot,
            limit=top_n,
        )
        return JsonResponse(ResultJson(ResultCode.SUCCESS, data={
            "course": {
                "id": course.id,
                "name": course.name,
                "code": course.code,
            },
            "candidates": candidates,
        }).result)


class TaskAssignPlanView(APIView):

    @permAuth("teaching:admin:task:add")
    def post(self, request: Request, *args, **kwargs):
        semester = _clean_text(request.data.get("semester"))
        if not semester:
            return JsonResponse(ResultJson(ret=(500, "缺少 semester", None)).result)

        items = request.data.get("items") or []
        if not isinstance(items, list):
            return JsonResponse(ResultJson(ret=(500, "items 必须是数组", None)).result)

        course_ids = _as_int_list(request.data.get("courseIds"))
        if not items:
            if course_ids:
                items = [{"courseId": course_id} for course_id in course_ids]
            else:
                items = [{"courseId": course_id} for course_id in Course.objects.filter(status="1").values_list("id", flat=True)]

        auto_match = _as_bool(request.data.get("autoMatch"), True)
        overwrite = _as_bool(request.data.get("overwrite"), False)
        username = request.headers.user_info.get("user", {}).get("username", "")

        summary = {
            "total": len(items),
            "success": 0,
            "failed": 0,
            "skipped": 0,
            "created": 0,
            "updated": 0,
            "manual_assigned": 0,
            "auto_assigned": 0,
        }
        details = []
        course_cache = {}

        for item in items:
            if not isinstance(item, dict):
                summary["failed"] += 1
                details.append({"status": "failed", "message": "无效的 item，必须为对象"})
                continue

            course_id = _as_int(item.get("courseId") or item.get("course"))
            teacher_value = item.get("teacherId") or item.get("teacher")
            teacher = _resolve_teacher(teacher_value) if teacher_value not in (None, "") else None
            time_slot = _clean_text(item.get("timeSlot"))
            location = _clean_text(item.get("location"))

            if not course_id:
                summary["failed"] += 1
                details.append({"status": "failed", "message": "缺少 courseId"})
                continue

            course = course_cache.get(course_id)
            if course is None:
                course = Course.objects.select_related("dept").filter(id=course_id).first()
                course_cache[course_id] = course
            if not course:
                summary["failed"] += 1
                details.append({"status": "failed", "course_id": course_id, "message": "课程不存在"})
                continue

            task_qs = TeachingTask.objects.filter(semester=semester, course_id=course_id).order_by("id")
            existing_task = task_qs.first()
            if existing_task and not overwrite:
                summary["skipped"] += 1
                details.append({
                    "status": "skipped",
                    "course_id": course_id,
                    "course_name": course.name,
                    "task_id": existing_task.id,
                    "teacher_id": existing_task.teacher_id,
                    "message": "该课程已分配，未启用覆盖模式",
                })
                continue

            mode = "manual" if teacher else "auto"
            if not teacher and not auto_match:
                summary["failed"] += 1
                details.append({
                    "status": "failed",
                    "course_id": course_id,
                    "course_name": course.name,
                    "message": "未指定教师且未开启自动匹配",
                })
                continue

            if not teacher and auto_match:
                candidates = _build_teacher_match_candidates(
                    course=course,
                    semester=semester,
                    time_slot=time_slot,
                    limit=10,
                )
                teacher = None
                for candidate in candidates:
                    if candidate.get("has_time_conflict"):
                        continue
                    teacher = _resolve_teacher(candidate.get("id"))
                    if teacher:
                        break
                if not teacher:
                    summary["failed"] += 1
                    details.append({
                        "status": "failed",
                        "course_id": course_id,
                        "course_name": course.name,
                        "message": "未找到可用教师（可调整课程时间后重试）",
                    })
                    continue

            resolved_time_slot = time_slot or (existing_task.timeSlot if existing_task else "")
            if resolved_time_slot:
                conflict_qs = TeachingTask.objects.filter(
                    semester=semester,
                    teacher_id=teacher.id,
                    timeSlot=resolved_time_slot,
                )
                if existing_task:
                    conflict_qs = conflict_qs.exclude(id=existing_task.id)
                if conflict_qs.exists():
                    summary["failed"] += 1
                    details.append({
                        "status": "failed",
                        "course_id": course_id,
                        "course_name": course.name,
                        "teacher_id": teacher.id,
                        "teacher_name": teacher.nickName,
                        "message": f"教师在时段 {resolved_time_slot} 已有任务冲突",
                    })
                    continue

            if existing_task:
                existing_task.teacher = teacher
                if time_slot:
                    existing_task.timeSlot = time_slot
                if location:
                    existing_task.location = location
                existing_task.save(update_fields=["teacher", "timeSlot", "location", "update_time"])
                task = existing_task
                summary["updated"] += 1
            else:
                task = TeachingTask.objects.create(
                    semester=semester,
                    course=course,
                    teacher=teacher,
                    timeSlot=time_slot,
                    location=location,
                    createBy=username,
                )
                summary["created"] += 1

            summary["success"] += 1
            if mode == "manual":
                summary["manual_assigned"] += 1
            else:
                summary["auto_assigned"] += 1

            details.append({
                "status": "success",
                "course_id": course_id,
                "course_name": course.name,
                "task_id": task.id,
                "teacher_id": teacher.id,
                "teacher_name": teacher.nickName,
                "mode": mode,
            })

        return JsonResponse(ResultJson(ResultCode.SUCCESS, data={
            "summary": summary,
            "progress": _build_progress_payload(semester),
            "details": details,
        }).result)


class TaskReassignView(APIView):

    @permAuth("teaching:admin:task:edit")
    def post(self, request: Request, *args, **kwargs):
        task_id = _as_int(request.data.get("taskId") or request.data.get("id"))
        new_teacher_value = request.data.get("newTeacherId") or request.data.get("teacherId") or request.data.get("teacher")
        reason = _clean_text(request.data.get("reason"))
        new_time_slot = _clean_text(request.data.get("newTimeSlot"))
        new_location = _clean_text(request.data.get("newLocation"))

        if not task_id:
            return JsonResponse(ResultJson(ret=(500, "缺少 taskId", None)).result)

        task = TeachingTask.objects.select_related("teacher", "course").filter(id=task_id).first()
        if not task:
            return JsonResponse(ResultJson(ret=(500, "任务不存在", None)).result)

        new_teacher = _resolve_teacher(new_teacher_value)
        if not new_teacher:
            return JsonResponse(ResultJson(ret=(500, "新教师不存在或不可用", None)).result)

        if task.teacher_id == new_teacher.id and not new_time_slot and not new_location:
            return JsonResponse(ResultJson(ret=(500, "任务信息未发生变化", None)).result)

        resolved_time_slot = new_time_slot or task.timeSlot
        if resolved_time_slot:
            has_conflict = TeachingTask.objects.filter(
                semester=task.semester,
                teacher_id=new_teacher.id,
                timeSlot=resolved_time_slot,
            ).exclude(id=task.id).exists()
            if has_conflict:
                return JsonResponse(ResultJson(ret=(500, f"教师在时段 {resolved_time_slot} 已有任务冲突", None)).result)

        old_teacher = task.teacher
        old_time_slot = task.timeSlot
        old_location = task.location

        task.teacher = new_teacher
        if new_time_slot:
            task.timeSlot = new_time_slot
        if new_location:
            task.location = new_location
        task.save(update_fields=["teacher", "timeSlot", "location", "update_time"])

        user_info = request.headers.user_info.get("user", {})
        operator = SystemUser.objects.filter(userId=user_info.get("userId", "")).first()
        TaskReassignLog.objects.create(
            task=task,
            semester=task.semester,
            old_teacher=old_teacher,
            new_teacher=new_teacher,
            old_time_slot=old_time_slot or "",
            new_time_slot=task.timeSlot or "",
            old_location=old_location or "",
            new_location=task.location or "",
            reason=reason,
            operator=operator,
            createBy=user_info.get("username", ""),
        )

        task_data = AdminTaskSerializer(instance=task).data
        return JsonResponse(ResultJson(ResultCode.SUCCESS, data={
            "task": task_data,
            "message": "重分配成功",
        }).result)
