from teaching.models import Score, StudentCourse


def ensure_task_score_records(task) -> int:
    task_id = getattr(task, "id", task)
    student_ids = list(
        StudentCourse.objects.filter(task_id=task_id).values_list("student_id", flat=True)
    )
    if not student_ids:
        return 0

    existing_student_ids = set(
        Score.objects.filter(task_id=task_id, student_id__in=student_ids).values_list("student_id", flat=True)
    )
    missing_student_ids = [student_id for student_id in student_ids if student_id not in existing_student_ids]
    if not missing_student_ids:
        return 0

    Score.objects.bulk_create(
        [Score(task_id=task_id, student_id=student_id) for student_id in missing_student_ids],
        ignore_conflicts=True,
    )
    return len(missing_student_ids)


def ensure_student_score_records(student) -> int:
    student_id = getattr(student, "userId", student)
    task_ids = list(
        StudentCourse.objects.filter(student_id=student_id).values_list("task_id", flat=True)
    )
    if not task_ids:
        return 0

    existing_task_ids = set(
        Score.objects.filter(student_id=student_id, task_id__in=task_ids).values_list("task_id", flat=True)
    )
    missing_task_ids = [task_id for task_id in task_ids if task_id not in existing_task_ids]
    if not missing_task_ids:
        return 0

    Score.objects.bulk_create(
        [Score(task_id=task_id, student_id=student_id) for task_id in missing_task_ids],
        ignore_conflicts=True,
    )
    return len(missing_task_ids)
