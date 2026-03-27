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
            <el-col :span="5">
              <el-select v-model="signMode" placeholder="签到方式" style="width: 100%">
                <el-option v-for="item in signModeOptions" :key="item.value" :label="item.label" :value="item.value" />
              </el-select>
            </el-col>
            <el-col :span="5">
              <el-date-picker
                v-model="attendanceDate"
                type="date"
                value-format="YYYY-MM-DD"
                placeholder="选择上课日期"
                style="width: 100%"
              />
            </el-col>
            <el-col :span="10">
              <el-button
                type="success"
                icon="Bell"
                :disabled="!currentTask || !week"
                @click="handleStartSign"
                v-hasPermi="['teaching:teacher:attendance:start']"
              >
                发起签到
              </el-button>
              <el-button
                type="primary"
                plain
                icon="Share"
                :loading="qrLoading"
                v-if="signState?.mode === 'qr'"
                @click="handleGenerateQr()"
                v-hasPermi="['teaching:teacher:attendance:start']"
              >
                生成二维码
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

          <el-card
            v-if="signMode === 'gesture' && !signState"
            shadow="never"
            class="mb8"
            style="background: #fff9f0; border-color: #f3d19e"
          >
            <div style="display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: 20px">
              <div style="display: flex; flex-direction: column; gap: 10px">
                <div style="font-size: 16px; font-weight: 600; color: #303133">请先绘制本次签到手势答案</div>
                <div style="color: #606266">老师绘制的九宫格轨迹会作为本次签到标准，学生必须按相同轨迹签到。</div>
                <div style="color: #e6a23c">当前已绘制 {{ gestureDraft.length }} 个点，至少连接 4 个点</div>
                <div>
                  <el-button plain @click="clearGestureDraft">重绘手势</el-button>
                </div>
              </div>
              <GesturePattern v-model="gestureDraft" />
            </div>
          </el-card>

          <el-card v-if="signState" shadow="hover" class="mb8" style="text-align: center; background: #f0f9eb">
            <div style="font-size: 14px; color: #67c23a; margin-bottom: 8px">签到进行中</div>
            <div style="font-size: 16px; color: #303133; margin-bottom: 12px">当前方式：{{ modeLabel(signState.mode) }}</div>
            <div v-if="signState.mode === 'code'" style="font-size: 64px; font-weight: bold; letter-spacing: 16px; color: #409eff">
              {{ signState.code }}
            </div>
            <div v-else-if="signState.mode === 'gesture'" style="display: flex; flex-direction: column; align-items: center; gap: 12px">
              <GesturePattern :model-value="signState.gesture" readonly />
              <div style="color: #606266">请学生按照老师展示的九宫格手势进行签到</div>
            </div>
            <div v-else style="display: flex; flex-direction: column; align-items: center; gap: 12px">
              <div style="color: #606266">当前为二维码签到，请学生扫码完成签到</div>
              <el-button type="primary" plain :loading="qrLoading" @click="handleGenerateQr()">
                {{ qrState ? "查看签到二维码" : "生成签到二维码" }}
              </el-button>
            </div>
            <div style="font-size: 20px; color: #e6a23c; margin-top: 12px">剩余时间 {{ countdownText }}</div>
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

          <el-card shadow="never" class="mb8" style="background: #fdf6ec">
            <template #header>
              <div style="display: flex; align-items: center; justify-content: space-between">
                <span style="font-weight: 600">智能考勤异常分析</span>
                <el-button
                  size="small"
                  plain
                  icon="Refresh"
                  :loading="analysisLoading"
                  :disabled="!currentTask"
                  @click="fetchAttendanceAnalysis()"
                >
                  刷新分析
                </el-button>
              </div>
            </template>

            <el-row :gutter="12" style="margin-bottom: 12px">
              <el-col :span="6">
                <el-card shadow="hover" body-style="padding: 10px 12px">
                  <div style="color: #909399; font-size: 12px">分析学生数</div>
                  <div style="font-size: 20px; font-weight: 700">{{ analysisData.overview.analyzed_students || 0 }} 人</div>
                </el-card>
              </el-col>
              <el-col :span="6">
                <el-card shadow="hover" body-style="padding: 10px 12px">
                  <div style="color: #909399; font-size: 12px">高风险学生</div>
                  <div style="font-size: 20px; font-weight: 700; color: #f56c6c">{{ analysisData.overview.high_risk_students || 0 }} 人</div>
                </el-card>
              </el-col>
              <el-col :span="6">
                <el-card shadow="hover" body-style="padding: 10px 12px">
                  <div style="color: #909399; font-size: 12px">预警条数</div>
                  <div style="font-size: 20px; font-weight: 700; color: #e6a23c">{{ analysisData.overview.warning_count || 0 }} 条</div>
                </el-card>
              </el-col>
              <el-col :span="6">
                <el-card shadow="hover" body-style="padding: 10px 12px">
                  <div style="color: #909399; font-size: 12px">分析时间</div>
                  <div style="font-size: 14px; font-weight: 600; margin-top: 4px">{{ analysisData.generated_at || "-" }}</div>
                </el-card>
              </el-col>
            </el-row>

            <el-alert
              title="系统将优先向学生端推送预警，教师端展示用于后续干预。"
              type="success"
              :closable="false"
              show-icon
              style="margin-bottom: 12px"
            />

            <el-row :gutter="12">
              <el-col :span="12">
                <el-card shadow="never" body-style="padding: 12px">
                  <template #header><span>自动预警提醒</span></template>
                  <div v-if="analysisData.warnings.length === 0" style="color: #909399">暂无明显异常预警</div>
                  <div v-for="(item, index) in analysisData.warnings" :key="index" style="margin-bottom: 10px">
                    <el-tag :type="analysisLevelType(item.level)" effect="dark" size="small">
                      {{ item.level === "high" ? "高风险" : item.level === "medium" ? "中风险" : "提醒" }}
                    </el-tag>
                    <span style="margin-left: 8px; color: #303133">{{ item.message }}</span>
                  </div>
                </el-card>
              </el-col>
              <el-col :span="12">
                <el-card shadow="never" body-style="padding: 12px">
                  <template #header><span>高风险学生（Top 5）</span></template>
                  <el-table :data="analysisData.high_risk_students.slice(0, 5)" size="small" border>
                    <el-table-column label="学号" prop="username" width="110" />
                    <el-table-column label="姓名" prop="studentName" width="90" />
                    <el-table-column label="风险分" min-width="90">
                      <template #default="scope">
                        <span style="color: #f56c6c; font-weight: 600">{{ scope.row.risk_score }}</span>
                      </template>
                    </el-table-column>
                    <el-table-column label="旷课率" min-width="90">
                      <template #default="scope">{{ formatPercent(scope.row.absent_rate) }}</template>
                    </el-table-column>
                    <el-table-column label="群体" min-width="110" prop="cluster_name" />
                  </el-table>
                </el-card>
              </el-col>
            </el-row>

            <el-card shadow="never" style="margin-top: 12px" body-style="padding: 12px">
              <template #header><span>后续考勤风险预测（课程/班级）</span></template>
              <el-table :data="analysisData.risk_forecast" size="small" border>
                <el-table-column label="课程" prop="course_name" min-width="140" />
                <el-table-column label="学期" prop="semester" width="100" />
                <el-table-column label="风险分" width="90">
                  <template #default="scope">
                    <span style="font-weight: 600">{{ scope.row.risk_score }}</span>
                  </template>
                </el-table-column>
                <el-table-column label="级别" width="90">
                  <template #default="scope">
                    <el-tag :type="scope.row.risk_level === 'high' ? 'danger' : scope.row.risk_level === 'medium' ? 'warning' : 'success'">
                      {{ scope.row.risk_level === "high" ? "高" : scope.row.risk_level === "medium" ? "中" : "低" }}
                    </el-tag>
                  </template>
                </el-table-column>
                <el-table-column label="原因" prop="reason" min-width="220" show-overflow-tooltip />
                <el-table-column label="建议" prop="suggestion" min-width="220" show-overflow-tooltip />
              </el-table>
            </el-card>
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
        请导入模板格式 Excel。列示例：学号（必填）、姓名（可选）、状态（可选，支持 出勤/迟到/早退/旷课/请假；默认出勤），不要直接导入“导出报表”文件。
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
        :on-change="handleUploadFileChange"
        :on-remove="handleUploadFileRemove"
        :on-success="handleUploadSuccess"
        :on-error="handleUploadError"
        drag
      >
        <el-icon style="font-size: 40px; color: #c0c4cc"><UploadFilled /></el-icon>
        <div>将文件拖到此处，或 <em>点击上传</em></div>
      </el-upload>
      <template #footer>
        <el-button @click="closeUploadDialog">取消</el-button>
        <el-button type="primary" @click="submitUpload">确定</el-button>
      </template>
    </el-dialog>

    <el-dialog title="签到二维码" v-model="qrDialogOpen" width="420px" append-to-body>
      <div v-if="qrState" style="text-align: center">
        <el-image
          v-if="qrState.image"
          :src="qrState.image"
          fit="contain"
          style="width: 260px; height: 260px; padding: 12px; border: 1px solid #ebeef5; border-radius: 12px; background: #fff"
        />
        <el-alert
          v-else
          :title="qrState.imageError || '二维码生成失败，请改用签到链接'"
          type="warning"
          :closable="false"
          show-icon
        />
        <div style="margin-top: 14px; color: #606266">学生扫码后会自动打开签到页并完成签到</div>
        <div style="margin-top: 8px; color: #e6a23c">剩余时间 {{ countdownText || "00:00" }}</div>
        <el-input
          :model-value="qrState.link"
          type="textarea"
          :rows="3"
          readonly
          style="margin-top: 14px"
        />
      </div>
      <template #footer>
        <el-button @click="copyQrLink">复制签到链接</el-button>
        <el-button type="primary" :loading="qrLoading" @click="handleGenerateQr({ silent: true })">重新生成</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup name="TeachingTeacherAttendance">
import { ElMessageBox } from "element-plus";
import { listMyTask } from "@/api/teaching/teacher";
import {
  startSign,
  getSignState,
  listAttendance,
  updateAttendance,
  getAttendanceStats,
  getAttendanceAnomalyAnalysis,
  generateAttendanceQr,
} from "@/api/teaching/attendance";
import { getToken } from "@/utils/auth";
import { createQrCodeDataUrl } from "@/utils/qrCode";
import GesturePattern from "@/components/GesturePattern/index.vue";

const { proxy } = getCurrentInstance();

const taskList = ref([]);
const taskLoading = ref(false);
const currentTask = ref(null);
const week = ref(undefined);
const signMode = ref("code");
const gestureDraft = ref("");
const attendanceDate = ref("");

const signState = ref(null);
const countdown = ref(0);
const countdownText = ref("");
const qrState = ref(null);
const qrDialogOpen = ref(false);
const qrLoading = ref(false);
let timer = null;

const attList = ref([]);
const attLoading = ref(false);
const attendanceStats = ref(defaultAttendanceStats());
const analysisLoading = ref(false);
const analysisData = ref(defaultAnalysisData());

const uploadRef = ref(null);
const selectedUploadFile = ref(null);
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

const signModeOptions = [
  { value: "code", label: "签到码" },
  { value: "qr", label: "二维码" },
  { value: "gesture", label: "手势" },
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

function modeLabel(mode) {
  return (
    {
      code: "签到码",
      qr: "二维码",
      gesture: "手势",
    }[String(mode)] || "签到码"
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
      fetchAttendanceAnalysis();
    })
    .finally(() => {
      taskLoading.value = false;
    });
}

function handleTaskChange(row) {
  if (!row) return;
  currentTask.value = row;
  signState.value = null;
  signMode.value = "code";
  clearGestureDraft();
  resetQrState();
  clearTimer();
  attendanceStats.value = defaultAttendanceStats();
  analysisData.value = defaultAnalysisData();
  checkSignState();
  fetchAttendanceAnalysis();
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
      signMode.value = res.data.mode || "code";
      gestureDraft.value = res.data.mode === "gesture" ? (res.data.gesture || "") : "";
      if (!week.value && res.data.week) {
        week.value = res.data.week;
      }
      startCountdown(res.data.ttl > 0 ? res.data.ttl : 600);
      if (res.data.mode === "qr") {
        handleGenerateQr({ silent: true });
      } else {
        resetQrState();
      }
    } else {
      signState.value = null;
      signMode.value = "code";
      clearGestureDraft();
      resetQrState();
      clearTimer();
    }
  });
}

function handleStartSign() {
  if (!currentTask.value || !week.value) {
    proxy.$modal.msgError("请先选择课程和周次");
    return;
  }
  if (signMode.value === "gesture" && gestureDraft.value.length < 4) {
    proxy.$modal.msgError("请先绘制至少 4 个点的签到手势");
    return;
  }

  const payload = {
    taskId: currentTask.value.id,
    week: week.value,
    signMode: signMode.value,
  };
  if (signMode.value === "gesture") {
    payload.gesture = gestureDraft.value;
  }

  startSign(payload).then((res) => {
    proxy.$modal.msgSuccess("签到已发起");
    signState.value = res.data;
    signMode.value = res.data.mode || signMode.value;
    gestureDraft.value = res.data.mode === "gesture" ? (res.data.gesture || gestureDraft.value) : "";
    startCountdown(res.data.timeout || 600);
    if (res.data.mode === "qr") {
      handleGenerateQr({ silent: true }).finally(() => {
        getAttList();
      });
      return;
    }
    resetQrState();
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
      resetQrState();
      clearGestureDraft();
      countdownText.value = "00:00";
      return;
    }
    updateCountdownText();
  }, 1000);
}

function clearGestureDraft() {
  gestureDraft.value = "";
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

function buildQrLink(token) {
  const baseUrl = window.location.href.split("#")[0];
  return `${baseUrl}#/a?t=${token}`;
}

function resetQrState() {
  qrState.value = null;
  qrDialogOpen.value = false;
}

function handleGenerateQr(options = {}) {
  const { silent = false } = options;
  if (!currentTask.value) {
    if (!silent) {
      proxy.$modal.msgError("请先选择课程");
    }
    return Promise.resolve();
  }
  if (!signState.value) {
    if (!silent) {
      proxy.$modal.msgError("请先发起签到");
    }
    return Promise.resolve();
  }
  if (signState.value.mode !== "qr") {
    if (!silent) {
      proxy.$modal.msgError("当前签到方式不是二维码");
    }
    return Promise.resolve();
  }

  qrLoading.value = true;
  return generateAttendanceQr({ taskId: currentTask.value.id })
    .then((res) => {
      const token = res?.data?.token;
      if (!token) {
        return;
      }

      const link = buildQrLink(token);
      let image = "";
      let imageError = "";
      try {
        image = createQrCodeDataUrl(link);
      } catch (error) {
        imageError = error?.message || "二维码生成失败，请改用签到链接";
      }

      qrState.value = {
        token,
        expire_seconds: res?.data?.expire_seconds || countdown.value || 600,
        link,
        image,
        imageError,
      };
      qrDialogOpen.value = true;

      if (!silent) {
        proxy.$modal.msgSuccess("二维码已生成");
      }
    })
    .catch((error) => {
      if (!silent) {
        return Promise.reject(error);
      }
      return null;
    })
    .finally(() => {
      qrLoading.value = false;
    });
}

async function copyQrLink() {
  if (!qrState.value?.link) {
    proxy.$modal.msgError("暂无可复制的签到链接");
    return;
  }

  try {
    await navigator.clipboard.writeText(qrState.value.link);
    proxy.$modal.msgSuccess("签到链接已复制");
  } catch (error) {
    proxy.$modal.msgError("复制失败，请手动复制");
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

function defaultAnalysisData() {
  return {
    generated_at: "",
    overview: {
      analyzed_students: 0,
      high_risk_students: 0,
      warning_count: 0,
    },
    warnings: [],
    high_risk_students: [],
    risk_forecast: [],
  };
}

function analysisLevelType(level) {
  return (
    {
      high: "danger",
      medium: "warning",
      low: "info",
    }[String(level)] || "info"
  );
}

function formatPercent(value) {
  const num = Number(value || 0);
  return `${num.toFixed(1)}%`;
}

function buildAttendanceQuery() {
  return {
    taskId: currentTask.value?.id,
    week: week.value,
    date: attendanceDate.value || undefined,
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

function fetchAttendanceAnalysis() {
  if (!currentTask.value?.id) {
    analysisData.value = defaultAnalysisData();
    return;
  }
  const query = buildAttendanceQuery();
  analysisLoading.value = true;
  getAttendanceAnomalyAnalysis({
    taskId: currentTask.value.id,
    lookbackDays: 120,
    week: query.week,
    date: query.date,
  })
    .then((res) => {
      const raw = res.data || {};
      const defaults = defaultAnalysisData();
      analysisData.value = {
        ...defaults,
        ...raw,
        overview: {
          ...defaults.overview,
          ...(raw.overview || {}),
        },
        warnings: Array.isArray(raw.warnings) ? raw.warnings : [],
        high_risk_students: Array.isArray(raw.high_risk_students) ? raw.high_risk_students : [],
        risk_forecast: Array.isArray(raw.risk_forecast) ? raw.risk_forecast : [],
      };
    })
    .catch(() => {
      analysisData.value = defaultAnalysisData();
    })
    .finally(() => {
      analysisLoading.value = false;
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
      fetchAttendanceAnalysis();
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
    fetchAttendanceAnalysis();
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
    date: query.date || buildTodayStr(),
    week: week.value,
  };
  upload.headers = { Authorization: "Bearer " + getToken() };
  clearUploadSelection();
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

function handleUploadFileChange(file) {
  selectedUploadFile.value = file?.raw || null;
  const fileName = String(file?.name || "").toLowerCase();
  if (fileName.includes("attendance_report")) {
    proxy.$modal.msgWarning("当前选择的是导出报表文件，导入请使用模板文件或包含学号、姓名、状态列的 Excel");
  }
}

function handleUploadFileRemove() {
  selectedUploadFile.value = null;
}

function clearUploadSelection() {
  selectedUploadFile.value = null;
  if (uploadRef.value) {
    uploadRef.value.clearFiles();
  }
}

function closeUploadDialog() {
  upload.open = false;
  clearUploadSelection();
}

function submitUpload() {
  if (!selectedUploadFile.value) {
    proxy.$modal.msgError("请先选择 Excel 文件");
    return;
  }
  uploadRef.value.submit();
}

function handleUploadSuccess(res) {
  if (res.code !== 200) {
    proxy.$modal.msgError(res.msg || "导入失败");
    return;
  }

  upload.open = false;
  clearUploadSelection();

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

watch(signMode, (value) => {
  if (value !== "gesture" && !signState.value) {
    clearGestureDraft();
  }
});

watch([week, attendanceDate], ([currentWeek, currentDate], [prevWeek]) => {
  if (!currentTask.value) {
    return;
  }
  if (currentWeek !== prevWeek && currentDate) {
    attendanceDate.value = "";
    return;
  }
  if (!currentWeek) {
    attList.value = [];
    attendanceStats.value = defaultAttendanceStats();
    return;
  }
  getAttList();
});

onBeforeUnmount(() => {
  clearTimer();
});

getTaskList();
</script>
