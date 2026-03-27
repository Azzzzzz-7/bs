<template>
  <div class="app-container">
    <el-form ref="queryRef" :model="queryParams" :inline="true" v-show="showSearch" label-width="80px">
      <el-form-item label="审核状态" prop="status">
        <el-select
          v-model="queryParams.status"
          placeholder="全部状态"
          clearable
          style="width: 140px"
          @change="handleQuery"
          @clear="handleQuery"
        >
          <el-option label="待审核" value="0" />
          <el-option label="已通过" value="1" />
          <el-option label="已驳回" value="2" />
        </el-select>
      </el-form-item>
      <el-form-item>
        <el-button type="primary" icon="Search" @click="handleQuery">搜索</el-button>
        <el-button icon="Refresh" @click="resetQuery">重置</el-button>
      </el-form-item>
    </el-form>

    <right-toolbar v-model:showSearch="showSearch" @queryTable="getList" />

    <el-table v-loading="loading" :data="dataList" border stripe>
      <el-table-column type="index" label="序号" width="60" align="center" />
      <el-table-column label="课程任务" align="center" prop="task_name" min-width="170" :show-overflow-tooltip="true" />
      <el-table-column label="申请教师" align="center" prop="teacher_name" width="120" />
      <el-table-column label="申请类型" align="center" width="90">
        <template #default="{ row }">
          <el-tag :type="row.type === '1' ? 'warning' : 'danger'">{{ row.type === '1' ? '调课' : '代课' }}</el-tag>
        </template>
      </el-table-column>
      <el-table-column label="原上课时间" align="center" prop="orig_time" width="140" :show-overflow-tooltip="true" />
      <el-table-column label="调整后时间" align="center" prop="new_time" width="140" :show-overflow-tooltip="true" />
      <el-table-column label="调整后地点" align="center" prop="new_location" width="130" :show-overflow-tooltip="true" />
      <el-table-column label="申请原因" align="center" prop="apply_reason" min-width="180" :show-overflow-tooltip="true" />
      <el-table-column label="状态" align="center" width="90">
        <template #default="{ row }">
          <el-tag :type="statusTag(row.status)">{{ statusLabel(row.status) }}</el-tag>
        </template>
      </el-table-column>
      <el-table-column label="审核意见" align="center" prop="review_comment" min-width="160" :show-overflow-tooltip="true" />
      <el-table-column label="申请时间" align="center" prop="create_time" width="170" />
      <el-table-column label="操作" align="center" width="180" fixed="right">
        <template #default="{ row }">
          <el-button
            v-if="row.status === '0'"
            link
            type="success"
            icon="CircleCheck"
            @click="openAudit(row, '1')"
            v-hasPermi="['teaching:admin:adjustment:audit']"
          >
            通过
          </el-button>
          <el-button
            v-if="row.status === '0'"
            link
            type="danger"
            icon="CircleClose"
            @click="openAudit(row, '2')"
            v-hasPermi="['teaching:admin:adjustment:audit']"
          >
            驳回
          </el-button>
          <span v-if="row.status !== '0'" style="color: #909399">已处理</span>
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

    <el-dialog :title="auditForm.status === '1' ? '通过申请' : '驳回申请'" v-model="auditOpen" width="560px" append-to-body>
      <el-descriptions :column="1" border size="small" v-if="currentRow.id">
        <el-descriptions-item label="课程任务">{{ currentRow.task_name || "-" }}</el-descriptions-item>
        <el-descriptions-item label="申请教师">{{ currentRow.teacher_name || "-" }}</el-descriptions-item>
        <el-descriptions-item label="申请类型">{{ currentRow.type === "1" ? "调课" : "代课" }}</el-descriptions-item>
        <el-descriptions-item label="调整后时间">{{ currentRow.new_time || "-" }}</el-descriptions-item>
        <el-descriptions-item label="调整后地点">{{ currentRow.new_location || "-" }}</el-descriptions-item>
      </el-descriptions>

      <el-form ref="auditRef" :model="auditForm" :rules="auditRules" label-width="90px" style="margin-top: 14px">
        <el-form-item label="审核意见" prop="reviewComment">
          <el-input
            v-model="auditForm.reviewComment"
            type="textarea"
            :rows="4"
            :placeholder="auditForm.status === '1' ? '可选，填写通过说明' : '请填写驳回原因'"
            maxlength="500"
            show-word-limit
          />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button type="primary" :loading="auditLoading" @click="submitAudit">确 定</el-button>
        <el-button @click="auditOpen = false">取 消</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup name="TeachingAdminAdjustment">
import { listAdminAdjustment, auditAdminAdjustment } from "@/api/teaching/admin"

const { proxy } = getCurrentInstance()

const loading = ref(false)
const showSearch = ref(true)
const dataList = ref([])
const total = ref(0)

const queryParams = reactive({
  pageNum: 1,
  pageSize: 10,
  status: undefined
})

const auditOpen = ref(false)
const auditLoading = ref(false)
const currentRow = ref({})
const auditForm = reactive({
  id: undefined,
  status: "1",
  reviewComment: ""
})

const auditRules = {
  reviewComment: [
    {
      validator: (rule, value, callback) => {
        if (auditForm.status === "2" && !String(value || "").trim()) {
          callback(new Error("驳回时请填写审核意见"))
          return
        }
        callback()
      },
      trigger: "blur"
    }
  ]
}

function statusLabel(status) {
  return { "0": "待审核", "1": "已通过", "2": "已驳回" }[status] || status
}

function statusTag(status) {
  return { "0": "warning", "1": "success", "2": "danger" }[status] || "info"
}

function getList() {
  loading.value = true
  listAdminAdjustment(queryParams).then(res => {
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
  proxy.resetForm("queryRef")
  queryParams.pageNum = 1
  queryParams.status = undefined
  getList()
}

function openAudit(row, status) {
  currentRow.value = row || {}
  auditForm.id = row.id
  auditForm.status = status
  auditForm.reviewComment = ""
  auditOpen.value = true
}

function submitAudit() {
  proxy.$refs.auditRef.validate(valid => {
    if (!valid) return
    auditLoading.value = true
    auditAdminAdjustment(auditForm.id, {
      status: auditForm.status,
      reviewComment: auditForm.reviewComment
    }).then(() => {
      proxy.$modal.msgSuccess("审核完成")
      auditOpen.value = false
      getList()
    }).finally(() => {
      auditLoading.value = false
    })
  })
}

getList()
</script>
