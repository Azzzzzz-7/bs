<template>
  <div class="student-dashboard-panel" v-loading="loading">
    <el-card shadow="never" class="hero-card">
      <div class="hero-top">
        <div>
          <div class="hero-title">{{ heroTitle }}</div>
          <div class="hero-subtitle">{{ heroSubtitle }}</div>
        </div>
        <el-tag size="large" effect="dark" :color="risk.color" class="risk-tag">
          {{ risk.label || learningStateText }}
        </el-tag>
      </div>

      <div class="risk-panel">
        <div class="risk-main">
          <div class="risk-score">
            <div class="risk-score-value">{{ risk.score ?? 0 }}</div>
            <div class="risk-score-label">{{ riskScoreLabel }}</div>
          </div>
          <div class="risk-metrics">
            <div class="metric-item">
              <span>{{ attendanceLabel }}</span>
              <strong>{{ formatPercent(risk.attendance_rate) }}</strong>
            </div>
            <div class="metric-item">
              <span>{{ homeworkQualityLabel }}</span>
              <strong>{{ formatPercent(risk.homework_score_avg) }}</strong>
            </div>
            <div class="metric-item">
              <span>{{ predictedScoreLabel }}</span>
              <strong>{{ risk.predicted_score ?? '-' }}</strong>
            </div>
            <div class="metric-item">
              <span>{{ sentimentLabel }}</span>
              <strong>{{ sentimentText(risk.sentiment?.dominant) }}</strong>
            </div>
          </div>
        </div>

        <el-alert
          :title="riskAlertTitle"
          :type="riskAlertType"
          :closable="false"
          show-icon
          :description="risk.advice || noRiskHintText"
        />

        <div class="insight-grid">
          <div class="insight-card">
            <span>{{ riskCourseLabel }}</span>
            <strong>{{ risk.risk_course_count ?? 0 }}</strong>
          </div>
          <div class="insight-card">
            <span>{{ positiveEvalLabel }}</span>
            <strong>{{ risk.sentiment?.positive_count ?? 0 }}</strong>
          </div>
          <div class="insight-card">
            <span>{{ neutralEvalLabel }}</span>
            <strong>{{ risk.sentiment?.neutral_count ?? 0 }}</strong>
          </div>
          <div class="insight-card">
            <span>{{ negativeEvalLabel }}</span>
            <strong>{{ risk.sentiment?.negative_count ?? 0 }}</strong>
          </div>
        </div>

        <div v-if="risk.reasons?.length" class="reason-row">
          <el-tag v-for="reason in risk.reasons" :key="reason" effect="plain" class="reason-tag">
            {{ reason }}
          </el-tag>
        </div>
      </div>
    </el-card>

    <div class="quick-grid">
      <button v-for="item in quickEntries" :key="item.title" class="quick-card" type="button" @click="go(item.path)">
        <div class="quick-icon" :style="{ background: item.bg, color: item.color }">
          <el-icon :size="24"><component :is="item.icon" /></el-icon>
        </div>
        <div class="quick-body">
          <div class="quick-title">{{ item.title }}</div>
          <div class="quick-meta">{{ item.meta }}</div>
        </div>
      </button>
    </div>
  </div>
</template>

<script setup name="StudentDashboardPanel">
import { getStudentDashboard } from '@/api/teaching/student'

const router = useRouter()
const loading = ref(false)

const heroTitle = '\u5b66\u751f\u5b66\u4e60\u4eea\u8868\u76d8'
const heroSubtitle = '\u9996\u9875\u4ec5\u4fdd\u7559\u5b66\u4e60\u98ce\u9669\u3001\u60c5\u7eea\u5206\u6790\u4e0e\u5feb\u6377\u5165\u53e3\u6982\u89c8\u3002'
const learningStateText = '\u5b66\u4e60\u72b6\u6001'
const riskScoreLabel = '\u98ce\u9669\u8bc4\u5206'
const attendanceLabel = '\u51fa\u52e4\u7387'
const homeworkQualityLabel = '\u4f5c\u4e1a\u8d28\u91cf'
const predictedScoreLabel = '\u9884\u6d4b/\u6700\u4f4e\u6210\u7ee9'
const sentimentLabel = '\u60c5\u611f\u503e\u5411'
const riskCourseLabel = '\u98ce\u9669\u8bfe\u7a0b\u6570'
const positiveEvalLabel = '\u6b63\u5411\u8bc4\u4ef7'
const neutralEvalLabel = '\u4e2d\u6027\u8bc4\u4ef7'
const negativeEvalLabel = '\u8d1f\u5411\u8bc4\u4ef7'
const noRiskHintText = '\u6682\u65e0\u98ce\u9669\u63d0\u793a'

const dashboard = ref({
  summary: {},
  risk_profile: {
    sentiment: {},
  },
})

const risk = computed(() => dashboard.value.risk_profile || { sentiment: {} })

const quickEntries = computed(() => {
  const summary = dashboard.value.summary || {}
  return [
    {
      title: '\u6211\u7684\u8bfe\u7a0b',
      meta: `${summary.course_count ?? 0} \u95e8\u5df2\u9009`,
      path: '/student-center/course',
      icon: 'Collection',
      bg: '#ecf5ff',
      color: '#409EFF',
    },
    {
      title: '\u9009\u8bfe\u4e2d\u5fc3',
      meta: `${summary.available_count ?? 0} \u95e8\u53ef\u9009`,
      path: '/student-center/available',
      icon: 'Select',
      bg: '#fdf6ec',
      color: '#E6A23C',
    },
    {
      title: '\u8003\u52e4\u8bb0\u5f55',
      meta: `${formatPercent(summary.attendance_rate)} \u51fa\u52e4\u7387`,
      path: '/student-center/attendance',
      icon: 'Calendar',
      bg: '#f0f9eb',
      color: '#67C23A',
    },
    {
      title: '\u6211\u7684\u6210\u7ee9',
      meta: `\u5747\u5206 ${summary.avg_score ?? '-'}`,
      path: '/student-center/score',
      icon: 'TrendCharts',
      bg: '#eef5ff',
      color: '#1D4ED8',
    },
    {
      title: '\u6559\u5b66\u8d44\u6599',
      meta: `${summary.material_count ?? 0} \u4efd\u53ef\u7528`,
      path: '/student-center/material',
      icon: 'Reading',
      bg: '#f3f4f6',
      color: '#4B5563',
    },
    {
      title: '\u8bfe\u7a0b\u8bc4\u4ef7',
      meta: `${summary.evaluation_pending_count ?? 0} \u95e8\u5f85\u8bc4`,
      path: '/student-center/evaluation',
      icon: 'ChatDotRound',
      bg: '#fff7ed',
      color: '#EA580C',
    },
  ]
})

const riskAlertType = computed(() => {
  return { high: 'error', medium: 'warning', low: 'success' }[risk.value.level] || 'info'
})

const riskAlertTitle = computed(() => {
  const label = risk.value.label || learningStateText
  const sentiment = sentimentText(risk.value.sentiment?.dominant)
  return `${label} · ${sentimentLabel} ${sentiment}`
})

function formatPercent(value) {
  if (value === null || value === undefined || value === '') return '-'
  return `${Number(value).toFixed(1)}%`
}

function sentimentText(label) {
  return {
    positive: '\u79ef\u6781',
    neutral: '\u4e2d\u6027',
    negative: '\u6d88\u6781',
  }[label] || '\u4e2d\u6027'
}

function go(path) {
  router.push({ path })
}

function loadDashboard() {
  loading.value = true
  getStudentDashboard().then(res => {
    dashboard.value = res.data || dashboard.value
  }).finally(() => {
    loading.value = false
  })
}

onMounted(() => {
  loadDashboard()
})
</script>

<style scoped lang="scss">
.student-dashboard-panel {
  display: flex;
  flex-direction: column;
  gap: 16px;
}

.hero-card {
  border: none;
  background:
    radial-gradient(circle at top right, rgba(29, 78, 216, 0.14), transparent 34%),
    linear-gradient(135deg, #f8fbff 0%, #eef6ff 56%, #f7fbf4 100%);
}

.hero-top {
  display: flex;
  justify-content: space-between;
  gap: 16px;
  align-items: flex-start;
}

.hero-title {
  font-size: 28px;
  font-weight: 700;
  color: #1f2937;
}

.hero-subtitle {
  margin-top: 8px;
  color: #4b5563;
  font-size: 14px;
}

.risk-tag {
  border: none;
  padding: 0 16px;
}

.risk-panel {
  margin-top: 18px;
  display: flex;
  flex-direction: column;
  gap: 14px;
}

.risk-main {
  display: flex;
  gap: 18px;
  align-items: center;
}

.risk-score {
  width: 140px;
  min-width: 140px;
  padding: 18px 12px;
  border-radius: 18px;
  text-align: center;
  background: #0f172a;
  color: #fff;
}

.risk-score-value {
  font-size: 34px;
  line-height: 1;
  font-weight: 700;
}

.risk-score-label {
  margin-top: 8px;
  font-size: 12px;
  color: rgba(255, 255, 255, 0.75);
}

.risk-metrics {
  flex: 1;
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 12px;
}

.metric-item,
.insight-card {
  padding: 14px 16px;
  border-radius: 16px;
  background: rgba(255, 255, 255, 0.72);
  display: flex;
  justify-content: space-between;
  gap: 12px;
  color: #475569;
}

.metric-item strong,
.insight-card strong {
  color: #111827;
  font-size: 15px;
}

.insight-grid {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 12px;
}

.reason-row {
  display: flex;
  flex-wrap: wrap;
  gap: 10px;
}

.reason-tag {
  max-width: 100%;
}

.quick-grid {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 14px;
}

.quick-card {
  border: 1px solid #e5e7eb;
  border-radius: 18px;
  background: #fff;
  padding: 16px 18px;
  display: flex;
  align-items: center;
  gap: 14px;
  text-align: left;
  cursor: pointer;
  transition: transform .2s ease, box-shadow .2s ease;
}

.quick-card:hover {
  transform: translateY(-2px);
  box-shadow: 0 12px 24px rgba(15, 23, 42, 0.08);
}

.quick-icon {
  width: 56px;
  height: 56px;
  border-radius: 18px;
  display: flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
}

.quick-title {
  font-size: 15px;
  font-weight: 600;
  color: #111827;
}

.quick-meta {
  margin-top: 4px;
  font-size: 12px;
  color: #6b7280;
}

@media (max-width: 1199px) {
  .insight-grid,
  .quick-grid {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
}

@media (max-width: 767px) {
  .hero-top,
  .risk-main {
    flex-direction: column;
    align-items: stretch;
  }

  .risk-score {
    width: 100%;
    min-width: 0;
  }

  .risk-metrics,
  .insight-grid,
  .quick-grid {
    grid-template-columns: 1fr;
  }
}
</style>
