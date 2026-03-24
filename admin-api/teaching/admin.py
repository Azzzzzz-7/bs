from django.contrib import admin

from teaching.models import Course, TeachingTask, StudentCourse, Score, TeachingNotice, Attendance, Homework, HomeworkSubmission


@admin.register(Course)
class CourseAdmin(admin.ModelAdmin):
    list_display = ('id', 'name', 'code', 'credit', 'dept')
    search_fields = ('name', 'code')


@admin.register(TeachingTask)
class TeachingTaskAdmin(admin.ModelAdmin):
    list_display = ('id', 'semester', 'course', 'teacher', 'location', 'timeSlot')
    search_fields = ('semester',)


@admin.register(StudentCourse)
class StudentCourseAdmin(admin.ModelAdmin):
    list_display = ('id', 'task', 'student')


@admin.register(TeachingNotice)
class TeachingNoticeAdmin(admin.ModelAdmin):
    list_display = ('id', 'title', 'type', 'priority', 'status', 'publish_time', 'read_count')
    search_fields = ('title',)
    list_filter = ('type', 'priority', 'status')


@admin.register(Attendance)
class AttendanceAdmin(admin.ModelAdmin):
    list_display = ('id', 'task', 'student', 'status', 'date', 'week')
    list_filter = ('status',)


@admin.register(Homework)
class HomeworkAdmin(admin.ModelAdmin):
    list_display = ('id', 'task', 'title', 'deadline')
    search_fields = ('title',)


@admin.register(HomeworkSubmission)
class HomeworkSubmissionAdmin(admin.ModelAdmin):
    list_display = ('id', 'homework', 'student', 'score', 'status')
    list_filter = ('status',)


@admin.register(Score)
class ScoreAdmin(admin.ModelAdmin):
    list_display = ('id', 'task', 'student', 'dailyScore', 'examScore', 'totalScore')
