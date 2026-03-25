from django.urls import path

from teaching.views import (
    MyCourseView, MyScoreView, AvailableCourseView, StudentSelectCourseView,
    StudentHomeworkView, StudentSubmitHomeworkView,
    TeacherManageView, CourseManageView, TaskAllocView, NoticeManageView, NoticeDetailView, NoticePublishView,
    TeacherTaskView, TaskStudentView, TaskClassInfoView, SubmitScoreView, ScoreExportView, ScoreStatsView,
    CourseHomeworkView, HomeworkDetailView, HomeworkSubmissionListView, HomeworkGradeView,
    HomeworkResultView, TaskConfirmView,
    TeacherSignTaskView, TeacherAttendanceListView, StudentSignView, StudentSignStateView, StudentAttendanceLogView,
    AttendanceQRGenerateView, AttendanceQRScanView, AttendanceImportView, AttendanceTemplateView,
    AttendanceStatsView, AttendanceExportView,
    TeacherMaterialView, TeacherMaterialDetailView, StudentMaterialView, StudentMaterialDownloadView, RecommendMaterialView,
    TeacherAdjustmentView, AdminAdjustmentListView, AdminAdjustmentAuditView,
    StudentImportView, TeacherImportView, TeacherExportView,
    TeacherPlanUploadView, TeacherPlanView, AdminPlanView,
    StudentEvaluationView, TeacherEvaluationView,
    AdminDashboardView, TeacherDashboardView, StudentDashboardView,
    TeacherNoticeView, StudentNoticeView, TeacherNoticeReadView, StudentNoticeReadView,
    AutoScheduleView,
    OCRGradeView, TeacherProfileView,
)
from teaching.views.admin import TeacherDetailView, CourseDetailView, TaskDetailView

urlpatterns = [
    path('student/mycourse', MyCourseView.as_view()),
    path('student/myscore', MyScoreView.as_view()),
    path('student/available', AvailableCourseView.as_view()),
    path('student/select', StudentSelectCourseView.as_view()),
    path('student/homework', StudentHomeworkView.as_view()),
    path('student/homework/submit', StudentSubmitHomeworkView.as_view()),

    path('admin/teacher', TeacherManageView.as_view()),
    path('admin/teacher/import', TeacherImportView.as_view()),
    path('admin/teacher/export', TeacherExportView.as_view()),
    path('admin/teacher/<str:userId>', TeacherDetailView.as_view()),
    path('admin/course', CourseManageView.as_view()),
    path('admin/course/<str:pk>', CourseDetailView.as_view()),
    path('admin/task/schedule', AutoScheduleView.as_view()),
    path('admin/task', TaskAllocView.as_view()),
    path('admin/task/<str:pk>', TaskDetailView.as_view()),
    path('admin/notice', NoticeManageView.as_view()),
    path('admin/notice/<str:pk>', NoticeDetailView.as_view()),
    path('admin/notice/<str:pk>/publish', NoticePublishView.as_view()),

    path('teacher/profile', TeacherProfileView.as_view()),
    path('teacher/task', TeacherTaskView.as_view()),
    path('teacher/task/confirm', TaskConfirmView.as_view()),
    path('teacher/task/<str:taskId>/student', TaskStudentView.as_view()),
    path('teacher/task/<str:taskId>/classinfo', TaskClassInfoView.as_view()),
    path('teacher/score', SubmitScoreView.as_view()),
    path('teacher/score/stats', ScoreStatsView.as_view()),
    path('teacher/score/export', ScoreExportView.as_view()),
    path('teacher/homework', CourseHomeworkView.as_view()),
    path('teacher/homework/grade', HomeworkGradeView.as_view()),
    path('teacher/homework/result', HomeworkResultView.as_view()),
    path('teacher/homework/<str:pk>', HomeworkDetailView.as_view()),
    path('teacher/homework/<str:pk>/submission', HomeworkSubmissionListView.as_view()),

    path('teacher/attendance/start', TeacherSignTaskView.as_view()),
    path('teacher/attendance/list', TeacherAttendanceListView.as_view()),
    path('student/attendance/sign', StudentSignView.as_view()),
    path('student/attendance/state', StudentSignStateView.as_view()),
    path('student/attendance/log', StudentAttendanceLogView.as_view()),

    path('teacher/attendance/qr/generate', AttendanceQRGenerateView.as_view()),
    path('student/attendance/qr/scan', AttendanceQRScanView.as_view()),

    path('teacher/attendance/import', AttendanceImportView.as_view()),
    path('teacher/attendance/template', AttendanceTemplateView.as_view()),
    path('teacher/attendance/stats', AttendanceStatsView.as_view()),
    path('teacher/attendance/export', AttendanceExportView.as_view()),

    path('teacher/material', TeacherMaterialView.as_view()),
    path('teacher/material/<str:pk>', TeacherMaterialDetailView.as_view()),
    path('student/material/recommend', RecommendMaterialView.as_view()),
    path('student/material', StudentMaterialView.as_view()),
    path('student/material/<str:pk>/download', StudentMaterialDownloadView.as_view()),

    path('teacher/adjustment', TeacherAdjustmentView.as_view()),
    path('admin/adjustment', AdminAdjustmentListView.as_view()),
    path('admin/adjustment/<str:pk>/audit', AdminAdjustmentAuditView.as_view()),

    path('admin/student/import', StudentImportView.as_view()),

    path('teacher/plan/upload', TeacherPlanUploadView.as_view()),
    path('teacher/plan', TeacherPlanView.as_view()),
    path('admin/plan', AdminPlanView.as_view()),

    path('student/evaluation', StudentEvaluationView.as_view()),
    path('teacher/evaluation', TeacherEvaluationView.as_view()),

    path('admin/dashboard', AdminDashboardView.as_view()),
    path('teacher/dashboard', TeacherDashboardView.as_view()),
    path('student/dashboard', StudentDashboardView.as_view()),

    path('teacher/notice', TeacherNoticeView.as_view()),
    path('teacher/notice/read', TeacherNoticeReadView.as_view()),
    path('student/notice', StudentNoticeView.as_view()),
    path('student/notice/read', StudentNoticeReadView.as_view()),

    path('teacher/homework/ocr/grade', OCRGradeView.as_view()),
]
