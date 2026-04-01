<template>
  <div class="app-container teacher-task-page">
    <el-form :model="queryParams" ref="queryRef" :inline="true" v-show="showSearch" label-width="68px">
      <el-form-item label="学期" prop="semester">
        <el-input
          v-model="queryParams.semester"
          placeholder="请输入学期"
          clearable
          style="width: 200px"
          @keyup.enter="handleQuery"
        />
      </el-form-item>
      <el-form-item>
        <el-button type="primary" icon="Search" @click="handleQuery">搜索</el-button>
        <el-button icon="Refresh" @click="resetQuery">重置</el-button>
      </el-form-item>
    </el-form>

    <el-row :gutter="10" class="mb8">
      <right-toolbar v-model:showSearch="showSearch" @queryTable="getList"></right-toolbar>
    </el-row>

    <el-table
      v-loading="loading"
      :data="dataList"
      :fit="false"
      scrollbar-always-on
      class="task-table"
    >
      <el-table-column type="index" label="序号" width="60" align="center" />
      <el-table-column label="学期" align="center" prop="semester" width="140" />
      <el-table-column label="课程名称" align="center" prop="course_name" min-width="220" :show-overflow-tooltip="true" />
      <el-table-column label="课程代码" align="center" prop="course_code" width="140" />
      <el-table-column label="学分" align="center" prop="credit" width="90" />
      <el-table-column label="上课时间" align="center" prop="timeSlot" min-width="170" :show-overflow-tooltip="true" />
      <el-table-column label="教室" align="center" prop="location" width="140" />
      <el-table-column label="教学进度" align="center" width="240">
        <template #default="{ row }">
          <div class="progress-cell">
            <el-progress
              :percentage="Math.min(row.progress || 0, 100)"
              :status="row.progress >= 100 ? 'success' : ''"
              style="width: 100%"
            />
            <span class="progress-text">{{ row.taught_hours }} / {{ row.hours }} 学时</span>
          </div>
        </template>
      </el-table-column>
      <el-table-column label="选课人数" align="center" prop="student_count" width="120">
        <template #default="{ row }">
          <el-tag type="info">{{ row.student_count }}</el-tag>
        </template>
      </el-table-column>
      <el-table-column label="操作" align="center" width="760">
        <template #default="{ row }">
          <div class="task-actions">
            <el-button class="task-action-btn" plain type="primary" icon="Edit" @click="handleScore(row)">录入成绩</el-button>
            <el-button class="task-action-btn" plain type="primary" icon="Document" @click="handleHomework(row)">作业管理</el-button>
            <el-button class="task-action-btn" plain type="primary" icon="Bell" @click="handleNotice(row)">发送通知</el-button>
            <el-button class="task-action-btn" plain type="primary" icon="FolderOpened" @click="handleMaterial(row)">资料管理</el-button>
            <el-button class="task-action-btn" plain type="primary" icon="User" @click="handleClassInfo(row)">班级信息</el-button>
          </div>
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

    <el-dialog :title="classInfo.title" v-model="classInfo.open" width="960px" append-to-body>
      <div class="dialog-toolbar">
        <span class="dialog-toolbar__summary">
          学生人数：<span class="dialog-toolbar__count">{{ classInfo.total }}</span>
        </span>
        <div class="dialog-toolbar__actions">
          <el-input
            v-model="classInfo.query.keyword"
            placeholder="请输入姓名或学号"
            clearable
            style="width: 220px"
            @keyup.enter="handleClassSearch"
          />
          <el-button type="primary" icon="Search" @click="handleClassSearch">搜索</el-button>
          <el-button icon="Refresh" @click="resetClassSearch">重置</el-button>
        </div>
      </div>

      <el-table v-loading="classInfo.loading" :data="classInfo.list" border stripe>
        <el-table-column type="index" label="序号" width="60" align="center" />
        <el-table-column label="姓名" align="center" prop="student_name" width="140" />
        <el-table-column label="班级" align="center" prop="class_name" width="180">
          <template #default="{ row }">
            <span>{{ row.class_name || "-" }}</span>
          </template>
        </el-table-column>
        <el-table-column label="学号" align="center" prop="username" width="160" />
        <el-table-column label="手机号" align="center" prop="phone" width="170">
          <template #default="{ row }">
            <span>{{ row.phone || "-" }}</span>
          </template>
        </el-table-column>
        <el-table-column label="邮箱" align="center" prop="email" :show-overflow-tooltip="true">
          <template #default="{ row }">
            <span>{{ row.email || "-" }}</span>
          </template>
        </el-table-column>
      </el-table>

      <pagination
        v-show="classInfo.total > 0"
        :total="classInfo.total"
        v-model:page="classInfo.query.pageNum"
        v-model:limit="classInfo.query.pageSize"
        @pagination="getClassInfoList"
      />
    </el-dialog>
  </div>
</template>

<script setup name="TeachingTeacherTask">
import { getTaskClassInfo, listMyTask } from "@/api/teaching/teacher";

const router = useRouter();
const { proxy } = getCurrentInstance();

const dataList = ref([]);
const loading = ref(true);
const showSearch = ref(true);
const total = ref(0);

const classInfo = reactive({
  open: false,
  title: "班级信息",
  taskId: undefined,
  loading: false,
  list: [],
  total: 0,
  query: {
    pageNum: 1,
    pageSize: 10,
    keyword: "",
  },
});

const data = reactive({
  queryParams: { pageNum: 1, pageSize: 10, semester: undefined },
});
const { queryParams } = toRefs(data);

function getList() {
  loading.value = true;
  listMyTask(queryParams.value)
    .then((res) => {
      dataList.value = res.data.data || [];
      total.value = res.data.total || 0;
    })
    .finally(() => {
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

function handleScore(row) {
  router.push({ path: "/teaching/teacher/score", query: { taskId: row.id, courseName: row.course_name } });
}

function handleHomework(row) {
  router.push({ path: "/teaching/teacher/homework", query: { taskId: row.id, courseName: row.course_name } });
}

function handleNotice(row) {
  router.push({
    path: "/teaching/teacher/notice",
    query: {
      tab: "created",
      taskId: String(row.id),
      compose: "1",
    },
  });
}

function handleMaterial(row) {
  router.push({ path: "/teaching/teacher/material", query: { taskId: row.id, courseName: row.course_name } });
}

function handleClassInfo(row) {
  classInfo.open = true;
  classInfo.title = `${row.course_name} - 班级信息`;
  classInfo.taskId = row.id;
  classInfo.query.pageNum = 1;
  classInfo.query.pageSize = 10;
  classInfo.query.keyword = "";
  getClassInfoList();
}

function handleClassSearch() {
  classInfo.query.pageNum = 1;
  getClassInfoList();
}

function resetClassSearch() {
  classInfo.query.keyword = "";
  classInfo.query.pageNum = 1;
  getClassInfoList();
}

function getClassInfoList() {
  if (!classInfo.taskId) {
    return;
  }
  classInfo.loading = true;
  getTaskClassInfo(classInfo.taskId, classInfo.query)
    .then((res) => {
      classInfo.list = res.data.data || [];
      classInfo.total = res.data.total || 0;
    })
    .finally(() => {
      classInfo.loading = false;
    });
}

getList();
</script>

<style scoped lang="scss">
.progress-cell {
  display: flex;
  flex-direction: column;
  align-items: center;
  min-width: 180px;
}

.progress-text {
  margin-top: 4px;
  font-size: 12px;
  color: #909399;
  white-space: nowrap;
}

.dialog-toolbar {
  margin-bottom: 12px;
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 12px;
  flex-wrap: wrap;
}

.dialog-toolbar__summary {
  font-size: 14px;
  color: #606266;
}

.dialog-toolbar__count {
  font-weight: 600;
}

.dialog-toolbar__actions {
  display: flex;
  align-items: center;
  gap: 8px;
}

.task-actions {
  display: grid;
  grid-template-columns: repeat(5, minmax(0, 1fr));
  align-items: center;
  width: 100%;
  gap: 10px;
  padding: 6px 8px;
  border-radius: 16px;
  background: linear-gradient(135deg, #f7fbff 0%, #eef5ff 100%);
  border: 1px solid #d9e8ff;
}

.task-table :deep(.task-action-btn) {
  margin: 0 !important;
  min-width: 0;
  width: 100%;
  min-height: 44px;
  border-radius: 12px;
  border-color: #cfe0ff;
  background: rgba(255, 255, 255, 0.92);
  font-weight: 600;
  justify-content: center;
}

.task-table :deep(.task-action-btn:hover) {
  border-color: #79aefc;
  background: #ffffff;
}

.task-table :deep(.task-action-btn .el-icon) {
  margin-right: 6px;
}

.task-table :deep(.el-table__cell) {
  white-space: nowrap;
}

.task-table :deep(.cell) {
  overflow: visible;
}

.task-table :deep(.el-scrollbar__bar.is-horizontal) {
  height: 12px;
}
</style>
