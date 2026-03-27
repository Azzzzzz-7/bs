from django.db import models

from database.core import CoreModel
from web.models import SystemDept, SystemUser


class CourseCategory(CoreModel):
    code = models.CharField(max_length=32, unique=True, verbose_name="分类编码", help_text="分类编码")
    name = models.CharField(max_length=64, unique=True, verbose_name="分类名称", help_text="分类名称")
    parent = models.ForeignKey(
        "self",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="children",
        verbose_name="父级分类",
        help_text="父级分类",
    )
    status = models.CharField(max_length=4, default="1", verbose_name="状态", help_text="0停用 1启用")
    sort = models.IntegerField(default=0, verbose_name="排序", help_text="排序")

    class Meta:
        db_table = "teaching_course_category"
        verbose_name = "课程分类"


class Course(CoreModel):
    name = models.CharField(max_length=128, verbose_name="课程名称", help_text="课程名称")
    code = models.CharField(max_length=64, unique=True, verbose_name="课程代码", help_text="课程代码")
    credit = models.DecimalField(max_digits=4, decimal_places=1, default=0, verbose_name="学分", help_text="学分")
    dept = models.ForeignKey(SystemDept, on_delete=models.CASCADE, verbose_name="开课院系", help_text="开课院系")
    status = models.CharField(max_length=4, default="1", verbose_name="状态", help_text="0停开 1开课")
    category = models.CharField(max_length=32, default="专业课", verbose_name="课程分类", help_text="公共课/专业课/选修课")
    category_ref = models.ForeignKey(
        CourseCategory,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="courses",
        verbose_name="课程分类关联",
        help_text="课程分类关联",
    )
    hours = models.IntegerField(default=32, verbose_name="学时", help_text="总学时")
    prerequisite = models.CharField(max_length=128, default="", blank=True, verbose_name="先修课程", help_text="先修课程名称或代码")
    major = models.CharField(max_length=128, default="", blank=True, verbose_name="适用专业", help_text="适用专业")

    class Meta:
        db_table = "teaching_course"
        verbose_name = "课程"


class TeachingTask(CoreModel):
    semester = models.CharField(max_length=32, verbose_name="学期", help_text="学期，如 2025-1")
    course = models.ForeignKey(Course, on_delete=models.CASCADE, verbose_name="课程", help_text="课程")
    teacher = models.ForeignKey(
        SystemUser,
        on_delete=models.CASCADE,
        limit_choices_to={"userType": "01"},
        verbose_name="授课教师",
        help_text="授课教师(userType=01)",
    )
    location = models.CharField(max_length=128, default="", blank=True, verbose_name="教室", help_text="教室")
    timeSlot = models.CharField(max_length=128, default="", blank=True, verbose_name="上课时间", help_text="上课时间")
    confirmed = models.BooleanField(default=False, verbose_name="教师确认", help_text="教师是否确认教学任务")

    class Meta:
        db_table = "teaching_task"
        verbose_name = "教学任务"
        unique_together = ("semester", "course", "teacher")


class TeacherSchedulePreference(CoreModel):
    teacher = models.ForeignKey(
        SystemUser,
        on_delete=models.CASCADE,
        limit_choices_to={"userType": "01"},
        related_name="schedule_preferences",
        verbose_name="教师",
        help_text="教师(userType=01)",
    )
    semester = models.CharField(
        max_length=32,
        default="",
        blank=True,
        verbose_name="学期",
        help_text="学期，空表示全局偏好",
    )
    avoid_friday_afternoon = models.BooleanField(
        default=False,
        verbose_name="避免周五下午",
        help_text="是否避免周五下午排课",
    )
    prefer_multimedia_room = models.BooleanField(
        default=False,
        verbose_name="优先多媒体教室",
        help_text="是否优先选择多媒体教室",
    )
    preferred_time_slots = models.JSONField(
        default=list,
        blank=True,
        verbose_name="偏好时间段",
        help_text="偏好时间段列表",
    )
    avoid_time_slots = models.JSONField(
        default=list,
        blank=True,
        verbose_name="避免时间段",
        help_text="避免时间段列表",
    )
    preferred_rooms = models.JSONField(
        default=list,
        blank=True,
        verbose_name="偏好教室",
        help_text="偏好教室列表",
    )
    notes = models.CharField(
        max_length=255,
        default="",
        blank=True,
        verbose_name="补充说明",
        help_text="补充说明",
    )

    class Meta:
        db_table = "teaching_teacher_schedule_preference"
        verbose_name = "教师排课偏好"
        unique_together = ("teacher", "semester")


class TaskReassignLog(CoreModel):
    task = models.ForeignKey(
        TeachingTask,
        on_delete=models.CASCADE,
        related_name="reassign_logs",
        verbose_name="教学任务",
        help_text="教学任务",
    )
    semester = models.CharField(max_length=32, default="", blank=True, verbose_name="学期", help_text="学期")
    old_teacher = models.ForeignKey(
        SystemUser,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="task_reassign_old_teacher_logs",
        limit_choices_to={"userType": "01"},
        verbose_name="原教师",
        help_text="原教师(userType=01)",
    )
    new_teacher = models.ForeignKey(
        SystemUser,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="task_reassign_new_teacher_logs",
        limit_choices_to={"userType": "01"},
        verbose_name="新教师",
        help_text="新教师(userType=01)",
    )
    old_time_slot = models.CharField(max_length=128, default="", blank=True, verbose_name="原时间", help_text="原上课时间")
    new_time_slot = models.CharField(max_length=128, default="", blank=True, verbose_name="新时间", help_text="新上课时间")
    old_location = models.CharField(max_length=128, default="", blank=True, verbose_name="原教室", help_text="原教室")
    new_location = models.CharField(max_length=128, default="", blank=True, verbose_name="新教室", help_text="新教室")
    reason = models.CharField(max_length=255, default="", blank=True, verbose_name="调整原因", help_text="调整原因")
    operator = models.ForeignKey(
        SystemUser,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="task_reassign_operator_logs",
        verbose_name="操作人",
        help_text="操作人",
    )

    class Meta:
        db_table = "teaching_task_reassign_log"
        verbose_name = "教学任务重分配日志"


class StudentCourse(CoreModel):
    task = models.ForeignKey(TeachingTask, on_delete=models.CASCADE, verbose_name="教学任务", help_text="教学任务")
    student = models.ForeignKey(
        SystemUser,
        on_delete=models.CASCADE,
        limit_choices_to={"userType": "02"},
        verbose_name="学生",
        help_text="学生(userType=02)",
    )

    class Meta:
        db_table = "teaching_student_course"
        verbose_name = "选课记录"
        unique_together = ("task", "student")


class TeachingNotice(CoreModel):
    title = models.CharField(max_length=200, verbose_name="标题", help_text="标题")
    content = models.TextField(default="", blank=True, verbose_name="内容", help_text="内容(富文本)")
    type = models.CharField(max_length=4, default="1", verbose_name="类型", help_text="1通知 2公告 3会议")
    priority = models.CharField(max_length=4, default="L", verbose_name="优先级", help_text="L普通 M紧急 H特急")
    audience = models.CharField(
        max_length=32,
        default="ALL_USERS",
        verbose_name="发布对象",
        help_text="ALL_TEACHERS全校教师 DEPT_TEACHERS特定院系教师 ALL_USERS全体师生",
    )
    target_dept = models.ForeignKey(
        SystemDept,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        verbose_name="接收院系",
        help_text="接收院系(空为全校)",
    )
    creator = models.ForeignKey(
        SystemUser,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="created_notices",
        verbose_name="创建人",
        help_text="创建人",
    )
    target_task = models.ForeignKey(
        "TeachingTask",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="notices",
        verbose_name="关联教学任务",
        help_text="关联教学任务",
    )
    status = models.CharField(max_length=4, default="0", verbose_name="状态", help_text="0草稿 1已发布")
    publish_time = models.DateTimeField(null=True, blank=True, verbose_name="发布时间", help_text="发布时间")
    expire_time = models.DateTimeField(null=True, blank=True, verbose_name="过期时间", help_text="过期时间")
    read_count = models.IntegerField(default=0, verbose_name="阅读量", help_text="阅读量")

    class Meta:
        db_table = "teaching_notice"
        verbose_name = "教务通知"


class NoticeReadLog(CoreModel):
    notice = models.ForeignKey(TeachingNotice, on_delete=models.CASCADE, verbose_name="通知", help_text="通知")
    user = models.ForeignKey(SystemUser, on_delete=models.CASCADE, verbose_name="用户", help_text="用户")
    read_time = models.DateTimeField(auto_now_add=True, verbose_name="阅读时间", help_text="阅读时间")

    class Meta:
        db_table = "teaching_notice_read_log"
        verbose_name = "通知阅读记录"
        unique_together = ("notice", "user")


class Attendance(CoreModel):
    task = models.ForeignKey(TeachingTask, on_delete=models.CASCADE, verbose_name="教学任务", help_text="教学任务")
    student = models.ForeignKey(
        SystemUser,
        on_delete=models.CASCADE,
        related_name="attendances",
        limit_choices_to={"userType": "02"},
        verbose_name="学生",
        help_text="学生(userType=02)",
    )
    status = models.CharField(max_length=4, default="1", verbose_name="状态", help_text="1出勤 2迟到 3早退 4旷课 5请假")
    date = models.DateField(verbose_name="考勤日期", help_text="考勤日期")
    week = models.IntegerField(default=1, verbose_name="周次", help_text="周次")
    sign_time = models.DateTimeField(null=True, blank=True, verbose_name="签到时间", help_text="签到时间")

    class Meta:
        db_table = "teaching_attendance"
        verbose_name = "考勤记录"
        unique_together = ("task", "student", "date")


class Homework(CoreModel):
    task = models.ForeignKey(TeachingTask, on_delete=models.CASCADE, verbose_name="教学任务", help_text="教学任务")
    title = models.CharField(max_length=200, verbose_name="作业标题", help_text="作业标题")
    content = models.TextField(default="", blank=True, verbose_name="作业内容", help_text="作业内容")
    deadline = models.DateTimeField(verbose_name="截止时间", help_text="截止时间")
    file_url = models.CharField(max_length=500, default="", blank=True, verbose_name="附件地址", help_text="附件地址")
    objective_questions = models.JSONField(default=list, blank=True, verbose_name="客观题配置", help_text="客观题配置")
    objective_total_score = models.DecimalField(
        max_digits=6,
        decimal_places=2,
        default=0,
        verbose_name="客观题总分",
        help_text="客观题总分",
    )
    result_published = models.BooleanField(default=False, verbose_name="结果已发布", help_text="是否已发布批改结果")
    result_publish_time = models.DateTimeField(null=True, blank=True, verbose_name="结果发布时间", help_text="批改结果发布时间")
    is_excellent = models.BooleanField(default=False, verbose_name="优秀示例", help_text="是否发布优秀作业示例")

    class Meta:
        db_table = "teaching_homework"
        verbose_name = "作业"


class HomeworkSubmission(CoreModel):
    homework = models.ForeignKey(Homework, on_delete=models.CASCADE, verbose_name="作业", help_text="作业")
    student = models.ForeignKey(
        SystemUser,
        on_delete=models.CASCADE,
        related_name="hw_submissions",
        limit_choices_to={"userType": "02"},
        verbose_name="学生",
        help_text="学生(userType=02)",
    )
    content = models.TextField(default="", blank=True, verbose_name="提交内容", help_text="提交内容")
    file_url = models.CharField(max_length=500, default="", blank=True, verbose_name="提交文件", help_text="提交文件")
    score = models.DecimalField(max_digits=5, decimal_places=2, null=True, blank=True, verbose_name="分数", help_text="分数")
    objective_score = models.DecimalField(
        max_digits=6,
        decimal_places=2,
        null=True,
        blank=True,
        verbose_name="客观题得分",
        help_text="客观题自动评分得分",
    )
    status = models.CharField(max_length=4, default="0", verbose_name="状态", help_text="0未批改 1已批改")
    objective_answers = models.JSONField(default=dict, blank=True, verbose_name="客观题识别答案", help_text="OCR识别客观题答案")
    objective_grading = models.JSONField(default=dict, blank=True, verbose_name="客观题批改结果", help_text="客观题批改结果")
    ocr_text = models.TextField(default="", blank=True, verbose_name="OCR识别文本", help_text="OCR识别文本")
    ocr_time = models.DateTimeField(null=True, blank=True, verbose_name="OCR批改时间", help_text="OCR批改时间")
    review_comment = models.TextField(default="", blank=True, verbose_name="批改意见", help_text="老师在线批注或评语")
    review_annotations = models.JSONField(default=list, blank=True, verbose_name="批注数据", help_text="老师在线批注标记")
    review_time = models.DateTimeField(null=True, blank=True, verbose_name="批改时间", help_text="最近一次批改时间")
    is_excellent = models.BooleanField(default=False, verbose_name="优秀示例", help_text="是否标记为优秀示例")

    class Meta:
        db_table = "teaching_homework_submission"
        verbose_name = "作业提交"
        unique_together = ("homework", "student")


class TeachingMaterial(CoreModel):
    task = models.ForeignKey(TeachingTask, on_delete=models.CASCADE, verbose_name="教学任务", help_text="教学任务")
    title = models.CharField(max_length=200, verbose_name="资料名称", help_text="资料名称")
    file_url = models.CharField(max_length=500, verbose_name="文件路径", help_text="文件存储路径或链接")
    is_external_link = models.BooleanField(default=False, verbose_name="外部链接", help_text="是否为外部资源链接")
    file_size = models.CharField(max_length=32, default="", blank=True, verbose_name="文件大小", help_text="文件大小")
    type = models.CharField(max_length=4, default="1", verbose_name="资料类型", help_text="1课件 2作业模板 3拓展阅读")
    knowledge_points = models.CharField(max_length=255, default="", blank=True, verbose_name="知识点标签", help_text="知识点标签(逗号分隔)")
    download_count = models.IntegerField(default=0, verbose_name="下载次数", help_text="下载次数")
    permission_type = models.CharField(max_length=4, default="1", verbose_name="可见范围", help_text="0全体可见 1仅本班可见")
    is_recommended_share = models.BooleanField(default=False, verbose_name="推荐分享", help_text="是否来自教师推荐分享")

    class Meta:
        db_table = "teaching_material"
        verbose_name = "教学资料"


class MaterialLog(CoreModel):
    material = models.ForeignKey(TeachingMaterial, on_delete=models.CASCADE, verbose_name="资料", help_text="资料")
    student = models.ForeignKey(SystemUser, on_delete=models.CASCADE, verbose_name="学生", help_text="学生")
    action_time = models.DateTimeField(auto_now_add=True, verbose_name="操作时间", help_text="操作时间")

    class Meta:
        db_table = "teaching_material_log"
        verbose_name = "资料下载日志"


class Score(CoreModel):
    task = models.ForeignKey(TeachingTask, on_delete=models.CASCADE, verbose_name="教学任务", help_text="教学任务")
    student = models.ForeignKey(
        SystemUser,
        on_delete=models.CASCADE,
        limit_choices_to={"userType": "02"},
        verbose_name="学生",
        help_text="学生(userType=02)",
    )
    dailyScore = models.DecimalField(max_digits=5, decimal_places=2, null=True, blank=True, verbose_name="平时成绩", help_text="平时成绩")
    midtermScore = models.DecimalField(max_digits=5, decimal_places=2, null=True, blank=True, verbose_name="期中成绩", help_text="期中成绩")
    examScore = models.DecimalField(max_digits=5, decimal_places=2, null=True, blank=True, verbose_name="考试成绩", help_text="考试成绩")
    totalScore = models.DecimalField(max_digits=5, decimal_places=2, null=True, blank=True, verbose_name="总评成绩", help_text="总评成绩")

    class Meta:
        db_table = "teaching_score"
        verbose_name = "成绩"
        unique_together = ("task", "student")


class ScoreLog(CoreModel):
    score = models.ForeignKey(Score, on_delete=models.CASCADE, verbose_name="关联成绩", help_text="关联成绩")
    type = models.CharField(max_length=32, verbose_name="成绩类型", help_text="成绩类型")
    old_value = models.CharField(max_length=32, verbose_name="修改前数值", help_text="修改前数值")
    new_value = models.CharField(max_length=32, verbose_name="修改后数值", help_text="修改后数值")
    operator = models.ForeignKey(SystemUser, on_delete=models.SET_NULL, null=True, verbose_name="操作人", help_text="操作人")

    class Meta:
        db_table = "teaching_score_log"
        verbose_name = "成绩修改日志"


class StudentAnalysis(CoreModel):
    task = models.ForeignKey(TeachingTask, on_delete=models.CASCADE, verbose_name="教学任务", help_text="教学任务")
    student = models.ForeignKey(
        SystemUser,
        on_delete=models.CASCADE,
        limit_choices_to={"userType": "02"},
        verbose_name="学生",
        help_text="学生(userType=02)",
    )
    attendance_rate = models.FloatField(default=0, verbose_name="出勤率", help_text="出勤率")
    homework_score_avg = models.FloatField(default=0, verbose_name="作业平均分", help_text="作业平均分")
    feature_vector = models.JSONField(default=dict, verbose_name="特征向量", help_text="特征向量 JSON")
    cluster_label = models.IntegerField(default=-1, verbose_name="聚类标签", help_text="聚类标签")
    cluster_name = models.CharField(max_length=32, default="", blank=True, verbose_name="聚类名称", help_text="聚类名称")
    predicted_score = models.FloatField(null=True, blank=True, verbose_name="预测分数", help_text="预测分数")
    is_risk = models.BooleanField(default=False, verbose_name="风险预警", help_text="是否风险预警")
    advice = models.TextField(default="", blank=True, verbose_name="辅导建议", help_text="辅导建议")

    class Meta:
        db_table = "teaching_student_analysis"
        verbose_name = "学生学业分析"
        unique_together = ("task", "student")


class CourseAdjustment(CoreModel):
    task = models.ForeignKey(TeachingTask, on_delete=models.CASCADE, verbose_name="教学任务", help_text="教学任务")
    type = models.CharField(max_length=4, default="1", verbose_name="申请类型", help_text="1调课 2代课")
    substitute_teacher = models.ForeignKey(
        SystemUser,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="substitute_adjustments",
        limit_choices_to={"userType": "01"},
        verbose_name="代课教师",
        help_text="代课教师(type=2 时使用)",
    )
    apply_reason = models.TextField(default="", blank=True, verbose_name="申请原因", help_text="申请原因")
    orig_time = models.CharField(max_length=128, default="", blank=True, verbose_name="原上课时间", help_text="原上课时间")
    new_time = models.CharField(max_length=128, default="", blank=True, verbose_name="新上课时间", help_text="新上课时间")
    new_location = models.CharField(max_length=128, default="", blank=True, verbose_name="新上课地点", help_text="新上课地点")
    status = models.CharField(max_length=4, default="0", verbose_name="状态", help_text="0待审核 1已通过 2已驳回")
    review_comment = models.TextField(default="", blank=True, verbose_name="审核意见", help_text="管理员审核意见")

    class Meta:
        db_table = "teaching_course_adjustment"
        verbose_name = "调课申请"


class TeachingPlan(CoreModel):
    task = models.ForeignKey(TeachingTask, on_delete=models.CASCADE, verbose_name="教学任务", help_text="教学任务")
    file_url = models.CharField(max_length=500, verbose_name="文件路径", help_text="文件路径")
    file_name = models.CharField(max_length=200, default="", blank=True, verbose_name="文件名", help_text="原始文件名")
    file_type = models.CharField(max_length=4, default="1", verbose_name="文件类型", help_text="1教学大纲 2教学计划")
    status = models.CharField(max_length=4, default="1", verbose_name="状态", help_text="1已提交")

    class Meta:
        db_table = "teaching_plan"
        verbose_name = "教学大纲/计划"
        unique_together = ("task", "file_type")


class CourseEvaluation(CoreModel):
    task = models.ForeignKey(TeachingTask, on_delete=models.CASCADE, verbose_name="教学任务", help_text="教学任务")
    student = models.ForeignKey(
        SystemUser,
        on_delete=models.CASCADE,
        related_name="evaluations",
        limit_choices_to={"userType": "02"},
        verbose_name="学生",
        help_text="学生(userType=02)",
    )
    score = models.DecimalField(max_digits=2, decimal_places=1, verbose_name="评分", help_text="评分(1-5)")
    comment = models.TextField(default="", blank=True, verbose_name="评价内容", help_text="评价内容")
    sentiment_label = models.CharField(max_length=4, default="1", verbose_name="情感标签", help_text="0消极 1中性 2积极")
    is_anonymous = models.BooleanField(default=True, verbose_name="是否匿名", help_text="是否匿名")

    class Meta:
        db_table = "teaching_course_evaluation"
        verbose_name = "课程评价"
        unique_together = ("task", "student")
