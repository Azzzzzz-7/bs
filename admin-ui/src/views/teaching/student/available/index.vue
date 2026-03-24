<template>
  <div class="app-container">
    <el-form :model="queryParams" ref="queryRef" :inline="true" v-show="showSearch" label-width="80px">
      <el-form-item label="学期" prop="semester">
        <el-input
          v-model="queryParams.semester"
          placeholder="请输入学期"
          clearable
          style="width: 200px"
          @keyup.enter="handleQuery"
        />
      </el-form-item>
      <el-form-item label="课程名称" prop="courseName">
        <el-input
          v-model="queryParams.courseName"
          placeholder="请输入课程名称"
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

    <el-table v-loading="loading" :data="dataList">
      <el-table-column type="index" label="序号" width="60" align="center" />
      <el-table-column label="学期" align="center" prop="semester" />
      <el-table-column label="课程名称" align="center" prop="course_name" :show-overflow-tooltip="true" />
      <el-table-column label="课程代码" align="center" prop="course_code" />
      <el-table-column label="授课教师" align="center" prop="teacher_name" />
      <el-table-column label="上课时间" align="center" prop="timeSlot" :show-overflow-tooltip="true" />
      <el-table-column label="教室" align="center" prop="location" />
      <el-table-column label="操作" align="center" width="120">
        <template #default="scope">
          <el-button type="primary" link icon="Select" @click="handleSelect(scope.row)">选课</el-button>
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
  </div>
</template>

<script setup name="TeachingStudentAvailableIndex">
import { listAvailableCourse, selectCourse } from "@/api/teaching/student";

const { proxy } = getCurrentInstance();
const dataList = ref([]);
const loading = ref(true);
const showSearch = ref(true);
const total = ref(0);

const data = reactive({
  queryParams: {
    pageNum: 1,
    pageSize: 10,
    semester: undefined,
    courseName: undefined
  }
});

const { queryParams } = toRefs(data);

function getList() {
  loading.value = true;
  listAvailableCourse(queryParams.value).then(res => {
    loading.value = false;
    dataList.value = res.data.data;
    total.value = res.data.total;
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

function handleSelect(row) {
  proxy.$modal.confirm('确认选修《' + row.course_name + '》课程吗？').then(() => {
    return selectCourse({ taskId: row.id });
  }).then(() => {
    proxy.$modal.msgSuccess("选课成功");
    getList();
  }).catch(() => {});
}

getList();
</script>
