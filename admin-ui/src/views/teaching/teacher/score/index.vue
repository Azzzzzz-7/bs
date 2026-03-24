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
