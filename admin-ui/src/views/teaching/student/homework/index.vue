<template>
  <div class="app-container">
    <el-form :model="queryParams" ref="queryRef" :inline="true" v-show="showSearch" label-width="68px">
      <el-form-item label="课程" prop="taskId">
        <el-select v-model="queryParams.taskId" filterable clearable placeholder="全部课程" style="width: 220px">
          <el-option v-for="item in courseList" :key="item.task" :label="item.course_name" :value="item.task" />
        </el-select>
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
      <el-table-column type="index" label="序号" width="55" align="center" />
      <el-table-column label="课程名称" align="center" prop="course_name" :show-overflow-tooltip="true" />
      <el-table-column label="作业标题" align="center" prop="title" :show-overflow-tooltip="true" />
      <el-table-column label="截止时间" align="center" prop="deadline" width="170" />
      <el-table-column label="状态" align="center" width="100">
        <template #default="scope">
          <el-tag v-if="scope.row.my_status === '0'" type="danger">未提交</el-tag>
          <el-tag v-else-if="scope.row.my_status === '2'" type="warning">已提交</el-tag>
          <el-tag v-else-if="scope.row.my_status === '1'" type="success">已批改</el-tag>
        </template>
      </el-table-column>
      <el-table-column label="分数" align="center" width="80">
        <template #default="scope">
          <span v-if="scope.row.my_score" :style="{ fontWeight: 'bold', color: Number(scope.row.my_score) < 60 ? '#F56C6C' : '#67C23A' }">{{ scope.row.my_score }}</span>
          <span v-else>—</span>
        </template>
      </el-table-column>
      <el-table-column label="提交时间" align="center" prop="my_submission_time" width="170">
        <template #default="scope">
          <span>{{ scope.row.my_submission_time || '—' }}</span>
        </template>
      </el-table-column>
      <el-table-column label="操作" align="center" width="120">
        <template #default="scope">
          <el-button v-if="scope.row.my_status === '0'" link type="primary" icon="Upload" @click="handleSubmit(scope.row)">提交</el-button>
          <el-button v-else-if="scope.row.my_status === '2'" link type="primary" icon="Edit" @click="handleSubmit(scope.row)">修改</el-button>
          <el-button v-else-if="scope.row.my_status === '1'" link type="primary" icon="View" @click="handleView(scope.row)">查看</el-button>
        </template>
      </el-table-column>
    </el-table>

    <pagination v-show="total > 0" :total="total" v-model:page="queryParams.pageNum" v-model:limit="queryParams.pageSize" @pagination="getList" />

    <!-- 提交作业弹窗 -->
    <el-dialog :title="submitTitle" v-model="submitOpen" width="600px" append-to-body>
      <el-form :model="submitForm" :rules="submitRules" ref="submitFormRef" label-width="80px">
        <el-form-item label="作业标题">
          <el-tag type="info">{{ currentHw.title }}</el-tag>
        </el-form-item>
        <el-form-item label="提交内容" prop="content">
          <el-input v-model="submitForm.content" type="textarea" :rows="6" placeholder="请输入作业内容" />
        </el-form-item>
        <el-form-item label="附件链接" prop="file_url">
          <el-input v-model="submitForm.file_url" placeholder="附件URL（可选）" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button type="primary" @click="doSubmit">提 交</el-button>
        <el-button @click="submitOpen = false">取 消</el-button>
      </template>
    </el-dialog>

    <!-- 查看详情弹窗 -->
    <el-dialog title="批改详情" v-model="viewOpen" width="400px" append-to-body>
      <el-descriptions :column="1" border>
        <el-descriptions-item label="作业标题">{{ currentHw.title }}</el-descriptions-item>
        <el-descriptions-item label="分数">
          <span style="font-weight: bold; font-size: 18px;">{{ currentHw.my_score || '—' }}</span>
        </el-descriptions-item>
        <el-descriptions-item label="提交时间">{{ currentHw.my_submission_time || '—' }}</el-descriptions-item>
      </el-descriptions>
    </el-dialog>
  </div>
</template>

<script setup name="TeachingStudentHomework">
import { listStudentHomework, submitStudentHomework, listMyCourse } from "@/api/teaching/student";

const { proxy } = getCurrentInstance();
const dataList = ref([]);
const loading = ref(true);
const showSearch = ref(true);
const total = ref(0);
const courseList = ref([]);
const submitOpen = ref(false);
const submitTitle = ref("");
const viewOpen = ref(false);
const currentHw = ref({});

const submitForm = ref({ homeworkId: undefined, content: "", file_url: "" });
const submitRules = reactive({
  content: [{ required: true, message: "内容不能为空", trigger: "blur" }]
});

const data = reactive({
  queryParams: { pageNum: 1, pageSize: 10, taskId: undefined }
});
const { queryParams } = toRefs(data);

function getCourseList() {
  listMyCourse({ pageNum: 1, pageSize: 999 }).then(res => {
    courseList.value = res.data.data || [];
  });
}

function getList() {
  loading.value = true;
  listStudentHomework(queryParams.value).then(res => {
    loading.value = false;
    dataList.value = res.data.data || [];
    total.value = res.data.total || 0;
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

function handleSubmit(row) {
  currentHw.value = row;
  submitForm.value = { homeworkId: row.id, content: "", file_url: "" };
  submitTitle.value = row.my_status === '0' ? '提交作业' : '修改作业';
  submitOpen.value = true;
}

function doSubmit() {
  proxy.$refs["submitFormRef"].validate(valid => {
    if (valid) {
      submitStudentHomework(submitForm.value).then(() => {
        proxy.$modal.msgSuccess("提交成功");
        submitOpen.value = false;
        getList();
      });
    }
  });
}

function handleView(row) {
  currentHw.value = row;
  viewOpen.value = true;
}

getCourseList();
getList();
</script>
