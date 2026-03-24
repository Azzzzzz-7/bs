<template>
  <div class="app-container">
    <el-row :gutter="20">
      <!-- 左侧: 我的课程列表 -->
      <el-col :span="6">
        <el-card shadow="never">
          <template #header><span>我的课程</span></template>
          <el-table :data="taskList" highlight-current-row size="small" @current-change="handleTaskChange" v-loading="taskLoading">
            <el-table-column label="课程" prop="course_name" :show-overflow-tooltip="true" />
            <el-table-column label="学期" prop="semester" width="80" />
          </el-table>
        </el-card>
      </el-col>

      <!-- 右侧: 作业列表 -->
      <el-col :span="18">
        <el-card shadow="never">
          <template #header>
            <div style="display: flex; justify-content: space-between; align-items: center;">
              <span>{{ currentTask ? currentTask.course_name + ' - 作业列表' : '请选择课程' }}</span>
              <el-button type="primary" plain icon="Plus" size="small" :disabled="!currentTask" @click="handleAdd" v-hasPermi="['teaching:teacher:homework:add']">发布作业</el-button>
            </div>
          </template>

          <el-table v-loading="hwLoading" :data="hwList">
            <el-table-column type="index" label="序号" width="55" align="center" />
            <el-table-column label="作业标题" align="center" prop="title" :show-overflow-tooltip="true" />
            <el-table-column label="截止时间" align="center" prop="deadline" width="170" />
            <el-table-column label="提交进度" align="center" width="110">
              <template #default="scope">
                <el-tag :type="scope.row.submit_count === scope.row.total_count ? 'success' : 'warning'">
                  {{ scope.row.submit_count }} / {{ scope.row.total_count }}
                </el-tag>
              </template>
            </el-table-column>
            <el-table-column label="操作" align="center" width="240">
              <template #default="scope">
                <el-button link type="primary" icon="Edit" @click="handleUpdate(scope.row)" v-hasPermi="['teaching:teacher:homework:edit']">修改</el-button>
                <el-button link type="primary" icon="Delete" @click="handleDelete(scope.row)" v-hasPermi="['teaching:teacher:homework:remove']">删除</el-button>
                <el-button link type="primary" icon="Finished" @click="handleGrade(scope.row)">批改</el-button>
              </template>
            </el-table-column>
          </el-table>

          <pagination v-show="hwTotal > 0" :total="hwTotal" v-model:page="hwQuery.pageNum" v-model:limit="hwQuery.pageSize" @pagination="getHwList" />
        </el-card>
      </el-col>
    </el-row>

    <!-- 发布/修改作业对话框 -->
    <el-dialog :title="hwTitle" v-model="hwOpen" width="650px" append-to-body>
      <el-form :model="hwForm" :rules="hwRules" ref="hwFormRef" label-width="80px">
        <el-form-item label="标题" prop="title">
          <el-input v-model="hwForm.title" placeholder="请输入作业标题" />
        </el-form-item>
        <el-form-item label="截止时间" prop="deadline">
          <el-date-picker v-model="hwForm.deadline" type="datetime" placeholder="选择截止时间" value-format="YYYY-MM-DD HH:mm:ss" style="width: 100%" />
        </el-form-item>
        <el-form-item label="附件链接" prop="file_url">
          <el-input v-model="hwForm.file_url" placeholder="附件URL（可选）" />
        </el-form-item>
        <el-form-item label="内容" prop="content">
          <editor v-model="hwForm.content" :min-height="192" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button type="primary" @click="submitHwForm">确 定</el-button>
        <el-button @click="hwOpen = false">取 消</el-button>
      </template>
    </el-dialog>

    <!-- 批改对话框 -->
    <el-dialog title="批改作业" v-model="gradeOpen" width="800px" append-to-body>
      <el-table v-loading="subLoading" :data="subList" border stripe>
        <el-table-column type="index" label="序号" width="55" align="center" />
        <el-table-column label="学号" align="center" prop="username" width="130" />
        <el-table-column label="姓名" align="center" prop="student_name" width="100" />
        <el-table-column label="提交时间" align="center" prop="create_time" width="170" />
        <el-table-column label="附件" align="center" width="80">
          <template #default="scope">
            <el-link v-if="scope.row.file_url" :href="scope.row.file_url" target="_blank" type="primary">下载</el-link>
            <span v-else>—</span>
          </template>
        </el-table-column>
        <el-table-column label="分数" align="center" width="140">
          <template #default="scope">
            <el-input-number v-model="scope.row._score" :min="0" :max="100" :precision="1" size="small" controls-position="right" />
          </template>
        </el-table-column>
        <el-table-column label="状态" align="center" width="80">
          <template #default="scope">
            <el-tag :type="scope.row.status === '1' ? 'success' : 'info'">{{ scope.row.status === '1' ? '已批改' : '未批改' }}</el-tag>
          </template>
        </el-table-column>
        <el-table-column label="操作" align="center" width="100">
          <template #default="scope">
            <el-button link type="primary" size="small" @click="confirmGrade(scope.row)">确认打分</el-button>
          </template>
        </el-table-column>
      </el-table>
    </el-dialog>
  </div>
</template>

<script setup name="TeachingTeacherHomework">
import { listMyTask } from "@/api/teaching/teacher";
import { listHomework, addHomework, updateHomework, delHomework, getSubmissionList, gradeHomework } from "@/api/teaching/teacher";

const route = useRoute();
const { proxy } = getCurrentInstance();

const taskList = ref([]);
const taskLoading = ref(true);
const currentTask = ref(null);

const hwList = ref([]);
const hwLoading = ref(false);
const hwTotal = ref(0);
const hwQuery = reactive({ pageNum: 1, pageSize: 10, taskId: undefined });
const hwOpen = ref(false);
const hwTitle = ref("");
const hwForm = ref({});
const hwRules = reactive({
  title: [{ required: true, message: "标题不能为空", trigger: "blur" }],
  deadline: [{ required: true, message: "截止时间不能为空", trigger: "change" }]
});

const gradeOpen = ref(false);
const subList = ref([]);
const subLoading = ref(false);

function getTaskList() {
  taskLoading.value = true;
  listMyTask({ pageNum: 1, pageSize: 999 }).then(res => {
    taskLoading.value = false;
    taskList.value = res.data.data || [];
    const initTaskId = route.query.taskId;
    if (initTaskId) {
      const found = taskList.value.find(t => String(t.id) === String(initTaskId));
      if (found) {
        currentTask.value = found;
        hwQuery.taskId = found.id;
        getHwList();
      }
    }
  });
}

function handleTaskChange(row) {
  if (!row) return;
  currentTask.value = row;
  hwQuery.taskId = row.id;
  hwQuery.pageNum = 1;
  getHwList();
}

function getHwList() {
  if (!hwQuery.taskId) return;
  hwLoading.value = true;
  listHomework(hwQuery).then(res => {
    hwLoading.value = false;
    hwList.value = res.data.data || [];
    hwTotal.value = res.data.total || 0;
  });
}

function resetHwForm() {
  hwForm.value = { id: undefined, task: currentTask.value?.id, title: undefined, content: "", deadline: undefined, file_url: "" };
  proxy.resetForm("hwFormRef");
}

function handleAdd() {
  resetHwForm();
  hwOpen.value = true;
  hwTitle.value = "发布作业";
}

function handleUpdate(row) {
  hwForm.value = { ...row };
  hwOpen.value = true;
  hwTitle.value = "修改作业";
}

function submitHwForm() {
  proxy.$refs["hwFormRef"].validate(valid => {
    if (valid) {
      if (hwForm.value.id != undefined) {
        updateHomework(hwForm.value).then(() => {
          proxy.$modal.msgSuccess("修改成功");
          hwOpen.value = false;
          getHwList();
        });
      } else {
        addHomework(hwForm.value).then(() => {
          proxy.$modal.msgSuccess("发布成功");
          hwOpen.value = false;
          getHwList();
        });
      }
    }
  });
}

function handleDelete(row) {
  proxy.$modal.confirm('确认删除作业"' + row.title + '"吗？').then(() => {
    return delHomework(row.id);
  }).then(() => {
    proxy.$modal.msgSuccess("删除成功");
    getHwList();
  }).catch(() => {});
}

function handleGrade(row) {
  gradeOpen.value = true;
  subLoading.value = true;
  getSubmissionList(row.id, { pageNum: 1, pageSize: 999 }).then(res => {
    subLoading.value = false;
    subList.value = (res.data.data || []).map(s => {
      s._score = s.score != null ? Number(s.score) : null;
      return s;
    });
  });
}

function confirmGrade(row) {
  if (row._score == null) {
    proxy.$modal.msgWarning("请输入分数");
    return;
  }
  gradeHomework({ submissionId: row.id, score: row._score }).then(() => {
    proxy.$modal.msgSuccess("打分成功");
    row.status = "1";
    row.score = row._score;
  });
}

getTaskList();
</script>
