<template>
  <div class="app-container">
    <el-form :inline="true" class="mb8">
      <el-form-item label="课程筛选">
        <el-select v-model="queryParams.taskId" placeholder="全部课程" clearable style="width: 240px" @change="handleQuery">
          <el-option
            v-for="item in courseList"
            :key="item.task"
            :label="item.course_name + ' (' + item.semester + ')'"
            :value="item.task"
          />
        </el-select>
      </el-form-item>
      <el-form-item label="类型">
        <el-select v-model="queryParams.type" placeholder="全部" clearable style="width: 120px" @change="handleQuery">
          <el-option label="课件" value="1" />
          <el-option label="作业模板" value="2" />
          <el-option label="拓展阅读" value="3" />
        </el-select>
      </el-form-item>
    </el-form>

    <el-card v-if="teacherSharedList.length" shadow="hover" class="mb8">
      <template #header>
        <div class="card-title">
          <span>教师推荐分享</span>
          <el-tag type="success">一键直达</el-tag>
        </div>
      </template>
      <el-space wrap>
        <el-tag
          v-for="item in teacherSharedList"
          :key="`shared-${item.id}`"
          type="success"
          effect="light"
          style="cursor: pointer"
          @click="handleDownload(item)"
        >
          {{ item.title }}
        </el-tag>
      </el-space>
    </el-card>

    <el-card v-if="smartRecommendList.length" shadow="hover" class="mb8">
      <template #header>
        <div class="card-title">
          <span>智能推荐</span>
          <el-tag type="warning">协同过滤</el-tag>
        </div>
      </template>
      <el-space wrap>
        <el-tag
          v-for="item in smartRecommendList"
          :key="`smart-${item.id || item.file_url}`"
          type="warning"
          effect="plain"
          style="cursor: pointer"
          @click="handleDownload(item)"
        >
          {{ item.title }}
        </el-tag>
      </el-space>
    </el-card>

    <el-table v-loading="loading" :data="dataList" border stripe>
      <el-table-column type="index" label="序号" width="55" align="center" />
      <el-table-column label="资料名称" prop="title" align="center" :show-overflow-tooltip="true" />
      <el-table-column label="课程" prop="course_name" align="center" width="150" />
      <el-table-column label="教师" prop="teacher_name" align="center" width="100" />
      <el-table-column label="类型" width="100" align="center">
        <template #default="scope">
          <el-tag :type="typeTag(scope.row.type)">{{ typeLabel(scope.row.type) }}</el-tag>
        </template>
      </el-table-column>
      <el-table-column label="资源形态" width="100" align="center">
        <template #default="scope">
          <el-tag :type="isExternal(scope.row) ? 'warning' : 'info'">
            {{ isExternal(scope.row) ? "链接" : "文件" }}
          </el-tag>
        </template>
      </el-table-column>
      <el-table-column label="推荐来源" width="110" align="center">
        <template #default="scope">
          <el-tag :type="scope.row.is_recommended_share ? 'success' : 'info'" effect="light">
            {{ scope.row.is_recommended_share ? "教师分享" : "普通资料" }}
          </el-tag>
        </template>
      </el-table-column>
      <el-table-column label="文件大小" prop="file_size" align="center" width="100" />
      <el-table-column label="下载次数" prop="download_count" align="center" width="90" />
      <el-table-column label="上传时间" prop="create_time" align="center" width="170" />
      <el-table-column label="操作" align="center" width="110">
        <template #default="scope">
          <el-button link type="primary" icon="Download" @click="handleDownload(scope.row)">
            {{ isExternal(scope.row) ? "打开" : "下载" }}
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
const teacherSharedList = ref([]);
const smartRecommendList = ref([]);

function typeLabel(val) {
  return { "1": "课件", "2": "作业模板", "3": "拓展阅读" }[String(val)] || val;
}

function typeTag(val) {
  return { "1": "", "2": "success", "3": "warning" }[String(val)] || "info";
}

function isExternal(row) {
  return Boolean(row?.is_external_link) || /^https?:\/\//i.test(String(row?.file_url || ""));
}

function getCourseList() {
  listMyCourse({ pageNum: 1, pageSize: 999 }).then((res) => {
    courseList.value = res.data.data || [];
  });
}

function getList() {
  loading.value = true;
  listStudentMaterial(queryParams).then((res) => {
    dataList.value = res.data.data || [];
    total.value = res.data.total || 0;
    loading.value = false;
  }).catch(() => {
    loading.value = false;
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
  const errMsg = errorCode[rspObj.code] || rspObj.msg || errorCode.default;
  proxy.$modal.msgError(errMsg);
}

function increaseDownloadCount(materialId) {
  if (!materialId) return;
  const updateCount = (items) => {
    const current = items.find((item) => item.id === materialId);
    if (current) {
      current.download_count = Number(current.download_count || 0) + 1;
    }
  };
  updateCount(dataList.value);
  updateCount(teacherSharedList.value);
  updateCount(smartRecommendList.value);
}

async function handleDownload(row) {
  if (isExternal(row)) {
    window.open(row.file_url, "_blank");
    increaseDownloadCount(row.id);
    return;
  }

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
  getRecommendMaterial().then((res) => {
    const payload = res.data;
    if (Array.isArray(payload)) {
      teacherSharedList.value = [];
      smartRecommendList.value = payload;
      return;
    }
    teacherSharedList.value = payload?.teacher_shared || [];
    smartRecommendList.value = payload?.smart_recommend || [];
  }).catch(() => {
    teacherSharedList.value = [];
    smartRecommendList.value = [];
  });
}

getCourseList();
getList();
getRecList();
</script>

<style scoped>
.card-title {
  display: flex;
  align-items: center;
  justify-content: space-between;
}
</style>
