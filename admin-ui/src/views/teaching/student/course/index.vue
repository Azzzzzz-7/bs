<template>
  <div class="app-container">
    <el-form :model="queryParams" ref="queryRef" :inline="true" v-show="showSearch" label-width="68px">
      <el-form-item label="学期" prop="semester">
        <el-input
          v-model="queryParams.semester"
          placeholder="请输入学期"
          clearable
          style="width: 240px"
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
      <el-table-column label="学期" align="center" prop="semester" width="150" />
      <el-table-column label="课程名称" align="center" prop="course_name" :show-overflow-tooltip="true" />
      <el-table-column label="课程代码" align="center" prop="course_code" width="120" />
      <el-table-column label="授课教师" align="center" prop="teacher_name" width="120" />
      <el-table-column label="上课时间" align="center" prop="timeSlot" :show-overflow-tooltip="true" />
      <el-table-column label="上课地点" align="center" prop="location" width="180" />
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

<script setup name="TeachingStudentCourseIndex">
import { listMyCourse } from "@/api/teaching/student";

const { proxy } = getCurrentInstance();
const dataList = ref([]);
const loading = ref(true);
const showSearch = ref(true);
const total = ref(0);

const data = reactive({
  queryParams: {
    pageNum: 1,
    pageSize: 10,
    semester: undefined
  }
});

const { queryParams } = toRefs(data);

/** 查询我的课程列表 */
function getList() {
  loading.value = true;
  listMyCourse(queryParams.value).then(res => {
    loading.value = false;
    dataList.value = res.data.data;
    total.value = res.data.total;
  });
}

/** 搜索按钮操作 */
function handleQuery() {
  queryParams.value.pageNum = 1;
  getList();
}

/** 重置按钮操作 */
function resetQuery() {
  proxy.resetForm("queryRef");
  handleQuery();
}

getList();
</script>
