<template>
  <div class="app-container">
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
            <div style="display:flex;justify-content:space-between;align-items:center;">
              <span>{{ currentTask ? currentTask.course_name + ' - 学生评价' : '请选择课程' }}</span>
              <div v-if="summary.count">
                <el-rate v-model="summary.avg" disabled show-score text-color="#ff9900" score-template="{value} 分" />
                <span style="margin-left:8px;color:#909399;font-size:13px">共 {{ summary.count }} 条评价</span>
              </div>
            </div>
          </template>

          <el-empty v-if="!currentTask" description="请从左侧选择课程" />
          <template v-else>
            <el-row :gutter="16" class="mb8">
              <el-col :span="8" v-for="item in sentimentStats" :key="item.label">
                <el-card shadow="hover" style="text-align:center">
                  <div style="font-size:24px;font-weight:bold;" :style="{ color: item.color }">{{ item.count }}</div>
                  <div style="font-size:13px;color:#606266;margin-top:4px">{{ item.label }}</div>
                </el-card>
              </el-col>
            </el-row>

            <el-table v-loading="loading" :data="dataList" border stripe>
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
import { listMyTask, listEvaluation } from '@/api/teaching/teacher'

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
