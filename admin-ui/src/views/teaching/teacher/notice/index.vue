<template>
  <div class="app-container">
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

    <el-table v-loading="loading" :data="dataList" border stripe>
      <el-table-column label="标题" min-width="260">
        <template #default="scope">
          <button class="link-button" type="button" @click="handleView(scope.row)">
            <el-badge v-if="!scope.row.is_read" is-dot class="notice-dot" />
            <span>{{ scope.row.title }}</span>
          </button>
        </template>
      </el-table-column>
      <el-table-column label="类型" align="center" width="90">
        <template #default="scope">
          <el-tag :type="typeTag(scope.row.type)">{{ typeLabel(scope.row.type) }}</el-tag>
        </template>
      </el-table-column>
      <el-table-column label="优先级" align="center" width="90">
        <template #default="scope">
          <el-tag :type="priorityTag(scope.row.priority)">{{ priorityLabel(scope.row.priority) }}</el-tag>
        </template>
      </el-table-column>
      <el-table-column label="适用范围" align="center" min-width="140">
        <template #default="scope">
          {{ scope.row.dept_name || '全校教师' }}
        </template>
      </el-table-column>
      <el-table-column label="发布人" align="center" width="120">
        <template #default="scope">
          {{ scope.row.creator_name || '管理员' }}
        </template>
      </el-table-column>
      <el-table-column label="发布时间" align="center" prop="publish_time" width="180" />
      <el-table-column label="操作" align="center" width="100">
        <template #default="scope">
          <el-button link type="primary" @click="handleView(scope.row)">查看</el-button>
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

    <el-dialog v-model="detailOpen" :title="detail.title || '通知详情'" width="720px" append-to-body>
      <div class="notice-meta">
        <el-tag :type="typeTag(detail.type)">{{ typeLabel(detail.type) }}</el-tag>
        <el-tag :type="priorityTag(detail.priority)" effect="plain">{{ priorityLabel(detail.priority) }}</el-tag>
        <span>适用范围：{{ detail.dept_name || '全校教师' }}</span>
        <span>发布时间：{{ detail.publish_time || '未发布' }}</span>
      </div>
      <div class="notice-content" v-html="detail.content || '<p>暂无内容</p>'"></div>
    </el-dialog>
  </div>
</template>

<script setup name="TeachingTeacherNotice">
import { listTeacherNotice, readTeacherNotice } from "@/api/teaching/teacher";

const { proxy } = getCurrentInstance();
const loading = ref(false);
const showSearch = ref(true);
const total = ref(0);
const dataList = ref([]);
const detailOpen = ref(false);
const detail = ref({});
const queryParams = reactive({
  pageNum: 1,
  pageSize: 10,
  title: undefined,
  type: undefined,
});

function typeLabel(val) {
  return { "1": "通知", "2": "公告", "3": "会议" }[val] || val || "-";
}

function typeTag(val) {
  return { "1": "", "2": "success", "3": "warning" }[val] || "info";
}

function priorityLabel(val) {
  return { L: "普通", M: "紧急", H: "特急" }[val] || "普通";
}

function priorityTag(val) {
  return { L: "info", M: "warning", H: "danger" }[val] || "info";
}

function getList() {
  loading.value = true;
  listTeacherNotice(queryParams).then(res => {
    dataList.value = res.data.data || [];
    total.value = res.data.total || 0;
  }).finally(() => {
    loading.value = false;
  });
}

function handleQuery() {
  queryParams.pageNum = 1;
  getList();
}

function resetQuery() {
  proxy.resetForm("queryRef");
  handleQuery();
}

function handleView(row) {
  detail.value = { ...row };
  detailOpen.value = true;
  if (row.is_read) {
    return;
  }
  readTeacherNotice({ noticeId: row.id }).then(() => {
    row.is_read = true;
  });
}

getList();
</script>

<style scoped lang="scss">
.link-button {
  padding: 0;
  border: none;
  background: transparent;
  color: #409eff;
  cursor: pointer;
  display: inline-flex;
  align-items: center;
  text-align: left;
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
  min-height: 160px;
  line-height: 1.8;
  color: #303133;
}
</style>
