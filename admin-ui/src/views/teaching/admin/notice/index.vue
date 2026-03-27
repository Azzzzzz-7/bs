<template>
  <div class="app-container">
    <el-form ref="queryRef" :model="queryParams" :inline="true" v-show="showSearch" label-width="70px">
      <el-form-item label="标题" prop="title">
        <el-input
          v-model="queryParams.title"
          placeholder="请输入通知标题"
          clearable
          style="width: 220px"
          @clear="handleQuery"
          @keyup.enter="handleQuery"
        />
      </el-form-item>
      <el-form-item label="类型" prop="type">
        <el-select v-model="queryParams.type" placeholder="全部类型" clearable style="width: 130px" @change="handleQuery" @clear="handleQuery">
          <el-option label="通知" value="1" />
          <el-option label="公告" value="2" />
          <el-option label="会议" value="3" />
        </el-select>
      </el-form-item>
      <el-form-item label="优先级" prop="priority">
        <el-select v-model="queryParams.priority" placeholder="全部优先级" clearable style="width: 130px" @change="handleQuery" @clear="handleQuery">
          <el-option label="普通" value="L" />
          <el-option label="紧急" value="M" />
        </el-select>
      </el-form-item>
      <el-form-item label="发布对象" prop="audience">
        <el-select v-model="queryParams.audience" placeholder="全部对象" clearable style="width: 170px" @change="handleQuery" @clear="handleQuery">
          <el-option label="全校教师" :value="AUDIENCE_ALL_TEACHERS" />
          <el-option label="特定院系教师" :value="AUDIENCE_DEPT_TEACHERS" />
          <el-option label="全体师生" :value="AUDIENCE_ALL_USERS" />
        </el-select>
      </el-form-item>
      <el-form-item label="状态" prop="status">
        <el-select v-model="queryParams.status" placeholder="全部状态" clearable style="width: 120px" @change="handleQuery" @clear="handleQuery">
          <el-option label="草稿" value="0" />
          <el-option label="已发布" value="1" />
        </el-select>
      </el-form-item>
      <el-form-item label="有效期" prop="expireStatus">
        <el-select v-model="queryParams.expireStatus" placeholder="全部" clearable style="width: 130px" @change="handleQuery" @clear="handleQuery">
          <el-option label="有效中" value="active" />
          <el-option label="已过期" value="expired" />
        </el-select>
      </el-form-item>
      <el-form-item>
        <el-button type="primary" icon="Search" @click="handleQuery">搜索</el-button>
        <el-button icon="Refresh" @click="resetQuery">重置</el-button>
      </el-form-item>
    </el-form>

    <el-row :gutter="10" class="mb8">
      <el-col :span="1.5">
        <el-button type="primary" plain icon="Plus" @click="handleAdd" v-hasPermi="['teaching:admin:notice:add']">新增</el-button>
      </el-col>
      <el-col :span="1.5">
        <el-button
          type="danger"
          plain
          icon="Delete"
          :disabled="multiple"
          @click="handleDelete"
          v-hasPermi="['teaching:admin:notice:remove']"
        >
          删除
        </el-button>
      </el-col>
      <right-toolbar v-model:showSearch="showSearch" @queryTable="getList" />
    </el-row>

    <el-table v-loading="loading" :data="dataList" @selection-change="handleSelectionChange">
      <el-table-column type="selection" width="50" align="center" />
      <el-table-column label="标题" align="left" min-width="260" prop="title" :show-overflow-tooltip="true" />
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
      <el-table-column label="发布对象" align="center" min-width="170">
        <template #default="{ row }">
          {{ audienceLabel(row) }}
        </template>
      </el-table-column>
      <el-table-column label="状态" align="center" width="90">
        <template #default="{ row }">
          <el-tag :type="row.status === '1' ? 'success' : 'info'">
            {{ row.status === '1' ? '已发布' : '草稿' }}
          </el-tag>
        </template>
      </el-table-column>
      <el-table-column label="有效期" align="center" min-width="180">
        <template #default="{ row }">
          <div>{{ row.expire_time || '长期有效' }}</div>
          <el-tag v-if="row.expire_time" :type="isExpired(row.expire_time) ? 'danger' : 'success'" size="small" effect="plain">
            {{ isExpired(row.expire_time) ? '已过期' : '有效中' }}
          </el-tag>
        </template>
      </el-table-column>
      <el-table-column label="阅读统计" align="center" min-width="200">
        <template #default="{ row }">
          <div class="read-summary">{{ formatReadSummary(row) }}</div>
          <el-progress :percentage="readPercent(row)" :stroke-width="8" :show-text="false" />
        </template>
      </el-table-column>
      <el-table-column label="发布时间" align="center" prop="publish_time" width="170" />
      <el-table-column label="操作" align="center" width="310" fixed="right">
        <template #default="{ row }">
          <el-button
            v-if="row.status === '0'"
            link
            type="primary"
            icon="Promotion"
            @click="handlePublish(row)"
            v-hasPermi="['teaching:admin:notice:edit']"
          >
            发布
          </el-button>
          <el-button link type="primary" icon="View" @click="openReadStats(row)" v-hasPermi="['teaching:admin:notice:query']">
            阅读统计
          </el-button>
          <el-button link type="primary" icon="Edit" @click="handleUpdate(row)" v-hasPermi="['teaching:admin:notice:edit']">
            修改
          </el-button>
          <el-button link type="danger" icon="Delete" @click="handleDelete(row)" v-hasPermi="['teaching:admin:notice:remove']">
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

    <el-dialog :title="title" v-model="open" width="860px" append-to-body destroy-on-close>
      <el-form :model="form" :rules="rules" ref="formRef" label-width="100px">
        <el-form-item label="通知标题" prop="title">
          <el-input v-model="form.title" maxlength="200" show-word-limit placeholder="请输入通知标题" />
        </el-form-item>
        <el-row :gutter="16">
          <el-col :span="8">
            <el-form-item label="通知类型" prop="type">
              <el-select v-model="form.type" placeholder="请选择">
                <el-option label="通知" value="1" />
                <el-option label="公告" value="2" />
                <el-option label="会议" value="3" />
              </el-select>
            </el-form-item>
          </el-col>
          <el-col :span="8">
            <el-form-item label="优先级" prop="priority">
              <el-select v-model="form.priority" placeholder="请选择">
                <el-option label="普通" value="L" />
                <el-option label="紧急" value="M" />
              </el-select>
            </el-form-item>
          </el-col>
          <el-col :span="8">
            <el-form-item label="有效期" prop="expire_time">
              <el-date-picker
                v-model="form.expire_time"
                type="datetime"
                format="YYYY-MM-DD HH:mm:ss"
                value-format="YYYY-MM-DD HH:mm:ss"
                placeholder="可选"
                clearable
                style="width: 100%"
              />
            </el-form-item>
          </el-col>
        </el-row>

        <el-form-item label="发布对象" prop="audience">
          <el-radio-group v-model="form.audience">
            <el-radio :label="AUDIENCE_ALL_TEACHERS">全校教师</el-radio>
            <el-radio :label="AUDIENCE_DEPT_TEACHERS">特定院系教师</el-radio>
            <el-radio :label="AUDIENCE_ALL_USERS">全体师生</el-radio>
          </el-radio-group>
        </el-form-item>

        <el-form-item label="目标院系" prop="target_dept" v-if="form.audience === AUDIENCE_DEPT_TEACHERS">
          <el-tree-select
            v-model="form.target_dept"
            :data="deptOptions"
            :props="{ value: 'id', label: 'label', children: 'children' }"
            value-key="id"
            placeholder="请选择目标院系"
            clearable
            check-strictly
            style="width: 100%"
          />
        </el-form-item>

        <el-form-item label="通知内容" prop="content">
          <editor :key="editorKey" v-model="form.content" :min-height="220" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button type="primary" @click="submitForm">确 定</el-button>
        <el-button @click="open = false">取 消</el-button>
      </template>
    </el-dialog>

    <el-dialog v-model="statsOpen" title="通知阅读统计" width="760px" append-to-body>
      <el-skeleton :loading="statsLoading" animated>
        <template #default>
          <div class="stats-header">
            <div class="stats-title">{{ statsData.title || '-' }}</div>
            <div class="stats-subtitle">发布对象：{{ audienceLabel(statsData) }}</div>
          </div>

          <div class="stats-grid">
            <div class="stats-card">
              <span>目标人数</span>
              <strong>{{ statsData.target_total || 0 }}</strong>
            </div>
            <div class="stats-card">
              <span>已读人数</span>
              <strong>{{ statsData.read_count || 0 }}</strong>
            </div>
            <div class="stats-card">
              <span>未读人数</span>
              <strong>{{ statsData.unread_count || 0 }}</strong>
            </div>
            <div class="stats-card">
              <span>已读率</span>
              <strong>{{ (Number(statsData.read_rate || 0)).toFixed(2) }}%</strong>
            </div>
          </div>

          <el-progress :percentage="Math.min(100, Number(statsData.read_rate || 0))" :stroke-width="14" />

          <el-divider content-position="left">分群统计</el-divider>

          <el-descriptions :column="2" border>
            <el-descriptions-item label="教师目标人数">{{ statsData.teacher_total || 0 }}</el-descriptions-item>
            <el-descriptions-item label="教师已读人数">{{ statsData.teacher_read_count || 0 }}</el-descriptions-item>
            <el-descriptions-item label="教师未读人数">{{ statsData.teacher_unread_count || 0 }}</el-descriptions-item>
            <el-descriptions-item label="学生目标人数">{{ statsData.student_total || 0 }}</el-descriptions-item>
            <el-descriptions-item label="学生已读人数">{{ statsData.student_read_count || 0 }}</el-descriptions-item>
            <el-descriptions-item label="学生未读人数">{{ statsData.student_unread_count || 0 }}</el-descriptions-item>
          </el-descriptions>
        </template>
      </el-skeleton>
      <template #footer>
        <el-button @click="statsOpen = false">关 闭</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup name="TeachingAdminNotice">
import {
  listNotice,
  addNotice,
  updateNotice,
  delNotice,
  getNotice,
  publishNotice,
  getNoticeReadStats
} from "@/api/teaching/admin";
import { deptTreeSelect } from "@/api/system/user";

const AUDIENCE_ALL_TEACHERS = "ALL_TEACHERS";
const AUDIENCE_DEPT_TEACHERS = "DEPT_TEACHERS";
const AUDIENCE_ALL_USERS = "ALL_USERS";

const { proxy } = getCurrentInstance();

const dataList = ref([]);
const loading = ref(true);
const showSearch = ref(true);
const total = ref(0);
const open = ref(false);
const title = ref("");
const ids = ref([]);
const multiple = ref(true);
const deptOptions = ref([]);
const editorKey = ref(0);

const statsOpen = ref(false);
const statsLoading = ref(false);
const statsData = ref({});

function getDefaultNoticeForm() {
  return {
    id: undefined,
    title: "",
    content: "",
    type: "1",
    priority: "L",
    audience: AUDIENCE_ALL_USERS,
    target_dept: undefined,
    expire_time: undefined
  };
}

function extractPlainText(value) {
  return String(value || "")
    .replace(/<[^>]+>/g, " ")
    .replace(/&nbsp;/gi, " ")
    .trim();
}

const data = reactive({
  form: getDefaultNoticeForm(),
  queryParams: {
    pageNum: 1,
    pageSize: 10,
    title: undefined,
    type: undefined,
    priority: undefined,
    audience: undefined,
    status: undefined,
    expireStatus: undefined
  },
  rules: {
    title: [{ required: true, message: "标题不能为空", trigger: "blur" }],
    type: [{ required: true, message: "请选择通知类型", trigger: "change" }],
    priority: [{ required: true, message: "请选择优先级", trigger: "change" }],
    audience: [{ required: true, message: "请选择发布对象", trigger: "change" }],
    target_dept: [{
      validator: (_rule, value, callback) => {
        if (form.value.audience === AUDIENCE_DEPT_TEACHERS && !value) {
          callback(new Error("发布对象为特定院系教师时必须选择院系"));
          return;
        }
        callback();
      },
      trigger: "change"
    }],
    content: [{
      validator: (_rule, value, callback) => {
        const plain = extractPlainText(value);
        if (!plain) {
          callback(new Error("通知内容不能为空"));
          return;
        }
        callback();
      },
      trigger: ["blur", "change"]
    }]
  }
});

const { queryParams, form, rules } = toRefs(data);

function normalizeNoticeForm(notice = {}) {
  const audience = notice.audience || AUDIENCE_ALL_USERS;
  const priority = notice.priority === "H" ? "M" : (notice.priority || "L");
  return {
    ...getDefaultNoticeForm(),
    id: notice.id,
    title: notice.title || "",
    content: notice.content || "",
    type: notice.type || "1",
    priority,
    audience,
    target_dept: notice.target_dept || undefined,
    expire_time: notice.expire_time || undefined
  };
}

function typeTag(type) {
  if (type === "2") return "success";
  if (type === "3") return "warning";
  return "";
}

function typeLabel(type) {
  if (type === "2") return "公告";
  if (type === "3") return "会议";
  return "通知";
}

function priorityTag(priority) {
  return priority === "L" ? "info" : "danger";
}

function priorityLabel(priority) {
  return priority === "L" ? "普通" : "紧急";
}

function audienceLabel(row = {}) {
  if (row.audience === AUDIENCE_ALL_TEACHERS) {
    return "全校教师";
  }
  if (row.audience === AUDIENCE_DEPT_TEACHERS) {
    return row.dept_name ? `特定院系教师（${row.dept_name}）` : "特定院系教师";
  }
  return "全体师生";
}

function isExpired(expireTime) {
  if (!expireTime) {
    return false;
  }
  const expireDate = new Date(String(expireTime).replace(/-/g, "/"));
  return expireDate.getTime() <= Date.now();
}

function readPercent(row = {}) {
  const totalCount = Number(row.target_total || 0);
  const readCount = Number(row.read_count || 0);
  if (!totalCount) {
    return 0;
  }
  return Math.min(100, Number(((readCount * 100) / totalCount).toFixed(2)));
}

function formatReadSummary(row = {}) {
  const totalCount = Number(row.target_total || 0);
  const readCount = Number(row.read_count || 0);
  const unreadCount = Number(row.unread_count || 0);
  return `已读 ${readCount} / 目标 ${totalCount}，未读 ${unreadCount}`;
}

function getDeptTree() {
  return deptTreeSelect().then(res => {
    deptOptions.value = res.data || [];
  });
}

function getList() {
  loading.value = true;
  return listNotice(queryParams.value).then(res => {
    dataList.value = res.data.data || [];
    total.value = Number(res.data.total || 0);
  }).finally(() => {
    loading.value = false;
  });
}

function handleQuery() {
  queryParams.value.pageNum = 1;
  getList();
}

function resetQuery() {
  proxy.resetForm("queryRef");
  handleQuery();
}

function handleSelectionChange(selection) {
  ids.value = selection.map(item => item.id);
  multiple.value = !selection.length;
}

function reset() {
  Object.assign(form.value, getDefaultNoticeForm());
  editorKey.value += 1;
  nextTick(() => {
    proxy.$refs["formRef"]?.clearValidate();
  });
}

function handleAdd() {
  reset();
  getDeptTree();
  open.value = true;
  title.value = "新增通知";
}

function handleUpdate(row) {
  reset();
  getDeptTree();
  getNotice(row.id).then(res => {
    Object.assign(form.value, normalizeNoticeForm(res.data || {}));
    editorKey.value += 1;
    open.value = true;
    title.value = "修改通知";
  });
}

function buildSubmitPayload() {
  const payload = {
    id: form.value.id,
    title: form.value.title,
    content: form.value.content,
    type: form.value.type,
    priority: form.value.priority,
    audience: form.value.audience,
    target_dept: form.value.audience === AUDIENCE_DEPT_TEACHERS ? form.value.target_dept : "",
    expire_time: form.value.expire_time || ""
  };
  return payload;
}

function submitForm() {
  proxy.$refs["formRef"].validate(valid => {
    if (!valid) {
      return;
    }

    const payload = buildSubmitPayload();
    const requestApi = payload.id ? updateNotice : addNotice;

    requestApi(payload).then(() => {
      proxy.$modal.msgSuccess(payload.id ? "修改成功" : "新增成功");
      open.value = false;
      getList();
    });
  });
}

function handlePublish(row) {
  proxy.$modal.confirm(`确认发布通知“${row.title}”吗？`).then(() => {
    return publishNotice(row.id);
  }).then(() => {
    proxy.$modal.msgSuccess("发布成功");
    getList();
  }).catch(() => {});
}

function openReadStats(row) {
  statsOpen.value = true;
  statsLoading.value = true;
  getNoticeReadStats(row.id).then(res => {
    statsData.value = res.data || {};
  }).finally(() => {
    statsLoading.value = false;
  });
}

function handleDelete(row) {
  const delIds = row.id || ids.value.join(",");
  if (!delIds) {
    return;
  }

  proxy.$modal.confirm("确认删除所选通知吗？").then(() => {
    return delNotice(delIds);
  }).then(() => {
    proxy.$modal.msgSuccess("删除成功");
    getList();
  }).catch(() => {});
}

watch(() => form.value.audience, val => {
  if (val !== AUDIENCE_DEPT_TEACHERS) {
    form.value.target_dept = undefined;
  }
});

watch(() => form.value.content, val => {
  if (extractPlainText(val)) {
    proxy.$refs["formRef"]?.clearValidate("content");
  }
});

getList();
</script>

<style scoped>
.read-summary {
  margin-bottom: 6px;
  color: #606266;
  font-size: 12px;
}

.stats-header {
  margin-bottom: 16px;
}

.stats-title {
  font-size: 16px;
  font-weight: 600;
  color: #303133;
  margin-bottom: 6px;
}

.stats-subtitle {
  color: #606266;
  font-size: 13px;
}

.stats-grid {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 10px;
  margin-bottom: 16px;
}

.stats-card {
  border: 1px solid #ebeef5;
  border-radius: 8px;
  padding: 10px 12px;
  display: flex;
  flex-direction: column;
  gap: 6px;
}

.stats-card span {
  color: #909399;
  font-size: 12px;
}

.stats-card strong {
  color: #303133;
  font-size: 18px;
  font-weight: 600;
}

@media (max-width: 992px) {
  .stats-grid {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
}
</style>
