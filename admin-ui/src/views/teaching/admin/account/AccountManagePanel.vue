<template>
  <div class="app-container">
    <el-form
      ref="queryRef"
      :model="queryParams"
      :inline="true"
      label-width="68px"
      v-show="showSearch"
    >
      <el-form-item :label="usernameLabel" prop="username">
        <el-input
          v-model="queryParams.username"
          :placeholder="`请输入${usernameLabel}`"
          clearable
          style="width: 200px"
          @keyup.enter="handleQuery"
        />
      </el-form-item>
      <el-form-item label="姓名" prop="nickName">
        <el-input
          v-model="queryParams.nickName"
          :placeholder="`请输入${userLabel}姓名`"
          clearable
          style="width: 200px"
          @keyup.enter="handleQuery"
        />
      </el-form-item>
      <el-form-item label="院系" prop="deptId">
        <el-tree-select
          v-model="queryParams.deptId"
          :data="deptOptions"
          :props="{ value: 'id', label: 'label', children: 'children' }"
          value-key="id"
          clearable
          check-strictly
          placeholder="请选择院系"
          style="width: 220px"
          @change="handleQuery"
        />
      </el-form-item>
      <el-form-item label="专业" prop="major">
        <el-input
          v-model="queryParams.major"
          placeholder="请输入专业"
          clearable
          style="width: 200px"
          @keyup.enter="handleQuery"
        />
      </el-form-item>
      <el-form-item label="状态" prop="status">
        <el-select
          v-model="queryParams.status"
          placeholder="请选择状态"
          clearable
          style="width: 140px"
          @change="handleQuery"
        >
          <el-option label="启用" value="0" />
          <el-option label="禁用" value="1" />
        </el-select>
      </el-form-item>
      <el-form-item>
        <el-button type="primary" icon="Search" @click="handleQuery">搜索</el-button>
        <el-button icon="Refresh" @click="resetQuery">重置</el-button>
      </el-form-item>
    </el-form>

    <el-row :gutter="10" class="mb8">
      <el-col :span="1.5">
        <el-button
          type="primary"
          plain
          icon="Plus"
          @click="handleAdd"
          v-hasPermi="[permissions.add]"
        >
          新增
        </el-button>
      </el-col>
      <el-col :span="1.5">
        <el-button
          type="danger"
          plain
          icon="Delete"
          :disabled="multiple"
          @click="handleDelete()"
          v-hasPermi="[permissions.remove]"
        >
          删除
        </el-button>
      </el-col>
      <el-col :span="1.5">
        <el-button
          type="info"
          plain
          icon="Upload"
          @click="handleImport"
          v-hasPermi="[permissions.import]"
        >
          导入
        </el-button>
      </el-col>
      <el-col :span="1.5">
        <el-button
          type="warning"
          plain
          icon="Download"
          @click="handleExport"
          v-hasPermi="[permissions.export]"
        >
          导出
        </el-button>
      </el-col>
      <right-toolbar v-model:showSearch="showSearch" @queryTable="getList" />
    </el-row>

    <el-table v-loading="loading" :data="dataList" @selection-change="handleSelectionChange">
      <el-table-column type="selection" width="50" align="center" />
      <el-table-column :label="usernameLabel" align="center" prop="username" min-width="120" />
      <el-table-column label="姓名" align="center" prop="nickName" min-width="110" />
      <el-table-column label="院系" align="center" prop="deptName" min-width="140" />
      <el-table-column label="专业" align="center" prop="major" min-width="140" />
      <el-table-column label="手机号" align="center" prop="phone" width="120" />
      <el-table-column label="邮箱" align="center" prop="email" min-width="180" :show-overflow-tooltip="true" />
      <el-table-column label="状态" align="center" width="100">
        <template #default="scope">
          <el-switch
            v-model="scope.row.status"
            active-value="0"
            inactive-value="1"
            @change="handleStatusChange(scope.row)"
            v-hasPermi="[permissions.edit]"
          />
          <el-tag
            v-if="!hasEditPermission"
            :type="scope.row.status === '0' ? 'success' : 'danger'"
          >
            {{ scope.row.status === '0' ? '启用' : '禁用' }}
          </el-tag>
        </template>
      </el-table-column>
      <el-table-column label="创建时间" align="center" prop="create_time" width="180" />
      <el-table-column label="操作" align="center" width="280">
        <template #default="scope">
          <el-button
            v-if="hasDetailApi"
            link
            type="primary"
            icon="View"
            @click="handleShowDetail(scope.row)"
          >
            详情
          </el-button>
          <el-button
            link
            type="primary"
            icon="Edit"
            @click="handleUpdate(scope.row)"
            v-hasPermi="[permissions.edit]"
          >
            修改
          </el-button>
          <el-button
            link
            type="primary"
            icon="Key"
            @click="handleResetPwd(scope.row)"
            v-hasPermi="[permissions.resetPwd]"
          >
            重置密码
          </el-button>
          <el-button
            link
            type="primary"
            icon="Delete"
            @click="handleDelete(scope.row)"
            v-hasPermi="[permissions.remove]"
          >
            删除
          </el-button>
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

    <el-dialog :title="dialogTitle" v-model="open" width="560px" append-to-body>
      <el-form ref="formRef" :model="form" :rules="rules" label-width="88px">
        <el-row :gutter="16">
          <el-col :span="12">
            <el-form-item :label="usernameLabel" prop="username">
              <el-input
                v-model="form.username"
                :placeholder="`请输入${usernameLabel}`"
                :disabled="form.userId !== undefined"
              />
            </el-form-item>
          </el-col>
          <el-col :span="12">
            <el-form-item label="姓名" prop="nickName">
              <el-input v-model="form.nickName" :placeholder="`请输入${userLabel}姓名`" />
            </el-form-item>
          </el-col>
        </el-row>
        <el-row :gutter="16">
          <el-col :span="12">
            <el-form-item label="所属院系" prop="deptId">
              <el-tree-select
                v-model="form.deptId"
                :data="deptOptions"
                :props="{ value: 'id', label: 'label', children: 'children' }"
                value-key="id"
                placeholder="请选择院系"
                check-strictly
              />
            </el-form-item>
          </el-col>
          <el-col :span="12">
            <el-form-item label="专业" prop="major">
              <el-input v-model="form.major" placeholder="请输入专业" />
            </el-form-item>
          </el-col>
        </el-row>
        <el-row :gutter="16">
          <el-col :span="12">
            <el-form-item label="手机号" prop="phone">
              <el-input v-model="form.phone" placeholder="请输入手机号" maxlength="11" />
            </el-form-item>
          </el-col>
          <el-col :span="12">
            <el-form-item label="邮箱" prop="email">
              <el-input v-model="form.email" placeholder="请输入邮箱" />
            </el-form-item>
          </el-col>
        </el-row>
        <el-row :gutter="16">
          <el-col :span="12">
            <el-form-item label="状态" prop="status">
              <el-radio-group v-model="form.status">
                <el-radio label="0">启用</el-radio>
                <el-radio label="1">禁用</el-radio>
              </el-radio-group>
            </el-form-item>
          </el-col>
          <el-col :span="12">
            <el-form-item v-if="form.userId === undefined" label="初始密码" prop="password">
              <el-input
                v-model="form.password"
                placeholder="为空默认123456"
                type="password"
                show-password
              />
            </el-form-item>
          </el-col>
        </el-row>
      </el-form>
      <template #footer>
        <el-button type="primary" @click="submitForm">确定</el-button>
        <el-button @click="open = false">取消</el-button>
      </template>
    </el-dialog>

    <el-dialog :title="`${userLabel}详情`" v-model="detailOpen" width="680px" append-to-body>
      <el-descriptions :column="2" border>
        <el-descriptions-item :label="usernameLabel">{{ detailData.username || '-' }}</el-descriptions-item>
        <el-descriptions-item label="姓名">{{ detailData.nickName || '-' }}</el-descriptions-item>
        <el-descriptions-item label="所属院系">{{ detailData.deptName || '-' }}</el-descriptions-item>
        <el-descriptions-item label="专业">{{ detailData.major || '-' }}</el-descriptions-item>
        <el-descriptions-item label="手机号">{{ detailData.phone || '-' }}</el-descriptions-item>
        <el-descriptions-item label="邮箱">{{ detailData.email || '-' }}</el-descriptions-item>
        <el-descriptions-item label="状态">{{ formatStatus(detailData.status) }}</el-descriptions-item>
        <el-descriptions-item label="性别">{{ formatSex(detailData.sex) }}</el-descriptions-item>
        <el-descriptions-item label="创建时间">{{ detailData.create_time || '-' }}</el-descriptions-item>
        <el-descriptions-item label="备注">{{ detailData.remark || '-' }}</el-descriptions-item>
      </el-descriptions>
      <template #footer>
        <el-button @click="detailOpen = false">关闭</el-button>
      </template>
    </el-dialog>

    <el-dialog :title="`${userLabel}导入`" v-model="upload.open" width="440px" append-to-body>
      <div class="upload-tip">
        Excel模板列：{{ usernameLabel }}、姓名、院系（支持院系名称或院系ID）、性别（可选）、手机号（可选）、专业（可选）
      </div>
      <el-upload
        ref="uploadRef"
        :limit="1"
        accept=".xlsx"
        :action="upload.url"
        :headers="upload.headers"
        :auto-upload="false"
        :on-success="handleUploadSuccess"
        :on-error="handleUploadError"
        drag
      >
        <el-icon class="upload-icon"><UploadFilled /></el-icon>
        <div>将文件拖到此处，或<em>点击上传</em></div>
      </el-upload>
      <template #footer>
        <el-button @click="upload.open = false">取消</el-button>
        <el-button type="primary" @click="submitUpload">确定</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup name="AccountManagePanel">
import { deptTreeSelect } from '@/api/system/user'
import auth from '@/plugins/auth'
import { getToken } from '@/utils/auth'

const props = defineProps({
  userLabel: {
    type: String,
    required: true
  },
  usernameLabel: {
    type: String,
    required: true
  },
  permissions: {
    type: Object,
    required: true
  },
  api: {
    type: Object,
    required: true
  },
  importPath: {
    type: String,
    required: true
  },
  exportPath: {
    type: String,
    required: true
  },
  exportPrefix: {
    type: String,
    required: true
  }
})

const { proxy } = getCurrentInstance()
const loading = ref(false)
const showSearch = ref(true)
const open = ref(false)
const detailOpen = ref(false)
const total = ref(0)
const dataList = ref([])
const ids = ref([])
const multiple = ref(true)
const deptOptions = ref([])
const uploadRef = ref(null)
const detailData = reactive({})

const upload = reactive({
  open: false,
  url: import.meta.env.VITE_APP_BASE_API + props.importPath,
  headers: {
    Authorization: getToken()
  }
})

const hasEditPermission = computed(() => auth.hasPermi(props.permissions.edit))
const hasDetailApi = computed(() => typeof props.api?.detail === 'function')
const dialogMode = ref('add')
const dialogTitle = computed(() => dialogMode.value === 'add' ? `新增${props.userLabel}` : `修改${props.userLabel}`)

const queryParams = reactive({
  pageNum: 1,
  pageSize: 10,
  username: undefined,
  nickName: undefined,
  deptId: undefined,
  major: undefined,
  status: undefined
})

watch(() => queryParams.deptId, (newVal, oldVal) => {
  if (newVal === oldVal) {
    return
  }
  handleQuery()
})

watch(() => queryParams.status, (newVal, oldVal) => {
  if (newVal === oldVal) {
    return
  }
  handleQuery()
})

const form = reactive({
  userId: undefined,
  username: undefined,
  nickName: undefined,
  deptId: undefined,
  major: undefined,
  phone: undefined,
  email: undefined,
  status: '0',
  password: undefined
})

const rules = {
  username: [{ required: true, message: `${props.usernameLabel}不能为空`, trigger: 'blur' }],
  nickName: [{ required: true, message: '姓名不能为空', trigger: 'blur' }],
  deptId: [{ required: true, message: '请选择所属院系', trigger: 'change' }],
  password: [{ required: true, message: '请输入初始密码', trigger: 'blur' }],
  phone: [{ pattern: /^$|^1[3-9]\d{9}$/, message: '请输入正确的手机号', trigger: 'blur' }],
  email: [{ type: 'email', message: '请输入正确的邮箱', trigger: 'blur' }]
}

function getDeptTree() {
  deptTreeSelect().then(res => {
    deptOptions.value = res.data || []
  })
}

function getList() {
  loading.value = true
  props.api.list(queryParams).then(res => {
    dataList.value = res.data.data || []
    total.value = res.data.total || 0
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
  queryParams.pageNum = 1
  queryParams.pageSize = 10
  getList()
}

function handleSelectionChange(selection) {
  ids.value = selection.map(item => item.userId)
  multiple.value = !selection.length
}

function resetFormData() {
  Object.assign(form, {
    userId: undefined,
    username: undefined,
    nickName: undefined,
    deptId: undefined,
    major: undefined,
    phone: undefined,
    email: undefined,
    status: '0',
    password: undefined
  })
  proxy.resetForm('formRef')
}

function handleAdd() {
  dialogMode.value = 'add'
  resetFormData()
  open.value = true
}

function handleUpdate(row) {
  dialogMode.value = 'edit'
  resetFormData()
  Object.assign(form, {
    ...row,
    password: undefined
  })
  open.value = true
}

function submitForm() {
  proxy.$refs.formRef.validate(valid => {
    if (!valid) {
      return
    }

    const request = form.userId !== undefined ? props.api.update(form) : props.api.add(form)
    request.then(() => {
      proxy.$modal.msgSuccess(form.userId !== undefined ? '修改成功' : '新增成功')
      open.value = false
      getList()
    })
  })
}

function handleDelete(row) {
  const userIds = row?.userId || ids.value.join(',')
  if (!userIds) {
    return
  }

  proxy.$modal.confirm(`确认删除所选${props.userLabel}账号吗？`).then(() => {
    return props.api.remove(userIds)
  }).then(() => {
    proxy.$modal.msgSuccess('删除成功')
    getList()
  }).catch(() => {})
}

function handleStatusChange(row) {
  const nextStatus = row.status
  const text = nextStatus === '0' ? '启用' : '禁用'
  proxy.$modal.confirm(`确认要${text}“${row.username}”吗？`).then(() => {
    return props.api.changeStatus(row.userId, nextStatus)
  }).then(() => {
    proxy.$modal.msgSuccess(`${text}成功`)
  }).catch(() => {
    row.status = nextStatus === '0' ? '1' : '0'
  })
}

function formatStatus(status) {
  return status === '0' ? '启用' : status === '1' ? '禁用' : '-'
}

function formatSex(sex) {
  if (sex === '0') return '男'
  if (sex === '1') return '女'
  if (sex === '2') return '未知'
  return '-'
}

function handleShowDetail(row) {
  if (!hasDetailApi.value) {
    return
  }

  props.api.detail(row.userId).then(res => {
    const payload = res.data || {}
    Object.assign(detailData, {
      userId: payload.userId,
      username: payload.username,
      nickName: payload.nickName,
      deptName: payload.deptName,
      major: payload.major,
      phone: payload.phone,
      email: payload.email,
      sex: payload.sex,
      status: payload.status,
      create_time: payload.create_time,
      remark: payload.remark
    })
    detailOpen.value = true
  })
}

function handleResetPwd(row) {
  proxy.$prompt(`请输入“${row.username}”的新密码`, '系统提示', {
    confirmButtonText: '确定',
    cancelButtonText: '取消',
    closeOnClickModal: false,
    inputPattern: /^.{5,20}$/,
    inputErrorMessage: '密码长度必须在 5 到 20 个字符之间'
  }).then(({ value }) => {
    props.api.resetPwd(row.userId, value).then(() => {
      proxy.$modal.msgSuccess(`重置成功，新密码为：${value}`)
    })
  }).catch(() => {})
}

function handleImport() {
  upload.headers = { Authorization: getToken() }
  upload.open = true
}

function submitUpload() {
  uploadRef.value?.submit()
}

function handleUploadSuccess(res) {
  upload.open = false
  uploadRef.value?.clearFiles()
  if (res.code !== 200) {
    proxy.$modal.msgError(res.msg || '导入失败')
    return
  }

  const success = res.data?.success || 0
  const fail = res.data?.fail || 0
  const failDetail = res.data?.failDetail || []
  const summary = `导入成功${success}条，失败${fail}条`
  if (failDetail.length) {
    proxy.$modal.alertWarning(`${summary}\n\n${failDetail.join('\n')}`)
  } else {
    proxy.$modal.msgSuccess(summary)
  }
  getList()
}

function handleUploadError() {
  proxy.$modal.msgError('上传失败')
}

function handleExport() {
  proxy.download(
    props.exportPath,
    { ...queryParams },
    `${props.exportPrefix}_${new Date().getTime()}.xlsx`
  )
}

onMounted(() => {
  getDeptTree()
  getList()
})
</script>

<style scoped lang="scss">
.upload-tip {
  margin-bottom: 12px;
  color: #909399;
  font-size: 13px;
  line-height: 1.6;
}

.upload-icon {
  font-size: 40px;
  color: #c0c4cc;
}
</style>
