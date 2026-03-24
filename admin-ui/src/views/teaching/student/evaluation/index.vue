<template>
  <div class="app-container" v-loading="loading">
    <el-row :gutter="16" class="mb16">
      <el-col :xs="12" :sm="12" :md="6">
        <el-card shadow="hover" class="stat-card">
          <div class="stat-value">{{ evaluationList.length }}</div>
          <div class="stat-label">已评价课程</div>
        </el-card>
      </el-col>
      <el-col :xs="12" :sm="12" :md="6">
        <el-card shadow="hover" class="stat-card">
          <div class="stat-value">{{ pendingTasks.length }}</div>
          <div class="stat-label">待评价课程</div>
        </el-card>
      </el-col>
      <el-col :xs="12" :sm="12" :md="6">
        <el-card shadow="hover" class="stat-card positive">
          <div class="stat-value">{{ sentimentSummary.positive }}</div>
          <div class="stat-label">积极评价</div>
        </el-card>
      </el-col>
      <el-col :xs="12" :sm="12" :md="6">
        <el-card shadow="hover" class="stat-card danger">
          <div class="stat-value">{{ sentimentSummary.negative }}</div>
          <div class="stat-label">消极评价</div>
        </el-card>
      </el-col>
    </el-row>

    <el-row :gutter="16">
      <el-col :xs="24" :lg="9">
        <el-card shadow="never">
          <template #header>
            <div class="section-header">
              <span>待评价课程</span>
              <el-tag type="warning" effect="plain">{{ pendingTasks.length }} 门待处理</el-tag>
            </div>
          </template>

          <div v-if="pendingTasks.length" class="course-list">
            <div v-for="item in pendingTasks" :key="item.id" class="course-item">
              <div>
                <div class="course-title">{{ item.course_name }}</div>
                <div class="course-meta">{{ item.teacher_name }} · {{ item.semester }}</div>
              </div>
              <el-button size="small" type="primary" plain @click="openDialog(item)">去评价</el-button>
            </div>
          </div>
          <el-empty v-else description="当前没有待评价课程" />
        </el-card>
      </el-col>

      <el-col :xs="24" :lg="15">
        <el-card shadow="never">
          <template #header>
            <div class="section-header">
              <span>我的评价记录</span>
              <el-tag effect="plain">情感倾向：{{ dominantSentimentText }}</el-tag>
            </div>
          </template>

          <el-table v-if="evaluationList.length" :data="evaluationList" border stripe>
            <el-table-column type="index" label="序号" width="55" align="center" />
            <el-table-column label="课程" prop="course_name" min-width="160" />
            <el-table-column label="学期" prop="semester" width="100" align="center" />
            <el-table-column label="评分" width="140" align="center">
              <template #default="scope">
                <el-rate v-model="scope.row._score" disabled size="small" />
              </template>
            </el-table-column>
            <el-table-column label="评价内容" prop="comment" min-width="220" :show-overflow-tooltip="true" />
            <el-table-column label="情感分析" width="100" align="center">
              <template #default="scope">
                <el-tag :type="sentimentTag(scope.row.sentiment_label)">{{ sentimentText(scope.row.sentiment_label) }}</el-tag>
              </template>
            </el-table-column>
            <el-table-column label="时间" prop="create_time" width="170" align="center" />
          </el-table>
          <el-empty v-else description="还没有提交过课程评价" />
        </el-card>
      </el-col>
    </el-row>

    <el-dialog :title="dialogTitle" v-model="dialogOpen" width="560px" append-to-body>
      <el-form ref="formRef" :model="form" :rules="rules" label-width="88px">
        <el-form-item label="课程名称">
          <el-tag type="info">{{ currentTask?.course_name || '-' }}</el-tag>
        </el-form-item>
        <el-form-item label="授课教师">
          <span>{{ currentTask?.teacher_name || '-' }}</span>
        </el-form-item>
        <el-form-item label="评分" prop="score">
          <el-rate v-model="form.score" show-score />
        </el-form-item>
        <el-form-item label="匿名评价">
          <el-switch v-model="form.isAnonymous" />
        </el-form-item>
        <el-form-item label="评价内容" prop="comment">
          <el-input v-model="form.comment" type="textarea" :rows="5" placeholder="请输入你对课程内容、节奏、作业或资料的真实感受" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="dialogOpen = false">取消</el-button>
        <el-button type="primary" :loading="submitting" @click="submitForm">提交评价</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup name="TeachingStudentEvaluation">
import { listMyCourse, listStudentEvaluation, submitStudentEvaluation } from '@/api/teaching/student'

const route = useRoute()
const loading = ref(false)
const submitting = ref(false)
const dialogOpen = ref(false)
const dialogTitle = ref('课程评价')
const currentTask = ref(null)
const courseList = ref([])
const evaluationList = ref([])

const formRef = ref()
const form = reactive({
  taskId: undefined,
  score: 5,
  comment: '',
  isAnonymous: true,
})

const rules = {
  score: [{ required: true, message: '请先给课程评分', trigger: 'change' }],
  comment: [{ required: true, message: '请输入评价内容', trigger: 'blur' }],
}

const pendingTasks = computed(() => {
  const evaluated = new Set(evaluationList.value.map(item => item.task))
  return courseList.value.filter(item => !evaluated.has(item.task))
})

const sentimentSummary = computed(() => {
  return evaluationList.value.reduce((acc, item) => {
    const key = normalizeSentiment(item.sentiment_label)
    acc[key] += 1
    return acc
  }, { positive: 0, neutral: 0, negative: 0 })
})

const dominantSentimentText = computed(() => {
  const entries = Object.entries(sentimentSummary.value)
  if (!entries.some(([, count]) => count > 0)) return '暂无'
  const [label] = entries.sort((a, b) => b[1] - a[1])[0]
  return sentimentText(label)
})

function normalizeSentiment(label) {
  return {
    '0': 'negative',
    '1': 'neutral',
    '2': 'positive',
    negative: 'negative',
    neutral: 'neutral',
    positive: 'positive',
  }[String(label ?? '').trim().toLowerCase()] || 'neutral'
}

function sentimentText(label) {
  return { positive: '积极', neutral: '中性', negative: '消极' }[normalizeSentiment(label)] || '中性'
}

function sentimentTag(label) {
  return { positive: 'success', neutral: 'info', negative: 'danger' }[normalizeSentiment(label)] || 'info'
}

function loadPageData() {
  loading.value = true
  Promise.all([
    listMyCourse({ pageNum: 1, pageSize: 999 }),
    listStudentEvaluation({ pageNum: 1, pageSize: 999 }),
  ]).then(([courseRes, evalRes]) => {
    courseList.value = courseRes.data.data || []
    evaluationList.value = (evalRes.data.data || []).map(item => ({
      ...item,
      _score: Number(item.score) || 0,
      sentiment_label: normalizeSentiment(item.sentiment_label),
    }))
    autoOpenFromQuery()
  }).finally(() => {
    loading.value = false
  })
}

function autoOpenFromQuery() {
  const taskId = Number(route.query.taskId)
  if (!taskId) return
  const target = pendingTasks.value.find(item => Number(item.task) === taskId)
  if (target) {
    openDialog(target)
  }
}

function openDialog(row) {
  currentTask.value = row
  dialogTitle.value = `${row.course_name} - 课程评价`
  form.taskId = row.task
  form.score = 5
  form.comment = ''
  form.isAnonymous = true
  dialogOpen.value = true
}

function submitForm() {
  formRef.value.validate(valid => {
    if (!valid) return
    submitting.value = true
    submitStudentEvaluation({
      taskId: form.taskId,
      score: form.score,
      comment: form.comment,
      isAnonymous: form.isAnonymous,
    }).then(() => {
      dialogOpen.value = false
      loadPageData()
    }).finally(() => {
      submitting.value = false
    })
  })
}

onMounted(() => {
  loadPageData()
})
</script>

<style scoped lang="scss">
.mb16 {
  margin-bottom: 16px;
}

.stat-card {
  text-align: center;
}

.stat-value {
  font-size: 30px;
  font-weight: 700;
  color: #111827;
}

.stat-label {
  margin-top: 8px;
  color: #6b7280;
  font-size: 13px;
}

.stat-card.positive .stat-value {
  color: #16a34a;
}

.stat-card.danger .stat-value {
  color: #dc2626;
}

.section-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
}

.course-list {
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.course-item {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  padding: 14px;
  border-radius: 16px;
  background: #f8fafc;
}

.course-title {
  font-size: 14px;
  font-weight: 600;
  color: #111827;
}

.course-meta {
  margin-top: 4px;
  color: #6b7280;
  font-size: 12px;
}
</style>
