import json
import re
import unicodedata
from decimal import Decimal, InvalidOperation


QUESTION_TYPE_SINGLE = "single_choice"
QUESTION_TYPE_FILL = "fill_blank"
QUESTION_TYPE_JUDGE = "judge"

QUESTION_TYPE_ALIASES = {
    QUESTION_TYPE_SINGLE: QUESTION_TYPE_SINGLE,
    "choice": QUESTION_TYPE_SINGLE,
    "single": QUESTION_TYPE_SINGLE,
    "select": QUESTION_TYPE_SINGLE,
    "single-choice": QUESTION_TYPE_SINGLE,
    "single_choice": QUESTION_TYPE_SINGLE,
    "singlechoice": QUESTION_TYPE_SINGLE,
    "选择题": QUESTION_TYPE_SINGLE,
    QUESTION_TYPE_FILL: QUESTION_TYPE_FILL,
    "fill": QUESTION_TYPE_FILL,
    "blank": QUESTION_TYPE_FILL,
    "fill-blank": QUESTION_TYPE_FILL,
    "fill_blank": QUESTION_TYPE_FILL,
    "填空题": QUESTION_TYPE_FILL,
    QUESTION_TYPE_JUDGE: QUESTION_TYPE_JUDGE,
    "tf": QUESTION_TYPE_JUDGE,
    "true_false": QUESTION_TYPE_JUDGE,
    "true-false": QUESTION_TYPE_JUDGE,
    "判断题": QUESTION_TYPE_JUDGE,
}

JUDGE_TRUE_SET = {"T", "TRUE", "Y", "YES", "1", "对", "是", "正确", "√"}
JUDGE_FALSE_SET = {"F", "FALSE", "N", "NO", "0", "错", "否", "错误", "×"}


def _to_half_width(value):
    return unicodedata.normalize("NFKC", str(value or ""))


def normalize_question_type(value):
    token = _to_half_width(value).strip().lower().replace(" ", "_")
    return QUESTION_TYPE_ALIASES.get(token, "")


def _to_score(value, default=Decimal("1.00")):
    try:
        score = Decimal(str(value))
    except (InvalidOperation, TypeError, ValueError):
        score = default
    if score <= 0:
        score = default
    return score.quantize(Decimal("0.01"))


def normalize_choice_answer(value):
    token = _to_half_width(value).upper()
    match = re.search(r"[A-Z]", token)
    return match.group(0) if match else ""


def normalize_judge_answer(value):
    token = _to_half_width(value).strip().upper()
    token = token.replace("√", "T").replace("×", "F")
    if token in JUDGE_TRUE_SET:
        return "T"
    if token in JUDGE_FALSE_SET:
        return "F"
    if token in {"对", "是"}:
        return "T"
    if token in {"错", "否"}:
        return "F"
    return ""


def normalize_fill_answer(value):
    token = _to_half_width(value).strip().lower()
    token = token.replace("\u3000", " ")
    token = re.sub(r"\s+", " ", token)
    return token


def _normalize_standard_answer(question_type, value):
    if question_type == QUESTION_TYPE_SINGLE:
        return normalize_choice_answer(value)
    if question_type == QUESTION_TYPE_JUDGE:
        return normalize_judge_answer(value)

    parts = re.split(r"[|｜]", _to_half_width(value))
    variants = [item.strip() for item in parts if item and item.strip()]
    return "|".join(variants)


def _normalize_choice_options(options):
    if isinstance(options, list):
        values = options
    else:
        values = str(options or "").splitlines()
    return [str(item).strip() for item in values if str(item).strip()]


def parse_objective_questions_payload(raw_questions):
    if raw_questions in (None, "", []):
        return []
    if isinstance(raw_questions, list):
        return raw_questions
    if isinstance(raw_questions, tuple):
        return list(raw_questions)
    if isinstance(raw_questions, str):
        raw_text = raw_questions.strip()
        if not raw_text:
            return []
        try:
            parsed = json.loads(raw_text)
        except (TypeError, ValueError, json.JSONDecodeError):
            raise ValueError("objective_questions must be a list")
        if not isinstance(parsed, list):
            raise ValueError("objective_questions must be a list")
        return parsed
    raise ValueError("objective_questions must be a list")


def normalize_homework_questions(raw_questions):
    raw_questions = parse_objective_questions_payload(raw_questions)
    if not raw_questions:
        return [], Decimal("0.00")

    normalized = []
    total_score = Decimal("0.00")
    used_numbers = set()

    for index, item in enumerate(raw_questions, start=1):
        if not isinstance(item, dict):
            raise ValueError(f"Question {index} format is invalid")

        question_type = normalize_question_type(item.get("question_type") or item.get("type"))
        if not question_type:
            raise ValueError(f"Question {index} type is invalid")

        try:
            question_no = int(item.get("question_no") or item.get("no") or index)
        except (TypeError, ValueError):
            question_no = index
        if question_no <= 0:
            question_no = index
        if question_no in used_numbers:
            raise ValueError(f"Question number {question_no} is duplicated")
        used_numbers.add(question_no)

        stem = str(item.get("stem") or item.get("title") or "").strip()
        if not stem:
            raise ValueError(f"Question {question_no} stem is required")

        answer = _normalize_standard_answer(question_type, item.get("answer", ""))
        if not answer:
            raise ValueError(f"Question {question_no} standard answer is required")

        score = _to_score(item.get("score"), Decimal("1.00"))
        options = []
        if question_type == QUESTION_TYPE_SINGLE:
            options = _normalize_choice_options(item.get("options", []))
            if len(options) < 2:
                raise ValueError(f"Question {question_no} must contain at least two options")
            labels = [chr(ord("A") + idx) for idx in range(len(options))]
            if answer not in labels:
                raise ValueError(f"Question {question_no} answer must be one of {', '.join(labels)}")

        normalized.append(
            {
                "question_no": question_no,
                "question_type": question_type,
                "stem": stem,
                "options": options,
                "answer": answer,
                "score": float(score),
            }
        )
        total_score += score

    normalized.sort(key=lambda item: item.get("question_no") or 0)
    return normalized, total_score


def sanitize_questions_for_student(questions):
    try:
        questions = parse_objective_questions_payload(questions)
    except ValueError:
        return []

    sanitized = []
    for item in questions or []:
        if not isinstance(item, dict):
            continue
        question_type = normalize_question_type(item.get("question_type") or item.get("type"))
        if not question_type:
            continue
        try:
            question_no = int(item.get("question_no") or item.get("no") or 0)
        except (TypeError, ValueError):
            question_no = 0
        if question_no <= 0:
            continue

        options = item.get("options") if isinstance(item.get("options"), list) else []
        sanitized.append(
            {
                "question_no": question_no,
                "question_type": question_type,
                "stem": str(item.get("stem") or "").strip(),
                "options": [str(opt).strip() for opt in options if str(opt).strip()],
                "score": float(_to_score(item.get("score"), Decimal("1.00"))),
            }
        )

    sanitized.sort(key=lambda row: row.get("question_no") or 0)
    return sanitized


def extract_answers_from_text(text):
    raw_text = _to_half_width(text)
    lines = [line.strip() for line in re.split(r"[\r\n]+", raw_text) if line and line.strip()]
    answers = {}

    line_pattern = re.compile(r"^(?:第\s*)?(\d{1,3})\s*(?:题)?\s*[\.:、:\-]?\s*(.+)$")
    for line in lines:
        match = line_pattern.match(line)
        if not match:
            continue
        question_no = str(int(match.group(1)))
        answer_text = re.sub(r"[;,，。；]+$", "", match.group(2).strip())
        if answer_text:
            answers[question_no] = answer_text

    if answers:
        return answers

    compact_pattern = re.compile(r"(?:第\s*)?(\d{1,3})\s*(?:题)?\s*[\.:、:\-]?\s*([A-Da-dTtFf√×对错是否])")
    for question_no, answer_text in compact_pattern.findall(raw_text):
        key = str(int(question_no))
        answers.setdefault(key, answer_text)

    return answers


def _is_fill_answer_correct(student_answer, standard_answer):
    student_norm = normalize_fill_answer(student_answer)
    if not student_norm:
        return False
    variants = [
        normalize_fill_answer(item)
        for item in re.split(r"[|｜]", str(standard_answer or ""))
        if item and normalize_fill_answer(item)
    ]
    return student_norm in variants


def _normalize_student_answer(question_type, value):
    if question_type == QUESTION_TYPE_SINGLE:
        return normalize_choice_answer(value)
    if question_type == QUESTION_TYPE_JUDGE:
        return normalize_judge_answer(value)
    return normalize_fill_answer(value)


def grade_objective_questions(questions, student_answers):
    normalized_questions, total_score = normalize_homework_questions(questions or [])
    answers = student_answers or {}

    details = []
    correct_count = 0
    earned_score = Decimal("0.00")

    for question in normalized_questions:
        question_no = str(question["question_no"])
        question_type = question["question_type"]
        standard_answer = question["answer"]
        score = _to_score(question["score"], Decimal("1.00"))

        student_raw = str(answers.get(question_no, "")).strip()
        student_norm = _normalize_student_answer(question_type, student_raw)

        if question_type == QUESTION_TYPE_FILL:
            is_correct = _is_fill_answer_correct(student_raw, standard_answer)
        else:
            is_correct = bool(student_norm and student_norm == standard_answer)

        earned = score if is_correct else Decimal("0.00")
        if is_correct:
            correct_count += 1
        earned_score += earned

        details.append(
            {
                "question_no": question["question_no"],
                "question_type": question_type,
                "stem": question["stem"],
                "standard_answer": standard_answer,
                "student_answer": student_raw,
                "is_correct": is_correct,
                "score": float(score),
                "earned_score": float(earned),
            }
        )

    total_questions = len(normalized_questions)
    accuracy = round(correct_count / total_questions * 100, 2) if total_questions else 0.0

    return {
        "total_questions": total_questions,
        "correct_count": correct_count,
        "wrong_count": max(total_questions - correct_count, 0),
        "total_score": float(total_score),
        "earned_score": float(earned_score),
        "accuracy": accuracy,
        "details": details,
    }


def build_question_accuracy_stats(questions, gradings):
    normalized_questions, _ = normalize_homework_questions(questions or [])
    grading_items = [item for item in (gradings or []) if isinstance(item, dict)]

    question_stats_map = {
        question["question_no"]: {
            "question_no": question["question_no"],
            "question_type": question["question_type"],
            "stem": question["stem"],
            "score": question["score"],
            "attempt_count": 0,
            "correct_count": 0,
            "accuracy_rate": None,
            "suggestion": "",
        }
        for question in normalized_questions
    }

    for grading in grading_items:
        details = grading.get("details")
        if not isinstance(details, list):
            continue
        for detail in details:
            if not isinstance(detail, dict):
                continue
            try:
                question_no = int(detail.get("question_no"))
            except (TypeError, ValueError):
                continue
            question_stat = question_stats_map.get(question_no)
            if not question_stat:
                continue
            question_stat["attempt_count"] += 1
            if bool(detail.get("is_correct")):
                question_stat["correct_count"] += 1

    warnings = []
    stats = []
    for question in normalized_questions:
        stat = question_stats_map[question["question_no"]]
        attempt_count = stat["attempt_count"]
        accuracy = round(stat["correct_count"] / attempt_count * 100, 2) if attempt_count else None
        stat["accuracy_rate"] = accuracy
        if accuracy is not None and accuracy < 60:
            stat["suggestion"] = f"第{stat['question_no']}题正确率仅{accuracy:.0f}%，需重点讲解"
            warnings.append(stat["suggestion"])
        stats.append(stat)

    stats.sort(
        key=lambda row: (
            1 if row["accuracy_rate"] is None else 0,
            row["accuracy_rate"] if row["accuracy_rate"] is not None else 100.0,
            row["question_no"],
        )
    )

    return {
        "question_stats": stats,
        "warnings": warnings,
        "graded_submission_count": len(grading_items),
    }
