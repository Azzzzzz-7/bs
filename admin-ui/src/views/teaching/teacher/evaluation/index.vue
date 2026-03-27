<template>
  <div class="app-container teacher-evaluation-page">
    <el-row :gutter="20">
      <el-col :span="6">
        <el-card shadow="never">
          <template #header><span>我的课程</span></template>
          <el-table
            :data="taskList"
            highlight-current-row
            size="small"
            @current-change="handleTaskChange"
            v-loading="taskLoading"
          >
            <el-table-column label="课程" prop="course_name" :show-overflow-tooltip="true" />
            <el-table-column label="学期" prop="semester" width="80" />
          </el-table>
        </el-card>
      </el-col>

      <el-col :span="18">
        <el-card shadow="never">
          <template #header>
            <div class="page-header-row">
              <span>{{ currentTask ? currentTask.course_name + ' - 学生评价' : '请选择课程' }}</span>
              <div v-if="summary.count" class="header-score">
                <el-rate v-model="summary.avg" disabled show-score text-color="#ff9900" score-template="{value} 分" />
                <span class="header-score__text">共 {{ summary.count }} 条评价</span>
              </div>
            </div>
          </template>

          <el-empty v-if="!currentTask" description="请从左侧选择课程" />
          <template v-else>
            <el-row :gutter="16" class="mb12">
              <el-col :span="8" v-for="item in sentimentStats" :key="item.label">
                <el-card shadow="hover" class="sentiment-card">
                  <div class="sentiment-card__value" :style="{ color: item.color }">{{ item.count }}</div>
                  <div class="sentiment-card__label">{{ item.label }}</div>
                </el-card>
              </el-col>
            </el-row>

            <el-card shadow="never" class="report-card" v-loading="reportLoading">
              <template #header>
                <div class="report-header-row">
                  <div>
                    <div class="report-title">教学质量智能评估与优化建议</div>
                    <div class="report-subtitle">整合评教、成绩与作业数据，生成教学质量评估报告与可执行优化动作。</div>
                  </div>
                  <div class="report-actions">
                    <el-tag v-if="reportData?.generated_at" type="info">生成于 {{ reportData.generated_at }}</el-tag>
                    <el-button type="primary" plain icon="Refresh" @click="loadEvaluationReport">刷新报告</el-button>
                  </div>
                </div>
              </template>

              <template v-if="reportData">
                <el-row :gutter="12" class="mb12">
                  <el-col :span="6">
                    <el-card shadow="hover" class="overview-card">
                      <div class="overview-card__label">综合质量分</div>
                      <div class="overview-card__value overview-card__value--primary">{{ reportData.overview.overall_score ?? '--' }}</div>
                      <el-tag size="small" :type="overallLevelTag(reportData.overview.overall_level)">{{ reportData.overview.overall_level || '--' }}</el-tag>
                    </el-card>
                  </el-col>
                  <el-col :span="6">
                    <el-card shadow="hover" class="overview-card">
                      <div class="overview-card__label">评教均分</div>
                      <div class="overview-card__value">{{ reportData.overview.evaluation_avg ?? '--' }}</div>
                      <div class="overview-card__hint">样本 {{ reportData.overview.evaluation_count || 0 }} 条</div>
                    </el-card>
                  </el-col>
                  <el-col :span="6">
                    <el-card shadow="hover" class="overview-card">
                      <div class="overview-card__label">成绩及格率</div>
                      <div class="overview-card__value">{{ percentText(reportData.overview.pass_rate) }}</div>
                      <div class="overview-card__hint">均分 {{ reportData.overview.score_avg ?? '--' }}</div>
                    </el-card>
                  </el-col>
                  <el-col :span="6">
                    <el-card shadow="hover" class="overview-card">
                      <div class="overview-card__label">作业质量指数</div>
                      <div class="overview-card__value">{{ reportData.overview.homework_quality_index ?? '--' }}</div>
                      <div class="overview-card__hint">提交率 {{ percentText(reportData.homework_quality.submission_rate) }}</div>
                    </el-card>
                  </el-col>
                </el-row>

                <div class="report-summary mb12">{{ reportData.report_summary }}</div>

                <el-row :gutter="12" class="mb12">
                  <el-col :span="12">
                    <el-card shadow="never" class="keyword-card keyword-card--positive">
                      <template #header>
                        <div class="keyword-header">正向关键词</div>
                      </template>
                      <div v-if="!reportData.sentiment_keywords.positive.length" class="keyword-empty">暂无可识别关键词</div>
                      <div v-else class="keyword-list">
                        <el-tag v-for="item in reportData.sentiment_keywords.positive" :key="`pos-${item.keyword}`" type="success" effect="light">
                          {{ item.keyword }} ({{ item.count }})
                        </el-tag>
                      </div>
                    </el-card>
                  </el-col>
                  <el-col :span="12">
                    <el-card shadow="never" class="keyword-card keyword-card--negative">
                      <template #header>
                        <div class="keyword-header">负向关键词</div>
                      </template>
                      <div v-if="!reportData.sentiment_keywords.negative.length" class="keyword-empty">暂无明显负向关键词</div>
                      <div v-else class="keyword-list">
                        <el-tag v-for="item in reportData.sentiment_keywords.negative" :key="`neg-${item.keyword}`" type="danger" effect="light">
                          {{ item.keyword }} ({{ item.count }})
                        </el-tag>
                      </div>
                    </el-card>
                  </el-col>
                </el-row>

                <el-row :gutter="12" class="mb12">
                  <el-col :span="10">
                    <el-card shadow="never" class="diagnosis-card">
                      <template #header>
                        <span>评估诊断</span>
                      </template>
                      <div class="diagnosis-list">
                        <div v-for="(item, idx) in reportData.diagnosis" :key="`diag-${idx}`" class="diagnosis-item">
                          {{ idx + 1 }}. {{ item }}
                        </div>
                      </div>
                    </el-card>
                  </el-col>
                  <el-col :span="14">
                    <el-card shadow="never" class="recommendation-card">
                      <template #header>
                        <span>针对性优化建议</span>
                      </template>
                      <div v-if="!reportData.recommendations.length" class="keyword-empty">暂无建议</div>
                      <div v-else class="recommendation-list">
                        <div v-for="(item, idx) in reportData.recommendations" :key="`rec-${idx}`" class="recommendation-item">
                          <div class="recommendation-item__title-row">
                            <span class="recommendation-item__title">{{ idx + 1 }}. {{ item.title }}</span>
                            <el-tag size="small" :type="priorityTag(item.priority)">{{ priorityText(item.priority) }}</el-tag>
                          </div>
                          <div class="recommendation-item__reason">依据：{{ item.reason }}</div>
                          <div class="recommendation-item__action">建议：{{ item.action }}</div>
                          <div v-if="item.reference_case" class="recommendation-item__ref">案例参考：{{ item.reference_case }}</div>
                        </div>
                      </div>
                    </el-card>
                  </el-col>
                </el-row>

                <el-card shadow="never" class="case-card">
                  <template #header>
                    <span>同类课程优秀教学案例</span>
                  </template>
                  <el-empty v-if="!reportData.excellent_cases.length" description="暂无可参考案例" :image-size="64" />
                  <el-table v-else :data="reportData.excellent_cases" size="small" border stripe>
                    <el-table-column label="课程" prop="course_name" min-width="130" />
                    <el-table-column label="学期" prop="semester" width="100" align="center" />
                    <el-table-column label="教师" prop="teacher_name" width="100" align="center" />
                    <el-table-column label="评教均分" prop="evaluation_avg" width="100" align="center" />
                    <el-table-column label="及格率" width="100" align="center">
                      <template #default="scope">{{ percentText(scope.row.pass_rate) }}</template>
                    </el-table-column>
                    <el-table-column label="作业提交率" width="110" align="center">
                      <template #default="scope">{{ percentText(scope.row.homework_submission_rate) }}</template>
                    </el-table-column>
                    <el-table-column label="质量分" prop="quality_score" width="90" align="center" />
                    <el-table-column label="亮点" prop="highlight" min-width="220" :show-overflow-tooltip="true" />
                  </el-table>
                </el-card>
              </template>

              <el-empty v-else description="请点击“刷新报告”生成教学质量评估" :image-size="72" />
            </el-card>

            <el-table v-loading="loading" :data="dataList" border stripe class="mt12">
              <el-table-column type="index" label="序号" width="55" align="center" />
              <el-table-column label="评价人" align="center" width="110">
                <template #default="scope">
                  <span>{{ scope.row.is_anonymous ? '匿名学生' : scope.row.student_name }}</span>
                </template>
              </el-table-column>
              <el-table-column label="评分" align="center" width="160">
                <template #default="scope">
                  <el-rate v-model="scope.row._score" disabled size="small" />
                </template>
              </el-table-column>
              <el-table-column label="评价内容" prop="comment" :show-overflow-tooltip="true" />
              <el-table-column label="情感分析" align="center" width="100">
                <template #default="scope">
                  <el-tag :type="sentimentTag(scope.row.sentiment_label)">{{ sentimentText(scope.row.sentiment_label) }}</el-tag>
                </template>
              </el-table-column>
              <el-table-column label="评价时间" align="center" prop="create_time" width="170" />
            </el-table>

            <pagination
              v-show="total > 0"
              :total="total"
              v-model:page="queryParams.pageNum"
              v-model:limit="queryParams.pageSize"
              @pagination="getEvalList"
            />
          </template>
        </el-card>
      </el-col>
    </el-row>
  </div>
</template>

<script setup name="TeacherEvaluation">
import { listMyTask, listEvaluation, getTeacherEvaluationReport } from '@/api/teaching/teacher'

const taskList = ref([])
const taskLoading = ref(true)
const currentTask = ref(null)
const dataList = ref([])
const loading = ref(false)
const total = ref(0)
const queryParams = reactive({ pageNum: 1, pageSize: 10, taskId: undefined })

const summary = ref({ avg: 0, count: 0 })
const sentimentStats = ref([
  { label: '积极评价', count: 0, color: '#67C23A' },
  { label: '消极评价', count: 0, color: '#F56C6C' },
  { label: '中性评价', count: 0, color: '#909399' },
])

const reportLoading = ref(false)
const reportData = ref(null)

function normalizeSentiment(label) {
  const value = String(label ?? '').trim().toLowerCase()
  const mapping = {
    '0': 'negative',
    '1': 'neutral',
    '2': 'positive',
    negative: 'negative',
    neutral: 'neutral',
    positive: 'positive',
  }
  return mapping[value] || 'neutral'
}

function sentimentTag(s) {
  return { positive: 'success', negative: 'danger', neutral: 'info' }[normalizeSentiment(s)] || 'info'
}

function sentimentText(s) {
  return { positive: '积极', negative: '消极', neutral: '中性' }[normalizeSentiment(s)] || '中性'
}

function percentText(val) {
  if (val === null || val === undefined || val === '') return '--'
  const num = Number(val)
  if (!Number.isFinite(num)) return '--'
  return `${num}%`
}

function priorityTag(priority) {
  if (priority === 'high') return 'danger'
  if (priority === 'medium') return 'warning'
  return 'info'
}

function priorityText(priority) {
  if (priority === 'high') return '高优先级'
  if (priority === 'medium') return '中优先级'
  return '低优先级'
}

function overallLevelTag(level) {
  if (level === '优秀') return 'success'
  if (level === '良好') return 'primary'
  if (level === '中等') return 'warning'
  if (level === '待提升') return 'danger'
  return 'info'
}

function normalizeKeywordList(list) {
  if (!Array.isArray(list)) return []
  return list
    .map(item => ({
      keyword: item?.keyword || '',
      count: Number(item?.count) || 0,
    }))
    .filter(item => item.keyword)
}

function normalizeRecommendations(list) {
  if (!Array.isArray(list)) return []
  return list.map(item => ({
    priority: item?.priority || 'medium',
    title: item?.title || '教学优化建议',
    reason: item?.reason || '',
    action: item?.action || '',
    reference_case: item?.reference_case || '',
  }))
}

function normalizeCases(list) {
  if (!Array.isArray(list)) return []
  return list.map(item => ({
    course_name: item?.course_name || '--',
    semester: item?.semester || '--',
    teacher_name: item?.teacher_name || '--',
    evaluation_avg: item?.evaluation_avg ?? '--',
    pass_rate: item?.pass_rate ?? null,
    homework_submission_rate: item?.homework_submission_rate ?? null,
    quality_score: item?.quality_score ?? '--',
    highlight: item?.highlight || '',
  }))
}

function normalizeReport(raw) {
  if (!raw || typeof raw !== 'object') {
    return null
  }
  const overview = raw.overview || {}
  const homeworkQuality = raw.homework_quality || {}
  const keywords = raw.sentiment_keywords || {}

  return {
    generated_at: raw.generated_at || '',
    report_summary: raw.report_summary || '',
    overview: {
      overall_score: overview.overall_score ?? null,
      overall_level: overview.overall_level || '',
      evaluation_avg: overview.evaluation_avg ?? null,
      evaluation_count: Number(overview.evaluation_count) || 0,
      positive_rate: overview.positive_rate ?? null,
      negative_rate: overview.negative_rate ?? null,
      score_avg: overview.score_avg ?? null,
      pass_rate: overview.pass_rate ?? null,
      homework_quality_index: overview.homework_quality_index ?? null,
    },
    homework_quality: {
      submission_rate: homeworkQuality.submission_rate ?? null,
    },
    sentiment_keywords: {
      positive: normalizeKeywordList(keywords.positive),
      negative: normalizeKeywordList(keywords.negative),
    },
    diagnosis: Array.isArray(raw.diagnosis) ? raw.diagnosis : [],
    recommendations: normalizeRecommendations(raw.recommendations),
    excellent_cases: normalizeCases(raw.excellent_cases),
  }
}

function getTaskList() {
  taskLoading.value = true
  listMyTask({ pageNum: 1, pageSize: 999 }).then(res => {
    taskLoading.value = false
    taskList.value = res.data.data || []
  }).catch(() => {
    taskLoading.value = false
  })
}

function handleTaskChange(row) {
  if (!row) return
  currentTask.value = row
  queryParams.taskId = row.id
  queryParams.pageNum = 1
  getEvalList()
  loadEvaluationReport()
}

function getEvalList() {
  if (!queryParams.taskId) return
  loading.value = true
  listEvaluation(queryParams).then(res => {
    loading.value = false
    const payload = res.data || {}
    const list = payload.data || []
    const normalized = list.map(r => ({
      ...r,
      _score: Number(r.score) || 0,
      sentiment_label: normalizeSentiment(r.sentiment_label),
    }))
    dataList.value = normalized
    total.value = payload.total || 0
    if (payload.summary) {
      applySummary(payload.summary)
    } else if ((payload.total || 0) <= normalized.length) {
      calcSummary(normalized)
    } else {
      resetSummary(payload.total || 0)
    }
  }).catch(() => {
    loading.value = false
  })
}

function loadEvaluationReport() {
  if (!queryParams.taskId) {
    reportData.value = null
    return
  }
  reportLoading.value = true
  getTeacherEvaluationReport({ taskId: queryParams.taskId }).then(res => {
    reportLoading.value = false
    reportData.value = normalizeReport(res.data || {})
  }).catch(() => {
    reportLoading.value = false
    reportData.value = null
  })
}

function resetSummary(count = 0) {
  summary.value = { avg: 0, count: Number(count) || 0 }
  sentimentStats.value[0].count = 0
  sentimentStats.value[1].count = 0
  sentimentStats.value[2].count = 0
}

function applySummary(raw) {
  summary.value = {
    avg: Number(raw.avg) || 0,
    count: Number(raw.count) || 0,
  }
  sentimentStats.value[0].count = Number(raw.positive_count) || 0
  sentimentStats.value[1].count = Number(raw.negative_count) || 0
  sentimentStats.value[2].count = Number(raw.neutral_count) || 0
}

function calcSummary(list) {
  if (!list.length) {
    resetSummary(0)
    return
  }

  const avg = list.reduce((s, r) => s + (Number(r.score) || 0), 0) / list.length
  summary.value = { avg: Math.round(avg * 10) / 10, count: list.length }
  sentimentStats.value[0].count = list.filter(r => normalizeSentiment(r.sentiment_label) === 'positive').length
  sentimentStats.value[1].count = list.filter(r => normalizeSentiment(r.sentiment_label) === 'negative').length
  sentimentStats.value[2].count = list.filter(r => normalizeSentiment(r.sentiment_label) === 'neutral').length
}

getTaskList()
</script>

<style scoped>
.teacher-evaluation-page .page-header-row {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 12px;
}

.header-score {
  display: flex;
  align-items: center;
}

.header-score__text {
  margin-left: 8px;
  color: #909399;
  font-size: 13px;
}

.mb12 {
  margin-bottom: 12px;
}

.mt12 {
  margin-top: 12px;
}

.sentiment-card {
  text-align: center;
}

.sentiment-card__value {
  font-size: 24px;
  font-weight: 700;
}

.sentiment-card__label {
  font-size: 13px;
  color: #606266;
  margin-top: 4px;
}

.report-card {
  border: 1px solid #ebeef5;
}

.report-header-row {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 12px;
}

.report-title {
  font-size: 16px;
  font-weight: 600;
  color: #303133;
}

.report-subtitle {
  font-size: 13px;
  color: #909399;
  margin-top: 2px;
}

.report-actions {
  display: flex;
  align-items: center;
  gap: 8px;
}

.overview-card {
  min-height: 120px;
}

.overview-card__label {
  font-size: 13px;
  color: #909399;
}

.overview-card__value {
  margin-top: 8px;
  margin-bottom: 8px;
  font-size: 24px;
  font-weight: 700;
  color: #303133;
}

.overview-card__value--primary {
  color: #409eff;
}

.overview-card__hint {
  font-size: 12px;
  color: #909399;
}

.report-summary {
  background: #f5f7fa;
  border-radius: 6px;
  padding: 12px;
  color: #606266;
  line-height: 1.7;
}

.keyword-header {
  font-size: 14px;
  font-weight: 600;
}

.keyword-list {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
}

.keyword-empty {
  color: #909399;
  font-size: 13px;
}

.diagnosis-list {
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.diagnosis-item {
  color: #606266;
  line-height: 1.7;
}

.recommendation-list {
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.recommendation-item {
  padding: 10px;
  border-radius: 6px;
  background: #f7faff;
  border: 1px solid #ecf5ff;
}

.recommendation-item__title-row {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
}

.recommendation-item__title {
  color: #303133;
  font-weight: 600;
}

.recommendation-item__reason,
.recommendation-item__action,
.recommendation-item__ref {
  margin-top: 6px;
  color: #606266;
  line-height: 1.6;
  font-size: 13px;
}
</style>
