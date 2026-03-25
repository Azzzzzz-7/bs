from django.db.models import Q
from django.utils import timezone

from teaching.models import NoticeReadLog, StudentCourse, TeachingNotice, TeachingTask


def _active_notice_q() -> Q:
    now = timezone.now()
    return Q(status="1") & (Q(expire_time__isnull=True) | Q(expire_time__gt=now))


def _department_notice_q(user) -> Q:
    dept_id = getattr(user, "deptId", "")
    if dept_id:
        return Q(target_dept__isnull=True) | Q(target_dept__deptId=dept_id)
    return Q(target_dept__isnull=True)


def _base_notice_queryset():
    return TeachingNotice.objects.select_related(
        "target_dept", "creator", "target_task", "target_task__course"
    )


def get_student_task_ids(student) -> list:
    return list(StudentCourse.objects.filter(student=student).values_list("task_id", flat=True))


def get_teacher_task_ids(teacher) -> list:
    return list(TeachingTask.objects.filter(teacher=teacher).values_list("id", flat=True))


def get_student_notice_queryset(student, task_ids=None):
    task_ids = task_ids if task_ids is not None else get_student_task_ids(student)
    return _base_notice_queryset().filter(
        _active_notice_q()
    ).filter(
        (Q(target_task__isnull=True) & _department_notice_q(student)) |
        Q(target_task_id__in=task_ids)
    ).order_by("-publish_time", "-create_time").distinct()


def get_teacher_notice_queryset(teacher):
    return _base_notice_queryset().filter(
        _active_notice_q()
    ).filter(
        Q(target_task__isnull=True) & _department_notice_q(teacher)
    ).order_by("-publish_time", "-create_time").distinct()


def get_teacher_created_notice_queryset(teacher):
    return _base_notice_queryset().filter(
        creator=teacher
    ).filter(
        Q(expire_time__isnull=True) | Q(expire_time__gt=timezone.now())
    ).order_by("-create_time")


def get_notice_read_ids(user, notice_ids: list) -> set:
    if not notice_ids:
        return set()
    return set(
        NoticeReadLog.objects.filter(user=user, notice_id__in=notice_ids).values_list("notice_id", flat=True)
    )


def annotate_notice_read_state(items: list, user) -> list:
    notice_ids = [item.get("id") for item in items if item.get("id") is not None]
    read_ids = get_notice_read_ids(user, notice_ids)
    for item in items:
        item["is_read"] = item.get("id") in read_ids
    return items


def teacher_can_access_notice(teacher, notice_id) -> bool:
    return get_teacher_notice_queryset(teacher).filter(id=notice_id).exists()


def student_can_access_notice(student, notice_id) -> bool:
    return get_student_notice_queryset(student).filter(id=notice_id).exists()
