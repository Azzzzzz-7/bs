
import json
import os
import re
import uuid
from datetime import datetime
from urllib.parse import quote, urlparse

from django.conf import settings
from django.db.models import Avg, Count, F, Q
from django.http import FileResponse
from django.http.response import JsonResponse
from rest_framework.request import Request
from rest_framework.views import APIView

from teaching.models import (
    Attendance,
    CourseEvaluation,
    HomeworkSubmission,
    MaterialLog,
    StudentAnalysis,
    StudentCourse,
    TeachingMaterial,
    TeachingTask,
)
from teaching.serializers import MaterialSerializer
from teaching.utils.algorithm import UserCF
from utils.myResFormat import ResultCode, ResultJson
from web.paginator import StandardResultsSetPagination
from web.system.views import permAuth

UPLOAD_DIR = os.path.join(settings.BASE_DIR, "media", "material")
os.makedirs(UPLOAD_DIR, exist_ok=True)

MATERIAL_FOLDER_MAP = {
    "1": {"key": "courseware", "label": "课件"},
    "2": {"key": "homework-template", "label": "作业模板"},
    "3": {"key": "extended-reading", "label": "拓展阅读"},
}

DOUBT_KEYWORDS = ["不懂", "疑问", "困难", "难", "听不懂", "看不懂", "不会", "卡住", "抽象", "复杂"]


def _normalize_material_type(material_type: str) -> str:
    value = str(material_type or "1")
    return value if value in MATERIAL_FOLDER_MAP else "1"


def _normalize_permission_type(permission_type: str) -> str:
    value = str(permission_type or "1")
    return value if value in {"0", "1"} else "1"


def _normalize_knowledge_points(raw_text: str) -> str:
    raw_text = str(raw_text or "").strip()
    if not raw_text:
        return ""
    tokens = [item.strip() for item in re.split(r"[,\n;，；、|]", raw_text) if item and item.strip()]
    unique_tokens = []
    seen = set()
    for token in tokens:
        key = token.lower()
        if key in seen:
            continue
        seen.add(key)
        unique_tokens.append(token[:30])
        if len(unique_tokens) >= 12:
            break
    return ",".join(unique_tokens)


def _get_material_folder_key(material_type: str) -> str:
    return MATERIAL_FOLDER_MAP[_normalize_material_type(material_type)]["key"]


def _is_external_link_url(file_url: str) -> bool:
    return bool(re.match(r"^https?://", str(file_url or "").strip(), flags=re.IGNORECASE))


def _is_valid_http_url(url: str) -> bool:
    parsed = urlparse(str(url or "").strip())
    return parsed.scheme in {"http", "https"} and bool(parsed.netloc)


def _resolve_material_file_path(file_url: str) -> str:
    relative_path = (file_url or "").lstrip("/\\")
    file_path = os.path.abspath(os.path.join(settings.BASE_DIR, relative_path))
    media_root = os.path.abspath(os.path.join(settings.BASE_DIR, "media"))
    if os.path.commonpath([media_root, file_path]) != media_root:
        return ""
    return file_path


def _build_download_name(material: TeachingMaterial, file_path: str) -> str:
    ext = os.path.splitext(file_path)[1]
    title = (material.title or "").strip()
    if title and ext and not title.lower().endswith(ext.lower()):
        return f"{title}{ext}"
    return title or os.path.basename(file_path)


def _safe_float(value, default=0.0):
    if value in (None, ""):
        return default
    try:
        return float(value)
    except (TypeError, ValueError):
        return default


def _extract_keywords(text: str, max_count: int = 16):
    text = str(text or "").strip()
    if not text:
        return []
    tokens = [item.strip() for item in re.split(r"[,\n\s;，；、|/()（）《》\[\]【】]+", text) if item and item.strip()]
    result = []
    seen = set()
    for token in tokens:
        if len(token) <= 1:
            continue
        key = token.lower()
        if key in seen:
            continue
        seen.add(key)
        result.append(token[:30])
        if len(result) >= max_count:
            break
    return result

def _build_task_profile(task: TeachingTask):
    total_hours = int(task.course.hours or 0)
    taught_days = Attendance.objects.filter(task=task).values("date").distinct().count()
    taught_hours = taught_days * 2
    progress_rate = round(taught_hours / total_hours * 100, 1) if total_hours else 0.0
    progress_rate = max(0.0, min(100.0, progress_rate))

    avg_homework_score = HomeworkSubmission.objects.filter(
        homework__task=task, status="1", score__isnull=False
    ).aggregate(avg_score=Avg("score")).get("avg_score")
    avg_homework_score = _safe_float(avg_homework_score, None)
    homework_error_rate = round(max(0.0, min(1.0, 1 - avg_homework_score / 100.0)), 4) if avg_homework_score is not None else 0.35

    total_students = StudentCourse.objects.filter(task=task).count()
    risk_students = StudentAnalysis.objects.filter(task=task, is_risk=True).count() if total_students else 0
    risk_student_rate = round(risk_students / total_students, 4) if total_students else 0.0

    weak_homework_rows = list(
        HomeworkSubmission.objects.filter(homework__task=task)
        .values("homework_id", "homework__title")
        .annotate(
            avg_score=Avg("score"),
            submit_count=Count("id"),
            graded_count=Count("id", filter=Q(status="1")),
        )
        .order_by("avg_score", "-submit_count")[:8]
    )
    weak_points = []
    for row in weak_homework_rows:
        title = (row.get("homework__title") or f"作业{row.get('homework_id')}").strip()
        score_rate = _safe_float(row.get("avg_score"), None)
        score_rate = round(max(0.0, min(1.0, score_rate / 100.0)), 4) if score_rate is not None else None
        submit_rate = round((row.get("submit_count") or 0) / total_students, 4) if total_students else 0.0
        level = "high" if (score_rate is not None and score_rate < 0.35) or submit_rate < 0.5 else "medium"
        if score_rate is not None and score_rate < 0.35:
            message = f"《{title}》得分率较低，建议课堂复盘并补充练习。"
        elif submit_rate < 0.5:
            message = f"《{title}》提交率偏低，建议加强作业跟踪。"
        else:
            message = f"《{title}》建议安排分层练习。"
        weak_points.append(
            {
                "homework_id": row.get("homework_id"),
                "title": title,
                "score_rate": None if score_rate is None else round(score_rate * 100, 2),
                "submit_rate": round(submit_rate * 100, 2),
                "level": level,
                "message": message,
            }
        )

    comments = list(
        CourseEvaluation.objects.filter(task=task)
        .exclude(comment__isnull=True)
        .exclude(comment="")
        .values_list("comment", flat=True)[:120]
    )
    common_doubts = []
    for comment in comments:
        text = str(comment).strip()
        if not text:
            continue
        if any(keyword in text for keyword in DOUBT_KEYWORDS):
            common_doubts.append(text[:36])
        if len(common_doubts) >= 6:
            break
    if not common_doubts and weak_points:
        common_doubts = [f"知识点《{item['title']}》掌握偏弱" for item in weak_points[:3]]

    keyword_sources = [
        task.course.name,
        task.course.code,
        task.course.major,
        task.course.prerequisite,
        ",".join(item["title"] for item in weak_points[:4]),
    ]
    knowledge_keywords = []
    for source in keyword_sources:
        knowledge_keywords.extend(_extract_keywords(source, max_count=6))
    if not knowledge_keywords:
        knowledge_keywords = _extract_keywords(task.course.name, max_count=6)

    deduped_keywords = []
    seen_keywords = set()
    for token in knowledge_keywords:
        key = token.lower()
        if key in seen_keywords:
            continue
        seen_keywords.add(key)
        deduped_keywords.append(token)
        if len(deduped_keywords) >= 16:
            break

    return {
        "course_name": task.course.name,
        "total_students": total_students,
        "taught_hours": taught_hours,
        "total_hours": total_hours,
        "progress_rate": progress_rate,
        "avg_homework_score": None if avg_homework_score is None else round(avg_homework_score, 2),
        "homework_error_rate": round(homework_error_rate * 100, 2),
        "risk_student_rate": round(risk_student_rate * 100, 2),
        "weak_points": weak_points,
        "common_doubts": common_doubts,
        "knowledge_keywords": deduped_keywords,
    }


def _score_material_candidate(material: TeachingMaterial, task: TeachingTask, profile: dict, cf_scores: dict):
    reasons = []
    detail = {"cf": 0.0, "knowledge": 0.0, "progress": 0.0, "learning": 0.0, "popularity": 0.0}
    score = 0.0

    cf_score = _safe_float(cf_scores.get(material.id), 0.0)
    if cf_score > 0:
        detail["cf"] = min(45.0, cf_score * 24.0)
        score += detail["cf"]
        reasons.append("协同过滤命中相似学习行为")

    text_corpus = " ".join(
        [
            str(material.title or ""),
            str(material.knowledge_points or ""),
            str(material.task.course.name if material.task and material.task.course else ""),
        ]
    ).lower()
    matched_keywords = []
    for token in profile.get("knowledge_keywords", []):
        if token.lower() in text_corpus:
            matched_keywords.append(token)
    if matched_keywords:
        detail["knowledge"] = min(24.0, len(matched_keywords) * 6.0)
        score += detail["knowledge"]
        reasons.append("匹配课程知识点: " + "、".join(matched_keywords[:3]))

    progress_rate = _safe_float(profile.get("progress_rate"), 0.0)
    if progress_rate < 35 and material.type == "1":
        detail["progress"] += 10.0
        reasons.append("当前处于前期进度，优先推荐课件")
    elif 35 <= progress_rate < 75 and material.type == "2":
        detail["progress"] += 10.0
        reasons.append("当前处于中期进度，优先推荐练习资源")
    elif progress_rate >= 75 and material.type in {"2", "3"}:
        detail["progress"] += 10.0
        reasons.append("当前处于后期进度，推荐复盘与拓展资源")
    score += detail["progress"]

    homework_error_rate = _safe_float(profile.get("homework_error_rate"), 0.0) / 100.0
    risk_student_rate = _safe_float(profile.get("risk_student_rate"), 0.0) / 100.0
    if homework_error_rate >= 0.35 and material.type == "2":
        detail["learning"] += 12.0
        reasons.append("作业错误率偏高，优先推荐习题资源")
    elif homework_error_rate >= 0.22 and material.type == "2":
        detail["learning"] += 8.0
        reasons.append("作业掌握一般，建议补充练习")

    if risk_student_rate >= 0.25 and material.type in {"2", "3"}:
        detail["learning"] += 6.0
        reasons.append("存在风险学生，推荐巩固与拓展资源")

    doubt_tokens = _extract_keywords(" ".join(profile.get("common_doubts", [])), max_count=10)
    if doubt_tokens and any(token.lower() in text_corpus for token in doubt_tokens):
        detail["learning"] += 6.0
        reasons.append("命中学生常见疑问主题")
    score += detail["learning"]

    if material.task and material.task.course_id == task.course_id:
        detail["knowledge"] += 6.0
        score += 6.0
        reasons.append("同课程历史资源")

    download_count = int(material.download_count or 0)
    detail["popularity"] = min(8.0, download_count / 15.0)
    score += detail["popularity"]

    if not reasons:
        reasons.append("综合热度和内容关联度推荐")

    return round(score, 2), detail, reasons

def _build_online_link_recommendations(task: TeachingTask, profile: dict):
    query_tokens = profile.get("knowledge_keywords") or _extract_keywords(task.course.name, max_count=2)
    base_query = query_tokens[0] if query_tokens else task.course.name
    weak_topic = profile.get("weak_points", [{}])[0].get("title", base_query) if profile.get("weak_points") else base_query

    progress_rate = _safe_float(profile.get("progress_rate"), 0.0)
    homework_error_rate = _safe_float(profile.get("homework_error_rate"), 0.0)

    items = [
        {
            "title": f"中国大学MOOC「{base_query}」检索结果",
            "file_url": f"https://www.icourse163.org/search.htm?search={quote(base_query)}",
            "reason": "覆盖高校课程资源，适合课堂同步补充",
        },
        {
            "title": f"学堂在线「{base_query}」课程检索",
            "file_url": f"https://www.xuetangx.com/search?query={quote(base_query)}",
            "reason": "可快速定位章节化课程视频和课后练习",
        },
        {
            "title": f"B站「{weak_topic}」知识点讲解",
            "file_url": f"https://search.bilibili.com/all?keyword={quote(weak_topic + ' 知识点 讲解')}",
            "reason": "适合课后查漏补缺与疑问回看",
        },
    ]

    results = []
    for index, item in enumerate(items, start=1):
        score = 48.0
        if progress_rate >= 70:
            score += 4.0
        if homework_error_rate >= 25:
            score += 6.0
        results.append(
            {
                "resource_id": f"link:{index}:{uuid.uuid4().hex[:10]}",
                "source_type": "link",
                "material_id": None,
                "title": item["title"],
                "type": "3",
                "type_label": MATERIAL_FOLDER_MAP["3"]["label"],
                "file_url": item["file_url"],
                "file_size": "",
                "course_name": task.course.name,
                "teacher_name": "",
                "score": round(score, 2),
                "reason": item["reason"],
                "is_external_link": True,
                "is_shared": False,
                "knowledge_points": base_query,
                "match_detail": {
                    "cf": 0.0,
                    "knowledge": 16.0,
                    "progress": 4.0 if progress_rate >= 70 else 0.0,
                    "learning": 6.0 if homework_error_rate >= 25 else 0.0,
                    "popularity": 0.0,
                },
            }
        )
    return results


def _build_teacher_recommendations(task: TeachingTask):
    profile = _build_task_profile(task)
    student_ids = list(StudentCourse.objects.filter(task=task).values_list("student_id", flat=True))
    cf_scores = UserCF().recommend_with_scores_for_group(student_ids, top_k=120, neighbor_k=30)

    shared_urls = set(TeachingMaterial.objects.filter(task=task).values_list("file_url", flat=True))
    candidates = list(
        TeachingMaterial.objects.exclude(task=task)
        .select_related("task", "task__course", "task__teacher")
        .order_by("-download_count", "-create_time")[:500]
    )

    recommendation_list = []
    for material in candidates:
        score, match_detail, reasons = _score_material_candidate(
            material=material,
            task=task,
            profile=profile,
            cf_scores=cf_scores,
        )
        if score < 10:
            continue
        recommendation_list.append(
            {
                "resource_id": f"material:{material.id}",
                "source_type": "material",
                "material_id": material.id,
                "title": material.title,
                "type": _normalize_material_type(material.type),
                "type_label": MATERIAL_FOLDER_MAP[_normalize_material_type(material.type)]["label"],
                "file_url": material.file_url,
                "file_size": material.file_size,
                "course_name": material.task.course.name if material.task and material.task.course else "",
                "teacher_name": material.task.teacher.nickName if material.task and material.task.teacher else "",
                "score": score,
                "reason": "；".join(reasons),
                "is_external_link": bool(material.is_external_link) or _is_external_link_url(material.file_url),
                "is_shared": material.file_url in shared_urls,
                "knowledge_points": material.knowledge_points or "",
                "match_detail": match_detail,
            }
        )

    recommendation_list.extend(_build_online_link_recommendations(task, profile))
    recommendation_list.sort(key=lambda item: (-_safe_float(item.get("score"), 0), item.get("title", "")))

    return profile, recommendation_list

class TeacherMaterialView(APIView):

    @permAuth("teaching:teacher:material:list")
    def get(self, request: Request, *args, **kwargs):
        user_info = request.headers.user_info
        user_id = user_info.get("user", {}).get("userId", "")

        queryset = TeachingMaterial.objects.filter(task__teacher__userId=user_id).select_related(
            "task", "task__course", "task__teacher"
        )

        task_id = request.GET.get("taskId")
        if task_id:
            queryset = queryset.filter(task_id=task_id)

        material_type = request.GET.get("type")
        if material_type:
            queryset = queryset.filter(type=material_type)

        queryset = queryset.order_by("-create_time")

        paginator = StandardResultsSetPagination()
        data = paginator.paginate_queryset_count(queryset, request, view=self, serializer=MaterialSerializer)
        return JsonResponse(ResultJson(ResultCode.SUCCESS, data=data).result)

    @permAuth("teaching:teacher:material:add")
    def post(self, request: Request, *args, **kwargs):
        user_info = request.headers.user_info
        user_id = user_info.get("user", {}).get("userId", "")

        task_id = request.POST.get("taskId") or request.data.get("taskId")
        title = (request.POST.get("title") or request.data.get("title", "")).strip()
        mat_type = _normalize_material_type(request.POST.get("type") or request.data.get("type", "1"))
        permission_type = _normalize_permission_type(request.POST.get("permission_type") or request.data.get("permission_type", "1"))
        knowledge_points = _normalize_knowledge_points(
            request.POST.get("knowledge_points") or request.data.get("knowledge_points", "")
        )

        task = TeachingTask.objects.filter(id=task_id, teacher__userId=user_id).first()
        if not task:
            return JsonResponse(ResultJson(ret=(500, "教学任务不存在或无权限操作", None)).result)

        link_url = (request.POST.get("link_url") or request.data.get("link_url", "")).strip()
        upload_file = request.FILES.get("file")

        if not upload_file and not link_url:
            return JsonResponse(ResultJson(ret=(500, "请上传文件或提供外部链接", None)).result)

        file_url = ""
        file_size = ""
        is_external_link = False

        if link_url and not upload_file:
            if not _is_valid_http_url(link_url):
                return JsonResponse(ResultJson(ret=(500, "外部链接格式不合法", None)).result)
            file_url = link_url
            is_external_link = True
            title = title or link_url
        else:
            size = upload_file.size
            if size < 1024:
                file_size = f"{size}B"
            elif size < 1024 * 1024:
                file_size = f"{size / 1024:.1f}KB"
            else:
                file_size = f"{size / (1024 * 1024):.1f}MB"

            ext = os.path.splitext(upload_file.name)[1]
            filename = f"{uuid.uuid4().hex}{ext}"
            folder_key = _get_material_folder_key(mat_type)
            date_dir = datetime.now().strftime("%Y%m%d")
            save_dir = os.path.join(UPLOAD_DIR, folder_key, date_dir)
            os.makedirs(save_dir, exist_ok=True)
            save_path = os.path.join(save_dir, filename)

            with open(save_path, "wb") as file_obj:
                for chunk in upload_file.chunks():
                    file_obj.write(chunk)

            file_url = f"/media/material/{folder_key}/{date_dir}/{filename}"
            title = title or upload_file.name

        TeachingMaterial.objects.create(
            task=task,
            title=title,
            file_url=file_url,
            is_external_link=is_external_link,
            file_size=file_size,
            type=mat_type,
            permission_type=permission_type,
            knowledge_points=knowledge_points,
            is_recommended_share=False,
        )
        return JsonResponse(ResultJson(ResultCode.SUCCESS).result)

    @permAuth("teaching:teacher:material:add")
    def put(self, request: Request, *args, **kwargs):
        user_info = request.headers.user_info
        user_id = user_info.get("user", {}).get("userId", "")

        data: dict = request.data
        pk = data.get("id")
        if not pk:
            return JsonResponse(ResultJson(ret=(500, "缺少id", None)).result)

        material = TeachingMaterial.objects.filter(id=pk, task__teacher__userId=user_id).first()
        if not material:
            return JsonResponse(ResultJson(ret=(500, "资料不存在或无权限操作", None)).result)

        update_fields = {}
        for key in ("title", "permission_type"):
            if key in data:
                update_fields[key] = data[key]
        if "type" in data:
            update_fields["type"] = _normalize_material_type(data.get("type"))
        if "knowledge_points" in data:
            update_fields["knowledge_points"] = _normalize_knowledge_points(data.get("knowledge_points"))

        if update_fields:
            TeachingMaterial.objects.filter(id=pk).update(**update_fields)
        return JsonResponse(ResultJson(ResultCode.SUCCESS).result)


class TeacherMaterialRecommendView(APIView):

    @permAuth("teaching:teacher:material:list")
    def get(self, request: Request, *args, **kwargs):
        user_info = request.headers.user_info
        user_id = user_info.get("user", {}).get("userId", "")

        task_id = request.GET.get("taskId")
        if not task_id:
            return JsonResponse(ResultJson(ret=(500, "缺少 taskId", None)).result)

        task = TeachingTask.objects.filter(id=task_id, teacher__userId=user_id).select_related("course").first()
        if not task:
            return JsonResponse(ResultJson(ret=(500, "教学任务不存在或无权限访问", None)).result)

        profile, recommendation_list = _build_teacher_recommendations(task)

        keyword = str(request.GET.get("keyword") or "").strip().lower()
        material_type = _normalize_material_type(request.GET.get("type")) if request.GET.get("type") else ""
        only_unshared = str(request.GET.get("only_unshared", "0")).strip().lower() in {"1", "true", "yes"}

        if keyword:
            recommendation_list = [
                item
                for item in recommendation_list
                if keyword in str(item.get("title", "")).lower()
                or keyword in str(item.get("reason", "")).lower()
                or keyword in str(item.get("course_name", "")).lower()
            ]

        if material_type:
            recommendation_list = [item for item in recommendation_list if str(item.get("type")) == material_type]

        if only_unshared:
            recommendation_list = [item for item in recommendation_list if not bool(item.get("is_shared"))]

        data = {
            "profile": {
                "task_id": task.id,
                "course_name": profile.get("course_name"),
                "total_students": profile.get("total_students"),
                "taught_hours": profile.get("taught_hours"),
                "total_hours": profile.get("total_hours"),
                "progress_rate": profile.get("progress_rate"),
                "avg_homework_score": profile.get("avg_homework_score"),
                "homework_error_rate": profile.get("homework_error_rate"),
                "risk_student_rate": profile.get("risk_student_rate"),
                "weak_points": profile.get("weak_points", [])[:5],
                "common_doubts": profile.get("common_doubts", [])[:5],
                "knowledge_keywords": profile.get("knowledge_keywords", [])[:8],
            },
            "list": recommendation_list[:60],
        }
        return JsonResponse(ResultJson(ResultCode.SUCCESS, data=data).result)

class TeacherMaterialRecommendShareView(APIView):

    @permAuth("teaching:teacher:material:add")
    def post(self, request: Request, *args, **kwargs):
        user_info = request.headers.user_info
        user_id = user_info.get("user", {}).get("userId", "")

        data: dict = request.data or {}
        task_id = data.get("taskId")
        permission_type = _normalize_permission_type(data.get("permission_type", "1"))
        resources = data.get("resources", [])

        if isinstance(resources, str):
            try:
                resources = json.loads(resources)
            except Exception:
                resources = []

        if not task_id:
            return JsonResponse(ResultJson(ret=(500, "缺少 taskId", None)).result)
        if not isinstance(resources, list) or not resources:
            return JsonResponse(ResultJson(ret=(500, "请至少选择一条推荐资源", None)).result)

        task = TeachingTask.objects.filter(id=task_id, teacher__userId=user_id).first()
        if not task:
            return JsonResponse(ResultJson(ret=(500, "教学任务不存在或无权限操作", None)).result)

        existing_urls = set(TeachingMaterial.objects.filter(task=task).values_list("file_url", flat=True))
        created_count = 0
        skipped_count = 0
        invalid_items = []

        for index, item in enumerate(resources, start=1):
            if not isinstance(item, dict):
                invalid_items.append({"index": index, "reason": "资源格式错误"})
                continue

            source_type = str(item.get("source_type") or "material")
            title = ""
            file_url = ""
            file_size = ""
            material_type = _normalize_material_type(item.get("type"))
            knowledge_points = _normalize_knowledge_points(item.get("knowledge_points"))
            is_external_link = False

            if source_type == "material":
                material_id = item.get("material_id") or item.get("id")
                source_material = TeachingMaterial.objects.filter(id=material_id).select_related("task", "task__course").first()
                if not source_material:
                    invalid_items.append({"index": index, "reason": "原始资源不存在"})
                    continue
                title = source_material.title
                file_url = source_material.file_url
                file_size = source_material.file_size
                material_type = _normalize_material_type(source_material.type)
                knowledge_points = source_material.knowledge_points or knowledge_points
                is_external_link = bool(source_material.is_external_link) or _is_external_link_url(source_material.file_url)
            elif source_type == "link":
                title = str(item.get("title") or "").strip()
                file_url = str(item.get("file_url") or item.get("url") or "").strip()
                if not _is_valid_http_url(file_url):
                    invalid_items.append({"index": index, "reason": "外部链接不合法"})
                    continue
                title = title or file_url
                is_external_link = True
            else:
                invalid_items.append({"index": index, "reason": "未知资源类型"})
                continue

            if file_url in existing_urls:
                skipped_count += 1
                continue

            TeachingMaterial.objects.create(
                task=task,
                title=title,
                file_url=file_url,
                is_external_link=is_external_link,
                file_size=file_size,
                type=material_type,
                permission_type=permission_type,
                knowledge_points=knowledge_points,
                is_recommended_share=True,
            )
            created_count += 1
            existing_urls.add(file_url)

        result_data = {
            "created": created_count,
            "skipped": skipped_count,
            "invalid_count": len(invalid_items),
            "invalid_items": invalid_items[:20],
        }
        return JsonResponse(ResultJson(ResultCode.SUCCESS, data=result_data).result)


class TeacherMaterialDetailView(APIView):

    @permAuth("teaching:teacher:material:remove")
    def delete(self, request: Request, pk: str, *args, **kwargs):
        user_info = request.headers.user_info
        user_id = user_info.get("user", {}).get("userId", "")
        ids = [item for item in str(pk).split(",") if item]
        TeachingMaterial.objects.filter(id__in=ids, task__teacher__userId=user_id).delete()
        return JsonResponse(ResultJson(ResultCode.SUCCESS).result)


class StudentMaterialView(APIView):

    @permAuth("teaching:student:material:list")
    def get(self, request: Request, *args, **kwargs):
        user_info = request.headers.user_info
        user_id = user_info.get("user", {}).get("userId", "")

        my_task_ids = StudentCourse.objects.filter(student__userId=user_id).values_list("task_id", flat=True)

        queryset = (
            TeachingMaterial.objects.filter(Q(task_id__in=my_task_ids) | Q(permission_type="0"))
            .select_related("task", "task__course", "task__teacher")
            .distinct()
            .order_by("-is_recommended_share", "-create_time")
        )

        task_id = request.GET.get("taskId")
        if task_id:
            queryset = queryset.filter(task_id=task_id)

        material_type = request.GET.get("type")
        if material_type:
            queryset = queryset.filter(type=material_type)

        paginator = StandardResultsSetPagination()
        data = paginator.paginate_queryset_count(queryset, request, view=self, serializer=MaterialSerializer)
        return JsonResponse(ResultJson(ResultCode.SUCCESS, data=data).result)


class StudentMaterialDownloadView(APIView):

    @permAuth("teaching:student:material:list")
    def put(self, request: Request, pk: str, *args, **kwargs):
        user_info = request.headers.user_info
        user_id = user_info.get("user", {}).get("userId", "")

        material = TeachingMaterial.objects.filter(id=pk).first()
        if not material:
            return JsonResponse(ResultJson(ret=(500, "资料不存在", None)).result)

        if material.permission_type == "1":
            if not StudentCourse.objects.filter(task=material.task, student__userId=user_id).exists():
                return JsonResponse(ResultJson(ret=(500, "无权限下载该资料", None)).result)

        if bool(material.is_external_link) or _is_external_link_url(material.file_url):
            return JsonResponse(ResultJson(ret=(500, "该资源为外部链接，请直接打开访问", None)).result)

        file_path = _resolve_material_file_path(material.file_url)
        if not file_path or not os.path.isfile(file_path):
            return JsonResponse(ResultJson(ret=(500, "资料文件不存在", None)).result)

        TeachingMaterial.objects.filter(id=pk).update(download_count=F("download_count") + 1)
        from web.models import SystemUser

        student = SystemUser.objects.filter(userId=user_id).first()
        if student:
            MaterialLog.objects.create(material_id=pk, student=student)
        response = FileResponse(open(file_path, "rb"), as_attachment=True, filename=_build_download_name(material, file_path))
        response["Access-Control-Expose-Headers"] = "Content-Disposition"
        return response


class RecommendMaterialView(APIView):

    @permAuth("teaching:student:material:list")
    def get(self, request: Request, *args, **kwargs):
        user_info = request.headers.user_info
        user_id = user_info.get("user", {}).get("userId", "")

        my_task_ids = list(StudentCourse.objects.filter(student__userId=user_id).values_list("task_id", flat=True))
        accessible_queryset = TeachingMaterial.objects.filter(
            Q(task_id__in=my_task_ids) | Q(permission_type="0")
        ).select_related("task", "task__course", "task__teacher").distinct()

        teacher_shared = list(
            accessible_queryset.filter(task_id__in=my_task_ids, is_recommended_share=True).order_by("-create_time")[:8]
        )

        rec_ids = UserCF().recommend(user_id, top_k=12, neighbor_k=20)
        smart_recommend = []
        if rec_ids:
            rank_map = {material_id: index for index, material_id in enumerate(rec_ids)}
            smart_recommend = list(accessible_queryset.filter(id__in=rec_ids))
            smart_recommend.sort(key=lambda item: rank_map.get(item.id, 9999))

        if not smart_recommend:
            smart_recommend = list(accessible_queryset.order_by("-download_count", "-create_time")[:8])
        else:
            smart_recommend = smart_recommend[:8]

        data = {
            "teacher_shared": MaterialSerializer(teacher_shared, many=True).data,
            "smart_recommend": MaterialSerializer(smart_recommend, many=True).data,
        }
        return JsonResponse(ResultJson(ResultCode.SUCCESS, data=data).result)
