<template>
  <div class="app-container">
    <div class="notice-hero">
      <div>
        <div class="notice-hero__title">课程通知中心</div>
        <div class="notice-hero__desc">教师可向本班学生发送作业提醒、上课地点变更等课程相关通知，也可以跟踪阅读情况。</div>
      </div>
    </div>

    <el-tabs v-model="activeTab" class="notice-tabs">
      <el-tab-pane label="我发布的课程通知" name="created" />
      <el-tab-pane label="收到的通知公告" name="inbox" />
    </el-tabs>

    <el-alert
      v-if="activeTab === 'created'"
      class="notice-alert"
      type="info"
      :closable="false"
      show-icon
      title="发送后仅选修该课程的学生可见；撤回后学生侧将不再展示，重新发送会重置阅读状态。"
    />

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
        <el-select
          v-model="queryParams.type"
          placeholder="请选择类型"
          clearable
          style="width: 140px"
          @change="handleQuery"
        >
          <el-option label="通知" value="1" />
          <el-option label="公告" value="2" />
          <el-option label="会议" value="3" />
        </el-select>
      </el-form-item>
      <el-form-item v-if="activeTab === 'created'" label="状态" prop="status">
        <el-select
          v-model="queryParams.status"
          placeholder="全部状态"
          clearable
          style="width: 140px"
          @change="handleQuery"
        >
          <el-option label="已发送" value="1" />
          <el-option label="已撤回" value="2" />
        </el-select>
      </el-form-item>
      <el-form-item v-if="activeTab === 'created'" label="课程" prop="taskId">
        <el-select
          v-model="queryParams.taskId"
          filterable
          clearable
          placeholder="全部课程"
          style="width: 260px"
          @change="handleQuery"
        >
          <el-option
            v-for="item in taskOptions"
            :key="item.id"
            :label="item.label"
            :value="item.id"
          />
        </el-select>
      </el-form-item>
      <el-form-item>
        <el-button type="primary" icon="Search" @click="handleQuery">搜索</el-button>
        <el-button icon="Refresh" @click="resetQuery">重置</el-button>
      </el-form-item>
    </el-form>

    <el-row :gutter="10" class="mb8">
      <el-col :span="1.5" v-if="activeTab === 'created'">
        <el-button type="primary" plain icon="Plus" @click="handleAdd">发送课程通知</el-button>
      </el-col>
      <right-toolbar v-model:showSearch="showSearch" @queryTable="getList" />
    </el-row>

    <el-table
      v-if="activeTab === 'created'"
      v-loading="loading"
      :data="dataList"
      border
      stripe
      :fit="false"
      scrollbar-always-on
      class="notice-table notice-table--created"
    >
      <el-table-column label="标题" width="420">
        <template #default="{ row }">
          <button class="link-button" type="button" @click="handleView(row)">
            <span>{{ row.title }}</span>
          </button>
        </template>
      </el-table-column>
      <el-table-column label="状态" align="center" width="120">
        <template #default="{ row }">
          <el-tag :type="statusTag(row.status)">{{ statusLabel(row.status) }}</el-tag>
        </template>
      </el-table-column>
      <el-table-column label="关联课程" align="center" width="290">
        <template #default="{ row }">
          <span>{{ row.task_name || '-' }}</span>
        </template>
      </el-table-column>
      <el-table-column label="类型" align="center" width="110">
        <template #default="{ row }">
          <el-tag :type="typeTag(row.type)">{{ typeLabel(row.type) }}</el-tag>
        </template>
      </el-table-column>
      <el-table-column label="优先级" align="center" width="120">
        <template #default="{ row }">
          <el-tag :type="priorityTag(row.priority)">{{ priorityLabel(row.priority) }}</el-tag>
        </template>
      </el-table-column>
      <el-table-column label="接收人数" align="center" width="130" prop="target_total" />
      <el-table-column label="已读" align="center" width="110" prop="read_count" />
      <el-table-column label="未读" align="center" width="110" prop="unread_count" />
      <el-table-column label="发布时间" align="center" prop="publish_time" width="220" />
      <el-table-column label="操作" align="center" width="320" fixed="right">
        <template #default="{ row }">
          <div class="notice-actions">
            <el-button link type="primary" @click="handleView(row)">查看</el-button>
            <el-button link type="primary" @click="openReadStatus(row)">阅读状态</el-button>
            <el-button v-if="row.status === '1'" link type="danger" @click="handleRevoke(row)">撤回</el-button>
            <el-button v-else link type="success" @click="handleResend(row)">再次发送</el-button>
          </div>
        </template>
      </el-table-column>
    </el-table>

    <el-table
      v-else
      v-loading="loading"
      :data="dataList"
      border
      stripe
      :fit="false"
      scrollbar-always-on
      class="notice-table notice-table--inbox"
    >
      <el-table-column label="标题" width="420">
        <template #default="{ row }">
          <button class="link-button" type="button" @click="handleView(row)">
            <el-badge v-if="!row.is_read" is-dot class="notice-dot" />
            <span>{{ row.title }}</span>
          </button>
        </template>
      </el-table-column>
      <el-table-column label="类型" align="center" width="110">
        <template #default="{ row }">
          <el-tag :type="typeTag(row.type)">{{ typeLabel(row.type) }}</el-tag>
        </template>
      </el-table-column>
      <el-table-column label="优先级" align="center" width="120">
        <template #default="{ row }">
          <el-tag :type="priorityTag(row.priority)">{{ priorityLabel(row.priority) }}</el-tag>
        </template>
      </el-table-column>
      <el-table-column label="来源" align="center" width="280">
        <template #default="{ row }">
          {{ row.task_name || row.dept_name || '学校通知' }}
        </template>
      </el-table-column>
      <el-table-column label="发布人" align="center" width="150">
        <template #default="{ row }">
          {{ row.creator_name || '管理员' }}
        </template>
      </el-table-column>
      <el-table-column label="发布时间" align="center" prop="publish_time" width="220" />
      <el-table-column label="操作" align="center" width="120">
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

    <el-dialog v-model="formOpen" title="发送课程通知" width="820px" append-to-body>
      <div class="send-tip">通知发送后会立即出现在选修该课程学生的通知列表中。</div>

      <div class="template-bar">
        <span class="template-bar__label">常用模板</span>
        <el-button
          v-for="item in templateOptions"
          :key="item.key"
          link
          type="primary"
          @click="applyTemplate(item.key)"
        >
          {{ item.label }}
        </el-button>
      </div>

      <el-form ref="formRef" :model="form" :rules="rules" label-width="88px">
        <el-form-item label="选择课程" prop="target_task">
          <el-select v-model="form.target_task" filterable placeholder="请选择课程" style="width: 100%">
            <el-option
              v-for="item in taskOptions"
              :key="item.id"
              :label="item.label"
              :value="item.id"
            />
          </el-select>
        </el-form-item>
        <el-form-item label="通知标题" prop="title">
          <el-input
            v-model="form.title"
            maxlength="200"
            show-word-limit
            placeholder="例如：第三周作业提醒 / 本周上课地点调整"
          />
        </el-form-item>
        <el-row :gutter="20">
          <el-col :span="12">
            <el-form-item label="通知类型" prop="type">
              <el-select v-model="form.type" placeholder="请选择通知类型" style="width: 100%">
                <el-option label="通知" value="1" />
                <el-option label="公告" value="2" />
                <el-option label="会议" value="3" />
              </el-select>
            </el-form-item>
          </el-col>
          <el-col :span="12">
            <el-form-item label="优先级" prop="priority">
              <el-select v-model="form.priority" placeholder="请选择优先级" style="width: 100%">
                <el-option label="普通" value="L" />
                <el-option label="紧急" value="M" />
                <el-option label="特急" value="H" />
              </el-select>
            </el-form-item>
          </el-col>
        </el-row>
        <el-form-item label="通知内容" prop="content">
          <editor v-model="form.content" :min-height="220" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="formOpen = false">取消</el-button>
        <el-button type="primary" :loading="submitting" @click="submitForm">立即发送</el-button>
      </template>
    </el-dialog>

    <el-dialog v-model="detailOpen" :title="detail.title || '通知详情'" width="760px" append-to-body>
      <div class="notice-meta">
        <el-tag :type="typeTag(detail.type)">{{ typeLabel(detail.type) }}</el-tag>
        <el-tag :type="priorityTag(detail.priority)" effect="plain">{{ priorityLabel(detail.priority) }}</el-tag>
        <el-tag v-if="detailScope === 'created'" :type="statusTag(detail.status)" effect="plain">
          {{ statusLabel(detail.status) }}
        </el-tag>
        <span v-if="detail.task_name">关联课程：{{ detail.task_name }}</span>
        <span v-if="detailScope === 'created'">接收对象：本班学生</span>
        <span v-else>发布人：{{ detail.creator_name || '管理员' }}</span>
        <span>发布时间：{{ detail.publish_time || '未发布' }}</span>
      </div>

      <div v-if="detailScope === 'created'" class="detail-summary">
        <div class="summary-card">
          <span>接收人数</span>
          <strong>{{ detail.target_total || 0 }}</strong>
        </div>
        <div class="summary-card">
          <span>已读人数</span>
          <strong>{{ detail.read_count || 0 }}</strong>
        </div>
        <div class="summary-card">
          <span>未读人数</span>
          <strong>{{ detail.unread_count || 0 }}</strong>
        </div>
        <el-button type="primary" plain @click="openReadStatus(detail)">查看阅读明细</el-button>
      </div>

      <div class="notice-content" v-html="detail.content || '<p>暂无内容</p>'"></div>
    </el-dialog>

    <el-dialog v-model="readStatusOpen" title="通知阅读状态" width="920px" append-to-body>
      <div class="read-status-summary">
        <div class="summary-card">
          <span>通知标题</span>
          <strong>{{ readStatusSummary.title || '-' }}</strong>
        </div>
        <div class="summary-card">
          <span>接收人数</span>
          <strong>{{ readStatusSummary.target_total || 0 }}</strong>
        </div>
        <div class="summary-card">
          <span>已读人数</span>
          <strong>{{ readStatusSummary.read_count || 0 }}</strong>
        </div>
        <div class="summary-card">
          <span>未读人数</span>
          <strong>{{ readStatusSummary.unread_count || 0 }}</strong>
        </div>
      </div>

      <el-form ref="readStatusQueryRef" :model="readStatusQuery" :inline="true" label-width="68px" class="read-status-filter">
        <el-form-item label="关键字" prop="keyword">
          <el-input
            v-model="readStatusQuery.keyword"
            placeholder="姓名 / 学号 / 手机 / 邮箱"
            clearable
            style="width: 260px"
            @keyup.enter="handleReadStatusQuery"
          />
        </el-form-item>
        <el-form-item label="状态" prop="readStatus">
          <el-select v-model="readStatusQuery.readStatus" placeholder="全部" clearable style="width: 140px">
            <el-option label="已读" value="1" />
            <el-option label="未读" value="0" />
          </el-select>
        </el-form-item>
        <el-form-item>
          <el-button type="primary" icon="Search" @click="handleReadStatusQuery">搜索</el-button>
          <el-button icon="Refresh" @click="resetReadStatusQuery">重置</el-button>
        </el-form-item>
      </el-form>

      <el-table v-loading="readStatusLoading" :data="readStatusList" border stripe>
        <el-table-column type="index" label="序号" width="60" align="center" />
        <el-table-column label="姓名" align="center" prop="student_name" width="140" />
        <el-table-column label="学号" align="center" prop="username" width="160" />
        <el-table-column label="班级" align="center" prop="class_name" width="180">
          <template #default="{ row }">
            <span>{{ row.class_name || '-' }}</span>
          </template>
        </el-table-column>
        <el-table-column label="手机号" align="center" prop="phone" width="150">
          <template #default="{ row }">
            <span>{{ row.phone || '-' }}</span>
          </template>
        </el-table-column>
        <el-table-column label="阅读状态" align="center" width="110">
          <template #default="{ row }">
            <el-tag :type="row.is_read ? 'success' : 'info'">{{ row.is_read ? '已读' : '未读' }}</el-tag>
          </template>
        </el-table-column>
        <el-table-column label="阅读时间" align="center" width="180">
          <template #default="{ row }">
            <span>{{ row.read_time || '-' }}</span>
          </template>
        </el-table-column>
      </el-table>

      <pagination
        v-show="readStatusTotal > 0"
        :total="readStatusTotal"
        v-model:page="readStatusQuery.pageNum"
        v-model:limit="readStatusQuery.pageSize"
        @pagination="loadReadStatus"
      />
    </el-dialog>
  </div>
</template>

<script setup name="TeachingTeacherNotice">
import {
  addTeacherNotice,
  getTeacherNoticeReadStatus,
  listMyTask,
  listTeacherNotice,
  readTeacherNotice,
  resendTeacherNotice,
  revokeTeacherNotice,
} from '@/api/teaching/teacher'

const route = useRoute()
const router = useRouter()
const { proxy } = getCurrentInstance()

const showSearch = ref(true)
const activeTab = ref('created')
const loading = ref(false)
const total = ref(0)
const dataList = ref([])
const taskOptions = ref([])
const formOpen = ref(false)
const detailOpen = ref(false)
const submitting = ref(false)
const detailScope = ref('created')
const initialized = ref(false)

const readStatusOpen = ref(false)
const readStatusLoading = ref(false)
const readStatusTotal = ref(0)
const readStatusList = ref([])
const currentReadNoticeId = ref(undefined)

const detail = ref({})
const readStatusSummary = ref({})

const queryParams = reactive({
  pageNum: 1,
  pageSize: 10,
  title: undefined,
  type: undefined,
  status: undefined,
  taskId: undefined,
})

const readStatusQuery = reactive({
  pageNum: 1,
  pageSize: 10,
  keyword: undefined,
  readStatus: undefined,
})

const form = reactive({
  target_task: undefined,
  title: '',
  type: '1',
  priority: 'L',
  content: '',
})

const templateOptions = [
  { key: 'homework', label: '作业提醒' },
  { key: 'location', label: '地点变更' },
  { key: 'suspend', label: '停课通知' },
]

const rules = {
  target_task: [{ required: true, message: '请选择课程', trigger: 'change' }],
  title: [{ required: true, message: '请输入通知标题', trigger: 'blur' }],
  type: [{ required: true, message: '请选择通知类型', trigger: 'change' }],
  content: [{ validator: validateContent, trigger: 'blur' }],
}

function normalizeQueryValue(value) {
  if (Array.isArray(value)) {
    return value[0]
  }
  return value
}

function normalizeTaskId(value) {
  const current = normalizeQueryValue(value)
  return current === undefined || current === null || current === '' ? undefined : String(current)
}

function normalizeScalarParam(value) {
  const current = normalizeQueryValue(value)
  return current === undefined || current === null || current === '' ? undefined : String(current)
}

function getTaskOption(taskId) {
  const currentId = normalizeTaskId(taskId)
  return taskOptions.value.find((item) => item.id === currentId)
}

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

function statusLabel(val) {
  return { '0': '草稿', '1': '已发送', '2': '已撤回' }[val] || '未知'
}

function statusTag(val) {
  return { '0': 'warning', '1': 'success', '2': 'info' }[val] || 'info'
}

function buildTaskLabel(item) {
  return `${item.course_name}（${item.semester}）`
}

function validateContent(rule, value, callback) {
  const plainText = String(value || '')
    .replace(/<[^>]+>/g, ' ')
    .replace(/&nbsp;/gi, ' ')
    .trim()
  if (!plainText) {
    callback(new Error('请输入通知内容'))
    return
  }
  callback()
}

function buildQueryParams() {
  const noticeType = normalizeScalarParam(queryParams.type)
  const params = {
    pageNum: queryParams.pageNum,
    pageSize: queryParams.pageSize,
    title: queryParams.title,
    type: noticeType,
  }

  if (activeTab.value === 'created') {
    params.scope = 'created'
    const status = normalizeScalarParam(queryParams.status)
    const taskId = normalizeTaskId(queryParams.taskId)
    if (status) {
      params.status = status
    }
    if (taskId) {
      params.taskId = taskId
    }
  }

  return params
}

function resetQuery() {
  proxy.resetForm('queryRef')
  queryParams.taskId = undefined
  queryParams.status = undefined
  handleQuery()
}

function handleQuery() {
  queryParams.pageNum = 1
  getList()
}

function resetForm(taskId) {
  Object.assign(form, {
    target_task: taskId || (taskOptions.value.length === 1 ? taskOptions.value[0].id : undefined),
    title: '',
    type: '1',
    priority: 'L',
    content: '',
  })
  proxy.resetForm('formRef')
}

function buildTemplateContent(templateKey) {
  const task = getTaskOption(form.target_task)
  const courseName = task?.course_name || '本课程'
  const location = task?.location || '原教室'
  const timeSlot = task?.timeSlot || '原上课时间'

  if (templateKey === 'homework') {
    return {
      title: `${courseName}作业提醒`,
      priority: 'M',
      content: `<p>各位同学：</p><p>请按时完成《${courseName}》相关作业，并在截止前完成提交。</p><p>如有疑问，请及时在课后或线上联系任课教师。</p>`,
    }
  }

  if (templateKey === 'location') {
    return {
      title: `${courseName}上课地点变更通知`,
      priority: 'H',
      content: `<p>各位同学：</p><p>《${courseName}》上课地点已调整，请按最新安排前往上课。</p><p>原安排：${timeSlot}，地点：${location}。</p><p>请大家相互转告，提前到场。</p>`,
    }
  }

  if (templateKey === 'suspend') {
    return {
      title: `${courseName}停课通知`,
      priority: 'H',
      content: `<p>各位同学：</p><p>因教学安排调整，《${courseName}》本次课程暂停进行。</p><p>后续补课时间和地点将另行通知，请关注课程通知。</p>`,
    }
  }

  return {
    title: '',
    priority: 'L',
    content: '',
  }
}

function applyTemplate(templateKey) {
  const template = buildTemplateContent(templateKey)
  form.title = template.title
  form.priority = template.priority
  form.content = template.content
}

function openCompose(taskId, templateKey) {
  resetForm(taskId)
  if (templateKey) {
    applyTemplate(templateKey)
  }
  formOpen.value = true
}

function handleAdd() {
  if (!taskOptions.value.length) {
    proxy.$modal.msgWarning('当前暂无可发送通知的课程')
    return
  }
  openCompose()
}

function getList() {
  loading.value = true
  listTeacherNotice(buildQueryParams())
    .then((res) => {
      dataList.value = res.data.data || []
      total.value = res.data.total || 0
      syncDetailWithLatestList()
    })
    .finally(() => {
      loading.value = false
    })
}

function syncDetailWithLatestList() {
  if (!detailOpen.value || !detail.value?.id || activeTab.value !== 'created') {
    return
  }

  const latest = dataList.value.find(item => String(item.id) === String(detail.value.id))
  if (latest) {
    detail.value = { ...latest }
  }
}

function getTaskOptions() {
  return listMyTask({ pageNum: 1, pageSize: 1000 }).then((res) => {
    taskOptions.value = (res.data.data || []).map((item) => ({
      ...item,
      id: String(item.id),
      label: buildTaskLabel(item),
    }))
  })
}

function submitForm() {
  proxy.$refs.formRef.validate((valid) => {
    if (!valid) {
      return
    }
    submitting.value = true
    addTeacherNotice({ ...form })
      .then(() => {
        proxy.$modal.msgSuccess('课程通知已发送')
        formOpen.value = false
        activeTab.value = 'created'
        queryParams.taskId = form.target_task
        queryParams.status = undefined
        queryParams.pageNum = 1
        getList()
      })
      .finally(() => {
        submitting.value = false
      })
  })
}

function handleView(row) {
  detail.value = { ...row }
  detailScope.value = activeTab.value
  detailOpen.value = true
  if (activeTab.value !== 'inbox' || row.is_read) {
    return
  }
  readTeacherNotice({ noticeId: row.id }).then(() => {
    row.is_read = true
    detail.value.is_read = true
  })
}

function handleRevoke(row) {
  proxy.$modal.confirm(`确认撤回通知“${row.title}”吗？`).then(() => {
    return revokeTeacherNotice(row.id)
  }).then(() => {
    proxy.$modal.msgSuccess('通知已撤回')
    if (String(detail.value.id) === String(row.id)) {
      detail.value = { ...detail.value, status: '2' }
    }
    getList()
    if (String(currentReadNoticeId.value) === String(row.id)) {
      loadReadStatus()
    }
  }).catch(() => {})
}

function handleResend(row) {
  proxy.$modal.confirm(`确认再次发送通知“${row.title}”吗？重新发送后阅读状态会清零。`).then(() => {
    return resendTeacherNotice(row.id)
  }).then(() => {
    proxy.$modal.msgSuccess('通知已重新发送')
    if (String(detail.value.id) === String(row.id)) {
      detail.value = {
        ...detail.value,
        status: '1',
        read_count: 0,
        unread_count: row.target_total || detail.value.target_total || 0,
      }
    }
    getList()
    if (String(currentReadNoticeId.value) === String(row.id)) {
      loadReadStatus()
    }
  }).catch(() => {})
}

function openReadStatus(row) {
  currentReadNoticeId.value = row.id
  readStatusSummary.value = { ...row }
  readStatusOpen.value = true
  readStatusQuery.pageNum = 1
  loadReadStatus()
}

function loadReadStatus() {
  if (!currentReadNoticeId.value) {
    return
  }

  readStatusLoading.value = true
  getTeacherNoticeReadStatus(currentReadNoticeId.value, { ...readStatusQuery })
    .then((res) => {
      const payload = res.data || {}
      readStatusList.value = payload.data || []
      readStatusTotal.value = payload.total || 0
      readStatusSummary.value = payload.summary || readStatusSummary.value

      if (String(detail.value.id) === String(currentReadNoticeId.value)) {
        detail.value = { ...detail.value, ...readStatusSummary.value }
      }
    })
    .finally(() => {
      readStatusLoading.value = false
    })
}

function handleReadStatusQuery() {
  readStatusQuery.pageNum = 1
  loadReadStatus()
}

function resetReadStatusQuery() {
  proxy.resetForm('readStatusQueryRef')
  readStatusQuery.keyword = undefined
  readStatusQuery.readStatus = undefined
  handleReadStatusQuery()
}

function applyRouteState() {
  const routeTab = normalizeQueryValue(route.query.tab)
  activeTab.value = routeTab === 'inbox' ? 'inbox' : 'created'

  const routeTaskId = normalizeTaskId(route.query.taskId)
  queryParams.taskId = activeTab.value === 'created' ? routeTaskId : undefined

  const shouldCompose = normalizeQueryValue(route.query.compose) === '1'
  const templateKey = normalizeQueryValue(route.query.template)
  if (shouldCompose) {
    activeTab.value = 'created'
    openCompose(routeTaskId, typeof templateKey === 'string' ? templateKey : undefined)

    const nextQuery = { ...route.query }
    delete nextQuery.compose
    delete nextQuery.template
    router.replace({ path: route.path, query: nextQuery })
  }
}

watch(activeTab, () => {
  if (!initialized.value) {
    return
  }
  queryParams.pageNum = 1
  if (activeTab.value !== 'created') {
    queryParams.taskId = undefined
    queryParams.status = undefined
  }
  getList()
})

onMounted(() => {
  getTaskOptions().then(() => {
    applyRouteState()
    initialized.value = true
    getList()
  })
})
</script>

<style scoped lang="scss">
.notice-hero {
  margin-bottom: 16px;
  padding: 18px 20px;
  border-radius: 12px;
  background: linear-gradient(135deg, #ecf5ff 0%, #f4f9ff 55%, #fff7e6 100%);
  border: 1px solid #d9ecff;
}

.notice-hero__title {
  font-size: 20px;
  font-weight: 600;
  color: #303133;
}

.notice-hero__desc {
  margin-top: 6px;
  font-size: 14px;
  color: #606266;
}

.notice-tabs {
  margin-bottom: 4px;
}

.notice-alert {
  margin-bottom: 16px;
}

.template-bar {
  display: flex;
  align-items: center;
  gap: 8px;
  margin-bottom: 16px;
  padding: 10px 12px;
  border-radius: 8px;
  background: #f8fafc;
}

.template-bar__label {
  color: #606266;
  font-size: 13px;
  white-space: nowrap;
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
  width: 100%;
  white-space: normal;
  line-height: 1.6;
}

.notice-dot {
  margin-right: 8px;
}

.notice-table {
  width: 100%;
}

.notice-table--created {
  min-width: 100%;
}

.notice-table--inbox {
  min-width: 100%;
}

.notice-table :deep(.el-scrollbar__bar.is-horizontal) {
  height: 12px;
}

.notice-table :deep(.el-scrollbar__thumb) {
  background-color: rgba(64, 158, 255, 0.45);
}

.notice-actions {
  display: inline-flex;
  align-items: center;
  gap: 14px;
  flex-wrap: nowrap;
  white-space: nowrap;
}

.send-tip {
  margin-bottom: 16px;
  padding: 10px 12px;
  border-radius: 8px;
  background: #f4f4f5;
  color: #606266;
  font-size: 13px;
  line-height: 1.6;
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

.detail-summary,
.read-status-summary {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 12px;
  margin-bottom: 16px;
}

.summary-card {
  border-radius: 12px;
  padding: 14px 16px;
  background: #f8fafc;
  border: 1px solid #edf2f7;
  display: flex;
  flex-direction: column;
  gap: 8px;
  color: #606266;
}

.summary-card strong {
  color: #303133;
  font-size: 18px;
  line-height: 1.4;
}

.read-status-filter {
  margin-bottom: 16px;
}

.notice-content {
  min-height: 160px;
  line-height: 1.8;
  color: #303133;
}

@media (max-width: 991px) {
  .detail-summary,
  .read-status-summary {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
}

@media (max-width: 767px) {
  .detail-summary,
  .read-status-summary {
    grid-template-columns: 1fr;
  }
}
</style>
