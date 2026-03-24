<template>
  <div class="app-container">
    <el-row :gutter="20">
      <el-col :span="6">
        <el-card shadow="never">
          <template #header><span>我的教学任务</span></template>
          <el-table
            v-loading="taskLoading"
            :data="taskList"
            highlight-current-row
            size="small"
            @current-change="handleTaskChange"
          >
            <el-table-column label="课程" prop="course_name" :show-overflow-tooltip="true" />
            <el-table-column label="学期" prop="semester" width="90" />
          </el-table>
        </el-card>
      </el-col>

      <el-col :span="18">
        <el-card shadow="never">
          <template #header>
            <span>{{ currentTask ? currentTask.course_name + " - 考勤管理" : "请选择课程" }}</span>
          </template>

          <el-row :gutter="10" class="mb8" align="middle">
            <el-col :span="4">
              <el-select v-model="week" placeholder="选择周次" style="width: 100%">
                <el-option v-for="w in 20" :key="w" :label="'第' + w + '周'" :value="w" />
              </el-select>
            </el-col>
            <el-col :span="6">
              <el-date-picker
                v-model="attendanceDate"
                type="date"
                value-format="YYYY-MM-DD"
                placeholder="选择上课日期"
                style="width: 100%"
              />
            </el-col>
            <el-col :span="14">
              <el-button
                type="success"
                icon="Bell"
                :disabled="!currentTask || !week"
                @click="handleStartSign"
                v-hasPermi="['teaching:teacher:attendance:start']"
              >
                发起签到
              </el-button>
              <el-button type="primary" icon="Search" :disabled="!currentTask" @click="getAttList">查询</el-button>
              <el-button
                type="info"
                icon="Upload"
                @click="handleImport"
                v-hasPermi="['teaching:teacher:attendance:import', 'teaching:teacher:attendance:edit']"
              >
                导入考勤
              </el-button>
              <el-button
                type="primary"
                plain
                icon="Download"
                @click="handleDownloadTemplate"
                v-hasPermi="['teaching:teacher:attendance:import', 'teaching:teacher:attendance:edit']"
              >
                下载导入模板
              </el-button>
              <el-button
                type="warning"
                icon="Download"
                @click="handleExport"
                v-hasPermi="['teaching:teacher:attendance:export', 'teaching:teacher:attendance:list']"
              >
                导出报表
              </el-button>
            </el-col>
          </el-row>

          <el-card v-if="signState" shadow="hover" class="mb8" style="text-align: center; background: #f0f9eb">
            <div style="font-size: 14px; color: #67c23a; margin-bottom: 8px">签到进行中</div>
            <div style="font-size: 64px; font-weight: bold; letter-spacing: 16px; color: #409eff">{{ signState.code }}</div>
            <div style="font-size: 20px; color: #e6a23c; margin-top: 8px">剩余时间 {{ countdownText }}</div>
          </el-card>

          <el-card shadow="never" class="mb8" style="background: #f8fbff">
            <div style="display: flex; justify-content: space-between; margin-bottom: 10px">
              <span style="font-weight: 600">单节课考勤统计</span>
              <span style="color: #909399">日期：{{ attendanceDate || "-" }}，周次：{{ week ? `第${week}周` : "-" }}</span>
            </div>
            <el-row :gutter="12">
              <el-col :span="8">
                <el-card shadow="hover" body-style="padding: 12px">
                  <div style="color: #e6a23c; font-size: 13px">迟到</div>
                  <div style="font-size: 22px; font-weight: 700; margin-top: 4px">{{ attendanceStats.late.count }} 人</div>
                  <div style="color: #909399; margin-top: 4px">{{ formatPercent(attendanceStats.late.ratio) }}</div>
                </el-card>
              </el-col>
              <el-col :span="8">
                <el-card shadow="hover" body-style="padding: 12px">
                  <div style="color: #409eff; font-size: 13px">早退</div>
                  <div style="font-size: 22px; font-weight: 700; margin-top: 4px">{{ attendanceStats.early_leave.count }} 人</div>
                  <div style="color: #909399; margin-top: 4px">{{ formatPercent(attendanceStats.early_leave.ratio) }}</div>
                </el-card>
              </el-col>
              <el-col :span="8">
                <el-card shadow="hover" body-style="padding: 12px">
                  <div style="color: #f56c6c; font-size: 13px">旷课</div>
                  <div style="font-size: 22px; font-weight: 700; margin-top: 4px">{{ attendanceStats.absent.count }} 人</div>
                  <div style="color: #909399; margin-top: 4px">{{ formatPercent(attendanceStats.absent.ratio) }}</div>
                </el-card>
              </el-col>
            </el-row>
            <div style="margin-top: 10px; color: #606266">
              已记录 {{ attendanceStats.recorded_count }} 人次 / 应到 {{ attendanceStats.total_students }} 人
            </div>
          </el-card>

          <el-table v-loading="attLoading" :data="attList" border stripe>
            <el-table-column type="index" label="序号" width="60" align="center" />
            <el-table-column label="学号" align="center" prop="username" width="140" />
            <el-table-column label="姓名" align="center" prop="studentName" width="120" />
            <el-table-column label="签到时间" align="center" prop="sign_time" width="180" />
            <el-table-column label="状态" align="center" width="120">
              <template #default="scope">
                <el-tag v-if="scope.row.status" :type="statusTagType(scope.row.status)">
                  {{ statusLabel(scope.row.status) }}
                </el-tag>
                <span v-else style="color: #999">未考勤</span>
              </template>
            </el-table-column>
            <el-table-column label="操作" align="center" width="170">
              <template #default="scope">
                <el-select
                  v-model="scope.row._editStatus"
                  placeholder="修改状态"
                  size="small"
                  style="width: 120px"
                  @change="handleUpdateStatus(scope.row)"
                  v-hasPermi="['teaching:teacher:attendance:edit']"
                >
                  <el-option v-for="item in statusOptions" :key="item.value" :label="item.label" :value="item.value" />
                </el-select>
              </template>
            </el-table-column>
          </el-table>
        </el-card>
      </el-col>
    </el-row>

    <el-dialog title="导入考勤 Excel" v-model="upload.open" width="420px" append-to-body>
      <div style="margin-bottom: 12px; color: #999; font-size: 13px">
        Excel 列示例：学号（必填）、姓名（可选）、状态（可选，支持 出勤/迟到/早退/旷课/请假；默认出勤）
      </div>
      <el-upload
        ref="uploadRef"
        :limit="1"
        accept=".xlsx,.xls"
        :action="upload.url"
        :headers="upload.headers"
        :data="upload.data"
        :auto-upload="false"
        :before-upload="beforeUpload"
        :on-success="handleUploadSuccess"
        :on-error="handleUploadError"
        drag
      >
        <el-icon style="font-size: 40px; color: #c0c4cc"><UploadFilled /></el-icon>
        <div>将文件拖到此处，或 <em>点击上传</em></div>
      </el-upload>
      <template #footer>
        <el-button @click="upload.open = false">取消</el-button>
        <el-button type="primary" @click="submitUpload">确定</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup name="TeachingTeacherAttendance">
import { ElMessageBox } from "element-plus";
import { listMyTask } from "@/api/teaching/teacher";
import { startSign, getSignState, listAttendance, updateAttendance, getAttendanceStats } from "@/api/teaching/attendance";
import { getToken } from "@/utils/auth";

const { proxy } = getCurrentInstance();

const taskList = ref([]);
const taskLoading = ref(false);
const currentTask = ref(null);
const week = ref(undefined);
const attendanceDate = ref(buildTodayStr());

const signState = ref(null);
const countdown = ref(0);
const countdownText = ref("");
let timer = null;

const attList = ref([]);
const attLoading = ref(false);
const attendanceStats = ref(defaultAttendanceStats());

const uploadRef = ref(null);
const upload = reactive({
  open: false,
  url: import.meta.env.VITE_APP_BASE_API + "/teaching/teacher/attendance/import",
  headers: { Authorization: "Bearer " + getToken() },
  data: {},
});

const statusOptions = [
  { value: "1", label: "出勤" },
  { value: "2", label: "迟到" },
  { value: "3", label: "早退" },
  { value: "4", label: "旷课" },
  { value: "5", label: "请假" },
];

function statusLabel(val) {
  return (
    {
      "1": "出勤",
      "2": "迟到",
      "3": "早退",
      "4": "旷课",
      "5": "请假",
    }[String(val)] || val
  );
}

function statusTagType(val) {
  return (
    {
      "1": "success",
      "2": "warning",
      "3": "",
      "4": "danger",
      "5": "info",
    }[String(val)] || "info"
  );
}

function getTaskList() {
  taskLoading.value = true;
  listMyTask({ pageNum: 1, pageSize: 999 })
    .then((res) => {
      taskList.value = res.data.data || [];
      if (!currentTask.value && taskList.value.length > 0) {
        currentTask.value = taskList.value[0];
      }
      checkSignState();
    })
    .finally(() => {
      taskLoading.value = false;
    });
}

function handleTaskChange(row) {
  if (!row) return;
  currentTask.value = row;
  signState.value = null;
  clearTimer();
  attendanceStats.value = defaultAttendanceStats();
  checkSignState();
  if (week.value) {
    getAttList();
  } else {
    attList.value = [];
  }
}

function checkSignState() {
  if (!currentTask.value) return;
  getSignState({ taskId: currentTask.value.id }).then((res) => {
    if (res.data) {
      signState.value = res.data;
      if (!week.value && res.data.week) {
        week.value = res.data.week;
      }
      startCountdown(res.data.ttl > 0 ? res.data.ttl : 600);
    } else {
      signState.value = null;
      clearTimer();
    }
  });
}

function handleStartSign() {
  if (!currentTask.value || !week.value) {
    proxy.$modal.msgError("请先选择课程和周次");
    return;
  }
  startSign({ taskId: currentTask.value.id, week: week.value }).then((res) => {
    proxy.$modal.msgSuccess("签到已发起");
    signState.value = { code: res.data.code };
    startCountdown(res.data.timeout || 600);
    getAttList();
  });
}

function startCountdown(seconds) {
  clearTimer();
  countdown.value = Number(seconds || 0);
  updateCountdownText();
  timer = setInterval(() => {
    countdown.value -= 1;
    if (countdown.value <= 0) {
      clearTimer();
      signState.value = null;
      countdownText.value = "00:00";
      return;
    }
    updateCountdownText();
  }, 1000);
}

function updateCountdownText() {
  const m = Math.floor(countdown.value / 60);
  const s = countdown.value % 60;
  countdownText.value = `${String(m).padStart(2, "0")}:${String(s).padStart(2, "0")}`;
}

function clearTimer() {
  if (timer) {
    clearInterval(timer);
    timer = null;
  }
}

function defaultAttendanceStats() {
  return {
    total_students: 0,
    recorded_count: 0,
    late: { count: 0, ratio: 0 },
    early_leave: { count: 0, ratio: 0 },
    absent: { count: 0, ratio: 0 },
  };
}

function formatPercent(value) {
  const num = Number(value || 0);
  return `${num.toFixed(1)}%`;
}

function buildAttendanceQuery() {
  return {
    taskId: currentTask.value?.id,
    week: week.value,
    date: attendanceDate.value || buildTodayStr(),
  };
}

function fetchAttendanceStats(query) {
  if (!currentTask.value || !week.value) {
    attendanceStats.value = defaultAttendanceStats();
    return;
  }
  const params = query || buildAttendanceQuery();
  getAttendanceStats(params)
    .then((res) => {
      attendanceStats.value = res.data || defaultAttendanceStats();
    })
    .catch(() => {
      attendanceStats.value = defaultAttendanceStats();
    });
}

function getAttList() {
  if (!currentTask.value) {
    proxy.$modal.msgError("请先选择课程");
    return;
  }
  if (!week.value) {
    proxy.$modal.msgError("请先选择周次");
    return;
  }
  const query = buildAttendanceQuery();
  attLoading.value = true;
  listAttendance(query)
    .then((res) => {
      attList.value = (res.data.data || []).map((item) => ({
        ...item,
        _editStatus: item.status || undefined,
      }));
      fetchAttendanceStats(query);
    })
    .finally(() => {
      attLoading.value = false;
    });
}

function handleUpdateStatus(row) {
  if (!row?._editStatus) {
    proxy.$modal.msgError("请选择考勤状态");
    return;
  }
  updateAttendance({
    studentId: row.studentId,
    taskId: currentTask.value.id,
    week: week.value,
    status: row._editStatus,
  }).then(() => {
    row.status = row._editStatus;
    proxy.$modal.msgSuccess("修改成功");
    fetchAttendanceStats();
  });
}

function handleExport() {
  if (!currentTask.value) {
    proxy.$modal.msgError("请先选择课程");
    return;
  }
  proxy.download("teaching/teacher/attendance/export", { taskId: currentTask.value.id }, `attendance_report_${Date.now()}.xlsx`);
}

function handleDownloadTemplate() {
  proxy.download("teaching/teacher/attendance/template", {}, `attendance_template_${Date.now()}.xlsx`);
}

function buildTodayStr() {
  const now = new Date();
  const y = now.getFullYear();
  const m = String(now.getMonth() + 1).padStart(2, "0");
  const d = String(now.getDate()).padStart(2, "0");
  return `${y}-${m}-${d}`;
}

function handleImport() {
  if (!currentTask.value || !week.value) {
    proxy.$modal.msgError("请先选择课程和周次");
    return;
  }
  const query = buildAttendanceQuery();
  upload.data = {
    taskId: currentTask.value.id,
    date: query.date,
    week: week.value,
  };
  upload.headers = { Authorization: "Bearer " + getToken() };
  upload.open = true;
}

function beforeUpload(file) {
  const isExcel = /\.(xlsx|xls)$/i.test(file.name || "");
  if (!isExcel) {
    proxy.$modal.msgError("仅支持 .xlsx 或 .xls 文件");
    return false;
  }
  return true;
}

function submitUpload() {
  if (!uploadRef.value || !uploadRef.value.uploadFiles || uploadRef.value.uploadFiles.length === 0) {
    proxy.$modal.msgError("请先选择 Excel 文件");
    return;
  }
  uploadRef.value.submit();
}

function handleUploadSuccess(res) {
  upload.open = false;
  if (uploadRef.value) {
    uploadRef.value.clearFiles();
  }

  if (res.code !== 200) {
    proxy.$modal.msgError(res.msg || "导入失败");
    return;
  }

  const success = Number(res?.data?.success || 0);
  const fail = Number(res?.data?.fail || 0);
  proxy.$modal.msgSuccess(`导入完成：成功 ${success} 条，失败 ${fail} 条`);

  const failDetail = Array.isArray(res?.data?.failDetail) ? res.data.failDetail : [];
  if (failDetail.length > 0) {
    ElMessageBox.alert(failDetail.join("<br/>"), "导入失败明细", {
      dangerouslyUseHTMLString: true,
      confirmButtonText: "我知道了",
    });
  }

  getAttList();
}

function handleUploadError() {
  proxy.$modal.msgError("上传失败，请稍后重试");
}

onBeforeUnmount(() => {
  clearTimer();
});

getTaskList();
</script>
