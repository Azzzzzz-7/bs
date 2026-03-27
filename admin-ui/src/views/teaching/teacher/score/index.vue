<template>
  <div class="app-container">
    <el-card shadow="never" class="mb8">
      <el-descriptions :column="3" border>
        <el-descriptions-item label="当前课程">
          <el-tag type="primary" size="large">{{ courseName || '--' }}</el-tag>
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

    <el-card shadow="never" class="mb8" v-loading="intelligenceLoading">
      <template #header>
        <div style="display: flex; justify-content: space-between; align-items: center; gap: 12px">
          <span>学生成绩智能预测与分析</span>
          <div style="display: flex; gap: 8px; align-items: center">
            <el-tag type="info">回归: {{ intelligenceData.model.regressionModel }}</el-tag>
            <el-tag type="warning">分类: {{ intelligenceData.model.classificationModel }}</el-tag>
            <el-button type="primary" plain icon="Refresh" @click="loadIntelligence">刷新分析</el-button>
          </div>
        </div>
      </template>

      <el-row :gutter="16" class="mb8">
        <el-col :span="6">
          <el-card shadow="hover" body-style="padding: 14px">
            <div style="color: #909399; font-size: 13px">平均达标概率</div>
            <div style="margin-top: 8px; font-size: 24px; font-weight: 700; color: #67C23A">
              {{ intelligenceData.summary.avgPassProbability == null ? '--' : intelligenceData.summary.avgPassProbability + '%' }}
            </div>
          </el-card>
        </el-col>
        <el-col :span="6">
          <el-card shadow="hover" body-style="padding: 14px">
            <div style="color: #909399; font-size: 13px">预测达标人数</div>
            <div style="margin-top: 8px; font-size: 24px; font-weight: 700; color: #409EFF">
              {{ intelligenceData.summary.predictedPassCount || 0 }}/{{ intelligenceData.summary.sampleSize || 0 }}
            </div>
          </el-card>
        </el-col>
        <el-col :span="6">
          <el-card shadow="hover" body-style="padding: 14px">
            <div style="color: #909399; font-size: 13px">风险学生数</div>
            <div style="margin-top: 8px; font-size: 24px; font-weight: 700; color: #F56C6C">
              {{ intelligenceData.summary.riskStudentCount || 0 }}
            </div>
          </el-card>
        </el-col>
        <el-col :span="6">
          <el-card shadow="hover" body-style="padding: 14px">
            <div style="color: #909399; font-size: 13px">波动学生数</div>
            <div style="margin-top: 8px; font-size: 24px; font-weight: 700; color: #E6A23C">
              {{ intelligenceData.summary.volatileStudentCount || 0 }}
            </div>
          </el-card>
        </el-col>
      </el-row>

      <el-table :data="intelligenceData.riskStudents" border stripe size="small" class="mb8">
        <el-table-column type="index" width="55" align="center" label="#" />
        <el-table-column prop="studentName" label="学生" min-width="120" />
        <el-table-column prop="predictedScore" label="预测分" width="92" align="center" />
        <el-table-column prop="passProbability" label="达标概率" width="96" align="center">
          <template #default="scope">{{ scope.row.passProbability }}%</template>
        </el-table-column>
        <el-table-column label="风险等级" width="96" align="center">
          <template #default="scope">
            <el-tag :type="riskMeta(scope.row.riskLevel).type">{{ riskMeta(scope.row.riskLevel).text }}</el-tag>
          </template>
        </el-table-column>
        <el-table-column prop="volatility" label="波动值" width="90" align="center" />
        <el-table-column prop="riskReasons" label="风险原因" min-width="240">
          <template #default="scope">
            <span>{{ (scope.row.riskReasons || []).join('；') || '--' }}</span>
          </template>
        </el-table-column>
        <el-table-column prop="advice" label="个性化辅导建议" min-width="320" show-overflow-tooltip />
      </el-table>

      <el-row :gutter="16">
        <el-col :span="12">
          <el-card shadow="never" body-style="padding: 14px; min-height: 220px">
            <template #header>
              <div style="display:flex; justify-content: space-between; align-items: center;">
                <span>课程成绩分布合理性</span>
                <el-tag type="info">{{ intelligenceData.distribution.source || 'none' }}</el-tag>
              </div>
            </template>
            <div style="display: flex; gap: 10px; margin-bottom: 12px; flex-wrap: wrap">
              <el-tag type="success">均分 {{ intelligenceData.distribution.avg ?? '--' }}</el-tag>
              <el-tag type="primary">及格率 {{ intelligenceData.distribution.passRate == null ? '--' : intelligenceData.distribution.passRate + '%' }}</el-tag>
              <el-tag type="warning">标准差 {{ intelligenceData.distribution.std ?? '--' }}</el-tag>
            </div>
            <div style="display: flex; gap: 8px; flex-wrap: wrap; margin-bottom: 10px">
              <el-tag v-for="item in distributionBands" :key="item.label" :type="item.type">
                {{ item.label }}: {{ item.count }}人 ({{ item.rate }}%)
              </el-tag>
            </div>
            <div style="line-height: 1.9; color: #606266">
              <div v-for="(tip, idx) in intelligenceData.distribution.recommendations" :key="idx">{{ idx + 1 }}. {{ tip }}</div>
            </div>
          </el-card>
        </el-col>
        <el-col :span="12">
          <el-card shadow="never" body-style="padding: 14px; min-height: 220px">
            <template #header>
              <span>薄弱知识点洞察</span>
            </template>
            <div v-if="!intelligenceData.weakKnowledgePoints.length" style="color: #909399">
              暂未识别到明显薄弱知识点。
            </div>
            <div v-else style="display: flex; flex-direction: column; gap: 10px">
              <el-card
                v-for="point in intelligenceData.weakKnowledgePoints"
                :key="point.homeworkId"
                shadow="hover"
                body-style="padding: 10px"
              >
                <div style="display: flex; justify-content: space-between; gap: 10px; margin-bottom: 4px">
                  <strong>{{ point.title }}</strong>
                  <el-tag :type="point.level === 'high' ? 'danger' : 'warning'">
                    {{ point.level === 'high' ? '高优先' : '关注' }}
                  </el-tag>
                </div>
                <div style="font-size: 12px; color: #909399; margin-bottom: 4px">
                  得分率: {{ point.scoreRate == null ? '--' : point.scoreRate + '%' }} ｜ 提交率: {{ point.submitRate }}%
                </div>
                <div style="color: #606266">{{ point.message }}</div>
              </el-card>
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
            {{ scope.row._total ?? scope.row.totalScore ?? '--' }}
          </span>
        </template>
      </el-table-column>
    </el-table>

    <div style="margin-top: 20px; text-align: center;">
      <el-button type="primary" size="large" icon="Check" :loading="submitting" @click="handleSubmit">
        保存全部成绩
      </el-button>
      <el-button type="success" size="large" icon="DataAnalysis" :loading="intelligenceLoading" @click="loadIntelligence">
        重新智能分析
      </el-button>
      <el-button type="warning" size="large" icon="Download" @click="handleExport" v-hasPermi="['teaching:teacher:score:export']">导出成绩</el-button>
      <el-button size="large" @click="goBack">返回</el-button>
    </div>
  </div>
</template>

<script setup name="TeachingTeacherScore">
import { getTaskStudents, submitScore, getScoreIntelligence } from "@/api/teaching/teacher";

const route = useRoute();
const router = useRouter();
const { proxy } = getCurrentInstance();

const taskId = ref(route.query.taskId || '');
const courseName = ref(route.query.courseName || '');
const dataList = ref([]);
const loading = ref(true);
const submitting = ref(false);
const dirty = ref(false);

const intelligenceLoading = ref(false);

function createDefaultIntelligenceData() {
  return {
    summary: {
      passLine: 60,
      sampleSize: 0,
      avgPassProbability: null,
      predictedPassCount: 0,
      riskStudentCount: 0,
      highRiskCount: 0,
      volatileStudentCount: 0,
    },
    model: {
      regressionModel: '--',
      classificationModel: '--',
      trainingSamples: 0,
      positiveSamples: 0,
      modelReady: false,
    },
    distribution: {
      source: 'none',
      sampleSize: 0,
      actualScoreCount: 0,
      avg: null,
      passRate: null,
      std: null,
      bins: {},
      recommendations: [],
    },
    riskStudents: [],
    weakKnowledgePoints: [],
    students: [],
  };
}

const intelligenceData = ref(createDefaultIntelligenceData());

function normalizeIntelligenceData(payload) {
  const defaults = createDefaultIntelligenceData();
  if (!payload || typeof payload !== 'object') {
    return defaults;
  }
  return {
    ...defaults,
    ...payload,
    summary: { ...defaults.summary, ...(payload.summary || {}) },
    model: { ...defaults.model, ...(payload.model || {}) },
    distribution: { ...defaults.distribution, ...(payload.distribution || {}) },
    riskStudents: Array.isArray(payload.riskStudents) ? payload.riskStudents : [],
    weakKnowledgePoints: Array.isArray(payload.weakKnowledgePoints) ? payload.weakKnowledgePoints : [],
    students: Array.isArray(payload.students) ? payload.students : [],
  };
}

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

const distributionBands = computed(() => {
  const bins = intelligenceData.value.distribution?.bins || {};
  const config = [
    { label: '90-100', type: 'success' },
    { label: '80-89', type: '' },
    { label: '70-79', type: 'warning' },
    { label: '60-69', type: 'info' },
    { label: '0-59', type: 'danger' },
  ];
  return config.map((item) => ({
    label: item.label,
    type: item.type,
    count: bins[item.label]?.count || 0,
    rate: bins[item.label]?.rate || 0,
  }));
});

function riskMeta(level) {
  if (level === 'high') {
    return { text: '高风险', type: 'danger' };
  }
  if (level === 'medium') {
    return { text: '中风险', type: 'warning' };
  }
  return { text: '低风险', type: 'success' };
}

function getList() {
  if (!taskId.value) {
    loading.value = false;
    router.replace('/teacher/task');
    return;
  }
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
    loadIntelligence();
  }).catch(() => {
    loading.value = false;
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

function loadIntelligence() {
  if (!taskId.value) {
    intelligenceData.value = createDefaultIntelligenceData();
    return;
  }
  intelligenceLoading.value = true;
  getScoreIntelligence({ taskId: taskId.value }).then((res) => {
    const raw = res?.data;
    const payload = (raw && typeof raw === 'object' && !Array.isArray(raw))
      ? (
          (raw.summary || raw.model || raw.distribution || Array.isArray(raw.students))
            ? raw
            : (raw.data || {})
        )
      : {};
    intelligenceData.value = normalizeIntelligenceData(payload);
    intelligenceLoading.value = false;
  }).catch(() => {
    intelligenceData.value = createDefaultIntelligenceData();
    intelligenceLoading.value = false;
  });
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
