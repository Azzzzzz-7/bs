<template>
  <div class="app-container">
    <el-row :gutter="10" class="mb8">
      <el-col :span="1.5">
        <el-button type="primary" plain icon="Plus" @click="handleAdd" v-hasPermi="['teaching:teacher:adjustment:add']">申请调课</el-button>
      </el-col>
      <el-form-item label="状态" style="margin-left:10px;margin-bottom:0">
        <el-select v-model="queryStatus" clearable placeholder="全部状态" style="width:120px" @change="getList">
          <el-option label="待审核" value="0" />
          <el-option label="已通过" value="1" />
          <el-option label="已驳回" value="2" />
        </el-select>
      </el-form-item>
      <right-toolbar @queryTable="getList"></right-toolbar>
    </el-row>

    <el-table v-loading="loading" :data="dataList" border stripe>
      <el-table-column type="index" label="序号" width="60" align="center" />
      <el-table-column label="课程名称" align="center" prop="course_name" :show-overflow-tooltip="true" />
      <el-table-column label="学期" align="center" prop="semester" width="100" />
      <el-table-column label="类型" align="center" width="90">
        <template #default="scope">
          <el-tag :type="scope.row.type === '1' ? 'warning' : 'danger'">
            {{ scope.row.type === '1' ? '调课' : '代课' }}
          </el-tag>
        </template>
      </el-table-column>
      <el-table-column label="原上课时间" align="center" prop="orig_time" width="130" :show-overflow-tooltip="true" />
      <el-table-column label="调整后时间" align="center" prop="new_time" width="130" :show-overflow-tooltip="true" />
      <el-table-column label="调整后地点" align="center" prop="new_location" width="120" :show-overflow-tooltip="true" />
      <el-table-column label="申请原因" align="center" prop="apply_reason" :show-overflow-tooltip="true" />
      <el-table-column label="状态" align="center" width="90">
        <template #default="scope">
          <el-tag :type="statusTag(scope.row.status)">{{ statusLabel(scope.row.status) }}</el-tag>
        </template>
      </el-table-column>
      <el-table-column label="审核意见" align="center" prop="review_comment" :show-overflow-tooltip="true" width="130" />
      <el-table-column label="申请时间" align="center" prop="create_time" width="170" />
    </el-table>

    <pagination v-show="total > 0" :total="total" v-model:page="queryParams.pageNum" v-model:limit="queryParams.pageSize" @pagination="getList" />

    <el-dialog title="申请调课/代课" v-model="dialogOpen" width="560px" append-to-body>
      <el-form :model="form" ref="formRef" label-width="100px" :rules="rules">
        <el-form-item label="选择课程" prop="taskId">
          <el-select v-model="form.taskId" placeholder="请选择课程" style="width:100%">
            <el-option v-for="t in taskOptions" :key="t.id" :label="`${t.course_name}(${t.semester})`" :value="t.id" />
          </el-select>
        </el-form-item>
        <el-form-item label="申请类型" prop="type">
          <el-radio-group v-model="form.type">
            <el-radio label="1">调课</el-radio>
            <el-radio label="2">代课</el-radio>
          </el-radio-group>
        </el-form-item>
        <el-form-item label="调整后时间" prop="newTime">
          <el-input v-model="form.newTime" placeholder="例：周五 1-2节" />
        </el-form-item>
        <el-form-item label="调整后地点">
          <el-input v-model="form.newLocation" placeholder="可选" />
        </el-form-item>
        <el-form-item label="申请原因" prop="applyReason">
          <el-input v-model="form.applyReason" type="textarea" :rows="3" placeholder="请说明调课原因" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button type="primary" :loading="submitting" @click="submitForm">提 交</el-button>
        <el-button @click="dialogOpen = false">取 消</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup name="TeacherAdjustment">
import { listAdjustment, addAdjustment } from '@/api/teaching/teacher'
import { listMyTask } from '@/api/teaching/teacher'

const { proxy } = getCurrentInstance()
const dataList = ref([])
const loading = ref(true)
const total = ref(0)
const queryStatus = ref(undefined)
const queryParams = reactive({ pageNum: 1, pageSize: 10 })

const dialogOpen = ref(false)
const submitting = ref(false)
const taskOptions = ref([])
const form = ref({ taskId: undefined, type: '1', newTime: '', newLocation: '', applyReason: '' })
const rules = {
  taskId: [{ required: true, message: '请选择课程', trigger: 'change' }],
  type: [{ required: true, message: '请选择类型', trigger: 'change' }],
  newTime: [{ required: true, message: '请填写调整后时间', trigger: 'blur' }],
  applyReason: [{ required: true, message: '请填写申请原因', trigger: 'blur' }],
}

function statusLabel(s) { return { '0': '待审核', '1': '已通过', '2': '已驳回' }[s] || s }
function statusTag(s) { return { '0': 'warning', '1': 'success', '2': 'danger' }[s] || 'info' }

function getList() {
  loading.value = true
  listAdjustment({ ...queryParams, status: queryStatus.value }).then(res => {
    loading.value = false
    dataList.value = res.data.data || []
    total.value = res.data.total || 0
  })
}

function handleAdd() {
  form.value = { taskId: undefined, type: '1', newTime: '', newLocation: '', applyReason: '' }
  listMyTask({ pageNum: 1, pageSize: 999 }).then(res => { taskOptions.value = res.data.data || [] })
  dialogOpen.value = true
}

function submitForm() {
  proxy.$refs.formRef.validate(valid => {
    if (!valid) return
    submitting.value = true
    addAdjustment(form.value).then(() => {
      proxy.$modal.msgSuccess('申请提交成功')
      submitting.value = false
      dialogOpen.value = false
      getList()
    }).catch(() => { submitting.value = false })
  })
}

getList()
</script>
