<template>
  <div class="app-container">
    <el-form :model="queryParams" ref="queryRef" :inline="true" v-show="showSearch" label-width="68px">
      <el-form-item label="学期" prop="semester">
        <el-input v-model="queryParams.semester" placeholder="请输入学期" clearable style="width: 200px" @keyup.enter="handleQuery" />
      </el-form-item>
      <el-form-item>
        <el-button type="primary" icon="Search" @click="handleQuery">搜索</el-button>
        <el-button icon="Refresh" @click="resetQuery">重置</el-button>
      </el-form-item>
    </el-form>

    <el-row :gutter="10" class="mb8">
      <right-toolbar v-model:showSearch="showSearch" @queryTable="getList"></right-toolbar>
    </el-row>

    <el-table v-loading="loading" :data="taskList" row-key="id">
      <el-table-column type="expand">
        <template #default="scope">
          <div style="padding: 0 20px 16px;">
            <el-table
              v-loading="scope.row._loading"
              :data="scope.row._scores"
              border
              size="small"
              @expand-change="(row) => loadScores(row)"
            >
              <el-table-column type="index" label="序号" width="60" align="center" />
              <el-table-column label="学号" prop="username" align="center" width="140" />
              <el-table-column label="姓名" prop="student_name" align="center" width="120" />
              <el-table-column label="平时成绩" prop="dailyScore" align="center" width="120">
                <template #default="s">{{ s.row.dailyScore ?? '—' }}</template>
              </el-table-column>
              <el-table-column label="期中成绩" prop="midtermScore" align="center" width="120">
                <template #default="s">{{ s.row.midtermScore ?? '—' }}</template>
              </el-table-column>
              <el-table-column label="期末成绩" prop="examScore" align="center" width="120">
                <template #default="s">{{ s.row.examScore ?? '—' }}</template>
              </el-table-column>
              <el-table-column label="总评成绩" prop="totalScore" align="center" width="120">
                <template #default="s">
                  <span v-if="s.row.totalScore != null" :style="{ color: s.row.totalScore < 60 ? '#F56C6C' : '#67C23A', fontWeight: 'bold' }">
                    {{ s.row.totalScore }}
                  </span>
                  <span v-else>—</span>
                </template>
              </el-table-column>
            </el-table>
          </div>
        </template>
      </el-table-column>
      <el-table-column type="index" label="序号" width="60" align="center" />
      <el-table-column label="学期" prop="semester" align="center" width="130" />
      <el-table-column label="课程名称" prop="course_name" align="center" :show-overflow-tooltip="true" />
      <el-table-column label="课程代码" prop="course_code" align="center" width="120" />
      <el-table-column label="选课人数" prop="student_count" align="center" width="90">
        <template #default="scope">
          <el-tag type="info">{{ scope.row.student_count }}</el-tag>
        </template>
      </el-table-column>
      <el-table-column label="操作" align="center" width="120">
        <template #default="scope">
          <el-button link type="primary" icon="Edit" @click="goEdit(scope.row)">录入成绩</el-button>
        </template>
      </el-table-column>
    </el-table>

    <pagination v-show="total > 0" :total="total" v-model:page="queryParams.pageNum" v-model:limit="queryParams.pageSize" @pagination="getList" />
  </div>
</template>

<script setup name="TeachingTeacherScoreManage">
import { listMyTask, getTaskStudents } from "@/api/teaching/teacher";

const router = useRouter();
const { proxy } = getCurrentInstance();
const taskList = ref([]);
const loading = ref(true);
const showSearch = ref(true);
const total = ref(0);

const data = reactive({
  queryParams: { pageNum: 1, pageSize: 10, semester: undefined }
});
const { queryParams } = toRefs(data);

function getList() {
  loading.value = true;
  listMyTask(queryParams.value).then(res => {
    loading.value = false;
    taskList.value = (res.data.data || []).map(row => ({ ...row, _scores: [], _loaded: false, _loading: false }));
    total.value = res.data.total;
  });
}

function loadScores(row) {
  if (row._loaded) return;
  row._loading = true;
  getTaskStudents(row.id, { pageNum: 1, pageSize: 999 }).then(res => {
    row._scores = res.data.data || [];
    row._loaded = true;
    row._loading = false;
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

function goEdit(row) {
  router.push({ path: '/teaching/teacher/score', query: { taskId: row.id, courseName: row.course_name } });
}

getList();
</script>
