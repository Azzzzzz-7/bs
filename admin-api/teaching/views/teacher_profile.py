from django.db.models import Avg, Count
from django.http.response import JsonResponse
from rest_framework.request import Request
from rest_framework.views import APIView

from teaching.models import Score, StudentCourse, TeachingTask
from utils.myResFormat import ResultJson, ResultCode
from web.models import SystemDept, SystemUser
from web.system.views import permAuth


class TeacherProfileView(APIView):

    @permAuth("teaching:teacher:task:list")
    def get(self, request: Request, *args, **kwargs):
        user_info = request.headers.user_info
        user_id = user_info.get("user", {}).get("userId", "")

        teacher = SystemUser.objects.filter(userId=user_id).first()
        if not teacher:
            return JsonResponse(ResultJson(ret=(500, "教师信息不存在", None)).result)

        tasks_qs = (
            TeachingTask.objects.filter(teacher=teacher)
            .select_related("course", "course__dept")
            .annotate(student_count=Count("studentcourse"))
        )
        tasks = list(tasks_qs)

        semesters = sorted({item.semester for item in tasks}, reverse=True)

        score_by_task = dict(
            Score.objects.filter(task__in=tasks, totalScore__isnull=False)
            .values("task_id")
            .annotate(avg_score=Avg("totalScore"))
            .values_list("task_id", "avg_score")
        )

        history = []
        for semester in semesters:
            semester_tasks = [item for item in tasks if item.semester == semester]
            history.append(
                {
                    "semester": semester,
                    "taskCount": len(semester_tasks),
                    "courses": [
                        {
                            "taskId": task.id,
                            "courseName": task.course.name,
                            "courseCode": task.course.code,
                            "credit": str(task.course.credit),
                            "hours": task.course.hours,
                            "location": task.location,
                            "timeSlot": task.timeSlot,
                            "deptName": task.course.dept.deptName if task.course.dept else "",
                            "studentCount": task.student_count,
                            "avgScore": (
                                round(float(score_by_task.get(task.id)), 2)
                                if score_by_task.get(task.id) is not None
                                else None
                            ),
                            "confirmed": task.confirmed,
                        }
                        for task in semester_tasks
                    ],
                }
            )

        total_tasks = tasks_qs.count()
        total_semesters = len(semesters)
        confirmed_tasks = tasks_qs.filter(confirmed=True).count()
        total_courses = tasks_qs.values("course_id").distinct().count()
        total_students = (
            StudentCourse.objects.filter(task__teacher=teacher)
            .values("student")
            .distinct()
            .count()
        )

        avg_total_score = (
            Score.objects.filter(task__teacher=teacher, totalScore__isnull=False)
            .aggregate(avg=Avg("totalScore"))
            .get("avg")
        )

        dept_name = ""
        if teacher.deptId:
            dept_name = (
                SystemDept.objects.filter(deptId=teacher.deptId)
                .values_list("deptName", flat=True)
                .first()
                or ""
            )

        qualification = {
            "name": teacher.nickName,
            "username": teacher.username,
            "email": teacher.email,
            "phone": teacher.phone,
            "sex": teacher.sex,
            "deptName": dept_name,
            "status": teacher.status,
            "userType": teacher.userType,
            "title": "教授" if "教授" in (teacher.nickName or "") else "教师",
            "createTime": teacher.create_time.strftime("%Y-%m-%d %H:%M:%S") if teacher.create_time else "",
            "lastLoginTime": teacher.loginDate or "",
            "totalSemesters": total_semesters,
            "totalTasks": total_tasks,
            "confirmedTasks": confirmed_tasks,
            "totalCourses": total_courses,
            "totalStudents": total_students,
            "avgTotalScore": round(float(avg_total_score), 2) if avg_total_score is not None else None,
        }

        return JsonResponse(
            ResultJson(
                ResultCode.SUCCESS,
                data={
                    "qualification": qualification,
                    "history": history,
                },
            ).result
        )
