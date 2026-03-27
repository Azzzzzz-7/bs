from teaching.views.student_runtime import (
    MyCourseView, MyScoreView, AvailableCourseView, StudentSelectCourseView, StudentHomeworkView, StudentSubmitHomeworkView
)
from teaching.views.admin import (
    TeacherManageView,
    CourseManageView,
    CourseCategoryTreeView,
    CourseCategoryManageView,
    TaskAllocView,
    NoticeManageView,
    NoticeDetailView,
    NoticePublishView,
    NoticeReadStatsView,
    StudentImportView,
    TeacherImportView,
    TeacherExportView,
)
from teaching.views.admin import TeacherStatusView, TeacherResetPwdView, StudentManageView, StudentStatusView, StudentResetPwdView, StudentExportView
from teaching.views.teacher import (
    TeacherTaskView, TaskStudentView, TaskClassInfoView, SubmitScoreView, ScoreExportView, ScoreStatsView,
    ScoreIntelligenceView,
    CourseHomeworkView, HomeworkDetailView,
    HomeworkResultView, TaskConfirmView,
)
from teaching.views.homework_review import HomeworkSubmissionListView, HomeworkGradeView, HomeworkObjectiveStatsView
from teaching.views.attendance import (
    TeacherSignTaskView, TeacherAttendanceListView, StudentSignView, StudentSignStateView, StudentAttendanceLogView,
    AttendanceQRGenerateView, AttendanceQRScanView, AttendanceImportView, AttendanceTemplateView,
    AttendanceStatsView, AttendanceAnomalyAnalysisView, StudentAttendanceWarningView, AttendanceExportView,
)
from teaching.views.material import (
    TeacherMaterialView,
    TeacherMaterialRecommendView,
    TeacherMaterialRecommendShareView,
    TeacherMaterialDetailView,
    StudentMaterialView,
    StudentMaterialDownloadView,
    RecommendMaterialView,
)
from teaching.views.adjustment import (
    TeacherAdjustmentView, AdminAdjustmentListView, AdminAdjustmentAuditView
)
from teaching.views.plan import TeacherPlanUploadView, TeacherPlanView, AdminPlanView
from teaching.views.evaluation import StudentEvaluationView, TeacherEvaluationView, TeacherEvaluationReportView
from teaching.views.dashboard import AdminDashboardView, TeacherDashboardView, StudentDashboardView
from teaching.views.notice_center import (
    TeacherNoticeView, TeacherNoticeRevokeView, TeacherNoticeResendView, TeacherNoticeReadStatusView,
    StudentNoticeView, StudentNoticeSummaryView, TeacherNoticeReadView, StudentNoticeReadView
)
from teaching.views.schedule import AutoScheduleView
from teaching.views.schedule import ScheduleSuggestionView, TeacherSchedulePreferenceView
from teaching.views.task_assignment import TaskAssignmentProgressView, TaskAssignPlanView, TaskTeacherMatchView, TaskReassignView
from teaching.views.ocr import OCRGradeView
from teaching.views.teacher_profile import TeacherProfileView
