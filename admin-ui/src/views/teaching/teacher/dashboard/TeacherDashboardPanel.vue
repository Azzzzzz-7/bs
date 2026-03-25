<template>
  <div class="teacher-dashboard-panel" v-loading="loading">
    <el-card shadow="never" class="hero-card">
      <div class="hero-top">
        <div>
          <div class="hero-title">{{ heroTitle }}</div>
          <div class="hero-subtitle">{{ heroSubtitle }}</div>
        </div>
        <el-tag size="large" effect="dark" :color="stateMeta.color" class="state-tag">
          {{ stateMeta.label }}
        </el-tag>
      </div>

      <div class="hero-main">
        <div class="hero-score">
          <div class="hero-score-value">{{ workloadScore }}</div>
          <div class="hero-score-label">{{ workloadScoreLabel }}</div>
        </div>
        <div class="hero-metrics">
          <div class="metric-item">
            <span>{{ taskCountLabel }}</span>
            <strong>{{ stats.task_count ?? 0 }}</strong>
          </div>
          <div class="metric-item">
            <span>{{ studentCountLabel }}</span>
            <strong>{{ stats.student_total ?? 0 }}</strong>
          </div>
          <div class="metric-item">
            <span>{{ homeworkPendingLabel }}</span>
            <strong>{{ stats.homework_pending ?? 0 }}</strong>
          </div>
          <div class="metric-item">
            <span>{{ riskStudentLabel }}</span>
            <strong>{{ stats.risk_student_count ?? 0 }}</strong>
          </div>
        </div>
      </div>

      <el-alert
        :title="alertTitle"
        :type="alertType"
        :closable="false"
        show-icon
        :description="alertDescription"
      />

      <div v-if="focusTags.length" class="tag-row">
        <el-tag v-for="item in focusTags" :key="item" effect="plain" class="focus-tag">
          {{ item }}
        </el-tag>
      </div>
    </el-card>

    <div class="quick-grid">
      <button v-for="item in quickEntries" :key="item.title" class="quick-card" type="button" @click="go(item)">
        <div class="quick-icon" :style="{ background: item.bg, color: item.color }">
          <el-icon :size="24"><component :is="item.icon" /></el-icon>
        </div>
        <div class="quick-body">
          <div class="quick-title">{{ item.title }}</div>
          <div class="quick-meta">{{ item.meta }}</div>
        </div>
      </button>
    </div>

    <el-card shadow="never" class="overview-card">
      <template #header>
        <div class="overview-header">
          <span>本学期课程考勤粗略统计</span>
          <el-tag type="info">{{ attendanceOverview.semester || '暂无学期' }}</el-tag>
        </div>
      </template>

      <div class="overview-metrics">
        <div class="overview-item late">
          <div class="overview-label">迟到</div>
          <div class="overview-value">{{ attendanceOverview.late.count }} 人次</div>
          <div class="overview-rate">{{ formatPercent(attendanceOverview.late.ratio) }}</div>
        </div>
        <div class="overview-item early">
          <div class="overview-label">早退</div>
          <div class="overview-value">{{ attendanceOverview.early_leave.count }} 人次</div>
          <div class="overview-rate">{{ formatPercent(attendanceOverview.early_leave.ratio) }}</div>
        </div>
        <div class="overview-item absent">
          <div class="overview-label">旷课</div>
          <div class="overview-value">{{ attendanceOverview.absent.count }} 人次</div>
          <div class="overview-rate">{{ formatPercent(attendanceOverview.absent.ratio) }}</div>
        </div>
      </div>

      <div class="overview-tip">
        统计口径：按本学期考勤记录人次汇总（总记录 {{ attendanceOverview.total_records || 0 }} 人次）。
      </div>

      <el-table :data="attendanceOverview.courses || []" size="small" border>
        <el-table-column label="课程" prop="course_name" min-width="180" />
        <el-table-column label="迟到" min-width="120">
          <template #default="scope">
            {{ scope.row.late_count }}（{{ formatPercent(scope.row.late_ratio) }}）
          </template>
        </el-table-column>
        <el-table-column label="早退" min-width="120">
          <template #default="scope">
            {{ scope.row.early_leave_count }}（{{ formatPercent(scope.row.early_leave_ratio) }}）
          </template>
        </el-table-column>
        <el-table-column label="旷课" min-width="120">
          <template #default="scope">
            {{ scope.row.absent_count }}（{{ formatPercent(scope.row.absent_ratio) }}）
          </template>
        </el-table-column>
        <el-table-column label="记录数" prop="total_records" width="110" align="center" />
      </el-table>
    </el-card>
  </div>
</template>

<script setup name="TeacherDashboardPanel">
import { getTeacherDashboard } from '@/api/teaching/teacher'

const router = useRouter()
const loading = ref(false)

const heroTitle = '\u6559\u5e08\u6559\u5b66\u4eea\u8868\u76d8'
const heroSubtitle = '\u9996\u9875\u4ec5\u4fdd\u7559\u6559\u5b66\u6982\u89c8\u3001\u5f85\u529e\u63d0\u793a\u4e0e\u5feb\u6377\u5165\u53e3\u3002'
const workloadScoreLabel = '\u5f85\u529e\u6307\u6570'
const taskCountLabel = '\u6559\u5b66\u4efb\u52a1'
const studentCountLabel = '\u8986\u76d6\u5b66\u751f'
const homeworkPendingLabel = '\u5f85\u6279\u6539\u4f5c\u4e1a'
const riskStudentLabel = '\u98ce\u9669\u5b66\u751f'
const noticeUnreadLabel = '\u672a\u8bfb\u901a\u77e5'
const stableLabel = '\u6559\u5b66\u7a33\u5b9a'
const activeLabel = '\u6559\u5b66\u8fdb\u884c\u4e2d'
const attentionLabel = '\u9700\u91cd\u70b9\u5173\u6ce8'

const stats = ref({})

function defaultAttendanceOverview() {
  return {
    semester: '',
    total_records: 0,
    late: { count: 0, ratio: 0 },
    early_leave: { count: 0, ratio: 0 },
    absent: { count: 0, ratio: 0 },
    courses: [],
  }
}

const attendanceOverview = computed(() => stats.value.attendance_overview || defaultAttendanceOverview())

function formatPercent(value) {
  const num = Number(value || 0)
  return `${num.toFixed(1)}%`
}

const workloadScore = computed(() => {
  const pending = Number(stats.value.homework_pending || 0)
  const risk = Number(stats.value.risk_student_count || 0)
  const noticeUnread = Number(stats.value.notice_unread || 0)
  return Math.min(pending * 6 + risk * 12 + noticeUnread * 8, 100)
})

const stateMeta = computed(() => {
  const pending = Number(stats.value.homework_pending || 0)
  const risk = Number(stats.value.risk_student_count || 0)
  const noticeUnread = Number(stats.value.notice_unread || 0)
  if (risk > 0) {
    return { label: attentionLabel, color: '#F56C6C' }
  }
  if (pending > 0 || noticeUnread > 0 || Number(stats.value.task_count || 0) > 0) {
    return { label: activeLabel, color: '#E6A23C' }
  }
  return { label: stableLabel, color: '#67C23A' }
})

const alertType = computed(() => {
  if (stateMeta.value.label === attentionLabel) return 'error'
  if (stateMeta.value.label === activeLabel) return 'warning'
  return 'success'
})

const alertTitle = computed(() => {
  return `${stateMeta.value.label} · ${taskCountLabel} ${stats.value.task_count ?? 0} \u95e8`
})

const alertDescription = computed(() => {
  const taskCount = Number(stats.value.task_count || 0)
  const studentCount = Number(stats.value.student_total || 0)
  const pending = Number(stats.value.homework_pending || 0)
  const risk = Number(stats.value.risk_student_count || 0)
  const noticeUnread = Number(stats.value.notice_unread || 0)
  if (risk > 0) {
    return `\u5f53\u524d\u6709 ${risk} \u540d\u5b66\u751f\u9700\u8981\u91cd\u70b9\u8ddf\u8fdb\uff0c\u5efa\u8bae\u4f18\u5148\u5173\u6ce8\u5b66\u4e1a\u9884\u8b66\u4e0e\u4f5c\u4e1a\u5b8c\u6210\u60c5\u51b5\u3002`
  }
  if (noticeUnread > 0) {
    return `\u5f53\u524d\u6709 ${noticeUnread} \u6761\u672a\u8bfb\u6559\u52a1\u901a\u77e5\uff0c\u5efa\u8bae\u4f18\u5148\u67e5\u770b\u6559\u5b66\u68c0\u67e5\u3001\u4f1a\u8bae\u5b89\u6392\u4e0e\u653f\u7b56\u53d8\u66f4\u3002`
  }
  if (pending > 0) {
    return `\u5f53\u524d\u5171\u6709 ${pending} \u4efd\u4f5c\u4e1a\u5f85\u6279\u6539\uff0c\u8986\u76d6 ${studentCount} \u540d\u5b66\u751f\u3002`
  }
  if (taskCount > 0) {
    return `\u5f53\u524d\u6559\u5b66\u4efb\u52a1\u8fd0\u884c\u5e73\u7a33\uff0c\u5df2\u8986\u76d6 ${studentCount} \u540d\u5b66\u751f\u3002`
  }
  return '\u6682\u65e0\u6559\u5b66\u4efb\u52a1\uff0c\u53ef\u4ece\u5feb\u6377\u5165\u53e3\u8fdb\u5165\u76f8\u5173\u6a21\u5757\u3002'
})

const focusTags = computed(() => {
  const tags = []
  if (Number(stats.value.homework_pending || 0) > 0) {
    tags.push(`\u5f85\u6279\u6539\u4f5c\u4e1a ${stats.value.homework_pending} \u4efd`)
  }
  if (Number(stats.value.risk_student_count || 0) > 0) {
    tags.push(`\u98ce\u9669\u5b66\u751f ${stats.value.risk_student_count} \u540d`)
  }
  if (Number(stats.value.notice_unread || 0) > 0) {
    tags.push(`\u672a\u8bfb\u901a\u77e5 ${stats.value.notice_unread} \u6761`)
  }
  if (Number(stats.value.student_total || 0) > 0) {
    tags.push(`\u5728\u8bfe\u5b66\u751f ${stats.value.student_total} \u540d`)
  }
  if (!tags.length) {
    tags.push('\u5f53\u524d\u65e0\u7d27\u6025\u5f85\u529e')
  }
  return tags
})

const quickEntries = computed(() => {
  return [
    {
      title: '\u6211\u7684\u4efb\u52a1',
      meta: `${stats.value.task_count ?? 0} \u95e8\u8fdb\u884c\u4e2d`,
      icon: 'Collection',
      color: '#409EFF',
      bg: '#ecf5ff',
      candidates: ['/teacher/task'],
      titles: ['\u6211\u7684\u4efb\u52a1'],
    },
    {
      title: '\u8003\u52e4\u7ba1\u7406',
      meta: `${stats.value.student_total ?? 0} \u540d\u5b66\u751f`,
      icon: 'Calendar',
      color: '#67C23A',
      bg: '#f0f9eb',
      candidates: ['/teacher/attendance'],
      titles: ['\u8003\u52e4\u7ba1\u7406'],
    },
    {
      title: '\u4f5c\u4e1a\u7ba1\u7406',
      meta: `${stats.value.homework_pending ?? 0} \u4efd\u5f85\u6279\u6539`,
      icon: 'EditPen',
      color: '#F56C6C',
      bg: '#fef0f0',
      candidates: ['/teacher/homework'],
      titles: ['\u4f5c\u4e1a\u7ba1\u7406'],
    },
    {
      title: '\u6210\u7ee9\u7ba1\u7406',
      meta: `${stats.value.risk_student_count ?? 0} \u540d\u9700\u5173\u6ce8`,
      icon: 'TrendCharts',
      color: '#1D4ED8',
      bg: '#eef5ff',
      candidates: ['/teacher/score'],
      titles: ['\u6210\u7ee9\u7ba1\u7406'],
    },
    {
      title: '\u6559\u5b66\u8d44\u6599',
      meta: '\u8bfe\u4ef6\u4e0e\u53c2\u8003\u8d44\u6599\u7ef4\u62a4',
      icon: 'Reading',
      color: '#4B5563',
      bg: '#f3f4f6',
      candidates: ['/teacher/material'],
      titles: ['\u6559\u5b66\u8d44\u6599'],
    },
    {
      title: '\u8bfe\u7a0b\u8bc4\u4ef7',
      meta: '\u67e5\u770b\u5b66\u751f\u8bfe\u7a0b\u53cd\u9988',
      icon: 'ChatDotRound',
      color: '#EA580C',
      bg: '#fff7ed',
      candidates: ['/teacher/evaluation'],
      titles: ['\u8bfe\u7a0b\u8bc4\u4ef7'],
    },
    {
      title: '\u901a\u77e5\u516c\u544a',
      meta: `${noticeUnreadLabel} ${stats.value.notice_unread ?? 0} \u6761`,
      icon: 'Bell',
      color: '#7C3AED',
      bg: '#f5f3ff',
      candidates: ['/teacher/notice'],
      titles: ['\u901a\u77e5\u516c\u544a', '\u6559\u52a1\u901a\u77e5'],
    },
  ]
})

function resolveRoutePath(entry) {
  const routes = router.getRoutes()
  const byPath = entry.candidates.find(path => routes.some(route => route.path === path))
  if (byPath) return byPath

  const byTitle = routes.find(route => entry.titles.includes(route.meta?.title))
  if (byTitle?.path) return byTitle.path

  return entry.candidates[0]
}

function go(entry) {
  const path = resolveRoutePath(entry)
  if (path) {
    router.push({ path })
  }
}

function loadDashboard() {
  loading.value = true
  getTeacherDashboard().then(res => {
    stats.value = res.data || {}
  }).catch(() => {
    stats.value = {}
  }).finally(() => {
    loading.value = false
  })
}

onMounted(() => {
  loadDashboard()
})
</script>

<style scoped lang="scss">
.teacher-dashboard-panel {
  display: flex;
  flex-direction: column;
  gap: 16px;
}

.hero-card {
  border: none;
  background:
    radial-gradient(circle at top right, rgba(16, 185, 129, 0.14), transparent 34%),
    linear-gradient(135deg, #f7fbff 0%, #eefaf5 56%, #f9fbf4 100%);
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

.state-tag {
  border: none;
  padding: 0 16px;
}

.hero-main {
  margin-top: 18px;
  display: flex;
  gap: 18px;
  align-items: center;
}

.hero-score {
  width: 140px;
  min-width: 140px;
  padding: 18px 12px;
  border-radius: 18px;
  text-align: center;
  background: #0f172a;
  color: #fff;
}

.hero-score-value {
  font-size: 34px;
  line-height: 1;
  font-weight: 700;
}

.hero-score-label {
  margin-top: 8px;
  font-size: 12px;
  color: rgba(255, 255, 255, 0.75);
}

.hero-metrics {
  flex: 1;
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 12px;
}

.metric-item {
  padding: 14px 16px;
  border-radius: 16px;
  background: rgba(255, 255, 255, 0.72);
  display: flex;
  justify-content: space-between;
  gap: 12px;
  color: #475569;
}

.metric-item strong {
  color: #111827;
  font-size: 15px;
}

.tag-row {
  margin-top: 14px;
  display: flex;
  flex-wrap: wrap;
  gap: 10px;
}

.focus-tag {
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

.overview-card {
  border: 1px solid #e5e7eb;
}

.overview-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
}

.overview-metrics {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 12px;
  margin-bottom: 10px;
}

.overview-item {
  border-radius: 14px;
  padding: 12px 14px;
  background: #f8fafc;
}

.overview-item.late {
  border: 1px solid #fcd9ad;
}

.overview-item.early {
  border: 1px solid #cde3ff;
}

.overview-item.absent {
  border: 1px solid #ffd2cf;
}

.overview-label {
  font-size: 13px;
  color: #6b7280;
}

.overview-value {
  margin-top: 4px;
  font-size: 20px;
  font-weight: 700;
  color: #111827;
}

.overview-rate {
  margin-top: 2px;
  color: #4b5563;
}

.overview-tip {
  margin-bottom: 10px;
  color: #6b7280;
  font-size: 12px;
}

@media (max-width: 1199px) {
  .quick-grid {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
}

@media (max-width: 767px) {
  .hero-top,
  .hero-main {
    flex-direction: column;
    align-items: stretch;
  }

  .hero-score {
    width: 100%;
    min-width: 0;
  }

  .hero-metrics,
  .overview-metrics,
  .quick-grid {
    grid-template-columns: 1fr;
  }
}
</style>
