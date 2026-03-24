<template>
  <div class="app-container">
    <el-card shadow="never" class="mb8">
      <template #header><span>立即签到</span></template>
      <el-form :inline="true" :model="signForm" label-width="80px">
        <el-form-item label="选择课程">
          <el-select v-model="signForm.taskId" placeholder="请选择课程" style="width:240px" filterable>
            <el-option v-for="item in courseList" :key="item.task" :label="item.course_name + ' (' + item.semester + ')'" :value="item.task" />
          </el-select>
        </el-form-item>
        <el-form-item label="签到码">
          <el-input v-model="signForm.code" placeholder="输入4位签到码" maxlength="4" style="width:160px" />
        </el-form-item>
        <el-form-item>
          <el-button type="success" icon="Check" :loading="signing" @click="handleSign">立即签到</el-button>
        </el-form-item>
      </el-form>
    </el-card>

    <el-card shadow="never">
      <template #header>
        <div style="display:flex;justify-content:space-between;align-items:center;">
          <span>我的考勤记录</span>
          <el-select v-model="queryParams.taskId" placeholder="筛选课程" clearable style="width:240px" @change="handleQuery">
            <el-option v-for="item in courseList" :key="item.task" :label="item.course_name" :value="item.task" />
          </el-select>
        </div>
      </template>

      <el-table v-loading="loading" :data="dataList" border stripe>
        <el-table-column type="index" label="序号" width="55" align="center" />
        <el-table-column label="课程名称" align="center" prop="course_name" :show-overflow-tooltip="true" />
        <el-table-column label="学期" align="center" prop="semester" width="110" />
        <el-table-column label="周次" align="center" prop="week" width="80" />
        <el-table-column label="考勤日期" align="center" prop="date" width="120" />
        <el-table-column label="签到时间" align="center" prop="sign_time" width="170" />
        <el-table-column label="状态" align="center" width="100">
          <template #default="scope">
            <el-tag :type="statusTagType(scope.row.status)">{{ statusLabel(scope.row.status) }}</el-tag>
          </template>
        </el-table-column>
      </el-table>

      <pagination v-show="total > 0" :total="total" v-model:page="queryParams.pageNum" v-model:limit="queryParams.pageSize" @pagination="getList" />
    </el-card>
  </div>
</template>

<script setup name="TeachingStudentAttendance">
import { listMyCourse } from "@/api/teaching/student";
import { studentSign, getMyAttendance } from "@/api/teaching/attendance";

const { proxy } = getCurrentInstance();

const courseList = ref([]);
const signForm = reactive({ taskId: undefined, code: '' });
const signing = ref(false);

const dataList = ref([]);
const loading = ref(true);
const total = ref(0);
const queryParams = reactive({ pageNum: 1, pageSize: 10, taskId: undefined });

function statusLabel(val) {
  const m = { '1': '出勤', '2': '迟到', '3': '早退', '4': '旷课', '5': '请假' };
  return m[val] || val;
}

function statusTagType(val) {
  const m = { '1': 'success', '2': 'warning', '3': '', '4': 'danger', '5': 'info' };
  return m[val] || 'info';
}

function getCourseList() {
  listMyCourse({ pageNum: 1, pageSize: 999 }).then(res => {
    courseList.value = res.data.data || [];
  });
}

function handleSign() {
  if (!signForm.taskId) { proxy.$modal.msgWarning("请选择课程"); return; }
  if (!signForm.code || signForm.code.length !== 4) { proxy.$modal.msgWarning("请输入4位签到码"); return; }
  signing.value = true;
  studentSign({ taskId: signForm.taskId, code: signForm.code }).then(() => {
    proxy.$modal.msgSuccess("签到成功");
    signForm.code = '';
    signing.value = false;
    getList();
  }).catch(() => { signing.value = false; });
}

function getList() {
  loading.value = true;
  getMyAttendance(queryParams).then(res => {
    loading.value = false;
    dataList.value = res.data.data || [];
    total.value = res.data.total || 0;
  });
}

function handleQuery() {
  queryParams.pageNum = 1;
  getList();
}

getCourseList();
getList();
</script>
