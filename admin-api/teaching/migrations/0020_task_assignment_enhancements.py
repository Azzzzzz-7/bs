from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):

    dependencies = [
        ("teaching", "0019_fix_admin_teacher_menu_path"),
        ("web", "0008_remove_system_menu"),
    ]

    operations = [
        migrations.CreateModel(
            name="TeacherSchedulePreference",
            fields=[
                ("id", models.BigAutoField(help_text="Id", primary_key=True, serialize=False, verbose_name="Id")),
                ("update_time", models.DateTimeField(auto_now=True, blank=True, help_text="修改时间", null=True, verbose_name="修改时间")),
                ("create_time", models.DateTimeField(auto_now_add=True, blank=True, help_text="创建时间", null=True, verbose_name="创建时间")),
                ("remark", models.CharField(blank=True, help_text="备注信息", max_length=64, verbose_name="备注信息")),
                ("createBy", models.CharField(blank=True, help_text="创建者", max_length=64, verbose_name="创建者")),
                ("semester", models.CharField(blank=True, default="", help_text="学期，空表示全局偏好", max_length=32, verbose_name="学期")),
                ("avoid_friday_afternoon", models.BooleanField(default=False, help_text="是否避免周五下午排课", verbose_name="避免周五下午")),
                ("prefer_multimedia_room", models.BooleanField(default=False, help_text="是否优先选择多媒体教室", verbose_name="优先多媒体教室")),
                ("preferred_time_slots", models.JSONField(blank=True, default=list, help_text="偏好时间段列表", verbose_name="偏好时间段")),
                ("avoid_time_slots", models.JSONField(blank=True, default=list, help_text="避免时间段列表", verbose_name="避免时间段")),
                ("preferred_rooms", models.JSONField(blank=True, default=list, help_text="偏好教室列表", verbose_name="偏好教室")),
                ("notes", models.CharField(blank=True, default="", help_text="补充说明", max_length=255, verbose_name="补充说明")),
                (
                    "teacher",
                    models.ForeignKey(
                        help_text="教师(userType=01)",
                        limit_choices_to={"userType": "01"},
                        on_delete=django.db.models.deletion.CASCADE,
                        related_name="schedule_preferences",
                        to="web.systemuser",
                        verbose_name="教师",
                    ),
                ),
            ],
            options={
                "verbose_name": "教师排课偏好",
                "db_table": "teaching_teacher_schedule_preference",
                "unique_together": {("teacher", "semester")},
            },
        ),
        migrations.CreateModel(
            name="TaskReassignLog",
            fields=[
                ("id", models.BigAutoField(help_text="Id", primary_key=True, serialize=False, verbose_name="Id")),
                ("update_time", models.DateTimeField(auto_now=True, blank=True, help_text="修改时间", null=True, verbose_name="修改时间")),
                ("create_time", models.DateTimeField(auto_now_add=True, blank=True, help_text="创建时间", null=True, verbose_name="创建时间")),
                ("remark", models.CharField(blank=True, help_text="备注信息", max_length=64, verbose_name="备注信息")),
                ("createBy", models.CharField(blank=True, help_text="创建者", max_length=64, verbose_name="创建者")),
                ("semester", models.CharField(blank=True, default="", help_text="学期", max_length=32, verbose_name="学期")),
                ("old_time_slot", models.CharField(blank=True, default="", help_text="原上课时间", max_length=128, verbose_name="原时间")),
                ("new_time_slot", models.CharField(blank=True, default="", help_text="新上课时间", max_length=128, verbose_name="新时间")),
                ("old_location", models.CharField(blank=True, default="", help_text="原教室", max_length=128, verbose_name="原教室")),
                ("new_location", models.CharField(blank=True, default="", help_text="新教室", max_length=128, verbose_name="新教室")),
                ("reason", models.CharField(blank=True, default="", help_text="调整原因", max_length=255, verbose_name="调整原因")),
                (
                    "new_teacher",
                    models.ForeignKey(
                        blank=True,
                        help_text="新教师(userType=01)",
                        limit_choices_to={"userType": "01"},
                        null=True,
                        on_delete=django.db.models.deletion.SET_NULL,
                        related_name="task_reassign_new_teacher_logs",
                        to="web.systemuser",
                        verbose_name="新教师",
                    ),
                ),
                (
                    "old_teacher",
                    models.ForeignKey(
                        blank=True,
                        help_text="原教师(userType=01)",
                        limit_choices_to={"userType": "01"},
                        null=True,
                        on_delete=django.db.models.deletion.SET_NULL,
                        related_name="task_reassign_old_teacher_logs",
                        to="web.systemuser",
                        verbose_name="原教师",
                    ),
                ),
                (
                    "operator",
                    models.ForeignKey(
                        blank=True,
                        help_text="操作人",
                        null=True,
                        on_delete=django.db.models.deletion.SET_NULL,
                        related_name="task_reassign_operator_logs",
                        to="web.systemuser",
                        verbose_name="操作人",
                    ),
                ),
                (
                    "task",
                    models.ForeignKey(
                        help_text="教学任务",
                        on_delete=django.db.models.deletion.CASCADE,
                        related_name="reassign_logs",
                        to="teaching.teachingtask",
                        verbose_name="教学任务",
                    ),
                ),
            ],
            options={
                "verbose_name": "教学任务重分配日志",
                "db_table": "teaching_task_reassign_log",
            },
        ),
    ]
