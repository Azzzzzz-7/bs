<template>
  <div class="app-container">
    <el-form :inline="true" class="mb8">
      <el-form-item label="课程筛选">
        <el-select v-model="queryParams.taskId" placeholder="全部课程" clearable style="width:240px" @change="handleQuery">
          <el-option v-for="item in courseList" :key="item.task" :label="item.course_name + ' (' + item.semester + ')'" :value="item.task" />
        </el-select>
      </el-form-item>
      <el-form-item label="类型">
        <el-select v-model="queryParams.type" placeholder="全部" clearable style="width:120px" @change="handleQuery">
          <el-option label="课件" value="1" />
          <el-option label="作业模板" value="2" />
          <el-option label="拓展阅读" value="3" />
        </el-select>
      </el-form-item>
    </el-form>

    <el-card v-if="recList.length" shadow="hover" class="mb8">
      <template #header><span style="font-weight:bold;">猜你喜欢</span></template>
      <el-space wrap>
        <el-tag v-for="item in recList" :key="item.id" style="cursor:pointer;" @click="handleDownload(item)">
          {{ item.title }}
        </el-tag>
      </el-space>
    </el-card>

    <el-table v-loading="loading" :data="dataList" border stripe>
      <el-table-column type="index" label="序号" width="55" align="center" />
      <el-table-column label="资料名称" align="center" prop="title" :show-overflow-tooltip="true" />
      <el-table-column label="课程" align="center" prop="course_name" width="150" />
      <el-table-column label="教师" align="center" prop="teacher_name" width="100" />
      <el-table-column label="类型" align="center" width="100">
        <template #default="scope">
          <el-tag :type="typeTag(scope.row.type)">{{ typeLabel(scope.row.type) }}</el-tag>
        </template>
      </el-table-column>
      <el-table-column label="文件大小" align="center" prop="file_size" width="100" />
      <el-table-column label="下载次数" align="center" prop="download_count" width="90" />
      <el-table-column label="上传时间" align="center" prop="create_time" width="170" />
      <el-table-column label="操作" align="center" width="100">
        <template #default="scope">
          <el-button link type="primary" icon="Download" @click="handleDownload(scope.row)">下载</el-button>
        </template>
      </el-table-column>
    </el-table>

    <pagination v-show="total > 0" :total="total" v-model:page="queryParams.pageNum" v-model:limit="queryParams.pageSize" @pagination="getList" />
  </div>
</template>

<script setup name="TeachingStudentMaterial">
import { listMyCourse, listStudentMaterial, downloadMaterial, getRecommendMaterial } from "@/api/teaching/student";
import errorCode from "@/utils/errorCode";
import { blobValidate } from "@/utils/ruoyi";
import { saveAs } from "file-saver";

const { proxy } = getCurrentInstance();

const courseList = ref([]);
const dataList = ref([]);
const loading = ref(true);
const total = ref(0);
const queryParams = reactive({ pageNum: 1, pageSize: 10, taskId: undefined, type: undefined });
const recList = ref([]);

function typeLabel(val) {
  return { '1': '课件', '2': '作业模板', '3': '拓展阅读' }[val] || val;
}

function typeTag(val) {
  return { '1': '', '2': 'success', '3': 'warning' }[val] || 'info';
}

function getCourseList() {
  listMyCourse({ pageNum: 1, pageSize: 999 }).then(res => {
    courseList.value = res.data.data || [];
  });
}

function getList() {
  loading.value = true;
  listStudentMaterial(queryParams).then(res => {
    loading.value = false;
    dataList.value = res.data.data || [];
    total.value = res.data.total || 0;
  });
}

function handleQuery() {
  queryParams.pageNum = 1;
  getList();
}

function buildDownloadName(row) {
  const fileUrl = row.file_url || "";
  const cleanUrl = fileUrl.split("?")[0];
  const lastDotIndex = cleanUrl.lastIndexOf(".");
  const ext = lastDotIndex >= 0 ? cleanUrl.slice(lastDotIndex) : "";
  const title = (row.title || "material").trim() || "material";
  if (ext && !title.toLowerCase().endsWith(ext.toLowerCase())) {
    return `${title}${ext}`;
  }
  return title;
}

async function showDownloadError(data) {
  const resText = await data.text();
  const rspObj = JSON.parse(resText);
  const errMsg = errorCode[rspObj.code] || rspObj.msg || errorCode["default"];
  proxy.$modal.msgError(errMsg);
}

function increaseDownloadCount(materialId) {
  const updateCount = (items) => {
    const current = items.find(item => item.id === materialId);
    if (current) {
      current.download_count = Number(current.download_count || 0) + 1;
    }
  };
  updateCount(dataList.value);
  updateCount(recList.value);
}

async function handleDownload(row) {
  try {
    const data = await downloadMaterial(row.id);
    if (!blobValidate(data)) {
      await showDownloadError(data);
      return;
    }

    saveAs(data, buildDownloadName(row));
    increaseDownloadCount(row.id);
  } catch (error) {
    console.error(error);
  }
}

function getRecList() {
  getRecommendMaterial().then(res => {
    recList.value = res.data || [];
  });
}

getCourseList();
getList();
getRecList();
</script>
