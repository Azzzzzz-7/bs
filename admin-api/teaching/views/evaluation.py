from collections import Counter
import re

from django.db.models import Avg, F
from django.http.response import JsonResponse
from django.utils import timezone
from rest_framework.request import Request
from rest_framework.views import APIView

from teaching.models import (
    CourseEvaluation,
    Homework,
    HomeworkSubmission,
    Score,
    StudentCourse,
    TeachingTask,
)
from teaching.serializers import CourseEvaluationSerializer
from teaching.utils.algorithm import analyze_sentiment
from utils.myResFormat import ResultCode, ResultJson
from web.models import SystemUser
from web.paginator import StandardResultsSetPagination
from web.system.views import permAuth


POSITIVE_KEYWORD_PATTERNS = {
    "课件清晰": ("课件清晰", "课件清楚", "ppt清晰", "讲义清晰"),
    "讲解清楚": ("讲解清楚", "讲得清楚", "思路清晰", "重点突出", "条理清楚"),
    "课堂互动积极": ("互动好", "互动很多", "课堂活跃", "讨论充分", "提问积极"),
    "案例贴近实际": ("案例丰富", "案例实用", "联系实际", "例子贴近"),
    "反馈及时": ("反馈及时", "批改及时", "答疑及时", "点评到位"),
    "教学态度认真": ("认真负责", "耐心", "负责", "态度好", "很用心"),
}

NEGATIVE_KEYWORD_PATTERNS = {
    "节奏过快": ("节奏过快", "讲太快", "太快了", "跟不上"),
    "课堂互动不足": ("互动不足", "缺少互动", "课堂沉闷", "参与度低", "缺少讨论"),
    "重点不清晰": ("重点不清晰", "重点不明确", "逻辑不清", "讲得模糊"),
    "作业反馈滞后": ("作业反馈慢", "批改慢", "反馈不及时", "点评太晚"),
    "难度偏大": ("难度大", "太难", "作业太难", "考试太难"),
    "案例不足": ("案例少", "例子少", "缺少案例"),
}

KEYWORD_RECOMMENDATION_RULES = {
    "课堂互动不足": {
        "priority": "high",
        "title": "增强课堂互动密度",
        "action": "学生反馈课堂互动不足，建议增加小组讨论环节（每节课至少 1 次 5-8 分钟），并设置随机汇报提升参与度。",
    },
    "节奏过快": {
        "priority": "high",
        "title": "优化课堂节奏",
        "action": "将关键知识点拆分为“讲授-练习-答疑”小循环，每 15-20 分钟进行一次节奏检查与即时测验。",
    },
    "重点不清晰": {
        "priority": "medium",
        "title": "强化重难点提示",
        "action": "每节课开头明确学习目标，结尾用 3-5 分钟进行重点回顾，并提供可复习的结构化导图。",
    },
    "作业反馈滞后": {
        "priority": "medium",
        "title": "缩短作业反馈周期",
        "action": "建立“48 小时反馈”机制，优先反馈共性问题并附带改进示例，形成作业学习闭环。",
    },
    "难度偏大": {
        "priority": "high",
        "title": "实施分层教学支持",
        "action": "按基础/进阶分层布置练习，增加课堂演示与过渡题，降低学生在核心知识点上的学习阻力。",
    },
    "案例不足": {
        "priority": "medium",
        "title": "补充情境化案例",
        "action": "每个核心主题至少加入 1 个真实场景案例，并配套讨论题，提升知识迁移能力。",
    },
}

GENERIC_COMMENT_STOP_WORDS = {
    "老师",
    "课程",
    "课堂",
    "教学",
    "感觉",
    "建议",
    "希望",
    "同学",
    "内容",
    "方面",
}

SCORE_BIN_CONFIG = (
    ("90-100", lambda v: v >= 90),
    ("80-89", lambda v: 80 <= v < 90),
    ("70-79", lambda v: 70 <= v < 80),
    ("60-69", lambda v: 60 <= v < 70),
    ("0-59", lambda v: v < 60),
)

PRIORITY_ORDER = {"high": 0, "medium": 1, "low": 2}


def _normalize_sentiment(label) -> str:
    mapping = {
        "0": "negative",
        "1": "neutral",
        "2": "positive",
        "negative": "negative",
        "neutral": "neutral",
        "positive": "positive",
    }
    if label is None:
        return "neutral"
    return mapping.get(str(label).strip().lower(), "neutral")


def _safe_rate(numerator: float, denominator: float):
    if not denominator:
        return None
    return round(float(numerator) / float(denominator) * 100, 2)


def _weighted_index(items):
    available = [(float(value), float(weight)) for value, weight in items if value is not None]
    if not available:
        return None
    total_weight = sum(weight for _, weight in available)
    if total_weight <= 0:
        return None
    total_score = sum(value * weight for value, weight in available)
    return round(total_score / total_weight, 2)


def _build_eval_summary(qs) -> dict:
    total = qs.count()
    avg_score = qs.aggregate(avg=Avg("score")).get("avg")
    summary = {
        "count": total,
        "avg": round(float(avg_score), 1) if avg_score is not None else 0,
        "positive_count": 0,
        "negative_count": 0,
        "neutral_count": 0,
    }
    if total == 0:
        return summary

    for raw in qs.values_list("sentiment_label", flat=True):
        normalized = _normalize_sentiment(raw)
        if normalized == "positive":
            summary["positive_count"] += 1
        elif normalized == "negative":
            summary["negative_count"] += 1
        else:
            summary["neutral_count"] += 1
    return summary


def _extract_comment_phrases(comment: str):
    if not comment:
        return []
    parts = re.split(r"[，,。；;！？!?、\n\r\t]+", comment)
    phrases = []
    for raw in parts:
        phrase = str(raw or "").strip()
        if len(phrase) < 2 or len(phrase) > 12:
            continue
        if phrase in GENERIC_COMMENT_STOP_WORDS:
            continue
        if re.fullmatch(r"[\d\W_]+", phrase):
            continue
        phrases.append(phrase)
    return phrases


def _count_keyword_hits(comment: str, keyword_map: dict, counter: Counter):
    text = str(comment or "").strip().lower()
    if not text:
        return
    for keyword, patterns in keyword_map.items():
        if any(pattern.lower() in text for pattern in patterns):
            counter[keyword] += 1


def _counter_to_keyword_list(counter: Counter, top_n: int = 8):
    return [{"keyword": key, "count": int(value)} for key, value in counter.most_common(top_n)]


def _extract_sentiment_keywords(evaluation_rows: list[dict]) -> dict:
    positive_counter = Counter()
    negative_counter = Counter()
    positive_phrase_counter = Counter()
    negative_phrase_counter = Counter()

    for row in evaluation_rows:
        comment = str((row or {}).get("comment", "") or "").strip()
        if not comment:
            continue
        sentiment = _normalize_sentiment((row or {}).get("sentiment_label"))
        if sentiment == "positive":
            _count_keyword_hits(comment, POSITIVE_KEYWORD_PATTERNS, positive_counter)
            positive_phrase_counter.update(_extract_comment_phrases(comment))
        elif sentiment == "negative":
            _count_keyword_hits(comment, NEGATIVE_KEYWORD_PATTERNS, negative_counter)
            negative_phrase_counter.update(_extract_comment_phrases(comment))

    if not positive_counter:
        for phrase, count in positive_phrase_counter.most_common(5):
            positive_counter[phrase] = int(count)
    if not negative_counter:
        for phrase, count in negative_phrase_counter.most_common(5):
            negative_counter[phrase] = int(count)

    return {
        "positive": _counter_to_keyword_list(positive_counter),
        "negative": _counter_to_keyword_list(negative_counter),
    }


def _build_evaluation_metrics(summary: dict) -> dict:
    count = int(summary.get("count") or 0)
    avg = float(summary.get("avg") or 0)
    positive_count = int(summary.get("positive_count") or 0)
    negative_count = int(summary.get("negative_count") or 0)
    neutral_count = int(summary.get("neutral_count") or 0)
    positive_rate = _safe_rate(positive_count, count)
    negative_rate = _safe_rate(negative_count, count)
    neutral_rate = _safe_rate(neutral_count, count)
    feedback_index = round(avg / 5 * 100, 2) if count > 0 else None
    return {
        "count": count,
        "avg_score": round(avg, 2) if count > 0 else None,
        "positive_count": positive_count,
        "negative_count": negative_count,
        "neutral_count": neutral_count,
        "positive_rate": positive_rate,
        "negative_rate": negative_rate,
        "neutral_rate": neutral_rate,
        "feedback_index": feedback_index,
    }


def _build_score_metrics(task: TeachingTask) -> dict:
    score_rows = list(
        Score.objects.filter(task=task).values_list("totalScore", flat=True)
    )
    scores = [float(score) for score in score_rows if score is not None]
    sample_size = len(scores)
    avg_score = round(sum(scores) / sample_size, 2) if sample_size else None
    pass_count = sum(1 for score in scores if score >= 60)
    pass_rate = _safe_rate(pass_count, sample_size)

    bins = []
    for label, checker in SCORE_BIN_CONFIG:
        count = sum(1 for score in scores if checker(score))
        bins.append(
            {
                "label": label,
                "count": count,
                "rate": _safe_rate(count, sample_size) or 0,
            }
        )

    return {
        "sample_size": sample_size,
        "avg_score": avg_score,
        "pass_count": pass_count,
        "pass_rate": pass_rate,
        "fail_count": sample_size - pass_count,
        "bins": bins,
    }


def _build_homework_quality_metrics(task: TeachingTask) -> dict:
    homework_count = Homework.objects.filter(task=task).count()
    student_count = StudentCourse.objects.filter(task=task).count()
    expected_submissions = homework_count * student_count

    submissions = HomeworkSubmission.objects.filter(homework__task=task)
    submitted_count = submissions.count()
    on_time_count = submissions.filter(create_time__lte=F("homework__deadline")).count()
    graded_count = submissions.filter(status="1").count()
    excellent_count = submissions.filter(is_excellent=True).count()
    scored_list = list(
        submissions.filter(score__isnull=False).values_list("score", flat=True)
    )
    scored_values = [float(value) for value in scored_list]
    avg_score = round(sum(scored_values) / len(scored_values), 2) if scored_values else None

    submission_rate = _safe_rate(submitted_count, expected_submissions)
    on_time_rate = _safe_rate(on_time_count, submitted_count)
    graded_rate = _safe_rate(graded_count, submitted_count)
    excellent_rate = _safe_rate(excellent_count, submitted_count)
    quality_index = _weighted_index(
        (
            (submission_rate, 0.35),
            (on_time_rate, 0.15),
            (graded_rate, 0.20),
            (avg_score, 0.20),
            (excellent_rate, 0.10),
        )
    )

    return {
        "homework_count": homework_count,
        "student_count": student_count,
        "expected_submissions": expected_submissions,
        "submitted_count": submitted_count,
        "submission_rate": submission_rate,
        "on_time_rate": on_time_rate,
        "graded_rate": graded_rate,
        "avg_score": avg_score,
        "excellent_count": excellent_count,
        "excellent_rate": excellent_rate,
        "quality_index": quality_index,
    }


def _build_overall_quality_score(evaluation_metrics: dict, score_metrics: dict, homework_metrics: dict):
    learning_outcome_index = _weighted_index(
        (
            (score_metrics.get("pass_rate"), 0.6),
            (score_metrics.get("avg_score"), 0.4),
        )
    )
    return _weighted_index(
        (
            (evaluation_metrics.get("feedback_index"), 0.45),
            (learning_outcome_index, 0.35),
            (homework_metrics.get("quality_index"), 0.20),
        )
    )


def _quality_level(score):
    if score is None:
        return "数据不足"
    if score >= 85:
        return "优秀"
    if score >= 75:
        return "良好"
    if score >= 60:
        return "中等"
    return "待提升"


def _format_case_reference(case: dict) -> str:
    if not case:
        return ""
    course_name = case.get("course_name") or "同类课程"
    semester = case.get("semester") or "--"
    teacher_name = case.get("teacher_name") or "--"
    highlight = case.get("highlight") or "教学质量表现稳定。"
    return f"参考《{course_name}》（{semester}，{teacher_name}）：{highlight}"


def _build_peer_task_candidates(current_task: TeachingTask, limit: int = 24):
    base_qs = TeachingTask.objects.exclude(id=current_task.id).select_related("course", "teacher")
    if current_task.course.category_ref_id:
        peer_qs = base_qs.filter(course__category_ref_id=current_task.course.category_ref_id)
    elif current_task.course.category:
        peer_qs = base_qs.filter(course__category=current_task.course.category)
    else:
        peer_qs = base_qs.filter(course__dept_id=current_task.course.dept_id)

    peers = list(peer_qs.order_by("-id")[:limit])
    if peers:
        return peers
    return list(
        base_qs.filter(course__dept_id=current_task.course.dept_id).order_by("-id")[:limit]
    )


def _build_excellent_cases(current_task: TeachingTask, limit: int = 3):
    cases = []
    for peer in _build_peer_task_candidates(current_task):
        eval_qs = CourseEvaluation.objects.filter(task=peer)
        eval_summary = _build_eval_summary(eval_qs)
        eval_metrics = _build_evaluation_metrics(eval_summary)
        score_metrics = _build_score_metrics(peer)
        homework_metrics = _build_homework_quality_metrics(peer)
        case_quality_score = _build_overall_quality_score(eval_metrics, score_metrics, homework_metrics)

        if not eval_metrics["count"] and not score_metrics["sample_size"]:
            continue

        keyword_payload = _extract_sentiment_keywords(
            list(eval_qs.values("comment", "sentiment_label"))
        )
        top_keywords = [item.get("keyword") for item in keyword_payload.get("positive", [])[:2] if item.get("keyword")]
        highlight = (
            f"高频正向关键词：{'、'.join(top_keywords)}。"
            if top_keywords
            else "学生正向评价较多，学习结果稳定。"
        )

        cases.append(
            {
                "task_id": peer.id,
                "course_name": peer.course.name if peer.course else "",
                "semester": peer.semester,
                "teacher_name": peer.teacher.nickName if peer.teacher else "",
                "evaluation_avg": eval_metrics.get("avg_score"),
                "pass_rate": score_metrics.get("pass_rate"),
                "homework_submission_rate": homework_metrics.get("submission_rate"),
                "quality_score": case_quality_score,
                "highlight": highlight,
            }
        )

    cases.sort(key=lambda item: float(item.get("quality_score") or 0), reverse=True)
    strong_cases = [item for item in cases if (item.get("quality_score") or 0) >= 75]
    return (strong_cases or cases)[:limit]


def _build_diagnosis(
    evaluation_metrics: dict,
    score_metrics: dict,
    homework_metrics: dict,
    keywords: dict,
) -> list[str]:
    diagnosis = []
    if evaluation_metrics.get("count"):
        diagnosis.append(
            (
                f"学生评教均分 {evaluation_metrics.get('avg_score')}/5，"
                f"积极评价占比 {evaluation_metrics.get('positive_rate') or 0}% ，"
                f"消极评价占比 {evaluation_metrics.get('negative_rate') or 0}%。"
            )
        )
    else:
        diagnosis.append("当前课程暂无学生评教记录，建议引导学生完成评教后再观察趋势。")

    if score_metrics.get("sample_size"):
        diagnosis.append(
            (
                f"成绩均分 {score_metrics.get('avg_score') or 0} 分，"
                f"及格率 {score_metrics.get('pass_rate') or 0}% ，"
                f"不及格人数 {score_metrics.get('fail_count') or 0} 人。"
            )
        )
    else:
        diagnosis.append("当前课程暂无完整成绩数据，建议先完成总评录入以提升评估准确度。")

    if homework_metrics.get("homework_count"):
        diagnosis.append(
            (
                f"作业提交率 {homework_metrics.get('submission_rate') or 0}% ，"
                f"按时提交率 {homework_metrics.get('on_time_rate') or 0}% ，"
                f"批改完成率 {homework_metrics.get('graded_rate') or 0}% 。"
            )
        )
    else:
        diagnosis.append("当前课程暂无作业数据，建议结合至少一次作业闭环后再生成更稳定结论。")

    positive_keywords = [item.get("keyword") for item in keywords.get("positive", [])[:3] if item.get("keyword")]
    negative_keywords = [item.get("keyword") for item in keywords.get("negative", [])[:3] if item.get("keyword")]
    if positive_keywords:
        diagnosis.append(f"学生正向反馈主要集中在：{'、'.join(positive_keywords)}。")
    if negative_keywords:
        diagnosis.append(f"当前待改进问题主要集中在：{'、'.join(negative_keywords)}。")

    return diagnosis


def _build_recommendations(
    evaluation_metrics: dict,
    score_metrics: dict,
    homework_metrics: dict,
    keywords: dict,
    excellent_cases: list[dict],
) -> list[dict]:
    recommendations = []
    used_titles = set()
    default_case_reference = _format_case_reference(excellent_cases[0]) if excellent_cases else ""

    def add_recommendation(priority: str, title: str, reason: str, action: str, reference_case: str = ""):
        if title in used_titles:
            return
        used_titles.add(title)
        recommendations.append(
            {
                "priority": priority,
                "title": title,
                "reason": reason,
                "action": action,
                "reference_case": reference_case or default_case_reference,
            }
        )

    for keyword_item in (keywords.get("negative") or [])[:5]:
        keyword = keyword_item.get("keyword")
        count = int(keyword_item.get("count") or 0)
        rule = KEYWORD_RECOMMENDATION_RULES.get(keyword)
        if not rule:
            continue
        add_recommendation(
            priority=rule["priority"],
            title=rule["title"],
            reason=f"负向关键词“{keyword}”出现 {count} 次。",
            action=rule["action"],
        )

    pass_rate = score_metrics.get("pass_rate")
    avg_score = score_metrics.get("avg_score")
    if pass_rate is not None and pass_rate < 75:
        add_recommendation(
            priority="high",
            title="开展分层学业帮扶",
            reason=f"课程及格率仅 {pass_rate}% ，低分段学生比例较高。",
            action="建议每两周组织一次分层答疑与随堂诊断，对高频错题进行集中讲评。",
        )
    elif avg_score is not None and avg_score < 70:
        add_recommendation(
            priority="medium",
            title="优化知识点巩固训练",
            reason=f"课程平均分为 {avg_score} 分，学生掌握程度存在提升空间。",
            action="建议增加章节小测和错题回顾，将课程目标细化为可追踪的阶段达成目标。",
        )

    submission_rate = homework_metrics.get("submission_rate")
    graded_rate = homework_metrics.get("graded_rate")
    on_time_rate = homework_metrics.get("on_time_rate")
    if submission_rate is not None and submission_rate < 85:
        add_recommendation(
            priority="high",
            title="提升作业完成率",
            reason=f"作业提交率为 {submission_rate}% ，学习闭环不完整。",
            action="建议将作业拆分为阶段任务并设置课堂内提交检查点，同时对未提交学生进行定向提醒。",
        )
    if graded_rate is not None and graded_rate < 85:
        add_recommendation(
            priority="medium",
            title="提高批改反馈时效",
            reason=f"作业批改完成率为 {graded_rate}% ，反馈时效偏弱。",
            action="建议采用“共性问题模板+个性化补充”批改方式，缩短反馈周期并提高可执行性。",
        )
    if on_time_rate is not None and on_time_rate < 80:
        add_recommendation(
            priority="medium",
            title="优化学习节奏管理",
            reason=f"按时提交率仅 {on_time_rate}% ，学生任务节奏管理存在风险。",
            action="建议在课前公布周目标与时间安排，并在截止前 48 小时发送进度提醒。",
        )

    negative_rate = evaluation_metrics.get("negative_rate")
    if negative_rate is not None and negative_rate >= 30:
        add_recommendation(
            priority="high",
            title="建立课堂反馈闭环",
            reason=f"消极评价占比达到 {negative_rate}% 。",
            action="建议每 2-3 周开展一次迷你反馈问卷，并将调整动作在下一次课中公开说明。",
        )

    positive_keywords = [item.get("keyword") for item in (keywords.get("positive") or [])[:2] if item.get("keyword")]
    if positive_keywords:
        add_recommendation(
            priority="low",
            title="固化高认可教学做法",
            reason=f"正向关键词“{'、'.join(positive_keywords)}”出现频次较高。",
            action="建议将高评价做法沉淀为固定教学动作，在后续章节保持连续性并扩大覆盖范围。",
            reference_case="",
        )

    if not recommendations:
        add_recommendation(
            priority="medium",
            title="持续跟踪教学数据",
            reason="当前数据波动不明显，但可持续观察趋势变化。",
            action="建议按月复盘评教、成绩和作业数据，形成常态化教学质量优化机制。",
            reference_case=default_case_reference,
        )

    recommendations.sort(key=lambda item: PRIORITY_ORDER.get(item.get("priority"), 9))
    return recommendations[:6]


def _build_report_summary(overall_score, level, evaluation_metrics: dict, score_metrics: dict, homework_metrics: dict) -> str:
    if overall_score is None:
        return "当前可用数据不足，建议补充评教、成绩或作业数据后再生成更完整报告。"
    return (
        f"本课程教学质量综合得分 {overall_score} 分，整体评估为“{level}”。"
        f"评教均分 {evaluation_metrics.get('avg_score') or 0}/5，"
        f"成绩及格率 {score_metrics.get('pass_rate') or 0}% ，"
        f"作业质量指数 {homework_metrics.get('quality_index') or 0}。"
    )


class StudentEvaluationView(APIView):

    @permAuth("teaching:student:evaluation:add")
    def post(self, request: Request, *args, **kwargs) -> JsonResponse:
        user_info = request.headers.user_info
        userId = user_info.get("user", {}).get("userId", "")

        task_id = request.data.get("taskId")
        score = request.data.get("score")
        comment = request.data.get("comment", "")
        is_anonymous = request.data.get("isAnonymous", True)

        if not task_id or score is None:
            return JsonResponse(ResultJson(ret=(500, "参数不完整", None)).result)

        student = SystemUser.objects.filter(userId=userId).first()
        if not student:
            return JsonResponse(ResultJson(ret=(500, "学生信息不存在", None)).result)

        if not StudentCourse.objects.filter(task_id=task_id, student=student).exists():
            return JsonResponse(ResultJson(ret=(500, "您未选修该课程", None)).result)

        if CourseEvaluation.objects.filter(task_id=task_id, student=student).exists():
            return JsonResponse(ResultJson(ret=(500, "请勿重复评价", None)).result)

        sentiment_label = analyze_sentiment(comment)

        CourseEvaluation.objects.create(
            task_id=task_id,
            student=student,
            score=score,
            comment=comment,
            sentiment_label=sentiment_label,
            is_anonymous=is_anonymous,
            createBy=userId,
        )
        return JsonResponse(ResultJson(ResultCode.SUCCESS).result)

    @permAuth("teaching:student:evaluation:list")
    def get(self, request: Request, *args, **kwargs) -> JsonResponse:
        user_info = request.headers.user_info
        userId = user_info.get("user", {}).get("userId", "")

        qs = CourseEvaluation.objects.filter(
            student__userId=userId
        ).select_related("task", "task__course", "student").order_by("-create_time")

        task_id = request.GET.get("taskId")
        if task_id:
            qs = qs.filter(task_id=task_id)

        paginator = StandardResultsSetPagination()
        data = paginator.paginate_queryset_count(qs, request, view=self, serializer=CourseEvaluationSerializer)
        return JsonResponse(ResultJson(ResultCode.SUCCESS, data=data).result)


class TeacherEvaluationView(APIView):

    @permAuth("teaching:teacher:evaluation:list")
    def get(self, request: Request, *args, **kwargs) -> JsonResponse:
        user_info = request.headers.user_info
        userId = user_info.get("user", {}).get("userId", "")

        qs = CourseEvaluation.objects.filter(
            task__teacher__userId=userId
        ).select_related("task", "task__course", "student").order_by("-create_time")

        task_id = request.GET.get("taskId")
        if task_id:
            qs = qs.filter(task_id=task_id)

        summary = _build_eval_summary(qs)
        paginator = StandardResultsSetPagination()
        data = paginator.paginate_queryset_count(qs, request, view=self, serializer=CourseEvaluationSerializer)
        for item in data.get("data", []):
            item["sentiment_label"] = _normalize_sentiment(item.get("sentiment_label"))
        data["summary"] = summary
        return JsonResponse(ResultJson(ResultCode.SUCCESS, data=data).result)


class TeacherEvaluationReportView(APIView):

    @permAuth("teaching:teacher:evaluation:list")
    def get(self, request: Request, *args, **kwargs) -> JsonResponse:
        user_info = request.headers.user_info
        user_id = user_info.get("user", {}).get("userId", "")
        task_id = request.GET.get("taskId")

        if not task_id:
            return JsonResponse(ResultJson(ret=(500, "缺少 taskId", None)).result)

        task = TeachingTask.objects.filter(
            id=task_id,
            teacher__userId=user_id
        ).select_related("course", "teacher").first()
        if not task:
            return JsonResponse(ResultJson(ret=(500, "任务不存在或无权访问", None)).result)

        eval_qs = CourseEvaluation.objects.filter(task=task).select_related("student")
        eval_summary = _build_eval_summary(eval_qs)
        evaluation_metrics = _build_evaluation_metrics(eval_summary)
        keyword_payload = _extract_sentiment_keywords(
            list(eval_qs.values("comment", "sentiment_label"))
        )

        score_metrics = _build_score_metrics(task)
        homework_metrics = _build_homework_quality_metrics(task)
        overall_score = _build_overall_quality_score(
            evaluation_metrics=evaluation_metrics,
            score_metrics=score_metrics,
            homework_metrics=homework_metrics,
        )
        quality_level = _quality_level(overall_score)

        excellent_cases = _build_excellent_cases(task, limit=3)
        diagnosis = _build_diagnosis(
            evaluation_metrics=evaluation_metrics,
            score_metrics=score_metrics,
            homework_metrics=homework_metrics,
            keywords=keyword_payload,
        )
        recommendations = _build_recommendations(
            evaluation_metrics=evaluation_metrics,
            score_metrics=score_metrics,
            homework_metrics=homework_metrics,
            keywords=keyword_payload,
            excellent_cases=excellent_cases,
        )
        report_summary = _build_report_summary(
            overall_score=overall_score,
            level=quality_level,
            evaluation_metrics=evaluation_metrics,
            score_metrics=score_metrics,
            homework_metrics=homework_metrics,
        )

        payload = {
            "task": {
                "id": task.id,
                "course_name": task.course.name if task.course else "",
                "semester": task.semester,
                "teacher_name": task.teacher.nickName if task.teacher else "",
            },
            "generated_at": timezone.now().strftime("%Y-%m-%d %H:%M:%S"),
            "overview": {
                "overall_score": overall_score,
                "overall_level": quality_level,
                "evaluation_avg": evaluation_metrics.get("avg_score"),
                "evaluation_count": evaluation_metrics.get("count"),
                "positive_rate": evaluation_metrics.get("positive_rate"),
                "negative_rate": evaluation_metrics.get("negative_rate"),
                "score_avg": score_metrics.get("avg_score"),
                "pass_rate": score_metrics.get("pass_rate"),
                "homework_quality_index": homework_metrics.get("quality_index"),
            },
            "sentiment_keywords": keyword_payload,
            "score_distribution": score_metrics,
            "homework_quality": homework_metrics,
            "diagnosis": diagnosis,
            "report_summary": report_summary,
            "recommendations": recommendations,
            "excellent_cases": excellent_cases,
        }
        return JsonResponse(ResultJson(ResultCode.SUCCESS, data=payload).result)
