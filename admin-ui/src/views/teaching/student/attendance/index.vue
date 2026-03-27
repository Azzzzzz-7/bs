<template>
  <div class="app-container">
    <el-alert
      v-if="qrNotice.text"
      :title="qrNotice.text"
      :type="qrNotice.type"
      show-icon
      class="mb8"
      @close="clearQrNotice"
    />

    <el-card v-if="studentWarningData.warnings.length > 0" shadow="never" class="mb8" v-loading="warningLoading">
      <template #header>
        <div style="display: flex; align-items: center; justify-content: space-between">
          <span>系统预警（先于教师提醒）</span>
          <el-tag :type="studentWarningData.overall_level === 'high' ? 'danger' : studentWarningData.overall_level === 'medium' ? 'warning' : 'info'">
            {{ studentWarningData.overall_level === "high" ? "高风险" : studentWarningData.overall_level === "medium" ? "中风险" : "提醒" }}
          </el-tag>
        </div>
      </template>
      <el-alert
        v-for="(item, index) in studentWarningData.warnings"
        :key="`${item.task_id}-${index}`"
        :title="item.message"
        :description="item.suggestion"
        :type="warningAlertType(item.level)"
        :closable="false"
        show-icon
        style="margin-bottom: 8px"
      />
    </el-card>

    <el-card shadow="never" class="mb8">
      <template #header><span>立即签到</span></template>

      <el-form :inline="true" label-width="80px">
        <el-form-item label="选择课程">
          <el-select v-model="signForm.taskId" placeholder="请选择课程" style="width: 260px" filterable @change="handleTaskChange">
            <el-option
              v-for="item in courseList"
              :key="item.task"
              :label="`${item.course_name} (${item.semester})`"
              :value="item.task"
            />
          </el-select>
        </el-form-item>
        <el-form-item>
          <el-button icon="Refresh" :loading="stateLoading" :disabled="!signForm.taskId" @click="refreshSignState()">
            刷新签到状态
          </el-button>
        </el-form-item>
      </el-form>

      <el-alert
        v-if="activeSignState"
        :title="`老师当前开启的是${modeLabel(activeSignState.mode)}签到`"
        type="success"
        :closable="false"
        show-icon
        class="mb8"
      />
      <el-alert
        v-else
        title="当前课程暂无进行中的签到，请等老师发起后再操作"
        type="info"
        :closable="false"
        show-icon
        class="mb8"
      />

      <template v-if="activeSignState?.mode === 'code'">
        <el-form :inline="true" :model="signForm" label-width="80px">
          <el-form-item label="签到码">
            <el-input v-model="signForm.code" placeholder="输入4位签到码" maxlength="4" style="width: 180px" />
          </el-form-item>
          <el-form-item>
            <el-button type="success" icon="Check" :loading="signing" @click="handleCodeSign">立即签到</el-button>
          </el-form-item>
        </el-form>
      </template>

      <template v-else-if="activeSignState?.mode === 'gesture'">
        <div style="display: flex; flex-wrap: wrap; gap: 20px; align-items: center">
          <div>
            <GesturePattern v-model="gestureValue" :disabled="signing" />
          </div>
          <div style="min-width: 220px">
            <div style="font-size: 14px; color: #606266; margin-bottom: 10px">请按照老师展示的九宫格手势进行绘制后签到</div>
            <div style="font-size: 13px; color: #909399; margin-bottom: 16px">当前已绘制 {{ gestureValue.length }} 个点</div>
            <el-button plain @click="clearGesture">重绘手势</el-button>
            <el-button type="success" icon="Check" :loading="signing" @click="handleGestureSign">手势签到</el-button>
          </div>
        </div>
      </template>

      <template v-else-if="activeSignState?.mode === 'qr'">
        <el-alert
          title="当前为二维码签到，请直接扫描老师展示的二维码完成签到"
          type="warning"
          :closable="false"
          show-icon
        />
      </template>
    </el-card>

    <el-card shadow="never">
      <template #header>
        <div style="display: flex; justify-content: space-between; align-items: center">
          <span>我的考勤记录</span>
          <el-select v-model="queryParams.taskId" placeholder="筛选课程" clearable style="width: 240px" @change="handleQuery">
            <el-option v-for="item in courseList" :key="item.task" :label="item.course_name" :value="item.task" />
          </el-select>
        </div>
      </template>

      <el-table v-loading="loading" :data="dataList" border stripe>
        <el-table-column type="index" label="序号" width="55" align="center" />
        <el-table-column label="课程名称" align="center" prop="course_name" :show-overflow-tooltip="true" />
        <el-table-column label="学期" align="center" prop="semester" width="110" />
        <el-table-column label="周次" align="center" prop="week" width="80" />
        <el-table-column label="考勤日期" align="center" prop="date" width="120" />
        <el-table-column label="签到时间" align="center" prop="sign_time" width="170" />
        <el-table-column label="状态" align="center" width="100">
          <template #default="scope">
            <el-tag :type="statusTagType(scope.row.status)">{{ statusLabel(scope.row.status) }}</el-tag>
          </template>
        </el-table-column>
      </el-table>

      <pagination
        v-show="total > 0"
        :total="total"
        v-model:page="queryParams.pageNum"
        v-model:limit="queryParams.pageSize"
        @pagination="getList"
      />
    </el-card>
  </div>
</template>

<script setup name="TeachingStudentAttendance">
import GesturePattern from "@/components/GesturePattern/index.vue";
import { listMyCourse } from "@/api/teaching/student";
import { studentSign, getMyAttendance, getStudentSignState, scanAttendanceQr, getStudentAttendanceWarning } from "@/api/teaching/attendance";

const { proxy } = getCurrentInstance();
const route = useRoute();
const router = useRouter();

const courseList = ref([]);
const signForm = reactive({ taskId: undefined, code: "" });
const gestureValue = ref("");
const activeSignState = ref(null);
const stateLoading = ref(false);
const signing = ref(false);
const handledQrToken = ref("");
const qrNotice = reactive({ type: "info", text: "" });
const studentWarningData = ref(defaultStudentWarningData());
const warningLoading = ref(false);

const dataList = ref([]);
const loading = ref(true);
const total = ref(0);
const queryParams = reactive({ pageNum: 1, pageSize: 10, taskId: undefined });

let signStateTimer = null;

function statusLabel(val) {
  const map = { "1": "出勤", "2": "迟到", "3": "早退", "4": "旷课", "5": "请假" };
  return map[String(val)] || val;
}

function statusTagType(val) {
  const map = { "1": "success", "2": "warning", "3": "", "4": "danger", "5": "info" };
  return map[String(val)] || "info";
}

function modeLabel(mode) {
  return (
    {
      code: "签到码",
      qr: "二维码",
      gesture: "手势",
    }[String(mode)] || "签到"
  );
}

function defaultStudentWarningData() {
  return {
    overall_level: "low",
    warnings: [],
  };
}

function warningAlertType(level) {
  return (
    {
      high: "error",
      medium: "warning",
      low: "info",
    }[String(level)] || "info"
  );
}

function setQrNotice(type, text) {
  qrNotice.type = type;
  qrNotice.text = text;
}

function clearQrNotice() {
  qrNotice.text = "";
}

function normalizeQueryValue(value) {
  if (Array.isArray(value)) {
    return String(value[0] || "").trim();
  }
  return String(value || "").trim();
}

function clearGesture() {
  gestureValue.value = "";
}

function fetchStudentWarnings(silent = true) {
  const params = { lookbackDays: 60 };
  if (signForm.taskId) {
    params.taskId = signForm.taskId;
  }

  warningLoading.value = true;
  return getStudentAttendanceWarning(params)
    .then((res) => {
      const raw = res.data || {};
      studentWarningData.value = {
        overall_level: raw.overall_level || "low",
        warnings: Array.isArray(raw.warnings) ? raw.warnings : [],
      };
    })
    .catch((error) => {
      studentWarningData.value = defaultStudentWarningData();
      if (!silent) {
        return Promise.reject(error);
      }
      return null;
    })
    .finally(() => {
      warningLoading.value = false;
    });
}

function clearQrQuery() {
  const nextQuery = { ...route.query };
  delete nextQuery.signToken;
  delete nextQuery.t;
  handledQrToken.value = "";
  router.replace({ path: route.path, query: nextQuery }).catch(() => {});
}

function resetSignInputs() {
  signForm.code = "";
  clearGesture();
}

function getCourseList() {
  listMyCourse({ pageNum: 1, pageSize: 999 }).then((res) => {
    courseList.value = res.data.data || [];
    if (!signForm.taskId && courseList.value.length > 0) {
      signForm.taskId = courseList.value[0].task;
      queryParams.taskId = courseList.value[0].task;
      refreshSignState(true);
      fetchStudentWarnings(true);
      getList();
      return;
    }
    fetchStudentWarnings(true);
  });
}

function refreshSignState(silent = false) {
  if (!signForm.taskId) {
    activeSignState.value = null;
    resetSignInputs();
    return Promise.resolve();
  }

  stateLoading.value = true;
  return getStudentSignState({ taskId: signForm.taskId })
    .then((res) => {
      const nextState = res.data || null;
      const previousMode = activeSignState.value?.mode || "";
      activeSignState.value = nextState;
      if (!nextState || nextState.mode !== previousMode) {
        resetSignInputs();
      }
    })
    .catch((error) => {
      activeSignState.value = null;
      if (!silent) {
        return Promise.reject(error);
      }
      return null;
    })
    .finally(() => {
      stateLoading.value = false;
    });
}

function handleTaskChange() {
  queryParams.taskId = signForm.taskId;
  queryParams.pageNum = 1;
  resetSignInputs();
  refreshSignState(true);
  fetchStudentWarnings(true);
  getList();
}

function handleCodeSign() {
  if (!signForm.taskId) {
    proxy.$modal.msgWarning("请选择课程");
    return;
  }
  if (activeSignState.value?.mode !== "code") {
    proxy.$modal.msgWarning("请按照老师当前开启的签到方式操作");
    return;
  }
  if (!signForm.code || signForm.code.length !== 4) {
    proxy.$modal.msgWarning("请输入4位签到码");
    return;
  }

  signing.value = true;
  studentSign({ taskId: signForm.taskId, code: signForm.code })
    .then(() => {
      proxy.$modal.msgSuccess("签到成功");
      resetSignInputs();
      refreshSignState(true);
      fetchStudentWarnings(true);
      getList();
    })
    .finally(() => {
      signing.value = false;
    });
}

function handleGestureSign() {
  if (!signForm.taskId) {
    proxy.$modal.msgWarning("请选择课程");
    return;
  }
  if (activeSignState.value?.mode !== "gesture") {
    proxy.$modal.msgWarning("请按照老师当前开启的签到方式操作");
    return;
  }
  if (gestureValue.value.length < 4) {
    proxy.$modal.msgWarning("请至少连接4个点");
    return;
  }

  signing.value = true;
  studentSign({ taskId: signForm.taskId, gesture: gestureValue.value })
    .then(() => {
      proxy.$modal.msgSuccess("签到成功");
      resetSignInputs();
      refreshSignState(true);
      fetchStudentWarnings(true);
      getList();
    })
    .finally(() => {
      signing.value = false;
    });
}

function handleQrSign(token) {
  if (!token) {
    return;
  }

  signing.value = true;
  setQrNotice("info", "检测到二维码签到请求，正在签到...");
  scanAttendanceQr({ token })
    .then(() => {
      setQrNotice("success", "二维码签到成功");
      proxy.$modal.msgSuccess("二维码签到成功");
      refreshSignState(true);
      fetchStudentWarnings(true);
      getList();
    })
    .catch((error) => {
      setQrNotice("warning", error?.message || "二维码签到失败，请稍后重试");
    })
    .finally(() => {
      signing.value = false;
      clearQrQuery();
    });
}

function getList() {
  loading.value = true;
  getMyAttendance(queryParams)
    .then((res) => {
      dataList.value = res.data.data || [];
      total.value = res.data.total || 0;
    })
    .finally(() => {
      loading.value = false;
    });
}

function handleQuery() {
  queryParams.pageNum = 1;
  getList();
}

function startStatePolling() {
  stopStatePolling();
  signStateTimer = setInterval(() => {
    if (signForm.taskId && !signing.value) {
      refreshSignState(true);
    }
  }, 15000);
}

function stopStatePolling() {
  if (signStateTimer) {
    clearInterval(signStateTimer);
    signStateTimer = null;
  }
}

watch(
  () => normalizeQueryValue(route.query.t || route.query.signToken),
  (token) => {
    if (!token || token === handledQrToken.value) {
      return;
    }
    handledQrToken.value = token;
    handleQrSign(token);
  },
  { immediate: true }
);

onBeforeUnmount(() => {
  stopStatePolling();
});

getCourseList();
getList();
startStatePolling();
</script>
