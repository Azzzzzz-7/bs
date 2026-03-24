import io
import logging
import random
import uuid
from datetime import date, datetime

from django.core.cache import cache
from django.http import HttpResponse
from django.http.response import JsonResponse
from rest_framework.request import Request
from rest_framework.views import APIView

from teaching.models import Attendance, StudentCourse, TeachingTask
from teaching.serializers import AttendanceSerializer
from utils.myResFormat import ResultCode, ResultJson
from web.models import SystemUser
from web.paginator import StandardResultsSetPagination
from web.system.views import permAuth

logger = logging.getLogger("django")

SIGN_CODE_EXPIRE_SECONDS = 600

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

        code = str(random.randint(1000, 9999))
        cache_key = f"sign_code:{task_id}"
        cache.set(cache_key, f"{code}|{week_int}", timeout=SIGN_CODE_EXPIRE_SECONDS)

        return JsonResponse(ResultJson(ResultCode.SUCCESS, data={"code": code, "timeout": SIGN_CODE_EXPIRE_SECONDS}).result)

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

        cache_key = f"sign_code:{task_id}"
        value = cache.get(cache_key)
        if not value:
            return JsonResponse(ResultJson(ResultCode.SUCCESS, data=None).result)

        ttl = cache.ttl(cache_key) if hasattr(cache, "ttl") else -1
        code, week = value.split("|")
        return JsonResponse(ResultJson(ResultCode.SUCCESS, data={"code": code, "week": int(week), "ttl": ttl}).result)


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
        code = request.data.get("code")
        if not task_id or not code:
            return JsonResponse(ResultJson(ret=(500, "\u53c2\u6570\u4e0d\u5b8c\u6574", None)).result)

        student = SystemUser.objects.filter(userId=user_id).first()
        if not student:
            return JsonResponse(ResultJson(ret=(500, "\u5b66\u751f\u4fe1\u606f\u4e0d\u5b58\u5728", None)).result)

        if not StudentCourse.objects.filter(task_id=task_id, student=student).exists():
            return JsonResponse(ResultJson(ret=(500, "\u60a8\u672a\u9009\u4fee\u8be5\u8bfe\u7a0b", None)).result)

        cache_key = f"sign_code:{task_id}"
        value = cache.get(cache_key)
        if not value:
            return JsonResponse(ResultJson(ret=(500, "\u7b7e\u5230\u5df2\u8fc7\u671f\u6216\u672a\u5f00\u542f", None)).result)

        real_code, week = value.split("|")
        if str(code) != real_code:
            return JsonResponse(ResultJson(ret=(500, "\u7b7e\u5230\u7801\u9519\u8bef", None)).result)

        task = TeachingTask.objects.filter(id=task_id).first()
        if Attendance.objects.filter(task=task, student=student, week=int(week)).exists():
            return JsonResponse(ResultJson(ret=(500, "\u8bf7\u52ff\u91cd\u590d\u7b7e\u5230", None)).result)

        Attendance.objects.create(
            task=task,
            student=student,
            status="1",
            date=date.today(),
            week=int(week),
            sign_time=datetime.now(),
        )
        return JsonResponse(ResultJson(ResultCode.SUCCESS).result)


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

    @permAuth("teaching:teacher:attendance:edit")
    def get(self, request: Request, *args, **kwargs):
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


class AttendanceExportView(APIView):

    @permAuth("teaching:teacher:attendance:list")
    def get(self, request: Request, *args, **kwargs):
        user_info = request.headers.user_info
        user_id = user_info.get("user", {}).get("userId", "")

        task_id = request.GET.get("taskId")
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


QR_KEY_PREFIX = "teaching:attendance:qr:"
QR_EXPIRE_SECONDS = 300


class AttendanceQRGenerateView(APIView):

    @permAuth("teaching:teacher:attendance:qr")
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

        token = uuid.uuid4().hex
        key = f"{QR_KEY_PREFIX}{token}"
        try:
            cache.set(key, str(task_id), timeout=QR_EXPIRE_SECONDS)
        except Exception as exc:
            logger.error("Redis set failed: %s", exc)
            return JsonResponse(ResultJson(ret=(500, "Redis\u670d\u52a1\u5f02\u5e38", None)).result)

        return JsonResponse(ResultJson(ResultCode.SUCCESS, data={"token": token, "expire_seconds": QR_EXPIRE_SECONDS}).result)


class AttendanceQRScanView(APIView):

    @permAuth("teaching:student:attendance:qrsign")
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
            task_id = cache.get(key)
        except Exception as exc:
            logger.error("Redis get failed: %s", exc)
            return JsonResponse(ResultJson(ret=(500, "Redis\u670d\u52a1\u5f02\u5e38", None)).result)

        if not task_id:
            return JsonResponse(ResultJson(ret=(500, "\u4e8c\u7ef4\u7801\u5df2\u8fc7\u671f", None)).result)

        user_id = user_data.get("userId", "")
        student = SystemUser.objects.filter(userId=user_id).first()
        if not student:
            return JsonResponse(ResultJson(ret=(500, "\u5b66\u751f\u4fe1\u606f\u4e0d\u5b58\u5728", None)).result)

        if not StudentCourse.objects.filter(task_id=task_id, student=student).exists():
            return JsonResponse(ResultJson(ret=(500, "\u60a8\u672a\u9009\u4fee\u8be5\u8bfe\u7a0b", None)).result)

        today = date.today()
        attendance, created = Attendance.objects.update_or_create(
            task_id=task_id,
            student=student,
            date=today,
            defaults={"status": "1", "sign_time": datetime.now()},
        )
        if not created and attendance.status == "1":
            return JsonResponse(ResultJson(ret=(500, "\u8bf7\u52ff\u91cd\u590d\u7b7e\u5230", None)).result)

        latitude = request.data.get("latitude")
        longitude = request.data.get("longitude")
        if latitude and longitude:
            logger.info("QR sign location: student=%s lat=%s lng=%s", user_id, latitude, longitude)

        return JsonResponse(ResultJson(ResultCode.SUCCESS, data={"message": "\u7b7e\u5230\u6210\u529f"}).result)
