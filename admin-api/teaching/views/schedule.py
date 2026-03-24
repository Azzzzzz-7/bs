from django.http.response import JsonResponse
from rest_framework.request import Request
from rest_framework.views import APIView

from teaching.models import TeachingTask
from teaching.utils.genetic_scheduler import ScheduleGA
from utils.myResFormat import ResultJson, ResultCode
from web.system.views import permAuth


class AutoScheduleView(APIView):

    @permAuth("teaching:admin:task:edit")
    def post(self, request: Request, *args, **kwargs):
        semester = request.data.get('semester')
        if not semester:
            return JsonResponse(ResultJson(ret=(500, '请指定学期', None)).result)

        tasks_qs = TeachingTask.objects.filter(semester=semester).select_related('teacher')
        if not tasks_qs.exists():
            return JsonResponse(ResultJson(ret=(500, '该学期无教学任务', None)).result)

        task_list = [{'id': t.id, 'teacher_id': t.teacher.userId} for t in tasks_qs]

        ga = ScheduleGA(task_list)
        best_schedule = ga.run()

        update_count = 0
        for tid, plan in best_schedule.items():
            TeachingTask.objects.filter(id=tid).update(
                timeSlot=plan['time'],
                location=plan['room']
            )
            update_count += 1

        return JsonResponse(ResultJson(ResultCode.SUCCESS, data=f"排课完成，更新{update_count}条任务").result)
