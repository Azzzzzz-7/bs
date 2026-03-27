import logging
from collections import defaultdict
from typing import Optional

import numpy as np
from django.db.models import Count, Q, Avg
from sklearn.cluster import KMeans
from sklearn.linear_model import LinearRegression

from teaching.models import (
    Attendance, HomeworkSubmission, Homework, StudentCourse,
    Score, StudentAnalysis, TeachingTask,
)

logger = logging.getLogger(__name__)

CLUSTER_NAMES = {0: "预警 (Risk)", 1: "正常 (Normal)", 2: "优秀 (Excellent)"}


class AcademicAnalyzer:

    def __init__(self, n_clusters: int = 3) -> None:
        self.n_clusters = n_clusters

    def analyze_task(self, task_id: int) -> dict:
        try:
            task = TeachingTask.objects.get(pk=task_id)
        except TeachingTask.DoesNotExist:
            logger.error("TeachingTask %s not found", task_id)
            return {"error": "task_not_found"}

        enrollments = StudentCourse.objects.filter(task=task).select_related("student")
        if not enrollments.exists():
            logger.warning("No students enrolled in task %s", task_id)
            return {"error": "no_students"}

        student_ids = list(enrollments.values_list("student_id", flat=True))
        features = self._build_features(task_id, student_ids)

        if not features:
            return {"error": "no_data"}

        ordered_ids = list(features.keys())
        X = np.array([features[sid] for sid in ordered_ids])

        labels, cluster_map = self._cluster(X)
        predicted_scores = self._predict_scores(task_id, ordered_ids, X)

        self._save_results(task_id, ordered_ids, features, labels, cluster_map, predicted_scores)

        return {
            "task_id": task_id,
            "student_count": len(ordered_ids),
            "cluster_distribution": {
                cluster_map.get(i, f"cluster_{i}"): int(np.sum(labels == i))
                for i in range(self.n_clusters)
            },
        }

    def _build_features(self, task_id: int, student_ids: list[int]) -> dict[int, list[float]]:
        total_attendance_dates = Attendance.objects.filter(task_id=task_id).values("date").distinct().count()
        total_homeworks = Homework.objects.filter(task_id=task_id).count()

        att_counts = dict(
            Attendance.objects.filter(
                task_id=task_id, student_id__in=student_ids, status__in=["1", "2"]
            ).values("student_id").annotate(cnt=Count("id")).values_list("student_id", "cnt")
        )

        hw_avgs = dict(
            HomeworkSubmission.objects.filter(
                homework__task_id=task_id, student_id__in=student_ids, status="1"
            ).values("student_id").annotate(avg_score=Avg("score")).values_list("student_id", "avg_score")
        )

        features: dict[int, list[float]] = {}
        for sid in student_ids:
            try:
                att_rate = att_counts.get(sid, 0) / total_attendance_dates if total_attendance_dates > 0 else 0.0
            except ZeroDivisionError:
                att_rate = 0.0

            avg_score = hw_avgs.get(sid)
            try:
                hw_rate = float(avg_score) / 100.0 if avg_score is not None and total_homeworks > 0 else 0.0
            except (ZeroDivisionError, TypeError):
                hw_rate = 0.0

            features[sid] = [round(att_rate, 4), round(hw_rate, 4)]

        return features

    def _cluster(self, X: np.ndarray) -> tuple[np.ndarray, dict[int, str]]:
        n = min(self.n_clusters, len(X))
        if n < 2:
            labels = np.zeros(len(X), dtype=int)
            return labels, {0: "正常 (Normal)"}

        km = KMeans(n_clusters=n, n_init=10, random_state=42)
        labels = km.fit_predict(X)

        center_means = km.cluster_centers_.mean(axis=1)
        sorted_indices = np.argsort(center_means)

        label_mapping: dict[int, int] = {}
        name_map = ["预警 (Risk)", "正常 (Normal)", "优秀 (Excellent)"]
        if n == 3:
            for rank, orig_label in enumerate(sorted_indices):
                label_mapping[orig_label] = rank
        elif n == 2:
            name_map = ["预警 (Risk)", "优秀 (Excellent)"]
            for rank, orig_label in enumerate(sorted_indices):
                label_mapping[orig_label] = rank

        remapped = np.array([label_mapping.get(l, l) for l in labels])
        cluster_map = {i: name_map[i] for i in range(n)}

        return remapped, cluster_map

    def _predict_scores(
        self, task_id: int, student_ids: list[int], X: np.ndarray
    ) -> dict[int, Optional[float]]:
        scores_qs = Score.objects.filter(
            task_id=task_id, student_id__in=student_ids, totalScore__isnull=False
        ).values_list("student_id", "totalScore")

        score_dict = {sid: float(s) for sid, s in scores_qs}

        train_X, train_y = [], []
        sid_to_idx = {sid: i for i, sid in enumerate(student_ids)}

        for sid, total in score_dict.items():
            idx = sid_to_idx.get(sid)
            if idx is not None:
                train_X.append(X[idx])
                train_y.append(total)

        predictions: dict[int, Optional[float]] = {}

        if len(train_X) >= 2:
            try:
                reg = LinearRegression()
                reg.fit(np.array(train_X), np.array(train_y))
                all_pred = reg.predict(X)
                for i, sid in enumerate(student_ids):
                    predictions[sid] = round(float(np.clip(all_pred[i], 0, 100)), 2)
            except Exception as e:
                logger.error("LinearRegression failed: %s", e)
                for sid in student_ids:
                    predictions[sid] = None
        else:
            for sid in student_ids:
                predictions[sid] = score_dict.get(sid)

        return predictions

    def _generate_advice(self, feat: list[float], cluster_name: str, predicted_score) -> str:
        att_rate, hw_rate = feat[0], feat[1]
        parts = []
        if att_rate < 0.6:
            parts.append(f"出勤率仅{att_rate*100:.0f}%，建议提高课堂出勤")
        if hw_rate < 0.6:
            parts.append(f"作业平均得分率{hw_rate*100:.0f}%偏低，建议加强作业练习，巩固薄弱知识点")
        if predicted_score is not None and predicted_score < 60:
            parts.append(f"预测期末成绩{predicted_score:.1f}分，存在不及格风险，建议重点复习并及时寻求教师辅导")
        elif predicted_score is not None and predicted_score < 75:
            parts.append(f"预测期末成绩{predicted_score:.1f}分，仍有提升空间，建议加强复习")
        if "预警" in cluster_name:
            parts.append("综合表现处于预警区间，建议教师重点关注并给予个性化指导")
        if not parts:
            parts.append("综合表现良好，请继续保持")
        return "；".join(parts) + "。"

    def _save_results(
        self,
        task_id: int,
        student_ids: list[int],
        features: dict[int, list[float]],
        labels: np.ndarray,
        cluster_map: dict[int, str],
        predicted_scores: dict[int, Optional[float]],
    ) -> None:
        risk_label = 0
        objs: list[StudentAnalysis] = []

        for i, sid in enumerate(student_ids):
            feat = features[sid]
            label = int(labels[i])
            cluster_name = cluster_map.get(label, "")
            predicted = predicted_scores.get(sid)
            advice = self._generate_advice(feat, cluster_name, predicted)
            obj = StudentAnalysis(
                task_id=task_id,
                student_id=sid,
                attendance_rate=feat[0],
                homework_score_avg=feat[1],
                feature_vector={"attendance_rate": feat[0], "homework_score_avg": feat[1]},
                cluster_label=label,
                cluster_name=cluster_name,
                predicted_score=predicted,
                is_risk=(label == risk_label),
                advice=advice,
            )
            objs.append(obj)

        try:
            StudentAnalysis.objects.filter(task_id=task_id).delete()
            StudentAnalysis.objects.bulk_create(objs, batch_size=500)
            logger.info("Saved %d analysis records for task %s", len(objs), task_id)
        except Exception as e:
            logger.error("Failed to save analysis for task %s: %s", task_id, e)


class UserCF:

    @staticmethod
    def _build_user_items():
        from teaching.models import MaterialLog
        logs = MaterialLog.objects.values_list('student_id', 'material_id')
        user_items: dict[int, set[int]] = defaultdict(set)
        for sid, mid in logs:
            user_items[int(sid)].add(int(mid))
        return user_items

    @staticmethod
    def _recommend_with_scores(target_items, user_items, exclude_user_ids=None, top_k=5, neighbor_k=10):
        target_items = set(target_items or [])
        if not target_items:
            return {}

        exclude_ids = set(exclude_user_ids or [])
        similarities = []
        for other_id, other_items in user_items.items():
            if other_id in exclude_ids:
                continue
            inter = len(target_items & other_items)
            if inter == 0:
                continue
            union = len(target_items | other_items)
            if union == 0:
                continue
            similarities.append((other_id, inter / union, other_items))

        similarities.sort(key=lambda x: -x[1])
        neighbors = similarities[:neighbor_k]

        candidate_scores: dict[int, float] = {}
        for _, sim, items in neighbors:
            for mid in items - target_items:
                candidate_scores[mid] = candidate_scores.get(mid, 0.0) + float(sim)

        if not candidate_scores:
            return {}

        ranked = sorted(candidate_scores.items(), key=lambda x: -x[1])[:top_k]
        return {int(mid): round(float(score), 6) for mid, score in ranked}

    def recommend(self, user_id, top_k=5, neighbor_k=10):
        from web.models import SystemUser

        student = SystemUser.objects.filter(userId=user_id).first()
        if not student:
            return []

        user_items = self._build_user_items()
        my_items = user_items.get(int(student.id), set())
        if not my_items:
            return []

        score_map = self._recommend_with_scores(
            target_items=my_items,
            user_items=user_items,
            exclude_user_ids={int(student.id)},
            top_k=top_k,
            neighbor_k=neighbor_k,
        )
        return list(score_map.keys())

    def recommend_with_scores_for_group(self, student_ids, top_k=20, neighbor_k=20):
        student_ids = [int(sid) for sid in (student_ids or []) if sid]
        if not student_ids:
            return {}

        user_items = self._build_user_items()
        group_items = set()
        for sid in student_ids:
            group_items.update(user_items.get(sid, set()))

        score_map = self._recommend_with_scores(
            target_items=group_items,
            user_items=user_items,
            exclude_user_ids=set(student_ids),
            top_k=max(top_k * 2, 20),
            neighbor_k=neighbor_k,
        )
        if not score_map:
            return {}

        item_users: dict[int, set[int]] = defaultdict(set)
        for sid, items in user_items.items():
            for mid in items:
                item_users[mid].add(sid)

        group_size = len(student_ids)
        for mid in list(score_map.keys()):
            overlap = len(item_users.get(mid, set()) & set(student_ids))
            overlap_score = (overlap / group_size) if group_size else 0.0
            score_map[mid] = round(float(score_map[mid]) + overlap_score, 6)

        ranked = sorted(score_map.items(), key=lambda x: -x[1])[:top_k]
        return {int(mid): float(score) for mid, score in ranked}

    def recommend_for_group(self, student_ids, top_k=20, neighbor_k=20):
        score_map = self.recommend_with_scores_for_group(
            student_ids=student_ids,
            top_k=top_k,
            neighbor_k=neighbor_k,
        )
        return list(score_map.keys())


POSITIVE_WORDS = [
    "好", "棒", "优秀", "清晰", "认真", "负责", "精彩", "有趣", "生动",
    "耐心", "详细", "专业", "满意", "喜欢", "推荐", "受益", "丰富", "深入",
]
NEGATIVE_WORDS = [
    "差", "烂", "模糊", "无聊", "敷衍", "枯燥", "失望", "糟糕", "混乱",
    "不好", "不行", "太难", "听不懂", "没用", "浪费", "照本宣科",
]


def analyze_sentiment(text: str) -> str:
    if not text:
        return "1"
    pos = sum(text.count(w) for w in POSITIVE_WORDS)
    neg = sum(text.count(w) for w in NEGATIVE_WORDS)
    if pos > neg:
        return "2"
    if neg > pos:
        return "0"
    return "1"
