from teaching.views.student import MyCourseView, MyScoreView, AvailableCourseView, StudentSelectCourseView, StudentHomeworkView, StudentSubmitHomeworkView
from teaching.views.admin import TeacherManageView, CourseManageView, TaskAllocView, NoticeManageView, NoticeDetailView, NoticePublishView, StudentImportView, TeacherImportView, TeacherExportView
from teaching.views.teacher import (
    TeacherTaskView, TaskStudentView, TaskClassInfoView, SubmitScoreView, ScoreExportView, ScoreStatsView,
    CourseHomeworkView, HomeworkDetailView, HomeworkSubmissionListView, HomeworkGradeView,
    HomeworkResultView, TaskConfirmView,
)
from teaching.views.attendance import (
    TeacherSignTaskView, TeacherAttendanceListView, StudentSignView, StudentAttendanceLogView,
    AttendanceQRGenerateView, AttendanceQRScanView, AttendanceImportView, AttendanceTemplateView,
    AttendanceStatsView, AttendanceExportView,
)
from teaching.views.material import (
    TeacherMaterialView, TeacherMaterialDetailView, StudentMaterialView, StudentMaterialDownloadView, RecommendMaterialView
)
from teaching.views.adjustment import (
    TeacherAdjustmentView, AdminAdjustmentListView, AdminAdjustmentAuditView
)
from teaching.views.plan import TeacherPlanUploadView, TeacherPlanView, AdminPlanView
from teaching.views.evaluation import StudentEvaluationView, TeacherEvaluationView
from teaching.views.dashboard import AdminDashboardView, TeacherDashboardView, StudentDashboardView
from teaching.views.notice import TeacherNoticeView, StudentNoticeView, NoticeReadView
from teaching.views.schedule import AutoScheduleView
from teaching.views.ocr import OCRGradeView
from teaching.views.teacher_profile import TeacherProfileView
