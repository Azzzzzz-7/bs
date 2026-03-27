import random
from datetime import date, timedelta, datetime
from decimal import Decimal

from django.core.management.base import BaseCommand
from django.db import transaction
from django.db.models import Q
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
    "鑰佸笀璁插緱澶ソ浜嗭紝鍙楃泭鍖祬",
    "璇剧▼鍐呭闈炲父娓呮櫚锛岃€佸笀寰堣鐪熻礋璐?,
    "璁茶В鐢熷姩鏈夎叮锛屾帹鑽愯繖闂ㄨ",
    "鑰佸笀涓撲笟姘村钩寰堥珮锛岃€愬績瑙ｇ瓟闂",
    "璇剧▼瀹夋帓鍚堢悊锛屾敹鑾峰緢澶?,
    "闈炲父妫掔殑璇剧▼锛岃€佸笀璁插緱娣卞叆娴呭嚭",
    "浼樼鐨勬暀瀛︼紝鍐呭涓板瘜璇︾粏",
]
NEUTRAL_COMMENTS = [
    "璇剧▼杩樿锛屼腑瑙勪腑鐭?,
    "鍐呭涓€鑸紝鏈変簺鍦版柟鍙互鏀硅繘",
    "鑰佸笀璁插緱杩樺彲浠ワ紝浣滀笟鏈夌偣澶?,
    "璇剧▼闅惧害閫備腑锛屾暣浣撹繕琛?,
    "鏁欏鍐呭姣旇緝甯歌",
]
NEGATIVE_COMMENTS = [
    "鍚笉鎳傦紝澶毦浜?,
    "璇剧▼寰堟棤鑱婏紝鐓ф湰瀹ｇ",
    "鑰佸笀璁插緱妯＄硦锛屽唴瀹规贩涔?,
    "澶樊浜嗭紝瀹屽叏鏄氮璐规椂闂?,
    "鍐呭鏋嚗锛岃浜哄け鏈?,
]

TEACHER_MENUS = [
    {"name": "鏁欏笀涓績", "type": "M", "path": "teacher", "component": "", "icon": "peoples", "order": 20, "children": [
        {"name": "鎴戠殑浠诲姟", "type": "C", "path": "task", "component": "teaching/teacher/task/index", "icon": "list", "order": 1,
         "perms": "teaching:teacher:task:list", "btn_perms": ["teaching:teacher:score:edit", "teaching:teacher:dashboard"]},
        {"name": "鑰冨嫟绠＄悊", "type": "C", "path": "attendance", "component": "teaching/teacher/attendance/index", "icon": "date", "order": 2,
         "perms": "teaching:teacher:attendance:list",
         "btn_perms": [
             "teaching:teacher:attendance:start",
             "teaching:teacher:attendance:edit",
             "teaching:teacher:attendance:qr",
             "teaching:teacher:attendance:import",
             "teaching:teacher:attendance:export",
         ]},
        {"name": "浣滀笟绠＄悊", "type": "C", "path": "homework", "component": "teaching/teacher/homework/index", "icon": "edit", "order": 3,
         "perms": "teaching:teacher:homework:list",
         "btn_perms": ["teaching:teacher:homework:add", "teaching:teacher:homework:edit", "teaching:teacher:homework:grade"]},
        {"name": "鎴愮哗绠＄悊", "type": "C", "path": "score", "component": "teaching/teacher/scoreManage/index", "icon": "chart", "order": 4,
         "perms": "teaching:teacher:score:edit"},
        {"name": "鏁欏璧勬枡", "type": "C", "path": "material", "component": "teaching/teacher/material/index", "icon": "documentation", "order": 5,
         "perms": "teaching:teacher:material:list",
         "btn_perms": ["teaching:teacher:material:add", "teaching:teacher:material:edit", "teaching:teacher:material:remove"]},
        {"name": "璋冭绠＄悊", "type": "C", "path": "adjustment", "component": "teaching/teacher/adjustment/index", "icon": "switch", "order": 6,
         "perms": "teaching:teacher:adjustment:list", "btn_perms": ["teaching:teacher:adjustment:add"]},
        {"name": "鏁欏璁″垝", "type": "C", "path": "plan", "component": "teaching/teacher/plan/index", "icon": "clipboard", "order": 7,
         "perms": "teaching:teacher:plan:list", "btn_perms": ["teaching:teacher:plan:add"]},
        {"name": "璇剧▼璇勪环", "type": "C", "path": "evaluation", "component": "teaching/teacher/evaluation/index", "icon": "rate", "order": 8,
         "perms": "teaching:teacher:evaluation:list"},
        {"name": "閫氱煡鍏憡", "type": "C", "path": "notice", "component": "teaching/teacher/notice/index", "icon": "message", "order": 9,
         "perms": "teaching:teacher:notice:list"},
    ]},
]

STUDENT_MENUS = [
    {"name": "瀛︾敓涓績", "type": "M", "path": "student-center", "component": "", "icon": "user", "order": 30, "children": [
        {"name": "鎴戠殑璇剧▼", "type": "C", "path": "course", "component": "teaching/student/course/index", "icon": "list", "order": 1,
         "perms": "teaching:student:course:list", "btn_perms": ["teaching:student:course:select"]},
        {"name": "閫夎涓績", "type": "C", "path": "available", "component": "teaching/student/available/index", "icon": "shopping", "order": 2,
         "perms": "teaching:student:course:select"},
        {"name": "鑰冨嫟璁板綍", "type": "C", "path": "attendance", "component": "teaching/student/attendance/index", "icon": "date", "order": 3,
         "perms": "teaching:student:attendance:log",
         "btn_perms": ["teaching:student:attendance:sign", "teaching:student:attendance:qrsign"]},
        {"name": "鎴戠殑浣滀笟", "type": "C", "path": "homework", "component": "teaching/student/homework/index", "icon": "edit", "order": 4,
         "perms": "teaching:student:homework:list", "btn_perms": ["teaching:student:homework:submit"]},
        {"name": "鎴戠殑鎴愮哗", "type": "C", "path": "score", "component": "teaching/student/score/index", "icon": "chart", "order": 5,
         "perms": "teaching:student:score:list"},
        {"name": "鏁欏璧勬枡", "type": "C", "path": "material", "component": "teaching/student/material/index", "icon": "documentation", "order": 6,
         "perms": "teaching:student:material:list", "btn_perms": ["teaching:student:material:download"]},
        {"name": "璇剧▼璇勪环", "type": "C", "path": "evaluation", "component": "teaching/student/evaluation/index", "icon": "message", "order": 7,
         "perms": "teaching:student:evaluation:list", "btn_perms": ["teaching:student:evaluation:add"]},
        {"name": "閫氱煡鍏憡", "type": "C", "path": "notice", "component": "teaching/student/notice/index", "icon": "message", "order": 8,
         "perms": "teaching:student:notice:list"},
        {"name": "瀛︾敓浠〃鐩?, "type": "C", "path": "dashboard", "component": "teaching/student/dashboard/index", "icon": "dashboard", "order": 0,
         "perms": "teaching:student:dashboard", "visible": "1"},
    ]},
]

STUDENT_USERNAME_PREFIX = "2022000"
TEACHER_USERNAME_PREFIX = "mock_teacher_"
COURSE_CODE_PREFIX = "MOCKC"
TOTAL_STUDENTS = 240
TOTAL_EXTRA_TEACHERS = 12
TOTAL_WEEKS = 15
SEMESTER_START = date(2025, 2, 24)
MOCK_COLLEGE_MAJOR_CONFIG = [
    {"deptId": "MOCK_CS", "deptName": "璁＄畻鏈哄闄?, "majors": ["杞欢宸ョ▼", "璁＄畻鏈虹瀛︿笌鎶€鏈?, "浜哄伐鏅鸿兘"]},
    {"deptId": "MOCK_IE", "deptName": "淇℃伅宸ョ▼瀛﹂櫌", "majors": ["閫氫俊宸ョ▼", "鐢靛瓙淇℃伅宸ョ▼", "鐗╄仈缃戝伐绋?]},
    {"deptId": "MOCK_ECO", "deptName": "缁忔祹绠＄悊瀛﹂櫌", "majors": ["宸ュ晢绠＄悊", "甯傚満钀ラ攢", "浼氳瀛?]},
    {"deptId": "MOCK_LANG", "deptName": "澶栧浗璇闄?, "majors": ["鑻辫", "鍟嗗姟鑻辫"]},
    {"deptId": "MOCK_ART", "deptName": "鑹烘湳璁捐瀛﹂櫌", "majors": ["瑙嗚浼犺揪璁捐", "鏁板瓧濯掍綋鑹烘湳"]},
]


class Command(BaseCommand):
    help = "Generate mock data for teaching system demo"

    def handle(self, *args, **options):
        with transaction.atomic():
            self._clean()
            depts = self._create_depts()
            primary_dept = depts[0]
            teacher = self._create_teacher(primary_dept)
            student_account = self._create_demo_student(primary_dept)
            self._create_roles_and_perms(teacher, student_account)
            extra_teachers = self._create_extra_teachers(depts)
            course = self._create_course(primary_dept)
            task = self._create_task(course, teacher)
            self._create_extra_courses(depts, [teacher] + extra_teachers)
            students = self._create_students()
            self._enroll(task, students)
            self._enroll_single(task, student_account)
            self._create_attendance(task, students)
            self._create_scores(task, students)
            self._create_demo_score(task, student_account)
            self._create_evaluations(task, students)
        self.stdout.write(self.style.SUCCESS("Mock data created."))
        self.stdout.write(self.style.SUCCESS(
            f"宸茬敓鎴愬鐢?{len(students)} 浜猴紝瑕嗙洊瀛﹂櫌 {len(depts)} 涓紝瑕嗙洊涓撲笟 {len({s.major for s in students if s.major})} 涓?
        ))
        self.stdout.write(self.style.SUCCESS(
            f"宸茬敓鎴愭暀甯?{len(extra_teachers) + 1} 浜猴紝璇剧▼ {Course.objects.filter(Q(code='CS3001') | Q(code__startswith=COURSE_CODE_PREFIX)).count()} 闂?
        ))
        self.stdout.write(self.style.SUCCESS("=" * 40))
        self.stdout.write(self.style.SUCCESS("鏁欏笀甯愬彿: teacher01 / 123456"))
        self.stdout.write(self.style.SUCCESS("瀛︾敓甯愬彿: student01 / 123456"))
        self.stdout.write(self.style.SUCCESS("=" * 40))

    def _clean(self):
        CourseEvaluation.objects.all().delete()
        Score.objects.filter(task__semester="2025-1").delete()
        Attendance.objects.filter(task__semester="2025-1").delete()
        StudentCourse.objects.filter(task__semester="2025-1").delete()
        TeachingTask.objects.filter(
            semester="2025-1"
        ).filter(
            Q(course__code="CS3001") | Q(course__code__startswith=COURSE_CODE_PREFIX)
        ).delete()
        Course.objects.filter(Q(code="CS3001") | Q(code__startswith=COURSE_CODE_PREFIX)).delete()
        demo_user_ids = list(
            SystemUser.objects.filter(
                username__startswith=STUDENT_USERNAME_PREFIX, userType="02"
            ).values_list("userId", flat=True)
        )
        demo_user_ids.extend(
            SystemUser.objects.filter(
                username__startswith=TEACHER_USERNAME_PREFIX, userType="01"
            ).values_list("userId", flat=True)
        )
        demo_user_ids.extend(
            SystemUser.objects.filter(
                username__in=["teacher01", "student01"]
            ).values_list("userId", flat=True)
        )
        if demo_user_ids:
            SystemUserRole.objects.filter(userId__in=demo_user_ids).delete()
        SystemUser.objects.filter(username__startswith=STUDENT_USERNAME_PREFIX, userType="02").delete()
        SystemUser.objects.filter(username__startswith=TEACHER_USERNAME_PREFIX, userType="01").delete()
        SystemUser.objects.filter(username__in=["teacher01", "student01"]).delete()
        for rk in ["mockTeacher", "mockStudent"]:
            role = SystemRole.objects.filter(roleKey=rk).first()
            if role:
                SystemRoleMenu.objects.filter(roleId=role.roleId).delete()
        SystemRole.objects.filter(roleKey__in=["mockTeacher", "mockStudent"]).delete()
        # Do not clear all teaching menus, otherwise admin menus are removed too.
        legacy_mock_menu_q = (
            Q(path__in=["teacher", "student-center"]) |
            Q(perms__startswith="teaching:teacher:") |
            Q(perms__startswith="teaching:student:")
        )
        SystemMenu.objects.filter(Q(createBy="init_mock_data") | legacy_mock_menu_q).delete()
        SystemDept.objects.filter(deptId__startswith="MOCK_").delete()

    def _create_depts(self) -> list[SystemDept]:
        depts: list[SystemDept] = []
        for idx, cfg in enumerate(MOCK_COLLEGE_MAJOR_CONFIG, start=1):
            dept, _ = SystemDept.objects.get_or_create(
                deptId=cfg["deptId"],
                defaults={
                    "deptName": cfg["deptName"],
                    "parentId": "0",
                    "orderNum": idx,
                    "status": "0",
                },
            )
            depts.append(dept)
        return depts

    def _create_teacher(self, dept: SystemDept) -> SystemUser:
        pwd = HashCipher.md5(config.ENCRYPT_STRING + "123456")
        teacher = SystemUser.objects.create(
            userId=Sf.generate(),
            username="teacher01",
            nickName="鐜嬫暀鎺?,
            userType="01",
            deptId=dept.deptId,
            password=pwd,
        )
        return teacher

    def _create_extra_teachers(self, depts: list[SystemDept]) -> list[SystemUser]:
        pwd = HashCipher.md5(config.ENCRYPT_STRING + "123456")
        dept_major_pairs = []
        for cfg in MOCK_COLLEGE_MAJOR_CONFIG:
            for major in cfg["majors"]:
                dept_major_pairs.append((cfg["deptId"], major))

        teachers: list[SystemUser] = []
        for i in range(TOTAL_EXTRA_TEACHERS):
            dept_id, major = dept_major_pairs[i % len(dept_major_pairs)]
            teacher = SystemUser.objects.create(
                userId=Sf.generate(),
                username=f"{TEACHER_USERNAME_PREFIX}{i + 1:03d}",
                nickName=f"{fake.name()}鑰佸笀",
                userType="01",
                deptId=dept_id,
                major=major,
                password=pwd,
            )
            ensure_default_role_binding(teacher)
            teachers.append(teacher)
        return teachers

    def _create_demo_student(self, dept: SystemDept) -> SystemUser:
        pwd = HashCipher.md5(config.ENCRYPT_STRING + "123456")
        student = SystemUser.objects.create(
            userId=Sf.generate(),
            username="student01",
            nickName="寮犲悓瀛?,
            userType="02",
            deptId=dept.deptId,
            major=MOCK_COLLEGE_MAJOR_CONFIG[0]["majors"][0],
            password=pwd,
        )
        return student

    def _create_roles_and_perms(self, teacher: SystemUser, student: SystemUser):
        teacher_role_id = Sf.generate()
        student_role_id = Sf.generate()

        SystemRole.objects.create(
            roleId=teacher_role_id, roleName="鏁欏笀瑙掕壊", roleKey="mockTeacher", roleSort=10, status="0",
        )
        SystemRole.objects.create(
            roleId=student_role_id, roleName="瀛︾敓瑙掕壊", roleKey="mockStudent", roleSort=11, status="0",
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
                createBy="init_mock_data",
            )
            SystemRoleMenu.objects.create(menuId=menu_id, roleId=role_id)

            for bp in item.get("btn_perms", []):
                btn_id = Sf.generate()
                SystemMenu.objects.create(
                    menuId=btn_id, menuName=bp, parentId=menu_id,
                    menuType="F", perms=bp, status="0",
                    createBy="init_mock_data",
                )
                SystemRoleMenu.objects.create(menuId=btn_id, roleId=role_id)

            for child in item.get("children", []):
                self._build_menus([child], role_id, parent_id=menu_id)

    def _enroll_single(self, task: TeachingTask, student: SystemUser):
        StudentCourse.objects.get_or_create(task=task, student=student)
        Score.objects.get_or_create(task=task, student=student)

    def _create_course(self, dept: SystemDept) -> Course:
        course = Course.objects.create(
            name="Python楂樼骇缂栫▼",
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
            location="鏁欏妤糀-301",
            timeSlot="鍛ㄤ簩 3-4鑺?,
        )
        return task

    def _create_extra_courses(self, depts: list[SystemDept], teachers: list[SystemUser]):
        category_cycle = ["涓撲笟鏍稿績璇?, "鍏叡鍩虹璇?, "閫変慨璇?]
        dept_id_to_name = {item["deptId"]: item["deptName"] for item in MOCK_COLLEGE_MAJOR_CONFIG}

        course_index = 1
        teacher_index = 0
        for cfg in MOCK_COLLEGE_MAJOR_CONFIG:
            dept = next((d for d in depts if d.deptId == cfg["deptId"]), None)
            if not dept:
                continue
            for major in cfg["majors"]:
                category = category_cycle[(course_index - 1) % len(category_cycle)]
                course = Course.objects.create(
                    name=f"{major}瀵艰",
                    code=f"{COURSE_CODE_PREFIX}{course_index:03d}",
                    credit=Decimal("2.0"),
                    dept=dept,
                    category=category,
                    major=major,
                )
                teacher = teachers[teacher_index % len(teachers)]
                teacher_index += 1
                TeachingTask.objects.create(
                    semester="2025-1",
                    course=course,
                    teacher=teacher,
                    location=f"{dept_id_to_name.get(cfg['deptId'], '鏁欏妤?)}-201",
                    timeSlot=f"鍛▄(course_index % 5) + 1} 1-2鑺?,
                )
                course_index += 1

    def _create_students(self) -> list[SystemUser]:
        pwd = HashCipher.md5(config.ENCRYPT_STRING + "123456")
        students = []
        student_profiles = []
        for cfg in MOCK_COLLEGE_MAJOR_CONFIG:
            for major in cfg["majors"]:
                student_profiles.append((cfg["deptId"], major))
        for i in range(TOTAL_STUDENTS):
            dept_id, major = student_profiles[i % len(student_profiles)]
            stu = SystemUser(
                userId=Sf.generate(),
                username=f"{STUDENT_USERNAME_PREFIX}{i:03d}",
                nickName=fake.name(),
                userType="02",
                deptId=dept_id,
                major=major,
                password=pwd,
            )
            students.append(stu)
        SystemUser.objects.bulk_create(students, batch_size=100)
        students = list(
            SystemUser.objects.filter(
                username__startswith=STUDENT_USERNAME_PREFIX, userType="02"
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

