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
              <span>{{ currentTask ? currentTask.course_name + ' - 教学计划' : '请选择课程' }}</span>
              <el-button
                type="primary"
                plain
                icon="Upload"
                size="small"
                :disabled="!currentTask"
                @click="uploadOpen = true"
                v-hasPermi="['teaching:teacher:plan:add']"
              >上传计划</el-button>
            </div>
          </template>

          <el-empty v-if="!currentTask" description="请从左侧选择课程" />
          <el-table v-else v-loading="planLoading" :data="planList" border stripe>
            <el-table-column type="index" label="序号" width="55" align="center" />
            <el-table-column label="文件名称" align="center" prop="file_name" :show-overflow-tooltip="true" />
            <el-table-column label="计划类型" align="center" width="110">
              <template #default="scope">
                <el-tag :type="typeTag(scope.row.file_type)">{{ typeLabel(scope.row.file_type) }}</el-tag>
              </template>
            </el-table-column>
            <el-table-column label="状态" align="center" width="90">
              <template #default="scope">
                <el-tag :type="scope.row.status === '1' ? 'success' : 'info'">{{ scope.row.status === '1' ? '已提交' : '草稿' }}</el-tag>
              </template>
            </el-table-column>
            <el-table-column label="上传时间" align="center" prop="create_time" width="170" />
            <el-table-column label="操作" align="center" width="100">
              <template #default="scope">
                <el-button link type="primary" icon="Download" @click="handleDownload(scope.row)">下载</el-button>
              </template>
            </el-table-column>
          </el-table>

          <pagination
            v-show="planTotal > 0"
            :total="planTotal"
            v-model:page="planQuery.pageNum"
            v-model:limit="planQuery.pageSize"
            @pagination="getPlanList"
          />
        </el-card>
      </el-col>
    </el-row>

    <el-dialog title="上传教学计划" v-model="uploadOpen" width="500px" append-to-body>
      <el-form :model="uploadForm" ref="uploadFormRef" label-width="90px" :rules="uploadRules">
        <el-form-item label="计划类型" prop="fileType">
          <el-select v-model="uploadForm.fileType" style="width:100%">
            <el-option label="教学大纲" value="1" />
            <el-option label="授课计划" value="2" />
            <el-option label="考核方案" value="3" />
          </el-select>
        </el-form-item>
        <el-form-item label="选择文件" prop="file">
          <el-upload
            ref="uploadRef"
            :auto-upload="false"
            :limit="1"
            :on-change="handleFileChange"
            :on-remove="handleFileRemove"
          >
            <el-button type="primary" plain>选择文件</el-button>
          </el-upload>
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button type="primary" :loading="uploading" @click="submitUpload">确 定</el-button>
        <el-button @click="uploadOpen = false">取 消</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup name="TeacherPlan">
import { listMyTask, listPlan, uploadPlan } from '@/api/teaching/teacher'

const route = useRoute()
const { proxy } = getCurrentInstance()

const taskList = ref([])
const taskLoading = ref(true)
const currentTask = ref(null)

const planList = ref([])
const planLoading = ref(false)
const planTotal = ref(0)
const planQuery = reactive({ pageNum: 1, pageSize: 10, taskId: undefined })

const uploadOpen = ref(false)
const uploading = ref(false)
const uploadForm = ref({ fileType: '1', file: null, fileName: '' })
const uploadRules = { fileType: [{ required: true, message: '请选择类型', trigger: 'change' }] }

function typeLabel(v) {
  return { '1': '教学大纲', '2': '授课计划', '3': '考核方案' }[v] || v
}

function typeTag(v) {
  return { '1': '', '2': 'success', '3': 'warning' }[v] || 'info'
}

function getTaskList() {
  taskLoading.value = true
  listMyTask({ pageNum: 1, pageSize: 999 }).then(res => {
    taskLoading.value = false
    taskList.value = res.data.data || []

    const initId = route.query.taskId
    if (!initId) return
    const found = taskList.value.find(t => String(t.id) === String(initId))
    if (found) {
      currentTask.value = found
      planQuery.taskId = found.id
      getPlanList()
    }
  }).catch(() => {
    taskLoading.value = false
  })
}

function handleTaskChange(row) {
  if (!row) return
  currentTask.value = row
  planQuery.taskId = row.id
  planQuery.pageNum = 1
  getPlanList()
}

function getPlanList() {
  if (!planQuery.taskId) return
  planLoading.value = true
  listPlan(planQuery).then(res => {
    planLoading.value = false
    planList.value = res.data.data || []
    planTotal.value = res.data.total || 0
  }).catch(() => {
    planLoading.value = false
  })
}

function handleFileChange(file) {
  uploadForm.value.file = file.raw
  uploadForm.value.fileName = file.name
}

function handleFileRemove() {
  uploadForm.value.file = null
  uploadForm.value.fileName = ''
}

function submitUpload() {
  if (!currentTask.value?.id) {
    proxy.$modal.msgWarning('请先选择课程')
    return
  }
  if (!uploadForm.value.file) {
    proxy.$modal.msgWarning('请选择文件')
    return
  }

  uploading.value = true
  const fd = new FormData()
  fd.append('taskId', currentTask.value.id)
  fd.append('fileType', uploadForm.value.fileType)
  fd.append('fileName', uploadForm.value.fileName)
  fd.append('file', uploadForm.value.file)

  uploadPlan(fd).then(() => {
    proxy.$modal.msgSuccess('上传成功')
    uploading.value = false
    uploadOpen.value = false
    uploadForm.value.file = null
    uploadForm.value.fileName = ''
    if (proxy.$refs.uploadRef) proxy.$refs.uploadRef.clearFiles()
    getPlanList()
  }).catch(() => {
    uploading.value = false
  })
}

function handleDownload(row) {
  const a = document.createElement('a')
  a.href = row.file_url
  a.download = row.file_name || 'plan'
  a.click()
}

getTaskList()
</script>
