<template>
  <div class="admin-dashboard-panel" v-loading="loading">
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
          <div class="hero-score-value">{{ coverageScore }}</div>
          <div class="hero-score-label">{{ coverageLabel }}</div>
        </div>
        <div class="hero-metrics">
          <div class="metric-item">
            <span>{{ teacherCountLabel }}</span>
            <strong>{{ stats.teacher_count ?? 0 }}</strong>
          </div>
          <div class="metric-item">
            <span>{{ studentCountLabel }}</span>
            <strong>{{ stats.student_count ?? 0 }}</strong>
          </div>
          <div class="metric-item">
            <span>{{ courseCountLabel }}</span>
            <strong>{{ stats.course_count ?? 0 }}</strong>
          </div>
          <div class="metric-item">
            <span>{{ taskCountLabel }}</span>
            <strong>{{ stats.task_count ?? 0 }}</strong>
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

      <div class="insight-grid">
        <div v-for="item in insightItems" :key="item.label" class="insight-card">
          <span>{{ item.label }}</span>
          <strong>{{ item.value }}</strong>
        </div>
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
  </div>
</template>

<script setup name="AdminDashboardPanel">
import { getAdminDashboard } from '@/api/teaching/admin'

const router = useRouter()
const loading = ref(false)

const heroTitle = '\u7ba1\u7406\u5458\u6559\u52a1\u4eea\u8868\u76d8'
const heroSubtitle = '\u9996\u9875\u4ec5\u4fdd\u7559\u5168\u5c40\u6559\u52a1\u6982\u89c8\u3001\u9662\u7cfb\u5206\u5e03\u4e0e\u7ba1\u7406\u5165\u53e3\u3002'
const coverageLabel = '\u5f00\u8bfe\u8986\u76d6'
const teacherCountLabel = '\u6559\u5e08\u603b\u6570'
const studentCountLabel = '\u5b66\u751f\u603b\u6570'
const courseCountLabel = '\u8bfe\u7a0b\u603b\u6570'
const taskCountLabel = '\u6559\u5b66\u4efb\u52a1'
const runningLabel = '\u8fd0\u884c\u4e2d'
const buildingLabel = '\u5f85\u5b8c\u5584'
const noticeCountLabel = '\u901a\u77e5\u516c\u544a'
const adjustmentPendingLabel = '\u5f85\u5ba1\u6838\u8c03\u8bfe'
const majorDeptLabel = '\u91cd\u70b9\u9662\u7cfb'

const stats = ref({
  dept_distribution: [],
})

const coverageScore = computed(() => {
  const courseCount = Number(stats.value.course_count || 0)
  const taskCount = Number(stats.value.task_count || 0)
  if (!courseCount) return 0
  return Math.min(Math.round(taskCount / courseCount * 100), 100)
})

const stateMeta = computed(() => {
  if (coverageScore.value >= 80) {
    return { label: runningLabel, color: '#67C23A' }
  }
  return { label: buildingLabel, color: '#E6A23C' }
})

const alertType = computed(() => stateMeta.value.label === runningLabel ? 'success' : 'warning')

const alertTitle = computed(() => {
  return `${stateMeta.value.label} · ${coverageLabel} ${coverageScore.value}%`
})

const alertDescription = computed(() => {
  return `\u5f53\u524d\u5171\u6709 ${stats.value.teacher_count ?? 0} \u540d\u6559\u5e08\uff0c${stats.value.student_count ?? 0} \u540d\u5b66\u751f\uff0c` +
    `${stats.value.course_count ?? 0} \u95e8\u8bfe\u7a0b\u548c ${stats.value.task_count ?? 0} \u9879\u6559\u5b66\u4efb\u52a1\u3002`
})

const insightItems = computed(() => {
  const deptItems = [...(stats.value.dept_distribution || [])]
    .sort((a, b) => Number(b.value || 0) - Number(a.value || 0))
    .slice(0, 2)
    .map(item => ({
      label: item.name || majorDeptLabel,
      value: `${item.value ?? 0} \u4eba`,
    }))

  const defaults = [
    {
      label: noticeCountLabel,
      value: `${stats.value.notice_count ?? 0} \u6761`,
    },
    {
      label: adjustmentPendingLabel,
      value: `${stats.value.adjustment_pending_count ?? 0} \u6761`,
    },
  ]

  return [...defaults, ...deptItems].slice(0, 4)
})

const quickEntries = computed(() => {
  return [
    {
      title: '\u6559\u5e08\u7ba1\u7406',
      meta: `${stats.value.teacher_count ?? 0} \u4f4d\u6559\u5e08`,
      icon: 'User',
      color: '#409EFF',
      bg: '#ecf5ff',
      candidates: ['/admin/teacher', '/teaching-admin/teacher'],
      titles: ['\u6559\u5e08\u7ba1\u7406', '\u6559\u5e08\u5217\u8868'],
    },
    {
      title: '\u5b66\u751f\u7ba1\u7406',
      meta: `${stats.value.student_count ?? 0} \u540d\u5b66\u751f`,
      icon: 'Avatar',
      color: '#14B8A6',
      bg: '#ecfeff',
      candidates: ['/admin/student', '/teaching-admin/student'],
      titles: ['\u5b66\u751f\u7ba1\u7406', '\u5b66\u751f\u5217\u8868'],
    },
    {
      title: '\u8bfe\u7a0b\u7ba1\u7406',
      meta: `${stats.value.course_count ?? 0} \u95e8\u8bfe\u7a0b`,
      icon: 'Reading',
      color: '#4B5563',
      bg: '#f3f4f6',
      candidates: ['/admin/course', '/teaching-admin/course'],
      titles: ['\u8bfe\u7a0b\u7ba1\u7406', '\u8bfe\u7a0b\u5217\u8868'],
    },
    {
      title: '\u6559\u5b66\u4efb\u52a1',
      meta: `${stats.value.task_count ?? 0} \u9879\u5b89\u6392`,
      icon: 'Calendar',
      color: '#67C23A',
      bg: '#f0f9eb',
      candidates: ['/admin/task', '/teaching-admin/task'],
      titles: ['\u6559\u5b66\u4efb\u52a1', '\u4efb\u52a1\u7ba1\u7406', '\u4efb\u52a1\u5206\u914d'],
    },
    {
      title: '\u901a\u77e5\u516c\u544a',
      meta: `${stats.value.notice_count ?? 0} \u6761\u53ef\u7ba1\u7406`,
      icon: 'Bell',
      color: '#EA580C',
      bg: '#fff7ed',
      candidates: ['/admin/notice', '/teaching-admin/notice'],
      titles: ['\u901a\u77e5\u516c\u544a', '\u516c\u544a\u7ba1\u7406', '\u901a\u77e5\u7ba1\u7406'],
    },
    {
      title: '\u8c03\u8bfe\u5ba1\u6279',
      meta: `${stats.value.adjustment_pending_count ?? 0} \u6761\u5f85\u5ba1\u6838`,
      icon: 'List',
      color: '#E11D48',
      bg: '#fff1f2',
      candidates: ['/admin/adjustment', '/teaching-admin/adjustment'],
      titles: ['\u8c03\u8bfe\u5ba1\u6279'],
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
  getAdminDashboard().then(res => {
    stats.value = res.data || stats.value
  }).catch(() => {
    stats.value = { dept_distribution: [] }
  }).finally(() => {
    loading.value = false
  })
}

onMounted(() => {
  loadDashboard()
})
</script>

<style scoped lang="scss">
.admin-dashboard-panel {
  display: flex;
  flex-direction: column;
  gap: 16px;
}

.hero-card {
  border: none;
  background:
    radial-gradient(circle at top right, rgba(59, 130, 246, 0.16), transparent 34%),
    linear-gradient(135deg, #f8fbff 0%, #eef5ff 52%, #f8fafc 100%);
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
  margin-top: 14px;
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 12px;
}

.quick-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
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
  .hero-main {
    flex-direction: column;
    align-items: stretch;
  }

  .hero-score {
    width: 100%;
    min-width: 0;
  }

  .hero-metrics,
  .insight-grid,
  .quick-grid {
    grid-template-columns: 1fr;
  }
}
</style>
