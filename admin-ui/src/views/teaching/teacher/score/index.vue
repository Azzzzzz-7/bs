<template>
  <div class="app-container">
    <el-card shadow="never" class="mb8">
      <el-descriptions :column="3" border>
        <el-descriptions-item label="当前课程">
          <el-tag type="primary" size="large">{{ courseName || '—' }}</el-tag>
        </el-descriptions-item>
        <el-descriptions-item label="任务ID">{{ taskId }}</el-descriptions-item>
        <el-descriptions-item label="学生人数">{{ dataList.length }}</el-descriptions-item>
      </el-descriptions>
    </el-card>

    <el-card shadow="never" class="mb8">
      <template #header>
        <div style="display: flex; justify-content: space-between; align-items: center; gap: 12px">
          <span>成绩分布统计</span>
          <span style="font-size: 13px; color: #909399">基于当前页面已录入的总评成绩实时统计</span>
        </div>
      </template>

      <el-row :gutter="16" class="mb8">
        <el-col :span="8">
          <el-card shadow="hover" body-style="padding: 16px">
            <div style="color: #909399; font-size: 13px">已录入人数</div>
            <div style="margin-top: 8px; font-size: 28px; font-weight: 700; color: #303133">
              {{ scoreStats.recorded }}/{{ dataList.length }}
            </div>
          </el-card>
        </el-col>
        <el-col :span="8">
          <el-card shadow="hover" body-style="padding: 16px">
            <div style="color: #909399; font-size: 13px">平均分</div>
            <div style="margin-top: 8px; font-size: 28px; font-weight: 700; color: #409EFF">
              {{ scoreStats.avgText }}
            </div>
          </el-card>
        </el-col>
        <el-col :span="8">
          <el-card shadow="hover" body-style="padding: 16px">
            <div style="color: #909399; font-size: 13px">及格率</div>
            <div style="margin-top: 8px; font-size: 28px; font-weight: 700; color: #67C23A">
              {{ scoreStats.passRateText }}
            </div>
          </el-card>
        </el-col>
      </el-row>

      <el-row :gutter="12">
        <el-col v-for="item in scoreStats.bands" :key="item.key" :span="4">
          <el-card shadow="hover" body-style="padding: 14px">
            <div style="display: flex; align-items: center; justify-content: space-between; gap: 12px">
              <span style="font-size: 13px; color: #606266">{{ item.label }}</span>
              <el-tag :type="item.type">{{ item.count }}人</el-tag>
            </div>
          </el-card>
        </el-col>
      </el-row>
    </el-card>

    <el-table v-loading="loading" :data="dataList" border stripe>
      <el-table-column type="index" label="序号" width="60" align="center" />
      <el-table-column label="学号" align="center" prop="username" width="140" />
      <el-table-column label="姓名" align="center" prop="student_name" width="120" />
      <el-table-column label="平时成绩 (20%)" align="center" width="170">
        <template #default="scope">
          <el-input-number
            v-model="scope.row.dailyScore"
            :min="0" :max="100" :precision="1" :step="1" size="small"
            controls-position="right"
            @change="calcTotal(scope.row)"
          />
        </template>
      </el-table-column>
      <el-table-column label="期中成绩 (30%)" align="center" width="170">
        <template #default="scope">
          <el-input-number
            v-model="scope.row.midtermScore"
            :min="0" :max="100" :precision="1" :step="1" size="small"
            controls-position="right"
            @change="calcTotal(scope.row)"
          />
        </template>
      </el-table-column>
      <el-table-column label="期末成绩 (50%)" align="center" width="170">
        <template #default="scope">
          <el-input-number
            v-model="scope.row.examScore"
            :min="0" :max="100" :precision="1" :step="1" size="small"
            controls-position="right"
            @change="calcTotal(scope.row)"
          />
        </template>
      </el-table-column>
      <el-table-column label="总评成绩" align="center" width="120">
        <template #default="scope">
          <span :style="{ color: (scope.row._total ?? scope.row.totalScore) < 60 ? '#F56C6C' : '#67C23A', fontWeight: 'bold', fontSize: '15px' }">
            {{ scope.row._total ?? scope.row.totalScore ?? '—' }}
          </span>
        </template>
      </el-table-column>
    </el-table>

    <div style="margin-top: 20px; text-align: center;">
      <el-button type="primary" size="large" icon="Check" :loading="submitting" @click="handleSubmit">
        保存全部成绩
      </el-button>
      <el-button type="warning" size="large" icon="Download" @click="handleExport" v-hasPermi="['teaching:teacher:score:export']">导出成绩</el-button>
      <el-button size="large" @click="goBack">返回</el-button>
    </div>
  </div>
</template>

<script setup name="TeachingTeacherScore">
import { getTaskStudents, submitScore } from "@/api/teaching/teacher";

const route = useRoute();
const router = useRouter();
const { proxy } = getCurrentInstance();

const taskId = ref(route.query.taskId || '');
const courseName = ref(route.query.courseName || '');
const dataList = ref([]);
const loading = ref(true);
const submitting = ref(false);
const dirty = ref(false);

const scoreBandConfig = [
  { key: "90-100", label: "90-100", min: 90, max: 100, type: "success" },
  { key: "80-89", label: "80-89", min: 80, max: 90, type: "" },
  { key: "70-79", label: "70-79", min: 70, max: 80, type: "warning" },
  { key: "60-69", label: "60-69", min: 60, max: 70, type: "info" },
  { key: "0-59", label: "0-59", min: 0, max: 60, type: "danger" },
];

const scoreStats = computed(() => {
  const scores = dataList.value
    .map((row) => row._total ?? row.totalScore)
    .map((value) => {
      if (value === null || value === undefined || value === "") return null;
      const num = Number(value);
      return Number.isFinite(num) ? num : null;
    })
    .filter((value) => value !== null);

  const recorded = scores.length;
  const avg = recorded
    ? Math.round((scores.reduce((sum, score) => sum + score, 0) / recorded) * 100) / 100
    : null;
  const passCount = scores.filter((score) => score >= 60).length;
  const passRate = recorded ? Math.round((passCount / recorded) * 10000) / 100 : null;

  const bands = scoreBandConfig.map((item) => ({
    ...item,
    count: scores.filter((score) => {
      if (item.key === "90-100") {
        return score >= item.min && score <= item.max;
      }
      return score >= item.min && score < item.max;
    }).length,
  }));

  return {
    recorded,
    avgText: avg === null ? "--" : avg.toFixed(2),
    passRateText: passRate === null ? "--" : `${passRate.toFixed(2)}%`,
    bands,
  };
});

function getList() {
  if (!taskId.value) { loading.value = false; router.replace('/teacher/task'); return; }
  loading.value = true;
  getTaskStudents(taskId.value, { pageNum: 1, pageSize: 999 }).then(res => {
    loading.value = false;
    dataList.value = (res.data.data || []).map(row => {
      row.dailyScore = row.dailyScore != null ? Number(row.dailyScore) : null;
      row.midtermScore = row.midtermScore != null ? Number(row.midtermScore) : null;
      row.examScore = row.examScore != null ? Number(row.examScore) : null;
      row._total = null;
      calcTotal(row, false);
      return row;
    });
  });
}

function calcTotal(row, markDirty = true) {
  if (markDirty) dirty.value = true;
  if (row.dailyScore != null && row.midtermScore != null && row.examScore != null) {
    row._total = Math.round((row.dailyScore * 0.2 + row.midtermScore * 0.3 + row.examScore * 0.5) * 100) / 100;
  } else {
    row._total = null;
  }
}

function handleSubmit() {
  const studentScores = dataList.value
    .filter(r => r.dailyScore != null || r.midtermScore != null || r.examScore != null)
    .map(r => ({
      studentId: r.student_id,
      dailyScore: r.dailyScore,
      midtermScore: r.midtermScore,
      examScore: r.examScore
    }));

  if (!studentScores.length) {
    proxy.$modal.msgWarning("没有需要保存的成绩");
    return;
  }

  submitting.value = true;
  submitScore({ taskId: taskId.value, studentScores }).then(() => {
    proxy.$modal.msgSuccess("成绩保存成功");
    dirty.value = false;
    submitting.value = false;
    getList();
  }).catch(() => {
    submitting.value = false;
  });
}

function handleExport() {
  if (!taskId.value) {
    proxy.$modal.msgError("缺少任务信息");
    return;
  }
  proxy.download('teaching/teacher/score/export', { taskId: taskId.value }, `成绩单_${courseName.value || taskId.value}.xlsx`);
}

function goBack() {
  router.push('/teacher/task');
}

onBeforeRouteLeave((to, from, next) => {
  if (dirty.value) {
    proxy.$modal.confirm("成绩尚未保存，确认离开吗？").then(() => {
      next();
    }).catch(() => {
      next(false);
    });
  } else {
    next();
  }
});

getList();
</script>
