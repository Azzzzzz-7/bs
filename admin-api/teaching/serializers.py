from rest_framework import serializers

from teaching.models import Course, TeachingTask, StudentCourse, Score, TeachingNotice, Homework, HomeworkSubmission, Attendance, TeachingMaterial, CourseAdjustment, TeachingPlan, CourseEvaluation
from web.models import SystemUser
from web.serializer import SystemUserSerializer


class CourseSerializer(serializers.ModelSerializer):
    update_time = serializers.DateTimeField(format='%Y-%m-%d %H:%M:%S', read_only=True)
    create_time = serializers.DateTimeField(format='%Y-%m-%d %H:%M:%S', read_only=True)
    dept_name = serializers.CharField(source='dept.deptName', read_only=True)

    class Meta:
        model = Course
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


class AdminTeacherSerializer(serializers.ModelSerializer):
    update_time = serializers.DateTimeField(format='%Y-%m-%d %H:%M:%S', read_only=True)
    create_time = serializers.DateTimeField(format='%Y-%m-%d %H:%M:%S', read_only=True)

    class Meta:
        model = SystemUser
        fields = '__all__'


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
        if sub.status != "1":
            return "2"
        if not obj.result_published:
            return "3"
        return "1"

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
