import random
from datetime import date, timedelta, datetime
from decimal import Decimal

from django.core.management.base import BaseCommand
from django.db import transaction
from faker import Faker

from config import config
from teaching.models import (
    Course, TeachingTask, StudentCourse, Attendance, Score, CourseEvaluation,
)
from teaching.utils.algorithm import analyze_sentiment
from utils.myEncrypt import HashCipher
from utils.mySnowflake import Sf
from web.auth_utils import ensure_default_role_binding
from web.models import SystemDept, SystemUser, SystemRole, SystemMenu, SystemRoleMenu, SystemUserRole

fake = Faker("zh_CN")

POSITIVE_COMMENTS = [
    "老师讲得太好了，受益匪浅",
    "课程内容非常清晰，老师很认真负责",
    "讲解生动有趣，推荐这门课",
    "老师专业水平很高，耐心解答问题",
    "课程安排合理，收获很大",
    "非常棒的课程，老师讲得深入浅出",
    "优秀的教学，内容丰富详细",
]
NEUTRAL_COMMENTS = [
    "课程还行，中规中矩",
    "内容一般，有些地方可以改进",
    "老师讲得还可以，作业有点多",
    "课程难度适中，整体还行",
    "教学内容比较常规",
]
NEGATIVE_COMMENTS = [
    "听不懂，太难了",
    "课程很无聊，照本宣科",
    "老师讲得模糊，内容混乱",
    "太差了，完全是浪费时间",
    "内容枯燥，让人失望",
]

TEACHER_MENUS = [
    {"name": "教师中心", "type": "M", "path": "teacher", "component": "", "icon": "peoples", "order": 20, "children": [
        {"name": "我的任务", "type": "C", "path": "task", "component": "teaching/teacher/task/index", "icon": "list", "order": 1,
         "perms": "teaching:teacher:task:list", "btn_perms": ["teaching:teacher:score:edit", "teaching:teacher:dashboard"]},
        {"name": "考勤管理", "type": "C", "path": "attendance", "component": "teaching/teacher/attendance/index", "icon": "date", "order": 2,
         "perms": "teaching:teacher:attendance:list",
         "btn_perms": [
             "teaching:teacher:attendance:start",
             "teaching:teacher:attendance:edit",
             "teaching:teacher:attendance:qr",
             "teaching:teacher:attendance:import",
             "teaching:teacher:attendance:export",
         ]},
        {"name": "作业管理", "type": "C", "path": "homework", "component": "teaching/teacher/homework/index", "icon": "edit", "order": 3,
         "perms": "teaching:teacher:homework:list",
         "btn_perms": ["teaching:teacher:homework:add", "teaching:teacher:homework:edit", "teaching:teacher:homework:grade"]},
        {"name": "成绩管理", "type": "C", "path": "score", "component": "teaching/teacher/scoreManage/index", "icon": "chart", "order": 4,
         "perms": "teaching:teacher:score:edit"},
        {"name": "教学资料", "type": "C", "path": "material", "component": "teaching/teacher/material/index", "icon": "documentation", "order": 5,
         "perms": "teaching:teacher:material:list",
         "btn_perms": ["teaching:teacher:material:add", "teaching:teacher:material:edit", "teaching:teacher:material:remove"]},
        {"name": "调课管理", "type": "C", "path": "adjustment", "component": "teaching/teacher/task/index", "icon": "swap", "order": 6,
         "perms": "teaching:teacher:adjustment:list", "btn_perms": ["teaching:teacher:adjustment:add"]},
        {"name": "教学计划", "type": "C", "path": "plan", "component": "teaching/teacher/task/index", "icon": "clipboard", "order": 7,
         "perms": "teaching:teacher:plan:list", "btn_perms": ["teaching:teacher:plan:add"]},
        {"name": "课程评价", "type": "C", "path": "evaluation", "component": "teaching/teacher/task/index", "icon": "message", "order": 8,
         "perms": "teaching:teacher:evaluation:list"},
        {"name": "閫氱煡鍏憡", "type": "C", "path": "notice", "component": "teaching/teacher/notice/index", "icon": "message", "order": 9,
         "perms": "teaching:teacher:notice:list"},
    ]},
]

STUDENT_MENUS = [
    {"name": "学生中心", "type": "M", "path": "student-center", "component": "", "icon": "user", "order": 30, "children": [
        {"name": "我的课程", "type": "C", "path": "course", "component": "teaching/student/course/index", "icon": "list", "order": 1,
         "perms": "teaching:student:course:list", "btn_perms": ["teaching:student:course:select"]},
        {"name": "选课中心", "type": "C", "path": "available", "component": "teaching/student/available/index", "icon": "shopping", "order": 2,
         "perms": "teaching:student:course:select"},
        {"name": "考勤记录", "type": "C", "path": "attendance", "component": "teaching/student/attendance/index", "icon": "date", "order": 3,
         "perms": "teaching:student:attendance:log",
         "btn_perms": ["teaching:student:attendance:sign", "teaching:student:attendance:qrsign"]},
        {"name": "我的作业", "type": "C", "path": "homework", "component": "teaching/student/homework/index", "icon": "edit", "order": 4,
         "perms": "teaching:student:homework:list", "btn_perms": ["teaching:student:homework:submit"]},
        {"name": "我的成绩", "type": "C", "path": "score", "component": "teaching/student/score/index", "icon": "chart", "order": 5,
         "perms": "teaching:student:score:list"},
        {"name": "教学资料", "type": "C", "path": "material", "component": "teaching/student/material/index", "icon": "documentation", "order": 6,
         "perms": "teaching:student:material:list", "btn_perms": ["teaching:student:material:download"]},
        {"name": "课程评价", "type": "C", "path": "evaluation", "component": "teaching/student/evaluation/index", "icon": "message", "order": 7,
         "perms": "teaching:student:evaluation:list", "btn_perms": ["teaching:student:evaluation:add"]},
        {"name": "通知公告", "type": "C", "path": "notice", "component": "teaching/student/notice/index", "icon": "message", "order": 8,
         "perms": "teaching:student:notice:list"},
        {"name": "学生仪表盘", "type": "C", "path": "dashboard", "component": "teaching/student/dashboard/index", "icon": "dashboard", "order": 0,
         "perms": "teaching:student:dashboard", "visible": "1"},
    ]},
]

TOTAL_STUDENTS = 50
TOTAL_WEEKS = 15
SEMESTER_START = date(2025, 2, 24)


class Command(BaseCommand):
    help = "Generate mock data for teaching system demo"

    def handle(self, *args, **options):
        with transaction.atomic():
            self._clean()
            dept = self._create_dept()
            teacher = self._create_teacher(dept)
            student_account = self._create_demo_student(dept)
            self._create_roles_and_perms(teacher, student_account)
            course = self._create_course(dept)
            task = self._create_task(course, teacher)
            students = self._create_students(dept)
            self._enroll(task, students)
            self._enroll_single(task, student_account)
            self._create_attendance(task, students)
            self._create_scores(task, students)
            self._create_demo_score(task, student_account)
            self._create_evaluations(task, students)
        self.stdout.write(self.style.SUCCESS("Mock data created."))
        self.stdout.write(self.style.SUCCESS("=" * 40))
        self.stdout.write(self.style.SUCCESS("教师帐号: teacher01 / 123456"))
        self.stdout.write(self.style.SUCCESS("学生帐号: student01 / 123456"))
        self.stdout.write(self.style.SUCCESS("=" * 40))

    def _clean(self):
        CourseEvaluation.objects.all().delete()
        Score.objects.filter(task__semester="2025-1").delete()
        Attendance.objects.filter(task__semester="2025-1").delete()
        StudentCourse.objects.filter(task__semester="2025-1").delete()
        TeachingTask.objects.filter(semester="2025-1", course__code="CS3001").delete()
        Course.objects.filter(code="CS3001").delete()
        demo_user_ids = list(
            SystemUser.objects.filter(
                username__startswith="2022000", userType="02"
            ).values_list("userId", flat=True)
        )
        demo_user_ids.extend(
            SystemUser.objects.filter(
                username__in=["teacher01", "student01"]
            ).values_list("userId", flat=True)
        )
        if demo_user_ids:
            SystemUserRole.objects.filter(userId__in=demo_user_ids).delete()
        SystemUser.objects.filter(username__startswith="2022000", userType="02").delete()
        SystemUser.objects.filter(username__in=["teacher01", "student01"]).delete()
        for rk in ["mockTeacher", "mockStudent"]:
            role = SystemRole.objects.filter(roleKey=rk).first()
            if role:
                SystemRoleMenu.objects.filter(roleId=role.roleId).delete()
        SystemRole.objects.filter(roleKey__in=["mockTeacher", "mockStudent"]).delete()
        SystemMenu.objects.filter(perms__startswith="teaching:").delete()
        SystemDept.objects.filter(deptId="MOCK_CS").delete()

    def _create_dept(self) -> SystemDept:
        dept, _ = SystemDept.objects.get_or_create(
            deptId="MOCK_CS",
            defaults={"deptName": "计算机学院", "parentId": "0", "orderNum": 1, "status": "0"},
        )
        return dept

    def _create_teacher(self, dept: SystemDept) -> SystemUser:
        pwd = HashCipher.md5(config.ENCRYPT_STRING + "123456")
        teacher = SystemUser.objects.create(
            userId=Sf.generate(),
            username="teacher01",
            nickName="王教授",
            userType="01",
            deptId=dept.deptId,
            password=pwd,
        )
        return teacher

    def _create_demo_student(self, dept: SystemDept) -> SystemUser:
        pwd = HashCipher.md5(config.ENCRYPT_STRING + "123456")
        student = SystemUser.objects.create(
            userId=Sf.generate(),
            username="student01",
            nickName="张同学",
            userType="02",
            deptId=dept.deptId,
            password=pwd,
        )
        return student

    def _create_roles_and_perms(self, teacher: SystemUser, student: SystemUser):
        teacher_role_id = Sf.generate()
        student_role_id = Sf.generate()

        SystemRole.objects.create(
            roleId=teacher_role_id, roleName="教师角色", roleKey="mockTeacher", roleSort=10, status="0",
        )
        SystemRole.objects.create(
            roleId=student_role_id, roleName="学生角色", roleKey="mockStudent", roleSort=11, status="0",
        )

        self._build_menus(TEACHER_MENUS, teacher_role_id)
        self._build_menus(STUDENT_MENUS, student_role_id)

        SystemUserRole.objects.create(userId=teacher.userId, roleId=teacher_role_id)
        SystemUserRole.objects.create(userId=student.userId, roleId=student_role_id)

    def _build_menus(self, menu_tree: list, role_id: str, parent_id: str = "0"):
        for item in menu_tree:
            menu_id = Sf.generate()
            SystemMenu.objects.create(
                menuId=menu_id,
                menuName=item["name"],
                parentId=parent_id,
                menuType=item["type"],
                path=item.get("path", ""),
                component=item.get("component", ""),
                icon=item.get("icon", ""),
                orderNum=item.get("order", 0),
                perms=item.get("perms", ""),
                status="0",
                visible=item.get("visible", "0"),
                isFrame="1",
                isCache="0",
            )
            SystemRoleMenu.objects.create(menuId=menu_id, roleId=role_id)

            for bp in item.get("btn_perms", []):
                btn_id = Sf.generate()
                SystemMenu.objects.create(
                    menuId=btn_id, menuName=bp, parentId=menu_id,
                    menuType="F", perms=bp, status="0",
                )
                SystemRoleMenu.objects.create(menuId=btn_id, roleId=role_id)

            for child in item.get("children", []):
                self._build_menus([child], role_id, parent_id=menu_id)

    def _enroll_single(self, task: TeachingTask, student: SystemUser):
        StudentCourse.objects.get_or_create(task=task, student=student)
        Score.objects.get_or_create(task=task, student=student)

    def _create_course(self, dept: SystemDept) -> Course:
        course = Course.objects.create(
            name="Python高级编程",
            code="CS3001",
            credit=Decimal("4.0"),
            dept=dept,
        )
        return course

    def _create_task(self, course: Course, teacher: SystemUser) -> TeachingTask:
        task = TeachingTask.objects.create(
            semester="2025-1",
            course=course,
            teacher=teacher,
            location="教学楼A-301",
            timeSlot="周二 3-4节",
        )
        return task

    def _create_students(self, dept: SystemDept) -> list[SystemUser]:
        pwd = HashCipher.md5(config.ENCRYPT_STRING + "123456")
        students = []
        for i in range(TOTAL_STUDENTS):
            stu = SystemUser(
                userId=Sf.generate(),
                username=f"2022000{i:02d}",
                nickName=fake.name(),
                userType="02",
                deptId=dept.deptId,
                password=pwd,
            )
            students.append(stu)
        SystemUser.objects.bulk_create(students, batch_size=100)
        students = list(
            SystemUser.objects.filter(
                username__startswith="2022000", userType="02"
            ).order_by("username")
        )
        for student in students:
            ensure_default_role_binding(student)
        return students

    def _enroll(self, task: TeachingTask, students: list[SystemUser]):
        objs = [StudentCourse(task=task, student=s) for s in students]
        StudentCourse.objects.bulk_create(objs, batch_size=100)

    def _get_group(self, idx: int) -> str:
        if idx < 10:
            return "excellent"
        if idx < 40:
            return "average"
        return "risk"

    def _create_attendance(self, task: TeachingTask, students: list[SystemUser]):
        objs = []
        for idx, stu in enumerate(students):
            group = self._get_group(idx)
            for week in range(1, TOTAL_WEEKS + 1):
                att_date = SEMESTER_START + timedelta(weeks=week - 1)
                if group == "excellent":
                    status = "1"
                elif group == "average":
                    status = "1" if random.random() < 0.90 else random.choice(["2", "4"])
                else:
                    status = "1" if random.random() < 0.45 else random.choice(["3", "4", "5"])
                sign_time = datetime.combine(att_date, datetime.min.time().replace(hour=8, minute=random.randint(0, 30))) if status == "1" else None
                objs.append(Attendance(
                    task=task, student=stu, status=status,
                    date=att_date, week=week, sign_time=sign_time,
                ))
        Attendance.objects.bulk_create(objs, batch_size=500)

    def _create_scores(self, task: TeachingTask, students: list[SystemUser]):
        objs = []
        for idx, stu in enumerate(students):
            group = self._get_group(idx)
            if group == "excellent":
                daily = random.uniform(90, 100)
                exam = random.uniform(90, 100)
            elif group == "average":
                daily = random.uniform(70, 89)
                exam = random.uniform(70, 89)
            else:
                daily = random.uniform(40, 65)
                exam = random.uniform(40, 65)
            total = round(daily * 0.4 + exam * 0.6, 2)
            objs.append(Score(
                task=task, student=stu,
                dailyScore=Decimal(str(round(daily, 2))),
                examScore=Decimal(str(round(exam, 2))),
                totalScore=Decimal(str(total)),
            ))
        Score.objects.bulk_create(objs, batch_size=100)

    def _create_demo_score(self, task: TeachingTask, student: SystemUser):
        daily = Decimal("88.00")
        midterm = Decimal("90.00")
        exam = Decimal("92.00")
        total = (daily * Decimal("0.2") + midterm * Decimal("0.3") + exam * Decimal("0.5")).quantize(Decimal("0.01"))
        Score.objects.update_or_create(
            task=task,
            student=student,
            defaults={
                "dailyScore": daily,
                "midtermScore": midterm,
                "examScore": exam,
                "totalScore": total,
            },
        )

    def _create_evaluations(self, task: TeachingTask, students: list[SystemUser]):
        objs = []
        for idx, stu in enumerate(students):
            group = self._get_group(idx)
            if group == "excellent":
                star = Decimal(str(round(random.uniform(4.5, 5.0), 1)))
                comment = random.choice(POSITIVE_COMMENTS)
            elif group == "average":
                star = Decimal(str(round(random.uniform(3.0, 4.0), 1)))
                comment = random.choice(NEUTRAL_COMMENTS)
            else:
                star = Decimal(str(round(random.uniform(1.0, 2.5), 1)))
                comment = random.choice(NEGATIVE_COMMENTS)
            sentiment = analyze_sentiment(comment)
            objs.append(CourseEvaluation(
                task=task, student=stu, score=star,
                comment=comment, sentiment_label=sentiment,
                is_anonymous=random.choice([True, False]),
            ))
        CourseEvaluation.objects.bulk_create(objs, batch_size=100)
