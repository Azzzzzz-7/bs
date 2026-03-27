from rest_framework import serializers

from teaching.models import (
    Course,
    CourseAdjustment,
    CourseCategory,
    CourseEvaluation,
    Homework,
    HomeworkSubmission,
    Score,
    StudentCourse,
    TeachingMaterial,
    TeachingNotice,
    TeachingPlan,
    TeachingTask,
    Attendance,
)
from teaching.utils.objective_grading import (
    extract_answers_from_text,
    parse_objective_questions_payload,
    sanitize_questions_for_student,
)
from web.models import SystemUser
from web.serializer import SystemUserSerializer


class CourseSerializer(serializers.ModelSerializer):
    update_time = serializers.DateTimeField(format='%Y-%m-%d %H:%M:%S', read_only=True)
    create_time = serializers.DateTimeField(format='%Y-%m-%d %H:%M:%S', read_only=True)
    dept_name = serializers.CharField(source='dept.deptName', read_only=True)
    category_name = serializers.SerializerMethodField()
    category_id = serializers.IntegerField(source='category_ref_id', read_only=True)

    class Meta:
        model = Course
        fields = '__all__'

    def get_category_name(self, obj):
        if obj.category_ref_id and obj.category_ref:
            return obj.category_ref.name
        return obj.category or ""


class CourseCategorySerializer(serializers.ModelSerializer):
    update_time = serializers.DateTimeField(format='%Y-%m-%d %H:%M:%S', read_only=True)
    create_time = serializers.DateTimeField(format='%Y-%m-%d %H:%M:%S', read_only=True)
    parent_name = serializers.CharField(source='parent.name', read_only=True, default='')
    parent_id = serializers.IntegerField(read_only=True)

    class Meta:
        model = CourseCategory
        fields = '__all__'


class TeachingTaskSerializer(serializers.ModelSerializer):
    update_time = serializers.DateTimeField(format='%Y-%m-%d %H:%M:%S', read_only=True)
    create_time = serializers.DateTimeField(format='%Y-%m-%d %H:%M:%S', read_only=True)
    course_name = serializers.CharField(source='course.name', read_only=True)
    course_code = serializers.CharField(source='course.code', read_only=True)
    teacher_name = serializers.CharField(source='teacher.nickName', read_only=True)

    class Meta:
        model = TeachingTask
        fields = '__all__'


class StudentCourseSerializer(serializers.ModelSerializer):
    update_time = serializers.DateTimeField(format='%Y-%m-%d %H:%M:%S', read_only=True)
    create_time = serializers.DateTimeField(format='%Y-%m-%d %H:%M:%S', read_only=True)
    course_name = serializers.CharField(source='task.course.name', read_only=True)
    course_code = serializers.CharField(source='task.course.code', read_only=True)
    teacher_name = serializers.CharField(source='task.teacher.nickName', read_only=True)
    semester = serializers.CharField(source='task.semester', read_only=True)
    location = serializers.CharField(source='task.location', read_only=True)
    timeSlot = serializers.CharField(source='task.timeSlot', read_only=True)

    class Meta:
        model = StudentCourse
        fields = '__all__'


class ScoreSerializer(serializers.ModelSerializer):
    update_time = serializers.DateTimeField(format='%Y-%m-%d %H:%M:%S', read_only=True)
    create_time = serializers.DateTimeField(format='%Y-%m-%d %H:%M:%S', read_only=True)
    course_name = serializers.CharField(source='task.course.name', read_only=True)
    course_code = serializers.CharField(source='task.course.code', read_only=True)
    semester = serializers.CharField(source='task.semester', read_only=True)

    class Meta:
        model = Score
        fields = '__all__'


class TeachingNoticeSerializer(serializers.ModelSerializer):
    update_time = serializers.DateTimeField(format='%Y-%m-%d %H:%M:%S', read_only=True)
    create_time = serializers.DateTimeField(format='%Y-%m-%d %H:%M:%S', read_only=True)
    publish_time = serializers.DateTimeField(format='%Y-%m-%d %H:%M:%S', read_only=True)
    expire_time = serializers.DateTimeField(format='%Y-%m-%d %H:%M:%S', read_only=True)
    dept_name = serializers.CharField(source='target_dept.deptName', read_only=True, default='')
    creator_name = serializers.CharField(source='creator.nickName', read_only=True, default='')
    task_name = serializers.SerializerMethodField(read_only=True)

    class Meta:
        model = TeachingNotice
        fields = '__all__'

    def get_task_name(self, obj) -> str:
        t = obj.target_task
        if t and t.course:
            return f"{t.course.name}({t.semester})"
        return ""


class AdminCourseSerializer(CourseSerializer):
    class Meta(CourseSerializer.Meta):
        pass


class AdminTaskSerializer(TeachingTaskSerializer):
    class Meta(TeachingTaskSerializer.Meta):
        pass


class AdminUserSerializer(serializers.ModelSerializer):
    update_time = serializers.DateTimeField(format='%Y-%m-%d %H:%M:%S', read_only=True)
    create_time = serializers.DateTimeField(format='%Y-%m-%d %H:%M:%S', read_only=True)

    class Meta:
        model = SystemUser
        fields = '__all__'


class AdminTeacherSerializer(AdminUserSerializer):
    class Meta(AdminUserSerializer.Meta):
        pass


class TeacherTaskSerializer(serializers.ModelSerializer):
    update_time = serializers.DateTimeField(format='%Y-%m-%d %H:%M:%S', read_only=True)
    create_time = serializers.DateTimeField(format='%Y-%m-%d %H:%M:%S', read_only=True)
    course_name = serializers.CharField(source='course.name', read_only=True)
    course_code = serializers.CharField(source='course.code', read_only=True)
    credit = serializers.DecimalField(source='course.credit', max_digits=4, decimal_places=1, read_only=True)
    hours = serializers.IntegerField(source='course.hours', read_only=True)
    student_count = serializers.IntegerField(read_only=True)
    taught_hours = serializers.SerializerMethodField()
    progress = serializers.SerializerMethodField()

    class Meta:
        model = TeachingTask
        fields = '__all__'

    def get_taught_hours(self, obj):
        return Attendance.objects.filter(task=obj).values('date').distinct().count() * 2

    def get_progress(self, obj):
        total = obj.course.hours
        if not total:
            return 0
        return round(self.get_taught_hours(obj) / total * 100, 1)


class TaskStudentScoreSerializer(serializers.ModelSerializer):
    student_id = serializers.CharField(source='student.userId', read_only=True)
    student_name = serializers.CharField(source='student.nickName', read_only=True)
    username = serializers.CharField(source='student.username', read_only=True)

    class Meta:
        model = Score
        fields = ('id', 'task', 'student', 'student_id', 'student_name', 'username',
                  'dailyScore', 'midtermScore', 'examScore', 'totalScore')


class TaskStudentClassInfoSerializer(serializers.ModelSerializer):
    student_id = serializers.CharField(source='student.userId', read_only=True)
    student_name = serializers.CharField(source='student.nickName', read_only=True)
    username = serializers.CharField(source='student.username', read_only=True)
    class_name = serializers.CharField(read_only=True)
    phone = serializers.CharField(source='student.phone', read_only=True)
    email = serializers.CharField(source='student.email', read_only=True)

    class Meta:
        model = StudentCourse
        fields = ('id', 'task', 'student', 'student_id', 'student_name', 'username', 'class_name', 'phone', 'email')


class NoticeRecipientSerializer(serializers.ModelSerializer):
    student_id = serializers.CharField(source='student.userId', read_only=True)
    student_name = serializers.CharField(source='student.nickName', read_only=True)
    username = serializers.CharField(source='student.username', read_only=True)
    class_name = serializers.CharField(read_only=True)
    phone = serializers.CharField(source='student.phone', read_only=True)
    email = serializers.CharField(source='student.email', read_only=True)
    read_time = serializers.DateTimeField(format='%Y-%m-%d %H:%M:%S', read_only=True)
    is_read = serializers.SerializerMethodField(read_only=True)

    class Meta:
        model = StudentCourse
        fields = (
            'id', 'task', 'student', 'student_id', 'student_name', 'username',
            'class_name', 'phone', 'email', 'read_time', 'is_read'
        )

    def get_is_read(self, obj):
        return bool(getattr(obj, 'read_time', None))


class HomeworkSerializer(serializers.ModelSerializer):
    update_time = serializers.DateTimeField(format='%Y-%m-%d %H:%M:%S', read_only=True)
    create_time = serializers.DateTimeField(format='%Y-%m-%d %H:%M:%S', read_only=True)
    deadline = serializers.DateTimeField(format='%Y-%m-%d %H:%M:%S')
    result_publish_time = serializers.DateTimeField(format='%Y-%m-%d %H:%M:%S', read_only=True)
    course_name = serializers.CharField(source='task.course.name', read_only=True)
    submit_count = serializers.SerializerMethodField()
    total_count = serializers.SerializerMethodField()
    graded_count = serializers.SerializerMethodField()
    excellent_count = serializers.SerializerMethodField()
    objective_question_count = serializers.SerializerMethodField()

    class Meta:
        model = Homework
        fields = '__all__'

    def get_submit_count(self, obj):
        return HomeworkSubmission.objects.filter(homework=obj).count()

    def get_total_count(self, obj):
        return StudentCourse.objects.filter(task=obj.task).count()

    def get_graded_count(self, obj):
        return HomeworkSubmission.objects.filter(homework=obj, status='1').count()

    def get_excellent_count(self, obj):
        return HomeworkSubmission.objects.filter(homework=obj, is_excellent=True).count()

    def get_objective_question_count(self, obj):
        try:
            questions = parse_objective_questions_payload(obj.objective_questions or [])
        except ValueError:
            questions = []
        return len(questions)


class HomeworkSubmissionSerializer(serializers.ModelSerializer):
    update_time = serializers.DateTimeField(format='%Y-%m-%d %H:%M:%S', read_only=True)
    create_time = serializers.DateTimeField(format='%Y-%m-%d %H:%M:%S', read_only=True)
    review_time = serializers.DateTimeField(format='%Y-%m-%d %H:%M:%S', read_only=True)
    result_publish_time = serializers.DateTimeField(source='homework.result_publish_time', format='%Y-%m-%d %H:%M:%S', read_only=True)
    student_name = serializers.CharField(source='student.nickName', read_only=True)
    username = serializers.CharField(source='student.username', read_only=True)
    student_id = serializers.CharField(source='student.userId', read_only=True)
    homework_title = serializers.CharField(source='homework.title', read_only=True)
    homework_content = serializers.CharField(source='homework.content', read_only=True)
    homework_file_url = serializers.CharField(source='homework.file_url', read_only=True)
    homework_deadline = serializers.DateTimeField(source='homework.deadline', format='%Y-%m-%d %H:%M:%S', read_only=True)
    result_published = serializers.BooleanField(source='homework.result_published', read_only=True)
    homework_objective_questions = serializers.JSONField(source='homework.objective_questions', read_only=True)
    homework_objective_total_score = serializers.DecimalField(
        source='homework.objective_total_score',
        max_digits=6,
        decimal_places=2,
        read_only=True,
    )

    class Meta:
        model = HomeworkSubmission
        fields = '__all__'


class AttendanceSerializer(serializers.ModelSerializer):
    update_time = serializers.DateTimeField(format='%Y-%m-%d %H:%M:%S', read_only=True)
    create_time = serializers.DateTimeField(format='%Y-%m-%d %H:%M:%S', read_only=True)
    sign_time = serializers.DateTimeField(format='%Y-%m-%d %H:%M:%S', read_only=True)
    student_name = serializers.CharField(source='student.nickName', read_only=True)
    username = serializers.CharField(source='student.username', read_only=True)
    course_name = serializers.CharField(source='task.course.name', read_only=True)
    semester = serializers.CharField(source='task.semester', read_only=True)

    class Meta:
        model = Attendance
        fields = '__all__'


class MaterialSerializer(serializers.ModelSerializer):
    update_time = serializers.DateTimeField(format='%Y-%m-%d %H:%M:%S', read_only=True)
    create_time = serializers.DateTimeField(format='%Y-%m-%d %H:%M:%S', read_only=True)
    course_name = serializers.CharField(source='task.course.name', read_only=True)
    semester = serializers.CharField(source='task.semester', read_only=True)
    teacher_name = serializers.CharField(source='task.teacher.nickName', read_only=True)

    class Meta:
        model = TeachingMaterial
        fields = '__all__'


class StudentHomeworkListSerializer(HomeworkSerializer):
    my_status = serializers.SerializerMethodField()
    my_score = serializers.SerializerMethodField()
    my_submission_time = serializers.SerializerMethodField()
    my_content = serializers.SerializerMethodField()
    my_file_url = serializers.SerializerMethodField()
    my_review_comment = serializers.SerializerMethodField()
    my_review_annotations = serializers.SerializerMethodField()
    my_review_time = serializers.SerializerMethodField()
    my_objective_score = serializers.SerializerMethodField()
    my_objective_grading = serializers.SerializerMethodField()
    my_objective_answers = serializers.SerializerMethodField()
    excellent_examples = serializers.SerializerMethodField()

    class Meta(HomeworkSerializer.Meta):
        pass

    def _get_submission(self, obj):
        student = self.context.get('student')
        if not student:
            return None
        if not hasattr(self, '_sub_cache'):
            self._sub_cache = {}
        if obj.id not in self._sub_cache:
            self._sub_cache[obj.id] = HomeworkSubmission.objects.filter(
                homework=obj, student=student
            ).first()
        return self._sub_cache[obj.id]

    def get_my_status(self, obj):
        sub = self._get_submission(obj)
        if not sub:
            return "0"
        if sub.status == "1" and obj.result_published:
            return "1"
        return "2"

    def get_my_score(self, obj):
        sub = self._get_submission(obj)
        if not sub or sub.status != "1" or not obj.result_published:
            return None
        return str(sub.score) if sub.score is not None else None

    def get_my_submission_time(self, obj):
        sub = self._get_submission(obj)
        if not sub:
            return None
        return sub.create_time.strftime('%Y-%m-%d %H:%M:%S') if sub.create_time else None

    def get_my_content(self, obj):
        sub = self._get_submission(obj)
        if not sub:
            return ""
        return sub.content or ""

    def get_my_file_url(self, obj):
        sub = self._get_submission(obj)
        if not sub:
            return ""
        return sub.file_url or ""

    def get_my_review_comment(self, obj):
        sub = self._get_submission(obj)
        if not sub or sub.status != "1" or not obj.result_published:
            return ""
        return sub.review_comment or ""

    def get_my_review_annotations(self, obj):
        sub = self._get_submission(obj)
        if not sub or sub.status != "1" or not obj.result_published:
            return []
        return sub.review_annotations or []

    def get_my_review_time(self, obj):
        sub = self._get_submission(obj)
        if not sub or sub.status != "1" or not obj.result_published or not sub.review_time:
            return None
        return sub.review_time.strftime('%Y-%m-%d %H:%M:%S')

    def get_my_objective_score(self, obj):
        sub = self._get_submission(obj)
        if not sub or sub.status != "1" or not obj.result_published:
            return None
        return str(sub.objective_score) if sub.objective_score is not None else None

    def get_my_objective_grading(self, obj):
        sub = self._get_submission(obj)
        if not sub or sub.status != "1" or not obj.result_published:
            return {}
        return sub.objective_grading or {}

    def get_my_objective_answers(self, obj):
        sub = self._get_submission(obj)
        if not sub:
            return {}

        objective_answers = sub.objective_answers if isinstance(sub.objective_answers, dict) else {}
        if not objective_answers and sub.content:
            objective_answers = extract_answers_from_text(sub.content)
        if not isinstance(objective_answers, dict):
            return {}

        return {
            str(key): str(value).strip()
            for key, value in objective_answers.items()
            if str(key).strip() and str(value or "").strip()
        }

    def get_excellent_examples(self, obj):
        if not obj.result_published:
            return []

        examples = HomeworkSubmission.objects.filter(
            homework=obj,
            status='1',
            is_excellent=True,
        ).order_by('-review_time', '-update_time')

        return [
            {
                "id": item.id,
                "title": f"优秀示例 {index + 1}",
                "content": item.content or "",
                "file_url": item.file_url or "",
                "score": str(item.score) if item.score is not None else None,
            }
            for index, item in enumerate(examples)
        ]

    def to_representation(self, instance):
        data = super().to_representation(instance)
        data["objective_questions"] = sanitize_questions_for_student(data.get("objective_questions") or [])
        return data


class CourseAdjustmentSerializer(serializers.ModelSerializer):
    update_time = serializers.DateTimeField(format='%Y-%m-%d %H:%M:%S', read_only=True)
    create_time = serializers.DateTimeField(format='%Y-%m-%d %H:%M:%S', read_only=True)
    task_name = serializers.SerializerMethodField(read_only=True)
    teacher_name = serializers.CharField(source='task.teacher.nickName', read_only=True)
    substitute_teacher_name = serializers.SerializerMethodField(read_only=True)

    class Meta:
        model = CourseAdjustment
        fields = '__all__'

    def get_task_name(self, obj) -> str:
        t = obj.task
        return f"{t.course.name}({t.semester})" if t and t.course else ""

    def get_substitute_teacher_name(self, obj) -> str:
        return obj.substitute_teacher.nickName if obj.substitute_teacher else ""


class TeachingPlanSerializer(serializers.ModelSerializer):
    update_time = serializers.DateTimeField(format='%Y-%m-%d %H:%M:%S', read_only=True)
    create_time = serializers.DateTimeField(format='%Y-%m-%d %H:%M:%S', read_only=True)
    course_name = serializers.CharField(source='task.course.name', read_only=True)
    teacher_name = serializers.CharField(source='task.teacher.nickName', read_only=True)
    semester = serializers.CharField(source='task.semester', read_only=True)

    class Meta:
        model = TeachingPlan
        fields = '__all__'


class CourseEvaluationSerializer(serializers.ModelSerializer):
    update_time = serializers.DateTimeField(format='%Y-%m-%d %H:%M:%S', read_only=True)
    create_time = serializers.DateTimeField(format='%Y-%m-%d %H:%M:%S', read_only=True)
    course_name = serializers.CharField(source='task.course.name', read_only=True)
    semester = serializers.CharField(source='task.semester', read_only=True)
    student_name = serializers.SerializerMethodField(read_only=True)

    class Meta:
        model = CourseEvaluation
        fields = '__all__'

    def get_student_name(self, obj) -> str:
        if obj.is_anonymous:
            return "匿名用户"
        return obj.student.nickName if obj.student else ""
