"""
Compatibility layer for teacher views.

The canonical implementation now lives in `teacher_runtime.py`.
"""

from teaching.views.teacher_runtime import (
    CourseHomeworkView,
    HomeworkDetailView,
    HomeworkGradeView,
    HomeworkResultView,
    HomeworkSubmissionListView,
    ScoreExportView,
    ScoreIntelligenceView,
    ScoreStatsView,
    SubmitScoreView,
    TaskClassInfoView,
    TaskConfirmView,
    TaskStudentView,
    TeacherTaskView,
)

__all__ = [
    "TeacherTaskView",
    "TaskStudentView",
    "TaskClassInfoView",
    "SubmitScoreView",
    "ScoreExportView",
    "ScoreStatsView",
    "ScoreIntelligenceView",
    "CourseHomeworkView",
    "HomeworkDetailView",
    "HomeworkSubmissionListView",
    "HomeworkGradeView",
    "TaskConfirmView",
    "HomeworkResultView",
]
