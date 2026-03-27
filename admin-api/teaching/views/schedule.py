import re
from collections import defaultdict

from django.db.models import Avg, Q
from django.http.response import JsonResponse
from rest_framework.request import Request
from rest_framework.views import APIView

from teaching.models import (
    CourseEvaluation,
    StudentCourse,
    TeacherSchedulePreference,
    TeachingTask,
)
from teaching.utils.genetic_scheduler import (
    PersonalizedScheduleGA,
    TIME_SLOTS,
    conflict_pairs_from_student_courses,
    normalize_room_options,
    normalize_time_slot,
)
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


def _parse_list(value):
    if isinstance(value, list):
        return value
    if value is None:
        return []
    text = _clean_text(value)
    if not text:
        return []
    return [item for item in re.split(r"[,\s]+", text) if item]


def _parse_int_list(value):
    container = []
    for item in _parse_list(value):
        parsed = _as_int(item)
        if parsed is not None:
            container.append(parsed)
    return container


def _resolve_teacher_id(value):
    if value is None or value == "":
        return None
    parsed = _as_int(value)
    if parsed is not None:
        exists = SystemUser.objects.filter(id=parsed, userType="01", delFlag="0").exists()
        return parsed if exists else None
    teacher = SystemUser.objects.filter(
        userId=_clean_text(value),
        userType="01",
        delFlag="0",
    ).first()
    return teacher.id if teacher else None


def _normalize_slot_list(value):
    slots = []
    for item in _parse_list(value):
        normalized = normalize_time_slot(item)
        if normalized:
            slots.append(normalized)
    return slots


def _normalize_room_payload(value):
    if isinstance(value, list):
        return normalize_room_options(value)
    return normalize_room_options([])


def _build_candidate_slots(selected_tasks, payload_slots):
    slots = []
    slots.extend(_normalize_slot_list(payload_slots))
    slots.extend(TIME_SLOTS)
    for task in selected_tasks:
        normalized = normalize_time_slot(task.timeSlot)
        if normalized:
            slots.append(normalized)
    unique_slots = []
    seen = set()
    for slot in slots:
        if slot in seen:
            continue
        seen.add(slot)
        unique_slots.append(slot)
    return unique_slots


def _build_room_options(selected_tasks, payload_rooms):
    room_options = _normalize_room_payload(payload_rooms)
    existing_names = {item["name"] for item in room_options}

    for task in selected_tasks:
        room = _clean_text(task.location)
        if room and room not in existing_names:
            room_options.append({"name": room, "is_multimedia": False})
            existing_names.add(room)
    return room_options


def _build_teacher_feedback_map(teacher_ids, semester):
    feedback_by_teacher = defaultdict(lambda: defaultdict(list))
    if not teacher_ids:
        return {}

    history_qs = (
        TeachingTask.objects.filter(teacher_id__in=teacher_ids)
        .exclude(timeSlot="")
        .exclude(timeSlot__isnull=True)
        .exclude(semester=semester)
    )
    if not history_qs.exists():
        history_qs = (
            TeachingTask.objects.filter(teacher_id__in=teacher_ids)
            .exclude(timeSlot="")
            .exclude(timeSlot__isnull=True)
        )

    task_list = list(history_qs.values("id", "teacher_id", "timeSlot"))
    task_ids = [item["id"] for item in task_list]
    eval_map = {}
    if task_ids:
        eval_map = dict(
            CourseEvaluation.objects.filter(task_id__in=task_ids)
            .values("task_id")
            .annotate(avg_score=Avg("score"))
            .values_list("task_id", "avg_score")
        )

    for item in task_list:
        task_id = item["id"]
        teacher_id = item["teacher_id"]
        slot = normalize_time_slot(item["timeSlot"])
        if not slot:
            continue
        avg_score = eval_map.get(task_id)
        if avg_score is None:
            normalized_score = 0.5
        else:
            normalized_score = max(0.0, min(float(avg_score) / 5.0, 1.0))
        feedback_by_teacher[teacher_id][slot].append(normalized_score)

    payload = {}
    for teacher_id in teacher_ids:
        slot_scores = {}
        for slot, score_list in feedback_by_teacher.get(teacher_id, {}).items():
            if not score_list:
                continue
            slot_scores[slot] = round(sum(score_list) / len(score_list), 4)
        payload[teacher_id] = slot_scores
    return payload


def _build_student_conflicts(task_ids):
    rows = list(
        StudentCourse.objects.filter(task_id__in=task_ids)
        .values("student_id", "task_id")
    )
    return conflict_pairs_from_student_courses(rows)


def _build_occupied_slots(semester, selected_task_ids):
    occupied = set()
    occupied_qs = (
        TeachingTask.objects.filter(semester=semester)
        .exclude(id__in=selected_task_ids)
        .exclude(timeSlot="")
        .exclude(location="")
        .values_list("location", "timeSlot")
    )
    for room, slot in occupied_qs:
        normalized_slot = normalize_time_slot(slot)
        room_name = _clean_text(room)
        if room_name and normalized_slot:
            occupied.add((room_name, normalized_slot))
    return occupied


def _pref_obj_to_dict(obj: TeacherSchedulePreference):
    return {
        "teacher_id": obj.teacher_id,
        "semester": obj.semester,
        "avoid_friday_afternoon": bool(obj.avoid_friday_afternoon),
        "prefer_multimedia_room": bool(obj.prefer_multimedia_room),
        "preferred_slots": _normalize_slot_list(obj.preferred_time_slots),
        "avoid_slots": _normalize_slot_list(obj.avoid_time_slots),
        "preferred_rooms": [_clean_text(item) for item in (obj.preferred_rooms or []) if _clean_text(item)],
        "notes": obj.notes or "",
    }


def _load_preference_map(teacher_ids, semester, override_payload):
    preference_map = {}
    if not teacher_ids:
        return preference_map

    base_qs = TeacherSchedulePreference.objects.filter(teacher_id__in=teacher_ids)
    exact_map = {
        obj.teacher_id: obj for obj in base_qs.filter(semester=semester)
    }
    global_map = {
        obj.teacher_id: obj for obj in base_qs.filter(semester="")
    }

    for teacher_id in teacher_ids:
        obj = exact_map.get(teacher_id) or global_map.get(teacher_id)
        if obj:
            preference_map[teacher_id] = _pref_obj_to_dict(obj)

    for item in override_payload or []:
        if not isinstance(item, dict):
            continue
        teacher_id = _resolve_teacher_id(item.get("teacherId") or item.get("teacher"))
        if not teacher_id or teacher_id not in teacher_ids:
            continue

        base = preference_map.get(teacher_id, {
            "teacher_id": teacher_id,
            "semester": semester,
            "avoid_friday_afternoon": False,
            "prefer_multimedia_room": False,
            "preferred_slots": [],
            "avoid_slots": [],
            "preferred_rooms": [],
            "notes": "",
        })
        base["avoid_friday_afternoon"] = _as_bool(
            item.get("avoidFridayAfternoon", item.get("avoid_friday_afternoon")),
            base["avoid_friday_afternoon"],
        )
        base["prefer_multimedia_room"] = _as_bool(
            item.get("preferMultimediaRoom", item.get("prefer_multimedia_room")),
            base["prefer_multimedia_room"],
        )
        preferred_slots = item.get("preferredTimeSlots", item.get("preferred_slots"))
        avoid_slots = item.get("avoidTimeSlots", item.get("avoid_slots"))
        preferred_rooms = item.get("preferredRooms", item.get("preferred_rooms"))
        if preferred_slots is not None:
            base["preferred_slots"] = _normalize_slot_list(preferred_slots)
        if avoid_slots is not None:
            base["avoid_slots"] = _normalize_slot_list(avoid_slots)
        if preferred_rooms is not None:
            base["preferred_rooms"] = [_clean_text(room) for room in _parse_list(preferred_rooms) if _clean_text(room)]
        if item.get("notes") is not None:
            base["notes"] = _clean_text(item.get("notes"))
        preference_map[teacher_id] = base

    return preference_map


def _serialize_assignments(task_list, schedule_map, room_options):
    room_meta = {item["name"]: item for item in room_options}
    assignments = []

    for task in task_list:
        gene = schedule_map.get(task.id)
        if not gene:
            continue
        room_name = _clean_text(gene.get("room"))
        assignments.append({
            "task_id": task.id,
            "semester": task.semester,
            "course_id": task.course_id,
            "course_name": task.course.name if task.course else "",
            "teacher_id": task.teacher_id,
            "teacher_name": task.teacher.nickName if task.teacher else "",
            "time_slot": gene.get("time"),
            "location": room_name,
            "is_multimedia_room": bool(room_meta.get(room_name, {}).get("is_multimedia")),
        })
    return assignments


def _save_preference(
    teacher_id: int,
    semester: str,
    avoid_friday_afternoon: bool,
    prefer_multimedia_room: bool,
    preferred_slots: list,
    avoid_slots: list,
    preferred_rooms: list,
    notes: str,
    operator_name: str,
):
    preference, _ = TeacherSchedulePreference.objects.update_or_create(
        teacher_id=teacher_id,
        semester=semester,
        defaults={
            "avoid_friday_afternoon": avoid_friday_afternoon,
            "prefer_multimedia_room": prefer_multimedia_room,
            "preferred_time_slots": preferred_slots,
            "avoid_time_slots": avoid_slots,
            "preferred_rooms": preferred_rooms,
            "notes": notes,
            "createBy": operator_name,
        },
    )
    return preference


def _optimize_schedule(request: Request, force_preview=False):
    semester = _clean_text(request.data.get("semester"))
    if not semester:
        return JsonResponse(ResultJson(ret=(500, "缺少 semester", None)).result)

    request_keys = set(request.data.keys()) if hasattr(request.data, "keys") else set()
    task_ids = _parse_int_list(request.data.get("taskIds"))
    locked_task_ids = set(_parse_int_list(request.data.get("lockedTaskIds")))
    preview = force_preview or _as_bool(request.data.get("preview"), False)
    apply_schedule = False if preview else _as_bool(request.data.get("apply"), True)

    task_qs = TeachingTask.objects.filter(semester=semester).select_related("course", "teacher")
    if task_ids:
        task_qs = task_qs.filter(id__in=task_ids)
    task_list = list(task_qs)
    if not task_list:
        return JsonResponse(ResultJson(ret=(500, "该学期无可优化教学任务", None)).result)

    selected_task_ids = [task.id for task in task_list]
    teacher_ids = sorted({task.teacher_id for task in task_list if task.teacher_id})
    candidate_slots = _build_candidate_slots(task_list, request.data.get("timeSlots"))
    room_options = _build_room_options(task_list, request.data.get("roomOptions"))

    feedback_map = _build_teacher_feedback_map(teacher_ids, semester)
    student_conflicts = _build_student_conflicts(selected_task_ids)
    occupied_slots = _build_occupied_slots(semester, selected_task_ids)
    preference_map = _load_preference_map(
        teacher_ids=teacher_ids,
        semester=semester,
        override_payload=request.data.get("teacherPreferences") or [],
    )

    save_preferences = _as_bool(request.data.get("savePreferences"), False)
    if save_preferences:
        user_info = request.headers.user_info.get("user", {})
        operator_name = user_info.get("username", "")
        for teacher_id, pref in preference_map.items():
            _save_preference(
                teacher_id=teacher_id,
                semester=semester,
                avoid_friday_afternoon=bool(pref.get("avoid_friday_afternoon")),
                prefer_multimedia_room=bool(pref.get("prefer_multimedia_room")),
                preferred_slots=_normalize_slot_list(pref.get("preferred_slots")),
                avoid_slots=_normalize_slot_list(pref.get("avoid_slots")),
                preferred_rooms=[_clean_text(item) for item in (pref.get("preferred_rooms") or []) if _clean_text(item)],
                notes=_clean_text(pref.get("notes")),
                operator_name=operator_name,
            )

    fixed_assignments = {}
    for task in task_list:
        if task.id not in locked_task_ids:
            continue
        normalized_slot = normalize_time_slot(task.timeSlot)
        room = _clean_text(task.location)
        if normalized_slot and room:
            fixed_assignments[task.id] = {"time": normalized_slot, "room": room}

    task_payload = [{"id": task.id, "teacher_id": task.teacher_id} for task in task_list]
    optimizer = PersonalizedScheduleGA(
        task_list=task_payload,
        candidate_time_slots=candidate_slots,
        room_options=room_options,
        teacher_feedback=feedback_map,
        student_conflicts=student_conflicts,
        teacher_preferences=preference_map,
        occupied_slots=occupied_slots,
        fixed_assignments=fixed_assignments,
        population_size=_as_int(request.data.get("populationSize"), 80) or 80,
        max_generations=_as_int(request.data.get("maxGenerations"), 180) or 180,
        mutation_rate=float(request.data.get("mutationRate", 0.12)),
    )
    optimize_result = optimizer.run(top_n=_as_int(request.data.get("topN"), 3) or 3)

    best_schedule = optimize_result.get("best_schedule", {})
    best_metrics = optimize_result.get("best_metrics", {})
    alternatives = optimize_result.get("alternatives", [])

    update_count = 0
    if apply_schedule:
        for task in task_list:
            plan = best_schedule.get(task.id)
            if not plan:
                continue
            next_time = _clean_text(plan.get("time"))
            next_room = _clean_text(plan.get("room"))
            if not next_time or not next_room:
                continue
            if task.timeSlot == next_time and task.location == next_room:
                continue
            TeachingTask.objects.filter(id=task.id).update(
                timeSlot=next_time,
                location=next_room,
            )
            update_count += 1

    response_data = {
        "semester": semester,
        "preview": preview,
        "applied": apply_schedule,
        "update_count": update_count,
        "task_count": len(task_list),
        "candidate_time_slot_count": len(candidate_slots),
        "candidate_room_count": len(room_options),
        "teacher_preference_count": len(preference_map),
        "student_conflict_pairs": len(student_conflicts),
        "best_fitness": optimize_result.get("best_fitness", 0),
        "best_metrics": best_metrics,
        "best_assignments": _serialize_assignments(task_list, best_schedule, room_options),
        "alternatives": [
            {
                "fitness": item.get("fitness"),
                "metrics": item.get("metrics"),
                "assignments": _serialize_assignments(task_list, item.get("schedule", {}), room_options),
            }
            for item in alternatives
        ],
        "generations": optimize_result.get("generations", 0),
    }

    legacy_request = request_keys.issubset({"semester"}) and not preview and apply_schedule and not force_preview
    if legacy_request:
        return JsonResponse(
            ResultJson(
                ResultCode.SUCCESS,
                data=f"排课完成，更新 {update_count} 条任务",
            ).result
        )
    return JsonResponse(ResultJson(ResultCode.SUCCESS, data=response_data).result)


class AutoScheduleView(APIView):

    @permAuth("teaching:admin:task:edit")
    def post(self, request: Request, *args, **kwargs):
        return _optimize_schedule(request, force_preview=False)


class ScheduleSuggestionView(APIView):

    @permAuth("teaching:admin:task:edit")
    def post(self, request: Request, *args, **kwargs):
        return _optimize_schedule(request, force_preview=True)


class TeacherSchedulePreferenceView(APIView):

    @permAuth("teaching:admin:task:list")
    def get(self, request: Request, *args, **kwargs):
        teacher_id = _resolve_teacher_id(request.GET.get("teacherId") or request.GET.get("teacher"))
        semester = _clean_text(request.GET.get("semester"))

        if teacher_id:
            exact = TeacherSchedulePreference.objects.filter(
                teacher_id=teacher_id,
                semester=semester,
            ).first() if semester else None
            global_obj = TeacherSchedulePreference.objects.filter(
                teacher_id=teacher_id,
                semester="",
            ).first()
            target = exact or global_obj
            if target:
                data = _pref_obj_to_dict(target)
            else:
                data = {
                    "teacher_id": teacher_id,
                    "semester": semester,
                    "avoid_friday_afternoon": False,
                    "prefer_multimedia_room": False,
                    "preferred_slots": [],
                    "avoid_slots": [],
                    "preferred_rooms": [],
                    "notes": "",
                }
            return JsonResponse(ResultJson(ResultCode.SUCCESS, data=data).result)

        qs = TeacherSchedulePreference.objects.select_related("teacher").all().order_by("-update_time", "teacher_id")
        if semester:
            qs = qs.filter(Q(semester=semester) | Q(semester=""))
        data = [
            {
                **_pref_obj_to_dict(item),
                "teacher_name": item.teacher.nickName if item.teacher else "",
                "teacher_username": item.teacher.username if item.teacher else "",
            }
            for item in qs[:200]
        ]
        return JsonResponse(ResultJson(ResultCode.SUCCESS, data=data).result)

    @permAuth("teaching:admin:task:edit")
    def put(self, request: Request, *args, **kwargs):
        teacher_id = _resolve_teacher_id(request.data.get("teacherId") or request.data.get("teacher"))
        semester = _clean_text(request.data.get("semester"))
        if teacher_id is None:
            return JsonResponse(ResultJson(ret=(500, "缺少 teacherId", None)).result)

        preferred_slots = _normalize_slot_list(request.data.get("preferredTimeSlots", request.data.get("preferred_slots")))
        avoid_slots = _normalize_slot_list(request.data.get("avoidTimeSlots", request.data.get("avoid_slots")))
        preferred_rooms = [
            _clean_text(item)
            for item in _parse_list(request.data.get("preferredRooms", request.data.get("preferred_rooms")))
            if _clean_text(item)
        ]

        user_info = request.headers.user_info.get("user", {})
        pref = _save_preference(
            teacher_id=teacher_id,
            semester=semester,
            avoid_friday_afternoon=_as_bool(
                request.data.get("avoidFridayAfternoon", request.data.get("avoid_friday_afternoon")),
                False,
            ),
            prefer_multimedia_room=_as_bool(
                request.data.get("preferMultimediaRoom", request.data.get("prefer_multimedia_room")),
                False,
            ),
            preferred_slots=preferred_slots,
            avoid_slots=avoid_slots,
            preferred_rooms=preferred_rooms,
            notes=_clean_text(request.data.get("notes")),
            operator_name=user_info.get("username", ""),
        )
        return JsonResponse(ResultJson(ResultCode.SUCCESS, data=_pref_obj_to_dict(pref)).result)
