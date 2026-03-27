import io
import json
import logging
import random
import uuid
from collections import defaultdict
from datetime import date, datetime, timedelta

from django.core.cache import cache
from django.db.models import Count, Q
from django.http import HttpResponse
from django.http.response import JsonResponse
from django_redis import get_redis_connection
from rest_framework.request import Request
from rest_framework.views import APIView

from teaching.models import Attendance, StudentCourse, TeachingTask
from teaching.serializers import AttendanceSerializer
from utils.myResFormat import ResultCode, ResultJson
from web.models import SystemUser
from web.paginator import StandardResultsSetPagination
from web.system.views import permAuth

try:
    import numpy as np
except Exception:  # pragma: no cover
    np = None

try:
    from sklearn.cluster import KMeans
except Exception:  # pragma: no cover
    KMeans = None

logger = logging.getLogger("django")

SIGN_CODE_EXPIRE_SECONDS = 600
SIGN_STATE_KEY_PREFIX = "sign_code:"
QR_KEY_PREFIX = "teaching:attendance:qr:"
QR_EXPIRE_SECONDS = 300

SIGN_MODE_CODE = "code"
SIGN_MODE_QR = "qr"
SIGN_MODE_GESTURE = "gesture"
SIGN_MODE_SET = {SIGN_MODE_CODE, SIGN_MODE_QR, SIGN_MODE_GESTURE}

ATTENDANCE_STATUS_VALUE_SET = {"1", "2", "3", "4", "5"}
ATTENDANCE_STATUS_MAP = {
    "1": "1",
    "\u51fa\u52e4": "1",
    "\u6b63\u5e38": "1",
    "present": "1",
    "2": "2",
    "\u8fdf\u5230": "2",
    "late": "2",
    "3": "3",
    "\u65e9\u9000": "3",
    "early_leave": "3",
    "4": "4",
    "\u65f7\u8bfe": "4",
    "absent": "4",
    "5": "5",
    "\u8bf7\u5047": "5",
    "leave": "5",
}


def build_sign_cache_key(task_id):
    return f"{SIGN_STATE_KEY_PREFIX}{task_id}"


def get_attendance_redis():
    return get_redis_connection()


def get_sign_ttl(task_id):
    cache_key = build_sign_cache_key(task_id)
    try:
        ttl = get_attendance_redis().ttl(cache_key)
    except Exception as exc:
        logger.error("Redis ttl failed: %s", exc)
        return SIGN_CODE_EXPIRE_SECONDS
    return ttl if isinstance(ttl, int) and ttl > 0 else SIGN_CODE_EXPIRE_SECONDS


def normalize_sign_mode(raw_mode, default=SIGN_MODE_CODE):
    mode_text = str(raw_mode or "").strip().lower()
    mode_map = {
        SIGN_MODE_CODE: SIGN_MODE_CODE,
        "signcode": SIGN_MODE_CODE,
        SIGN_MODE_QR: SIGN_MODE_QR,
        "qrcode": SIGN_MODE_QR,
        SIGN_MODE_GESTURE: SIGN_MODE_GESTURE,
        "pattern": SIGN_MODE_GESTURE,
    }
    return mode_map.get(mode_text, default)


def normalize_gesture_value(raw_gesture):
    raw_text = "".join(ch for ch in str(raw_gesture or "") if ch in "123456789")
    unique_nodes = []
    for ch in raw_text:
        if ch not in unique_nodes:
            unique_nodes.append(ch)
    return "".join(unique_nodes)


def load_sign_state(task_id):
    if not task_id:
        return None

    cache_key = build_sign_cache_key(task_id)
    try:
        value = get_attendance_redis().get(cache_key)
    except Exception as exc:
        logger.error("Load sign state failed: %s", exc)
        try:
            get_attendance_redis().delete(cache_key)
        except Exception:
            pass
        return None
    if not value:
        return None

    if isinstance(value, dict):
        week = value.get("week")
        try:
            week_int = int(week)
        except Exception:
            return None

        mode = normalize_sign_mode(value.get("mode"), default=SIGN_MODE_CODE)
        state = {"mode": mode, "week": week_int}
        if mode == SIGN_MODE_CODE:
            state["code"] = str(value.get("code") or "")
        elif mode == SIGN_MODE_GESTURE:
            state["gesture"] = normalize_gesture_value(value.get("gesture"))
        return state

    if isinstance(value, str):
        value_text = value.strip()
        if value_text.startswith("{"):
            try:
                value_obj = json.loads(value_text)
            except Exception:
                value_obj = None
            if isinstance(value_obj, dict):
                week = value_obj.get("week")
                try:
                    week_int = int(week)
                except Exception:
                    return None

                mode = normalize_sign_mode(value_obj.get("mode"), default=SIGN_MODE_CODE)
                state = {"mode": mode, "week": week_int}
                if mode == SIGN_MODE_CODE:
                    state["code"] = str(value_obj.get("code") or "")
                elif mode == SIGN_MODE_GESTURE:
                    state["gesture"] = normalize_gesture_value(value_obj.get("gesture"))
                return state

        parts = value_text.split("|")
        if len(parts) == 2:
            code, week = parts
            try:
                return {"mode": SIGN_MODE_CODE, "code": str(code), "week": int(week)}
            except Exception:
                return None

    return None


def save_sign_state(task_id, state, timeout=SIGN_CODE_EXPIRE_SECONDS):
    cache_key = build_sign_cache_key(task_id)
    payload = json.dumps(state, ensure_ascii=False)
    get_attendance_redis().set(cache_key, payload, ex=timeout)


def build_teacher_sign_state_payload(task_id, state):
    payload = {
        "mode": state.get("mode"),
        "week": int(state.get("week") or 0),
        "ttl": get_sign_ttl(task_id),
    }
    if state.get("mode") == SIGN_MODE_CODE:
        payload["code"] = state.get("code", "")
    elif state.get("mode") == SIGN_MODE_GESTURE:
        payload["gesture"] = state.get("gesture", "")
    return payload


def build_student_sign_state_payload(task_id, state):
    return {
        "mode": state.get("mode"),
        "week": int(state.get("week") or 0),
        "ttl": get_sign_ttl(task_id),
    }


def normalize_status(raw_status, default="1"):
    if raw_status is None:
        return default
    status_text = str(raw_status).strip()
    if not status_text:
        return default
    if status_text in ATTENDANCE_STATUS_VALUE_SET:
        return status_text
    return ATTENDANCE_STATUS_MAP.get(status_text.lower(), ATTENDANCE_STATUS_MAP.get(status_text, default))


def parse_attendance_filters(date_text=None, week_text=None):
    parsed_date = None
    parsed_week = None
    if date_text not in (None, ""):
        try:
            parsed_date = datetime.strptime(str(date_text), "%Y-%m-%d").date()
        except Exception:
            raise ValueError("\u65e5\u671f\u683c\u5f0f\u9519\u8bef")

    if week_text not in (None, ""):
        try:
            parsed_week = int(week_text)
        except Exception:
            raise ValueError("\u5468\u6b21\u683c\u5f0f\u9519\u8bef")

    return parsed_date, parsed_week


def build_attendance_stat_payload(qs, total_students):
    total_students = int(total_students or 0)
    late_count = qs.filter(status="2").count()
    early_count = qs.filter(status="3").count()
    absent_count = qs.filter(status="4").count()

    def ratio(count):
        if total_students <= 0:
            return 0.0
        return round(count / total_students * 100, 1)

    return {
        "total_students": total_students,
        "recorded_count": qs.count(),
        "late": {"count": late_count, "ratio": ratio(late_count)},
        "early_leave": {"count": early_count, "ratio": ratio(early_count)},
        "absent": {"count": absent_count, "ratio": ratio(absent_count)},
    }


ANALYSIS_DEFAULT_LOOKBACK_DAYS = 120
ANALYSIS_MIN_LOOKBACK_DAYS = 14
ANALYSIS_MAX_LOOKBACK_DAYS = 365
STUDENT_WARNING_DEFAULT_DAYS = 60
ANALYSIS_WARNING_LIMIT = 12


def parse_lookback_days(raw_value, default_days):
    if raw_value in (None, ""):
        return default_days
    try:
        value = int(raw_value)
    except Exception:
        raise ValueError("lookbackDays格式错误")
    if value < ANALYSIS_MIN_LOOKBACK_DAYS:
        return ANALYSIS_MIN_LOOKBACK_DAYS
    if value > ANALYSIS_MAX_LOOKBACK_DAYS:
        return ANALYSIS_MAX_LOOKBACK_DAYS
    return value


def ratio(count, total):
    total = int(total or 0)
    if total <= 0:
        return 0.0
    return round(float(count or 0) / total, 4)


def calc_streak(statuses, target_set):
    max_streak = 0
    current = 0
    for status in statuses:
        if status in target_set:
            current += 1
            if current > max_streak:
                max_streak = current
        else:
            current = 0

    tail = 0
    for status in reversed(statuses):
        if status in target_set:
            tail += 1
        else:
            break
    return max_streak, tail


def build_student_metric_item(student, records):
    records = sorted(records, key=lambda x: (x.date, x.week, x.id))
    statuses = [item.status for item in records]
    total = len(statuses)

    absent_count = sum(1 for s in statuses if s == "4")
    late_count = sum(1 for s in statuses if s == "2")
    early_leave_count = sum(1 for s in statuses if s == "3")
    leave_count = sum(1 for s in statuses if s == "5")
    risk_count = sum(1 for s in statuses if s in {"2", "3", "4"})

    recent_window = 5 if total >= 5 else total
    recent_statuses = statuses[-recent_window:] if recent_window > 0 else []
    history_statuses = statuses[:-recent_window] if recent_window > 0 else statuses

    recent_risk_count = sum(1 for s in recent_statuses if s in {"2", "3", "4"})
    history_risk_count = sum(1 for s in history_statuses if s in {"2", "3", "4"})

    recent_risk_rate = ratio(recent_risk_count, recent_window)
    history_risk_rate = ratio(history_risk_count, len(history_statuses))

    max_absent_streak, current_absent_streak = calc_streak(statuses, {"4"})
    max_late_streak, current_late_streak = calc_streak(statuses, {"2"})
    _, current_issue_streak = calc_streak(statuses, {"2", "3", "4"})

    absent_rate = ratio(absent_count, total)
    late_rate = ratio(late_count, total)
    leave_rate = ratio(leave_count, total)

    trend_delta = max(0.0, recent_risk_rate - history_risk_rate)
    base_score = absent_rate * 60 + late_rate * 25 + recent_risk_rate * 15
    streak_bonus = min(current_absent_streak, 5) * 0.08 + min(current_issue_streak, 5) * 0.04
    trend_bonus = trend_delta * 0.25
    risk_score = min(100.0, round((base_score + streak_bonus + trend_bonus) * 100, 1))

    return {
        "studentId": student.userId,
        "studentName": student.nickName,
        "username": student.username,
        "total_records": total,
        "absent_count": absent_count,
        "late_count": late_count,
        "early_leave_count": early_leave_count,
        "leave_count": leave_count,
        "risk_count": risk_count,
        "absent_rate": absent_rate,
        "late_rate": late_rate,
        "leave_rate": leave_rate,
        "recent_risk_rate": recent_risk_rate,
        "history_risk_rate": history_risk_rate,
        "trend_delta": trend_delta,
        "max_absent_streak": max_absent_streak,
        "current_absent_streak": current_absent_streak,
        "max_late_streak": max_late_streak,
        "current_late_streak": current_late_streak,
        "current_issue_streak": current_issue_streak,
        "latest_status": statuses[-1] if statuses else "",
        "last_date": str(records[-1].date) if records else "",
        "risk_score": risk_score,
        "cluster_label": -1,
        "cluster_name": "数据不足",
    }


def build_cluster_name_map(cluster_count):
    if cluster_count <= 1:
        return ["稳定群体"]
    if cluster_count == 2:
        return ["高风险群体", "稳定群体"]
    return ["高风险群体", "关注群体", "稳定群体"]


def apply_cluster_for_metrics(metric_rows):
    valid_rows = [item for item in metric_rows if item.get("total_records", 0) > 0]
    if len(valid_rows) < 2 or np is None or KMeans is None:
        for row in metric_rows:
            score = row.get("risk_score", 0)
            if score >= 70:
                row["cluster_name"] = "高风险群体"
            elif score >= 45:
                row["cluster_name"] = "关注群体"
            else:
                row["cluster_name"] = "稳定群体"
        return build_cluster_summary(metric_rows)

    matrix = np.array(
        [
            [
                row["absent_rate"],
                row["late_rate"],
                row["leave_rate"],
                row["recent_risk_rate"],
                min(row["current_absent_streak"], 5) / 5,
                min(row["current_issue_streak"], 5) / 5,
            ]
            for row in valid_rows
        ],
        dtype=float,
    )

    n_clusters = min(3, len(valid_rows))
    try:
        model = KMeans(n_clusters=n_clusters, n_init=10, random_state=42)
        labels = model.fit_predict(matrix)
        centers = model.cluster_centers_
    except Exception as exc:
        logger.error("attendance cluster failed: %s", exc)
        for row in metric_rows:
            score = row.get("risk_score", 0)
            if score >= 70:
                row["cluster_name"] = "高风险群体"
            elif score >= 45:
                row["cluster_name"] = "关注群体"
            else:
                row["cluster_name"] = "稳定群体"
        return build_cluster_summary(metric_rows)

    risk_values = []
    for idx, center in enumerate(centers):
        risk_value = (
            float(center[0]) * 0.55
            + float(center[1]) * 0.22
            + float(center[3]) * 0.18
            + float(center[4]) * 0.05
            + float(center[5]) * 0.05
        )
        risk_values.append((idx, risk_value))
    sorted_by_risk = sorted(risk_values, key=lambda x: x[1], reverse=True)

    rank_map = {label: rank for rank, (label, _) in enumerate(sorted_by_risk)}
    name_list = build_cluster_name_map(n_clusters)

    for row, label in zip(valid_rows, labels):
        label_int = int(label)
        rank = rank_map.get(label_int, len(name_list) - 1)
        name_index = rank if rank < len(name_list) else len(name_list) - 1
        row["cluster_label"] = label_int
        row["cluster_name"] = name_list[name_index]

    for row in metric_rows:
        if row.get("total_records", 0) <= 0:
            row["cluster_label"] = -1
            row["cluster_name"] = "数据不足"

    return build_cluster_summary(metric_rows)


def build_cluster_summary(metric_rows):
    group_map = defaultdict(list)
    for row in metric_rows:
        group_map[row.get("cluster_name") or "未分组"].append(row)

    cluster_summary = []
    order = ["高风险群体", "关注群体", "稳定群体", "数据不足", "未分组"]
    for group_name in order:
        rows = group_map.get(group_name, [])
        if not rows:
            continue
        cluster_summary.append({
            "cluster_name": group_name,
            "student_count": len(rows),
            "avg_risk_score": round(sum(item.get("risk_score", 0) for item in rows) / len(rows), 1),
            "avg_absent_rate": round(sum(item.get("absent_rate", 0) for item in rows) / len(rows) * 100, 1),
            "avg_late_rate": round(sum(item.get("late_rate", 0) for item in rows) / len(rows) * 100, 1),
        })
    return cluster_summary


def build_student_anomaly_patterns(metric_rows):
    patterns = []
    dedup_keys = set()

    def push_pattern(key, level, row, message, suggestion):
        if key in dedup_keys:
            return
        dedup_keys.add(key)
        patterns.append({
            "type": key.split(":")[0],
            "level": level,
            "risk_score": row.get("risk_score", 0),
            "studentId": row.get("studentId"),
            "studentName": row.get("studentName"),
            "username": row.get("username"),
            "message": message,
            "suggestion": suggestion,
            "last_date": row.get("last_date", ""),
        })

    for row in metric_rows:
        sid = row.get("studentId", "")
        total = row.get("total_records", 0)
        if total <= 0:
            continue

        if row.get("current_absent_streak", 0) >= 3:
            streak = row["current_absent_streak"]
            push_pattern(
                key=f"absent_streak:{sid}:{streak}",
                level="high",
                row=row,
                message=f"学生{row['studentName']}连续{streak}次旷课，建议立即联系并核实原因。",
                suggestion="建议联系学生并同步辅导员，安排补学与跟踪。",
            )

        if row.get("late_count", 0) >= 3 and row.get("late_rate", 0) >= 0.3:
            push_pattern(
                key=f"late_habit:{sid}",
                level="medium",
                row=row,
                message=f"学生{row['studentName']}存在长期迟到（迟到率{row['late_rate'] * 100:.1f}%）。",
                suggestion="建议课前提醒并跟进到课时间管理。",
            )

        if row.get("absent_rate", 0) >= 0.35 and total >= 4:
            push_pattern(
                key=f"high_absent_rate:{sid}",
                level="high",
                row=row,
                message=f"学生{row['studentName']}旷课率偏高（{row['absent_rate'] * 100:.1f}%）。",
                suggestion="建议制定阶段性到课目标并每周复盘。",
            )

        if row.get("recent_risk_rate", 0) >= 0.6 and row.get("trend_delta", 0) >= 0.2:
            push_pattern(
                key=f"deteriorating:{sid}",
                level="medium",
                row=row,
                message=f"学生{row['studentName']}近期考勤波动明显，风险有上升趋势。",
                suggestion="建议提前进行一次学习状态沟通。",
            )

    level_order = {"high": 0, "medium": 1, "low": 2}
    patterns.sort(key=lambda x: (level_order.get(x["level"], 9), -x.get("risk_score", 0)))
    return patterns[:ANALYSIS_WARNING_LIMIT]


def build_collective_absence_patterns(attendance_qs, total_students):
    total_students = int(total_students or 0)
    if total_students <= 0:
        return []

    date_rows = list(
        attendance_qs.values("date").annotate(
            absent_count=Count("id", filter=Q(status="4")),
            late_count=Count("id", filter=Q(status="2")),
            risk_count=Count("id", filter=Q(status__in=["2", "3", "4"])),
            recorded_count=Count("id"),
        ).order_by("-date")
    )
    if not date_rows:
        return []

    absent_ratios = [ratio(item.get("absent_count", 0), total_students) for item in date_rows]
    avg_absent = sum(absent_ratios) / len(absent_ratios) if absent_ratios else 0
    variance = (
        sum((r - avg_absent) * (r - avg_absent) for r in absent_ratios) / len(absent_ratios)
        if absent_ratios else 0
    )
    std_absent = variance ** 0.5
    threshold = max(0.25, avg_absent + std_absent * 1.1)

    patterns = []
    for item in date_rows:
        absent_count = int(item.get("absent_count") or 0)
        late_count = int(item.get("late_count") or 0)
        risk_count = int(item.get("risk_count") or 0)
        absent_ratio = ratio(absent_count, total_students)
        risk_ratio = ratio(risk_count, total_students)

        if absent_ratio >= threshold and absent_count >= max(2, int(total_students * 0.15)):
            date_text = str(item.get("date") or "")
            patterns.append({
                "type": "date_absence_peak",
                "level": "high" if absent_ratio >= 0.4 else "medium",
                "date": date_text,
                "absent_count": absent_count,
                "late_count": late_count,
                "absent_ratio": round(absent_ratio * 100, 1),
                "message": f"{date_text} 出现集体缺勤，旷课率达到 {absent_ratio * 100:.1f}%。",
                "suggestion": "建议复盘该节课时间安排与课堂节奏，提前发布到课提醒。",
            })
        elif risk_ratio >= 0.55 and risk_count >= max(3, int(total_students * 0.2)):
            date_text = str(item.get("date") or "")
            patterns.append({
                "type": "date_risk_peak",
                "level": "medium",
                "date": date_text,
                "absent_count": absent_count,
                "late_count": late_count,
                "absent_ratio": round(absent_ratio * 100, 1),
                "message": f"{date_text} 考勤异常集中（异常率 {risk_ratio * 100:.1f}%）。",
                "suggestion": "建议在该时间段前设置系统提醒并做好课堂签到引导。",
            })

    patterns.sort(
        key=lambda x: (0 if x.get("level") == "high" else 1, -float(x.get("absent_ratio", 0)))
    )
    return patterns[:6]


def build_teacher_warning_messages(student_patterns, collective_patterns):
    warnings = []
    for item in student_patterns:
        warnings.append({
            "level": item.get("level", "medium"),
            "message": item.get("message", ""),
            "suggestion": item.get("suggestion", ""),
            "target": "student",
            "studentId": item.get("studentId"),
            "studentName": item.get("studentName"),
            "risk_score": item.get("risk_score", 0),
        })
    for item in collective_patterns:
        warnings.append({
            "level": item.get("level", "medium"),
            "message": item.get("message", ""),
            "suggestion": item.get("suggestion", ""),
            "target": "class",
            "date": item.get("date", ""),
            "risk_score": item.get("absent_ratio", 0),
        })

    level_order = {"high": 0, "medium": 1, "low": 2}
    warnings.sort(key=lambda x: (level_order.get(x.get("level"), 9), -float(x.get("risk_score", 0))))
    return warnings[:ANALYSIS_WARNING_LIMIT]


def build_task_risk_forecast(task_qs, lookback_start=None, filter_date=None, filter_week=None):
    forecast_rows = []
    tasks = list(task_qs.select_related("course"))

    for task in tasks:
        total_students = StudentCourse.objects.filter(task=task).values("student_id").distinct().count()
        if total_students <= 0:
            continue

        qs = Attendance.objects.filter(task=task)
        if filter_date is not None:
            qs = qs.filter(date=filter_date)
        if filter_week is not None:
            qs = qs.filter(week=filter_week)
        if filter_date is None and filter_week is None and lookback_start:
            qs = qs.filter(date__gte=lookback_start)

        day_rows = list(
            qs.values("date").annotate(
                absent_count=Count("id", filter=Q(status="4")),
                late_count=Count("id", filter=Q(status="2")),
                leave_count=Count("id", filter=Q(status="5")),
            ).order_by("-date")
        )

        if not day_rows:
            forecast_rows.append({
                "task_id": task.id,
                "course_name": task.course.name,
                "semester": task.semester,
                "risk_score": 18.0,
                "risk_level": "low",
                "reason": "近期考勤数据不足",
                "suggestion": "建议先保持常规签到并积累数据。",
            })
            continue

        recent_rows = day_rows[:4]
        prev_rows = day_rows[4:8]

        def avg_ratio(rows, key):
            if not rows:
                return 0.0
            return sum(ratio(item.get(key, 0), total_students) for item in rows) / len(rows)

        recent_absent = avg_ratio(recent_rows, "absent_count")
        recent_late = avg_ratio(recent_rows, "late_count")
        recent_leave = avg_ratio(recent_rows, "leave_count")
        prev_absent = avg_ratio(prev_rows, "absent_count")
        prev_late = avg_ratio(prev_rows, "late_count")

        trend = max(0.0, recent_absent - prev_absent) * 0.8 + max(0.0, recent_late - prev_late) * 0.4

        day_absent_ratios = [ratio(item.get("absent_count", 0), total_students) for item in day_rows[:8]]
        avg_absent = sum(day_absent_ratios) / len(day_absent_ratios) if day_absent_ratios else 0.0
        variance = (
            sum((item - avg_absent) * (item - avg_absent) for item in day_absent_ratios) / len(day_absent_ratios)
            if day_absent_ratios else 0.0
        )
        volatility = variance ** 0.5

        score = (
            recent_absent * 0.60
            + recent_late * 0.25
            + recent_leave * 0.10
            + trend * 0.25
            + volatility * 0.10
        ) * 100
        risk_score = round(min(100.0, score), 1)

        if risk_score >= 65:
            risk_level = "high"
            suggestion = "建议提前发布考勤提醒并针对高风险学生进行点对点跟进。"
        elif risk_score >= 40:
            risk_level = "medium"
            suggestion = "建议加强课前签到提醒，关注近两周考勤变化。"
        else:
            risk_level = "low"
            suggestion = "风险总体可控，保持当前考勤管理节奏即可。"

        reason_parts = []
        if recent_absent >= 0.2:
            reason_parts.append(f"近期旷课率 {recent_absent * 100:.1f}% 偏高")
        if recent_late >= 0.2:
            reason_parts.append(f"近期迟到率 {recent_late * 100:.1f}% 偏高")
        if trend >= 0.08:
            reason_parts.append("缺勤与迟到风险有上升趋势")
        if volatility >= 0.12:
            reason_parts.append("考勤波动较大")
        if not reason_parts:
            reason_parts.append("近期考勤整体稳定")

        forecast_rows.append({
            "task_id": task.id,
            "course_name": task.course.name,
            "semester": task.semester,
            "risk_score": risk_score,
            "risk_level": risk_level,
            "reason": "；".join(reason_parts),
            "suggestion": suggestion,
        })

    forecast_rows.sort(key=lambda x: -float(x.get("risk_score", 0)))
    return forecast_rows[:6]


def build_student_prewarnings_for_task(task, metric_rows):
    warnings = []
    for row in metric_rows:
        total = int(row.get("total_records") or 0)
        if total <= 0:
            continue

        level = ""
        message = ""
        suggestion = ""

        if row.get("current_absent_streak", 0) >= 2:
            level = "high" if row.get("current_absent_streak", 0) >= 3 else "medium"
            streak = row.get("current_absent_streak", 0)
            message = f"你在《{task.course.name}》已连续 {streak} 次旷课，请尽快调整。"
            suggestion = "建议立即与老师沟通缺勤原因并补齐学习内容。"
        elif row.get("late_count", 0) >= 3 and row.get("late_rate", 0) >= 0.3:
            level = "medium"
            message = f"你在《{task.course.name}》迟到率为 {row['late_rate'] * 100:.1f}%，存在考勤风险。"
            suggestion = "建议提前到课并预留通勤时间，避免连续迟到。"
        elif row.get("recent_risk_rate", 0) >= 0.5 and row.get("trend_delta", 0) >= 0.15:
            level = "medium"
            message = f"你在《{task.course.name}》最近考勤波动较大，系统已提前预警。"
            suggestion = "建议本周保持全勤，尽快恢复稳定状态。"
        elif row.get("risk_score", 0) >= 35:
            level = "low"
            message = f"你在《{task.course.name}》有轻微考勤风险，请注意按时到课。"
            suggestion = "建议关注上课时间，避免风险升级。"

        if not message:
            continue

        warnings.append({
            "task_id": task.id,
            "course_name": task.course.name,
            "semester": task.semester,
            "level": level or "low",
            "risk_score": row.get("risk_score", 0),
            "message": message,
            "suggestion": suggestion,
            "last_date": row.get("last_date", ""),
            "student_first": True,
        })

    level_order = {"high": 0, "medium": 1, "low": 2}
    warnings.sort(key=lambda x: (level_order.get(x.get("level"), 9), -float(x.get("risk_score", 0))))
    return warnings[:5]


class TeacherSignTaskView(APIView):

    @permAuth("teaching:teacher:attendance:start")
    def post(self, request: Request, *args, **kwargs):
        user_info = request.headers.user_info
        user_id = user_info.get("user", {}).get("userId", "")

        task_id = request.data.get("taskId")
        week = request.data.get("week")
        if not task_id or week is None:
            return JsonResponse(ResultJson(ret=(500, "\u53c2\u6570\u4e0d\u5b8c\u6574", None)).result)

        try:
            week_int = int(week)
        except Exception:
            return JsonResponse(ResultJson(ret=(500, "\u5468\u6b21\u683c\u5f0f\u9519\u8bef", None)).result)

        task = TeachingTask.objects.filter(id=task_id, teacher__userId=user_id).first()
        if not task:
            return JsonResponse(ResultJson(ret=(500, "\u4efb\u52a1\u4e0d\u5b58\u5728\u6216\u65e0\u6743\u64cd\u4f5c", None)).result)

        sign_mode = normalize_sign_mode(request.data.get("signMode"), default=SIGN_MODE_CODE)
        state = {"mode": sign_mode, "week": week_int}
        if sign_mode == SIGN_MODE_CODE:
            state["code"] = str(random.randint(1000, 9999))
        elif sign_mode == SIGN_MODE_GESTURE:
            gesture = normalize_gesture_value(request.data.get("gesture"))
            if len(gesture) < 4:
                return JsonResponse(ResultJson(ret=(500, "请先绘制手势答案", None)).result)
            state["gesture"] = gesture

        save_sign_state(task_id, state, timeout=SIGN_CODE_EXPIRE_SECONDS)
        payload = build_teacher_sign_state_payload(task_id, state)
        payload["timeout"] = SIGN_CODE_EXPIRE_SECONDS
        return JsonResponse(ResultJson(ResultCode.SUCCESS, data=payload).result)

    @permAuth("teaching:teacher:attendance:start")
    def get(self, request: Request, *args, **kwargs):
        user_info = request.headers.user_info
        user_id = user_info.get("user", {}).get("userId", "")

        task_id = request.GET.get("taskId")
        if not task_id:
            return JsonResponse(ResultJson(ret=(500, "\u7f3a\u5c11taskId", None)).result)

        task = TeachingTask.objects.filter(id=task_id, teacher__userId=user_id).first()
        if not task:
            return JsonResponse(ResultJson(ret=(500, "\u4efb\u52a1\u4e0d\u5b58\u5728\u6216\u65e0\u6743\u64cd\u4f5c", None)).result)

        state = load_sign_state(task_id)
        if not state:
            return JsonResponse(ResultJson(ResultCode.SUCCESS, data=None).result)

        return JsonResponse(ResultJson(ResultCode.SUCCESS, data=build_teacher_sign_state_payload(task_id, state)).result)


class TeacherAttendanceListView(APIView):

    @permAuth("teaching:teacher:attendance:list")
    def get(self, request: Request, *args, **kwargs):
        user_info = request.headers.user_info
        user_id = user_info.get("user", {}).get("userId", "")

        task_id = request.GET.get("taskId")
        week = request.GET.get("week")
        att_date = request.GET.get("date")
        if not task_id:
            return JsonResponse(ResultJson(ret=(500, "\u7f3a\u5c11taskId", None)).result)

        task = TeachingTask.objects.filter(id=task_id, teacher__userId=user_id).first()
        if not task:
            return JsonResponse(ResultJson(ret=(500, "\u4efb\u52a1\u4e0d\u5b58\u5728\u6216\u65e0\u6743\u64cd\u4f5c", None)).result)

        students = StudentCourse.objects.filter(task=task).select_related("student")
        attendance_qs = Attendance.objects.filter(task=task)
        try:
            date_obj, week_int = parse_attendance_filters(att_date, week)
        except ValueError as exc:
            return JsonResponse(ResultJson(ret=(500, str(exc), None)).result)

        if date_obj is not None:
            attendance_qs = attendance_qs.filter(date=date_obj)
        if week_int is not None:
            attendance_qs = attendance_qs.filter(week=week_int)

        attendance_map = {item.student_id: item for item in attendance_qs}

        result = []
        for sc in students:
            stu = sc.student
            att = attendance_map.get(stu.id)
            result.append({
                "studentId": stu.userId,
                "studentName": stu.nickName,
                "username": stu.username,
                "status": att.status if att else "",
                "sign_time": att.sign_time.strftime("%Y-%m-%d %H:%M:%S") if att and att.sign_time else "",
                "week": att.week if att else (int(week) if week not in (None, "") else ""),
            })

        return JsonResponse(ResultJson(ResultCode.SUCCESS, data={"data": result, "total": len(result)}).result)

    @permAuth("teaching:teacher:attendance:edit")
    def put(self, request: Request, *args, **kwargs):
        user_info = request.headers.user_info
        user_id = user_info.get("user", {}).get("userId", "")

        student_id = request.data.get("studentId")
        task_id = request.data.get("taskId")
        week = request.data.get("week")
        status = request.data.get("status")

        if not all([student_id, task_id, week, status]):
            return JsonResponse(ResultJson(ret=(500, "\u53c2\u6570\u4e0d\u5b8c\u6574", None)).result)

        try:
            week_int = int(week)
        except Exception:
            return JsonResponse(ResultJson(ret=(500, "\u5468\u6b21\u683c\u5f0f\u9519\u8bef", None)).result)

        status_val = normalize_status(status, default="")
        if not status_val:
            return JsonResponse(ResultJson(ret=(500, "\u8003\u52e4\u72b6\u6001\u4e0d\u5408\u6cd5", None)).result)

        task = TeachingTask.objects.filter(id=task_id, teacher__userId=user_id).first()
        if not task:
            return JsonResponse(ResultJson(ret=(500, "\u4efb\u52a1\u4e0d\u5b58\u5728\u6216\u65e0\u6743\u64cd\u4f5c", None)).result)

        student = SystemUser.objects.filter(userId=student_id).first()
        if not student:
            return JsonResponse(ResultJson(ret=(500, "\u5b66\u751f\u4e0d\u5b58\u5728", None)).result)

        Attendance.objects.update_or_create(
            task=task,
            student=student,
            week=week_int,
            defaults={"status": status_val, "date": date.today()},
        )
        return JsonResponse(ResultJson(ResultCode.SUCCESS).result)


class StudentSignView(APIView):

    @permAuth("teaching:student:attendance:sign")
    def post(self, request: Request, *args, **kwargs):
        user_info = request.headers.user_info
        user_id = user_info.get("user", {}).get("userId", "")

        task_id = request.data.get("taskId")
        if not task_id:
            return JsonResponse(ResultJson(ret=(500, "\u53c2\u6570\u4e0d\u5b8c\u6574", None)).result)

        student = SystemUser.objects.filter(userId=user_id).first()
        if not student:
            return JsonResponse(ResultJson(ret=(500, "\u5b66\u751f\u4fe1\u606f\u4e0d\u5b58\u5728", None)).result)

        if not StudentCourse.objects.filter(task_id=task_id, student=student).exists():
            return JsonResponse(ResultJson(ret=(500, "\u60a8\u672a\u9009\u4fee\u8be5\u8bfe\u7a0b", None)).result)

        sign_state = load_sign_state(task_id)
        if not sign_state:
            return JsonResponse(ResultJson(ret=(500, "\u7b7e\u5230\u5df2\u8fc7\u671f\u6216\u672a\u5f00\u542f", None)).result)

        sign_mode = sign_state.get("mode")
        if sign_mode == SIGN_MODE_CODE:
            code = str(request.data.get("code") or "").strip()
            if not code:
                return JsonResponse(ResultJson(ret=(500, "\u8bf7\u8f93\u5165\u7b7e\u5230\u7801", None)).result)
            if code != str(sign_state.get("code") or ""):
                return JsonResponse(ResultJson(ret=(500, "\u7b7e\u5230\u7801\u9519\u8bef", None)).result)
        elif sign_mode == SIGN_MODE_GESTURE:
            gesture = normalize_gesture_value(request.data.get("gesture"))
            if len(gesture) < 4:
                return JsonResponse(ResultJson(ret=(500, "\u8bf7\u7ed8\u5236\u624b\u52bf\u8f68\u8ff9", None)).result)
            if gesture != str(sign_state.get("gesture") or ""):
                return JsonResponse(ResultJson(ret=(500, "\u624b\u52bf\u9a8c\u8bc1\u5931\u8d25", None)).result)
        else:
            return JsonResponse(ResultJson(ret=(500, "\u5f53\u524d\u4e3a\u4e8c\u7ef4\u7801\u7b7e\u5230\uff0c\u8bf7\u626b\u7801\u5b8c\u6210", None)).result)

        task = TeachingTask.objects.filter(id=task_id).first()
        today = date.today()
        if Attendance.objects.filter(task=task, student=student, date=today).exists():
            return JsonResponse(ResultJson(ret=(500, "\u8bf7\u52ff\u91cd\u590d\u7b7e\u5230", None)).result)

        Attendance.objects.create(
            task=task,
            student=student,
            status="1",
            date=today,
            week=int(sign_state.get("week") or 1),
            sign_time=datetime.now(),
        )
        return JsonResponse(ResultJson(ResultCode.SUCCESS).result)


class StudentSignStateView(APIView):

    @permAuth("teaching:student:attendance:sign")
    def get(self, request: Request, *args, **kwargs):
        user_info = request.headers.user_info
        user_id = user_info.get("user", {}).get("userId", "")

        task_id = request.GET.get("taskId")
        if not task_id:
            return JsonResponse(ResultJson(ret=(500, "\u7f3a\u5c11taskId", None)).result)

        student = SystemUser.objects.filter(userId=user_id).first()
        if not student:
            return JsonResponse(ResultJson(ret=(500, "\u5b66\u751f\u4fe1\u606f\u4e0d\u5b58\u5728", None)).result)

        if not StudentCourse.objects.filter(task_id=task_id, student=student).exists():
            return JsonResponse(ResultJson(ret=(500, "\u60a8\u672a\u9009\u4fee\u8be5\u8bfe\u7a0b", None)).result)

        sign_state = load_sign_state(task_id)
        if not sign_state:
            return JsonResponse(ResultJson(ResultCode.SUCCESS, data=None).result)

        return JsonResponse(ResultJson(ResultCode.SUCCESS, data=build_student_sign_state_payload(task_id, sign_state)).result)


class AttendanceImportView(APIView):

    @permAuth("teaching:teacher:attendance:edit")
    def post(self, request: Request, *args, **kwargs):
        user_info = request.headers.user_info
        user_id = user_info.get("user", {}).get("userId", "")

        file = request.FILES.get("file")
        task_id = request.data.get("taskId")
        att_date = request.data.get("date")
        week = request.data.get("week")

        if not all([file, task_id, att_date, week]):
            return JsonResponse(ResultJson(ret=(500, "\u53c2\u6570\u4e0d\u5b8c\u6574", None)).result)

        try:
            week_int = int(week)
            att_date_obj = datetime.strptime(str(att_date), "%Y-%m-%d").date()
        except Exception:
            return JsonResponse(ResultJson(ret=(500, "\u65e5\u671f\u6216\u5468\u6b21\u683c\u5f0f\u9519\u8bef", None)).result)

        task = TeachingTask.objects.filter(id=task_id, teacher__userId=user_id).first()
        if not task:
            return JsonResponse(ResultJson(ret=(500, "\u4efb\u52a1\u4e0d\u5b58\u5728\u6216\u65e0\u6743\u64cd\u4f5c", None)).result)

        try:
            from openpyxl import load_workbook
        except Exception:
            return JsonResponse(ResultJson(ret=(500, "\u670d\u52a1\u7aef\u7f3a\u5c11openpyxl\u4f9d\u8d56", None)).result)

        workbook = None
        try:
            workbook = load_workbook(filename=file, read_only=True, data_only=True)
            sheet = workbook.active
        except Exception:
            return JsonResponse(ResultJson(ret=(500, "Excel\u89e3\u6790\u5931\u8d25", None)).result)
        try:
            rows = sheet.iter_rows(values_only=True)
            header_row = next(rows, None)
            if not header_row:
                return JsonResponse(ResultJson(ret=(500, "Excel\u4e3a\u7a7a", None)).result)

            def norm_header(value):
                return str(value or "").strip().lower().replace(" ", "").replace("_", "")

            headers = [str(h or "").strip() for h in header_row]
            header_map = {norm_header(h): i for i, h in enumerate(headers) if norm_header(h)}

            student_col_idx = None
            for key in ("\u5b66\u53f7", "\u5b66\u751f\u5b66\u53f7", "username", "student_no", "studentno"):
                idx = header_map.get(norm_header(key))
                if idx is not None:
                    student_col_idx = idx
                    break
            if student_col_idx is None:
                return JsonResponse(ResultJson(ret=(500, "Excel\u7f3a\u5c11\"\u5b66\u53f7\"\u5217", None)).result)

            status_col_idx = None
            for key in ("\u72b6\u6001", "\u8003\u52e4\u72b6\u6001", "\u51fa\u52e4\u72b6\u6001", "status"):
                idx = header_map.get(norm_header(key))
                if idx is not None:
                    status_col_idx = idx
                    break

            student_map = {}
            for sc in StudentCourse.objects.filter(task=task).select_related("student"):
                student_map[sc.student.username] = sc.student

            success = 0
            fail_rows = []
            for row_no, row in enumerate(rows, start=2):
                sno_cell = row[student_col_idx] if student_col_idx < len(row) else ""
                sno = str(sno_cell or "").strip()
                if not sno:
                    fail_rows.append(f"\u7b2c{row_no}\u884c: \u5b66\u53f7\u4e3a\u7a7a")
                    continue

                raw_status = "\u51fa\u52e4"
                if status_col_idx is not None and status_col_idx < len(row):
                    raw_status = str(row[status_col_idx] or "\u51fa\u52e4").strip()
                status_val = normalize_status(raw_status, default="1")

                student = student_map.get(sno)
                if not student:
                    fail_rows.append(f"\u7b2c{row_no}\u884c: \u5b66\u53f7{sno}\u4e0d\u5728\u8be5\u73ed\u7ea7")
                    continue

                Attendance.objects.update_or_create(
                    task=task,
                    student=student,
                    date=att_date_obj,
                    defaults={"status": status_val, "week": week_int},
                )
                success += 1

            return JsonResponse(ResultJson(ResultCode.SUCCESS, data={
                "success": success,
                "fail": len(fail_rows),
                "failDetail": fail_rows,
            }).result)
        finally:
            if workbook is not None:
                workbook.close()


class AttendanceTemplateView(APIView):

    def _build_response(self):
        try:
            from openpyxl import Workbook
        except Exception:
            return JsonResponse(ResultJson(ret=(500, "\u670d\u52a1\u7aef\u7f3a\u5c11openpyxl\u4f9d\u8d56", None)).result)

        wb = Workbook()
        ws = wb.active
        ws.title = "attendance_template"
        ws.append(["\u5b66\u53f7", "\u59d3\u540d", "\u72b6\u6001"])
        ws.append(["20230001", "\u5f20\u4e09", "\u51fa\u52e4"])
        ws.append(["20230002", "\u674e\u56db", "\u8fdf\u5230"])
        ws.append(["20230003", "\u738b\u4e94", "\u65e9\u9000"])
        ws.append(["20230004", "\u8d75\u516d", "\u65f7\u8bfe"])
        ws.append(["20230005", "\u94b1\u4e03", "\u8bf7\u5047"])

        buf = io.BytesIO()
        wb.save(buf)
        wb.close()
        buf.seek(0)

        response = HttpResponse(
            buf.getvalue(),
            content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        )
        response["Content-Disposition"] = "attachment; filename=attendance_template.xlsx"
        return response

    @permAuth("teaching:teacher:attendance:edit")
    def get(self, request: Request, *args, **kwargs):
        return self._build_response()

    @permAuth("teaching:teacher:attendance:edit")
    def post(self, request: Request, *args, **kwargs):
        return self._build_response()


class AttendanceStatsView(APIView):

    @permAuth("teaching:teacher:attendance:list")
    def get(self, request: Request, *args, **kwargs):
        user_info = request.headers.user_info
        user_id = user_info.get("user", {}).get("userId", "")

        task_id = request.GET.get("taskId")
        week = request.GET.get("week")
        att_date = request.GET.get("date")
        if not task_id:
            return JsonResponse(ResultJson(ret=(500, "\u7f3a\u5c11taskId", None)).result)

        task = TeachingTask.objects.filter(id=task_id, teacher__userId=user_id).first()
        if not task:
            return JsonResponse(ResultJson(ret=(500, "\u4efb\u52a1\u4e0d\u5b58\u5728\u6216\u65e0\u6743\u64cd\u4f5c", None)).result)

        try:
            date_obj, week_int = parse_attendance_filters(att_date, week)
        except ValueError as exc:
            return JsonResponse(ResultJson(ret=(500, str(exc), None)).result)

        total_students = StudentCourse.objects.filter(task=task).values("student_id").distinct().count()
        attendance_qs = Attendance.objects.filter(task=task)
        if date_obj is not None:
            attendance_qs = attendance_qs.filter(date=date_obj)
        if week_int is not None:
            attendance_qs = attendance_qs.filter(week=week_int)

        payload = build_attendance_stat_payload(attendance_qs, total_students)
        payload.update({
            "task_id": task_id,
            "week": week_int if week_int is not None else "",
            "date": str(date_obj) if date_obj is not None else "",
        })
        return JsonResponse(ResultJson(ResultCode.SUCCESS, data=payload).result)


class AttendanceAnomalyAnalysisView(APIView):

    @permAuth("teaching:teacher:attendance:list")
    def get(self, request: Request, *args, **kwargs):
        user_info = request.headers.user_info
        user_id = user_info.get("user", {}).get("userId", "")

        task_id = request.GET.get("taskId")
        if not task_id:
            return JsonResponse(ResultJson(ret=(500, "缺少taskId", None)).result)

        try:
            lookback_days = parse_lookback_days(
                request.GET.get("lookbackDays"),
                ANALYSIS_DEFAULT_LOOKBACK_DAYS,
            )
        except ValueError as exc:
            return JsonResponse(ResultJson(ret=(500, str(exc), None)).result)

        att_date = request.GET.get("date")
        week = request.GET.get("week")
        try:
            date_obj, week_int = parse_attendance_filters(att_date, week)
        except ValueError as exc:
            return JsonResponse(ResultJson(ret=(500, str(exc), None)).result)

        task = TeachingTask.objects.filter(
            id=task_id,
            teacher__userId=user_id,
        ).select_related("course").first()
        if not task:
            return JsonResponse(ResultJson(ret=(500, "任务不存在或无权操作", None)).result)

        enrollments = list(StudentCourse.objects.filter(task=task).select_related("student"))
        total_students = len(enrollments)

        lookback_start = date.today() - timedelta(days=max(1, lookback_days) - 1)
        attendance_qs = Attendance.objects.filter(task=task).select_related("student")
        if date_obj is not None:
            attendance_qs = attendance_qs.filter(date=date_obj)
        if week_int is not None:
            attendance_qs = attendance_qs.filter(week=week_int)
        if date_obj is None and week_int is None:
            attendance_qs = attendance_qs.filter(date__gte=lookback_start)

        record_map = defaultdict(list)
        for record in attendance_qs.order_by("student_id", "date", "week", "id"):
            record_map[record.student_id].append(record)

        metric_rows = []
        for enrollment in enrollments:
            metric_rows.append(build_student_metric_item(enrollment.student, record_map.get(enrollment.student_id, [])))

        cluster_summary = apply_cluster_for_metrics(metric_rows)
        student_patterns = build_student_anomaly_patterns(metric_rows)
        collective_patterns = build_collective_absence_patterns(attendance_qs, total_students)
        warnings = build_teacher_warning_messages(student_patterns, collective_patterns)

        high_risk_students = []
        for row in metric_rows:
            if row.get("cluster_name") == "高风险群体" or row.get("risk_score", 0) >= 70:
                high_risk_students.append({
                    "studentId": row.get("studentId"),
                    "studentName": row.get("studentName"),
                    "username": row.get("username"),
                    "risk_score": row.get("risk_score", 0),
                    "absent_rate": round(row.get("absent_rate", 0) * 100, 1),
                    "late_rate": round(row.get("late_rate", 0) * 100, 1),
                    "current_absent_streak": row.get("current_absent_streak", 0),
                    "cluster_name": row.get("cluster_name", ""),
                })
        high_risk_students.sort(key=lambda x: -float(x.get("risk_score", 0)))

        teacher_tasks = TeachingTask.objects.filter(teacher__userId=user_id)
        risk_forecast = build_task_risk_forecast(
            teacher_tasks,
            lookback_start=lookback_start,
            filter_date=date_obj,
            filter_week=week_int,
        )

        payload = {
            "task_id": task.id,
            "course_name": task.course.name,
            "semester": task.semester,
            "lookback_days": lookback_days,
            "week": week_int if week_int is not None else "",
            "date": str(date_obj) if date_obj is not None else "",
            "generated_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "overview": {
                "total_students": total_students,
                "attendance_records": attendance_qs.count(),
                "analyzed_students": len([row for row in metric_rows if row.get("total_records", 0) > 0]),
                "high_risk_students": len(high_risk_students),
                "warning_count": len(warnings),
            },
            "cluster_summary": cluster_summary,
            "student_patterns": student_patterns,
            "collective_patterns": collective_patterns,
            "warnings": warnings,
            "high_risk_students": high_risk_students[:8],
            "risk_forecast": risk_forecast,
            "student_first_strategy": {
                "enabled": True,
                "description": "系统会优先向学生端推送考勤风险预警，教师端用于后续干预。",
            },
        }
        return JsonResponse(ResultJson(ResultCode.SUCCESS, data=payload).result)


class StudentAttendanceWarningView(APIView):

    @permAuth("teaching:student:attendance:log")
    def get(self, request: Request, *args, **kwargs):
        user_info = request.headers.user_info
        user_id = user_info.get("user", {}).get("userId", "")

        try:
            lookback_days = parse_lookback_days(
                request.GET.get("lookbackDays"),
                STUDENT_WARNING_DEFAULT_DAYS,
            )
        except ValueError as exc:
            return JsonResponse(ResultJson(ret=(500, str(exc), None)).result)

        student = SystemUser.objects.filter(userId=user_id).first()
        if not student:
            return JsonResponse(ResultJson(ret=(500, "学生信息不存在", None)).result)

        task_id = request.GET.get("taskId")
        enrollment_qs = StudentCourse.objects.filter(student=student).select_related("task", "task__course")
        if task_id:
            enrollment_qs = enrollment_qs.filter(task_id=task_id)
            if not enrollment_qs.exists():
                return JsonResponse(ResultJson(ret=(500, "您未选修该课程", None)).result)

        enrollments = list(enrollment_qs)
        if not enrollments:
            payload = {
                "student_first": True,
                "generated_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                "lookback_days": lookback_days,
                "overall_level": "low",
                "summary": {"task_count": 0, "warning_count": 0, "high_count": 0},
                "warnings": [],
            }
            return JsonResponse(ResultJson(ResultCode.SUCCESS, data=payload).result)

        task_ids = [item.task_id for item in enrollments]
        lookback_start = date.today() - timedelta(days=max(1, lookback_days) - 1)

        attendance_qs = Attendance.objects.filter(
            student=student,
            task_id__in=task_ids,
            date__gte=lookback_start,
        ).order_by("task_id", "date", "week", "id")

        task_record_map = defaultdict(list)
        for record in attendance_qs:
            task_record_map[record.task_id].append(record)

        warnings = []
        for item in enrollments:
            metric_row = build_student_metric_item(student, task_record_map.get(item.task_id, []))
            task_warnings = build_student_prewarnings_for_task(item.task, [metric_row])
            warnings.extend(task_warnings)

        dedup_map = {}
        for warning in warnings:
            key = f"{warning.get('task_id')}|{warning.get('message')}"
            if key not in dedup_map or float(dedup_map[key].get("risk_score", 0)) < float(warning.get("risk_score", 0)):
                dedup_map[key] = warning
        warnings = list(dedup_map.values())

        level_order = {"high": 0, "medium": 1, "low": 2}
        warnings.sort(key=lambda x: (level_order.get(x.get("level"), 9), -float(x.get("risk_score", 0))))

        high_count = len([item for item in warnings if item.get("level") == "high"])
        medium_count = len([item for item in warnings if item.get("level") == "medium"])
        if high_count > 0:
            overall_level = "high"
        elif medium_count > 0:
            overall_level = "medium"
        else:
            overall_level = "low"

        payload = {
            "student_first": True,
            "generated_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "lookback_days": lookback_days,
            "overall_level": overall_level,
            "summary": {
                "task_count": len(enrollments),
                "warning_count": len(warnings),
                "high_count": high_count,
            },
            "warnings": warnings[:6],
            "message": "系统已先于教师提醒向你发送考勤风险预警，请及时调整。",
        }
        return JsonResponse(ResultJson(ResultCode.SUCCESS, data=payload).result)


class AttendanceExportView(APIView):

    def _build_response(self, request: Request):
        user_info = request.headers.user_info
        user_id = user_info.get("user", {}).get("userId", "")

        task_id = request.data.get("taskId") or request.GET.get("taskId")
        if not task_id:
            return JsonResponse(ResultJson(ret=(500, "\u7f3a\u5c11taskId", None)).result)

        task = TeachingTask.objects.filter(id=task_id, teacher__userId=user_id).first()
        if not task:
            return JsonResponse(ResultJson(ret=(500, "\u4efb\u52a1\u4e0d\u5b58\u5728\u6216\u65e0\u6743\u64cd\u4f5c", None)).result)

        try:
            from openpyxl import Workbook
        except Exception:
            return JsonResponse(ResultJson(ret=(500, "\u670d\u52a1\u7aef\u7f3a\u5c11openpyxl\u4f9d\u8d56", None)).result)

        students = StudentCourse.objects.filter(task=task).select_related("student")
        attendance_qs = Attendance.objects.filter(task=task)
        attendance_map = {}
        for att in attendance_qs:
            attendance_map.setdefault(att.student_id, []).append(att)

        rows = []
        for sc in students:
            stu = sc.student
            records = attendance_map.get(stu.id, [])
            total = len(records)
            c1 = sum(1 for r in records if r.status == "1")
            c2 = sum(1 for r in records if r.status == "2")
            c3 = sum(1 for r in records if r.status == "3")
            c4 = sum(1 for r in records if r.status == "4")
            c5 = sum(1 for r in records if r.status == "5")
            rate = f"{round(c1 / total * 100, 1)}%" if total else "0%"
            rows.append([stu.username, stu.nickName, c1, c2, c3, c4, c5, rate])

        wb = Workbook()
        ws = wb.active
        ws.title = "attendance_report"
        ws.append([
            "\u5b66\u53f7",
            "\u59d3\u540d",
            "\u51fa\u52e4",
            "\u8fdf\u5230",
            "\u65e9\u9000",
            "\u65f7\u8bfe",
            "\u8bf7\u5047",
            "\u51fa\u52e4\u7387",
        ])
        for row in rows:
            ws.append(row)

        buf = io.BytesIO()
        wb.save(buf)
        wb.close()
        buf.seek(0)

        response = HttpResponse(
            buf.getvalue(),
            content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        )
        response["Content-Disposition"] = "attachment; filename=attendance_report.xlsx"
        return response

    @permAuth("teaching:teacher:attendance:list")
    def get(self, request: Request, *args, **kwargs):
        return self._build_response(request)

    @permAuth("teaching:teacher:attendance:list")
    def post(self, request: Request, *args, **kwargs):
        return self._build_response(request)


class StudentAttendanceLogView(APIView):

    @permAuth("teaching:student:attendance:log")
    def get(self, request: Request, *args, **kwargs):
        user_info = request.headers.user_info
        user_id = user_info.get("user", {}).get("userId", "")

        qs = Attendance.objects.filter(student__userId=user_id).select_related("task", "task__course", "student")

        task_id = request.GET.get("taskId")
        if task_id:
            qs = qs.filter(task_id=task_id)

        paginator = StandardResultsSetPagination()
        data = paginator.paginate_queryset_count(qs, request, view=self, serializer=AttendanceSerializer)
        return JsonResponse(ResultJson(ResultCode.SUCCESS, data=data).result)

class AttendanceQRGenerateView(APIView):

    @permAuth("teaching:teacher:attendance:start")
    def post(self, request: Request, *args, **kwargs) -> JsonResponse:
        user_info = request.headers.user_info
        user_data = user_info.get("user", {})
        user_type = user_data.get("userType", "")
        if user_type != "01":
            return JsonResponse(ResultJson(ret=(403, "\u4ec5\u6559\u5e08\u53ef\u64cd\u4f5c", None)).result)

        task_id = request.data.get("taskId", "")
        if not task_id:
            return JsonResponse(ResultJson(ret=(500, "\u7f3a\u5c11taskId", None)).result)

        user_id = user_data.get("userId", "")
        task = TeachingTask.objects.filter(id=task_id, teacher__userId=user_id).first()
        if not task:
            return JsonResponse(ResultJson(ret=(500, "\u4efb\u52a1\u4e0d\u5b58\u5728\u6216\u65e0\u6743\u64cd\u4f5c", None)).result)

        sign_state = load_sign_state(task_id)
        if not sign_state:
            return JsonResponse(ResultJson(ret=(500, "\u8bf7\u5148\u53d1\u8d77\u7b7e\u5230", None)).result)

        if sign_state.get("mode") != SIGN_MODE_QR:
            return JsonResponse(ResultJson(ret=(500, "\u5f53\u524d\u7b7e\u5230\u65b9\u5f0f\u4e0d\u662f\u4e8c\u7ef4\u7801", None)).result)

        timeout = get_sign_ttl(task_id)

        token = uuid.uuid4().hex
        key = f"{QR_KEY_PREFIX}{token}"
        try:
            get_attendance_redis().set(key, f"{task_id}|{int(sign_state.get('week') or 1)}", ex=timeout)
        except Exception as exc:
            logger.error("Redis set failed: %s", exc)
            return JsonResponse(ResultJson(ret=(500, "Redis\u670d\u52a1\u5f02\u5e38", None)).result)

        return JsonResponse(ResultJson(ResultCode.SUCCESS, data={"token": token, "expire_seconds": timeout}).result)


class AttendanceQRScanView(APIView):

    @permAuth("teaching:student:attendance:sign")
    def post(self, request: Request, *args, **kwargs) -> JsonResponse:
        user_info = request.headers.user_info
        user_data = user_info.get("user", {})
        user_type = user_data.get("userType", "")
        if user_type != "02":
            return JsonResponse(ResultJson(ret=(403, "\u4ec5\u5b66\u751f\u53ef\u64cd\u4f5c", None)).result)

        token = request.data.get("token", "")
        if not token:
            return JsonResponse(ResultJson(ret=(500, "\u7f3a\u5c11token", None)).result)

        key = f"{QR_KEY_PREFIX}{token}"
        try:
            qr_value = get_attendance_redis().get(key)
        except Exception as exc:
            logger.error("Redis get failed: %s", exc)
            return JsonResponse(ResultJson(ret=(500, "Redis\u670d\u52a1\u5f02\u5e38", None)).result)

        if not qr_value:
            return JsonResponse(ResultJson(ret=(500, "\u4e8c\u7ef4\u7801\u5df2\u8fc7\u671f", None)).result)

        try:
            task_id, week = str(qr_value).split("|")
            week_int = int(week)
        except ValueError:
            return JsonResponse(ResultJson(ret=(500, "\u4e8c\u7ef4\u7801\u6570\u636e\u5f02\u5e38", None)).result)

        sign_state = load_sign_state(task_id)
        if not sign_state or sign_state.get("mode") != SIGN_MODE_QR or int(sign_state.get("week") or 0) != week_int:
            return JsonResponse(ResultJson(ret=(500, "\u4e8c\u7ef4\u7801\u5df2\u5931\u6548\uff0c\u8bf7\u91cd\u65b0\u626b\u7801", None)).result)

        user_id = user_data.get("userId", "")
        student = SystemUser.objects.filter(userId=user_id).first()
        if not student:
            return JsonResponse(ResultJson(ret=(500, "\u5b66\u751f\u4fe1\u606f\u4e0d\u5b58\u5728", None)).result)

        if not StudentCourse.objects.filter(task_id=task_id, student=student).exists():
            return JsonResponse(ResultJson(ret=(500, "\u60a8\u672a\u9009\u4fee\u8be5\u8bfe\u7a0b", None)).result)

        today = date.today()
        if Attendance.objects.filter(task_id=task_id, student=student, date=today).exists():
            return JsonResponse(ResultJson(ret=(500, "\u8bf7\u52ff\u91cd\u590d\u7b7e\u5230", None)).result)

        Attendance.objects.create(
            task_id=task_id,
            student=student,
            date=today,
            week=week_int,
            status="1",
            sign_time=datetime.now(),
        )

        latitude = request.data.get("latitude")
        longitude = request.data.get("longitude")
        if latitude and longitude:
            logger.info("QR sign location: student=%s lat=%s lng=%s", user_id, latitude, longitude)

        return JsonResponse(ResultJson(ResultCode.SUCCESS, data={"message": "\u7b7e\u5230\u6210\u529f"}).result)
