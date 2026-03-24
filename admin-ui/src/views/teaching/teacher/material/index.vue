<template>
  <div class="app-container">
    <el-row :gutter="20">
      <el-col :span="6">
        <el-card shadow="never">
          <template #header><span>我的课程</span></template>
          <el-table :data="taskList" highlight-current-row size="small" @current-change="handleTaskChange" v-loading="taskLoading">
            <el-table-column label="课程" prop="course_name" :show-overflow-tooltip="true" />
            <el-table-column label="学期" prop="semester" width="80" />
          </el-table>
        </el-card>
      </el-col>

      <el-col :span="18">
        <el-card shadow="never">
          <template #header>
            <div style="display:flex;justify-content:space-between;align-items:center;">
              <span>{{ currentTask ? currentTask.course_name + ' - 教学资料' : '请选择课程' }}</span>
              <el-button type="primary" plain icon="Upload" size="small" :disabled="!currentTask" @click="uploadOpen = true" v-hasPermi="['teaching:teacher:material:add']">上传资料</el-button>
            </div>
          </template>

          <el-table v-loading="matLoading" :data="matList" border stripe>
            <el-table-column type="index" label="序号" width="55" align="center" />
            <el-table-column label="资料名称" align="center" prop="title" :show-overflow-tooltip="true" />
            <el-table-column label="类型" align="center" width="100">
              <template #default="scope">
                <el-tag :type="typeTag(scope.row.type)">{{ typeLabel(scope.row.type) }}</el-tag>
              </template>
            </el-table-column>
            <el-table-column label="可见范围" align="center" width="110">
              <template #default="scope">
                <el-tag :type="scope.row.permission_type === '0' ? 'success' : ''">{{ scope.row.permission_type === '0' ? '全体可见' : '仅本班' }}</el-tag>
              </template>
            </el-table-column>
            <el-table-column label="文件大小" align="center" prop="file_size" width="100" />
            <el-table-column label="下载次数" align="center" prop="download_count" width="90" />
            <el-table-column label="上传时间" align="center" prop="create_time" width="170" />
            <el-table-column label="操作" align="center" width="160">
              <template #default="scope">
                <el-button link type="primary" icon="Download" @click="handleDownload(scope.row)">下载</el-button>
                <el-button link type="danger" icon="Delete" @click="handleDelete(scope.row)" v-hasPermi="['teaching:teacher:material:remove']">删除</el-button>
              </template>
            </el-table-column>
          </el-table>

          <pagination v-show="matTotal > 0" :total="matTotal" v-model:page="matQuery.pageNum" v-model:limit="matQuery.pageSize" @pagination="getMatList" />
        </el-card>
      </el-col>
    </el-row>

    <el-dialog title="上传教学资料" v-model="uploadOpen" width="500px" append-to-body>
      <el-form :model="uploadForm" ref="uploadFormRef" label-width="80px" :rules="uploadRules">
        <el-form-item label="资料名称" prop="title">
          <el-input v-model="uploadForm.title" placeholder="可选，默认使用文件名" />
        </el-form-item>
        <el-form-item label="资料类型" prop="type">
          <el-select v-model="uploadForm.type" style="width:100%">
            <el-option label="课件" value="1" />
            <el-option label="习题" value="2" />
            <el-option label="参考资料" value="3" />
          </el-select>
        </el-form-item>
        <el-form-item label="可见范围" prop="permission_type">
          <el-radio-group v-model="uploadForm.permission_type">
            <el-radio label="1">仅本班可见</el-radio>
            <el-radio label="0">全体可见</el-radio>
          </el-radio-group>
        </el-form-item>
        <el-form-item label="选择文件" prop="file">
          <el-upload ref="uploadRef" :auto-upload="false" :limit="1" :on-change="handleFileChange" :on-remove="handleFileRemove">
            <el-button type="primary" plain>选择文件</el-button>
          </el-upload>
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button type="primary" :loading="uploading" @click="submitUpload">确 定</el-button>
        <el-button @click="uploadOpen = false">取 消</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup name="TeachingTeacherMaterial">
import { listMyTask, listMaterial, uploadMaterial, delMaterial } from "@/api/teaching/teacher";

const route = useRoute();
const { proxy } = getCurrentInstance();

const taskList = ref([]);
const taskLoading = ref(true);
const currentTask = ref(null);

const matList = ref([]);
const matLoading = ref(false);
const matTotal = ref(0);
const matQuery = reactive({ pageNum: 1, pageSize: 10, taskId: undefined });

const uploadOpen = ref(false);
const uploading = ref(false);
const uploadForm = ref({ title: '', type: '1', permission_type: '1', file: null });
const uploadRules = reactive({
  type: [{ required: true, message: "请选择类型", trigger: "change" }]
});

function typeLabel(val) {
  return { '1': '课件', '2': '习题', '3': '参考资料' }[val] || val;
}

function typeTag(val) {
  return { '1': '', '2': 'success', '3': 'warning' }[val] || 'info';
}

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
        matQuery.taskId = found.id;
        getMatList();
      }
    }
  });
}

function handleTaskChange(row) {
  if (!row) return;
  currentTask.value = row;
  matQuery.taskId = row.id;
  matQuery.pageNum = 1;
  getMatList();
}

function getMatList() {
  if (!matQuery.taskId) return;
  matLoading.value = true;
  listMaterial(matQuery).then(res => {
    matLoading.value = false;
    matList.value = res.data.data || [];
    matTotal.value = res.data.total || 0;
  });
}

function handleFileChange(file) {
  uploadForm.value.file = file.raw;
}

function handleFileRemove() {
  uploadForm.value.file = null;
}

function submitUpload() {
  if (!uploadForm.value.file) {
    proxy.$modal.msgWarning("请选择文件");
    return;
  }
  const fd = new FormData();
  fd.append('taskId', currentTask.value.id);
  fd.append('title', uploadForm.value.title);
  fd.append('type', uploadForm.value.type);
  fd.append('permission_type', uploadForm.value.permission_type);
  fd.append('file', uploadForm.value.file);
  uploading.value = true;
  uploadMaterial(fd).then(() => {
    proxy.$modal.msgSuccess("上传成功");
    uploading.value = false;
    uploadOpen.value = false;
    uploadForm.value = { title: '', type: '1', permission_type: '1', file: null };
    if (proxy.$refs.uploadRef) proxy.$refs.uploadRef.clearFiles();
    getMatList();
  }).catch(() => { uploading.value = false; });
}

function handleDownload(row) {
  const a = document.createElement('a');
  a.href = row.file_url;
  a.download = row.title || 'file';
  a.click();
}

function handleDelete(row) {
  proxy.$modal.confirm('确认删除资料"' + row.title + '"吗？').then(() => {
    return delMaterial(row.id);
  }).then(() => {
    proxy.$modal.msgSuccess("删除成功");
    getMatList();
  }).catch(() => {});
}

getTaskList();
</script>
