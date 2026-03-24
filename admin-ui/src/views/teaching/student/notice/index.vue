<template>
  <div class="app-container">
    <el-table v-loading="loading" :data="dataList" border stripe>
      <el-table-column type="index" label="序号" width="55" align="center" />
      <el-table-column label="标题" align="left" min-width="200">
        <template #default="scope">
          <span style="cursor:pointer;color:#409EFF;" @click="handleView(scope.row)">
            <el-badge v-if="!scope.row.is_read" is-dot style="margin-right:6px;" />
            {{ scope.row.title }}
          </span>
        </template>
      </el-table-column>
      <el-table-column label="类型" align="center" width="90">
        <template #default="scope">
          <el-tag :type="typeTag(scope.row.type)">{{ typeLabel(scope.row.type) }}</el-tag>
        </template>
      </el-table-column>
      <el-table-column label="来源" align="center" width="160">
        <template #default="scope">
          {{ scope.row.task_name || scope.row.dept_name || '全校通知' }}
        </template>
      </el-table-column>
      <el-table-column label="发布时间" align="center" prop="publish_time" width="180" />
    </el-table>

    <pagination v-show="total > 0" :total="total" v-model:page="queryParams.pageNum" v-model:limit="queryParams.pageSize" @pagination="getList" />

    <el-dialog :title="detail.title" v-model="detailOpen" width="600px" append-to-body>
      <div v-html="detail.content" style="min-height:100px;line-height:1.8;"></div>
      <div style="margin-top:16px;color:#999;font-size:13px;">
        发布时间：{{ detail.publish_time }}
      </div>
    </el-dialog>
  </div>
</template>

<script setup name="TeachingStudentNotice">
import { listNotice, readNotice } from "@/api/teaching/student";

const { proxy } = getCurrentInstance();
const dataList = ref([]);
const loading = ref(true);
const total = ref(0);
const queryParams = reactive({ pageNum: 1, pageSize: 10 });
const detailOpen = ref(false);
const detail = ref({});

function typeLabel(val) {
  return { '1': '通知', '2': '公告', '3': '会议' }[val] || val;
}

function typeTag(val) {
  return { '1': '', '2': 'success', '3': 'warning' }[val] || 'info';
}

function getList() {
  loading.value = true;
  listNotice(queryParams).then(res => {
    loading.value = false;
    dataList.value = res.data.data || [];
    total.value = res.data.total || 0;
  });
}

function handleView(row) {
  detail.value = row;
  detailOpen.value = true;
  if (!row.is_read) {
    readNotice({ noticeId: row.id }).then(() => {
      row.is_read = true;
    });
  }
}

getList();
</script>
