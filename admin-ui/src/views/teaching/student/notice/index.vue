<template>
  <div class="app-container">
    <div class="notice-banner">
      <div>
        <div class="notice-banner__title">通知公告</div>
        <div class="notice-banner__desc">课程提醒、上课调整和学校公告都会在这里汇总展示。</div>
      </div>
      <el-tag :type="noticeStore.studentUnreadCount ? 'danger' : 'success'" effect="dark" size="large">
        未读 {{ noticeStore.studentUnreadCount || 0 }} 条
      </el-tag>
    </div>

    <el-form ref="queryRef" :model="queryParams" :inline="true" label-width="68px" v-show="showSearch">
      <el-form-item label="标题" prop="title">
        <el-input
          v-model="queryParams.title"
          placeholder="请输入通知标题"
          clearable
          style="width: 220px"
          @keyup.enter="handleQuery"
        />
      </el-form-item>
      <el-form-item label="类型" prop="type">
        <el-select v-model="queryParams.type" placeholder="请选择类型" clearable style="width: 140px">
          <el-option label="通知" value="1" />
          <el-option label="公告" value="2" />
          <el-option label="会议" value="3" />
        </el-select>
      </el-form-item>
      <el-form-item>
        <el-button type="primary" icon="Search" @click="handleQuery">搜索</el-button>
        <el-button icon="Refresh" @click="resetQuery">重置</el-button>
      </el-form-item>
    </el-form>

    <el-row :gutter="10" class="mb8">
      <right-toolbar v-model:showSearch="showSearch" @queryTable="getList" />
    </el-row>

    <el-table v-loading="loading" :data="dataList" border stripe>
      <el-table-column type="index" label="序号" width="60" align="center" />
      <el-table-column label="标题" min-width="240">
        <template #default="{ row }">
          <button class="link-button" type="button" @click="handleView(row)">
            <el-badge v-if="!row.is_read" is-dot class="notice-dot" />
            <span>{{ row.title }}</span>
          </button>
        </template>
      </el-table-column>
      <el-table-column label="类型" align="center" width="90">
        <template #default="{ row }">
          <el-tag :type="typeTag(row.type)">{{ typeLabel(row.type) }}</el-tag>
        </template>
      </el-table-column>
      <el-table-column label="优先级" align="center" width="90">
        <template #default="{ row }">
          <el-tag :type="priorityTag(row.priority)">{{ priorityLabel(row.priority) }}</el-tag>
        </template>
      </el-table-column>
      <el-table-column label="来源" align="center" min-width="180">
        <template #default="{ row }">
          {{ row.task_name || row.dept_name || '学校通知' }}
        </template>
      </el-table-column>
      <el-table-column label="发布时间" align="center" prop="publish_time" width="180" />
      <el-table-column label="操作" align="center" width="100">
        <template #default="{ row }">
          <el-button link type="primary" @click="handleView(row)">查看</el-button>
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

    <el-dialog v-model="detailOpen" :title="detail.title || '通知详情'" width="680px" append-to-body>
      <div class="notice-meta">
        <el-tag :type="typeTag(detail.type)">{{ typeLabel(detail.type) }}</el-tag>
        <el-tag :type="priorityTag(detail.priority)" effect="plain">{{ priorityLabel(detail.priority) }}</el-tag>
        <span>{{ detail.task_name || detail.dept_name || '学校通知' }}</span>
        <span>发布时间：{{ detail.publish_time || '-' }}</span>
      </div>
      <div class="notice-content" v-html="detail.content || '<p>暂无内容</p>'"></div>
    </el-dialog>
  </div>
</template>

<script setup name="TeachingStudentNotice">
import { listNotice, readNotice } from '@/api/teaching/student'
import useNoticeStore from '@/store/modules/notice'

const route = useRoute()
const router = useRouter()
const { proxy } = getCurrentInstance()
const noticeStore = useNoticeStore()

const showSearch = ref(true)
const loading = ref(false)
const total = ref(0)
const dataList = ref([])
const detailOpen = ref(false)
const detail = ref({})

const queryParams = reactive({
  pageNum: 1,
  pageSize: 10,
  title: undefined,
  type: undefined,
})

function typeLabel(val) {
  return { '1': '通知', '2': '公告', '3': '会议' }[val] || val || '-'
}

function typeTag(val) {
  return { '1': '', '2': 'success', '3': 'warning' }[val] || 'info'
}

function priorityLabel(val) {
  return { L: '普通', M: '紧急', H: '特急' }[val] || '普通'
}

function priorityTag(val) {
  return { L: 'info', M: 'warning', H: 'danger' }[val] || 'info'
}

function getList() {
  loading.value = true
  listNotice(queryParams).then(res => {
    dataList.value = res.data.data || []
    total.value = res.data.total || 0
    tryOpenRouteNotice()
  }).finally(() => {
    loading.value = false
  })
}

function handleQuery() {
  queryParams.pageNum = 1
  getList()
}

function resetQuery() {
  proxy.resetForm('queryRef')
  handleQuery()
}

function syncNoticeSummary() {
  noticeStore.refreshStudentNoticeSummary().catch(() => {})
}

function markNoticeRead(row) {
  if (row.is_read) {
    return Promise.resolve()
  }

  return readNotice({ noticeId: row.id }).then(() => {
    row.is_read = true
    detail.value.is_read = true
    syncNoticeSummary()
  })
}

function handleView(row) {
  detail.value = { ...row }
  detailOpen.value = true
  markNoticeRead(row)
}

function tryOpenRouteNotice() {
  const noticeId = route.query.noticeId
  if (!noticeId) {
    return
  }

  const target = dataList.value.find(item => String(item.id) === String(noticeId))
  if (!target) {
    return
  }

  handleView(target)
  const nextQuery = { ...route.query }
  delete nextQuery.noticeId
  router.replace({ path: route.path, query: nextQuery })
}

onMounted(() => {
  getList()
  syncNoticeSummary()
})

watch(() => route.query.noticeId, () => {
  tryOpenRouteNotice()
})
</script>

<style scoped lang="scss">
.notice-banner {
  margin-bottom: 16px;
  padding: 18px 20px;
  border-radius: 12px;
  border: 1px solid #dbeafe;
  background: linear-gradient(135deg, #eff6ff 0%, #f8fbff 55%, #f0fdf4 100%);
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 16px;
}

.notice-banner__title {
  font-size: 20px;
  font-weight: 600;
  color: #1f2937;
}

.notice-banner__desc {
  margin-top: 6px;
  font-size: 14px;
  color: #4b5563;
}

.link-button {
  padding: 0;
  border: none;
  background: transparent;
  color: #409eff;
  cursor: pointer;
  display: inline-flex;
  align-items: center;
  text-align: left;
  font-size: 14px;
}

.notice-dot {
  margin-right: 8px;
}

.notice-meta {
  display: flex;
  flex-wrap: wrap;
  gap: 10px 14px;
  align-items: center;
  margin-bottom: 16px;
  color: #606266;
  font-size: 13px;
}

.notice-content {
  min-height: 140px;
  line-height: 1.8;
  color: #303133;
}

@media (max-width: 767px) {
  .notice-banner {
    flex-direction: column;
    align-items: flex-start;
  }
}
</style>
