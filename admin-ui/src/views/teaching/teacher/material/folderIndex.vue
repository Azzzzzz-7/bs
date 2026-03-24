<template>
  <div class="app-container">
    <el-row :gutter="20">
      <el-col :xl="5" :lg="6" :md="7" :sm="24" :xs="24">
        <el-card shadow="never" class="task-card">
          <template #header>
            <span>我的课程</span>
          </template>

          <el-table
            v-loading="taskLoading"
            :data="taskList"
            row-key="id"
            highlight-current-row
            size="small"
            :current-row-key="currentTask ? currentTask.id : undefined"
            @current-change="handleTaskChange"
          >
            <el-table-column label="课程" prop="course_name" :show-overflow-tooltip="true" />
            <el-table-column label="学期" prop="semester" width="100" />
          </el-table>
        </el-card>
      </el-col>

      <el-col :xl="19" :lg="18" :md="17" :sm="24" :xs="24">
        <el-card shadow="never">
          <template #header>
            <div class="header-bar">
              <div>
                <div class="header-title">
                  {{ currentTask ? currentTask.course_name + " - 资料分类文件夹" : "请选择课程" }}
                </div>
                <div class="header-subtitle">
                  上传资料时会自动归入当前分类文件夹，方便老师整理课件、作业模板和拓展阅读。
                </div>
              </div>
              <el-button
                type="primary"
                plain
                icon="Upload"
                size="small"
                :disabled="!currentTask"
                v-hasPermi="['teaching:teacher:material:add']"
                @click="openUploadDialog"
              >
                上传资料
              </el-button>
            </div>
          </template>

          <el-alert
            title="资料已按分类文件夹管理，点击下方文件夹即可切换查看。"
            type="info"
            :closable="false"
            class="mb12"
          />

          <div class="folder-grid">
            <div
              v-for="item in folderOptions"
              :key="item.value"
              class="folder-card"
              :class="{ 'is-active': activeFolder === item.value }"
              @click="handleFolderSelect(item.value)"
            >
              <div class="folder-card__top">
                <span class="folder-card__title">{{ item.label }}</span>
                <el-tag :type="item.tagType">{{ folderCounts[item.value] }} 个</el-tag>
              </div>
              <div class="folder-card__desc">{{ item.description }}</div>
            </div>
          </div>

          <div class="folder-toolbar">
            <span>当前文件夹</span>
            <el-tag :type="currentFolder.tagType">{{ currentFolder.label }}</el-tag>
          </div>

          <el-table v-loading="matLoading" :data="matList" border stripe>
            <el-table-column type="index" label="序号" width="55" align="center" />
            <el-table-column label="资料名称" align="center" prop="title" :show-overflow-tooltip="true" />
            <el-table-column label="分类文件夹" align="center" width="120">
              <template #default="scope">
                <el-tag :type="typeTag(scope.row.type)">{{ typeLabel(scope.row.type) }}</el-tag>
              </template>
            </el-table-column>
            <el-table-column label="可见范围" align="center" width="120">
              <template #default="scope">
                <el-tag :type="scope.row.permission_type === '0' ? 'success' : ''">
                  {{ scope.row.permission_type === "0" ? "全体可见" : "仅本班可见" }}
                </el-tag>
              </template>
            </el-table-column>
            <el-table-column label="文件大小" align="center" prop="file_size" width="100" />
            <el-table-column label="下载次数" align="center" prop="download_count" width="100" />
            <el-table-column label="上传时间" align="center" prop="create_time" width="170" />
            <el-table-column label="操作" align="center" width="160">
              <template #default="scope">
                <el-button link type="primary" icon="Download" @click="handleDownload(scope.row)">下载</el-button>
                <el-button
                  link
                  type="danger"
                  icon="Delete"
                  v-hasPermi="['teaching:teacher:material:remove']"
                  @click="handleDelete(scope.row)"
                >
                  删除
                </el-button>
              </template>
            </el-table-column>
          </el-table>

          <pagination
            v-show="matTotal > 0"
            :total="matTotal"
            v-model:page="matQuery.pageNum"
            v-model:limit="matQuery.pageSize"
            @pagination="getMatList"
          />
        </el-card>
      </el-col>
    </el-row>

    <el-dialog title="上传教学资料" v-model="uploadOpen" width="520px" append-to-body @closed="resetUploadForm">
      <el-form ref="uploadFormRef" :model="uploadForm" label-width="90px" :rules="uploadRules">
        <el-form-item label="资料名称" prop="title">
          <el-input v-model="uploadForm.title" placeholder="可选，默认使用文件名" />
        </el-form-item>
        <el-form-item label="分类文件夹" prop="type">
          <el-select v-model="uploadForm.type" style="width: 100%">
            <el-option v-for="item in folderOptions" :key="item.value" :label="item.label" :value="item.value" />
          </el-select>
        </el-form-item>
        <el-form-item label="可见范围" prop="permission_type">
          <el-radio-group v-model="uploadForm.permission_type">
            <el-radio label="1">仅本班可见</el-radio>
            <el-radio label="0">全体可见</el-radio>
          </el-radio-group>
        </el-form-item>
        <el-form-item label="选择文件" prop="file">
          <el-upload
            ref="uploadRef"
            :auto-upload="false"
            :limit="1"
            :on-change="handleFileChange"
            :on-remove="handleFileRemove"
          >
            <el-button type="primary" plain>选择文件</el-button>
          </el-upload>
        </el-form-item>
      </el-form>

      <template #footer>
        <el-button type="primary" :loading="uploading" @click="submitUpload">确定</el-button>
        <el-button @click="uploadOpen = false">取消</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup name="TeachingTeacherMaterialFolder">
import { listMyTask, listMaterial, uploadMaterial, delMaterial } from "@/api/teaching/teacher";

const route = useRoute();
const { proxy } = getCurrentInstance();

const folderOptions = [
  { value: "1", label: "课件", description: "讲义、PPT、实验指导等课堂资料", tagType: "" },
  { value: "2", label: "作业模板", description: "作业要求、模板、示例文档", tagType: "success" },
  { value: "3", label: "拓展阅读", description: "论文、案例、延伸阅读材料", tagType: "warning" },
];

const taskList = ref([]);
const taskLoading = ref(true);
const currentTask = ref(null);

const activeFolder = ref(String(route.query.folder || "1"));
const folderCounts = reactive({ "1": 0, "2": 0, "3": 0 });

const matList = ref([]);
const matLoading = ref(false);
const matTotal = ref(0);
const matQuery = reactive({
  pageNum: 1,
  pageSize: 10,
  taskId: undefined,
  type: activeFolder.value,
});

const uploadOpen = ref(false);
const uploading = ref(false);
const uploadRef = ref(null);
const uploadFormRef = ref(null);
const uploadForm = reactive({
  title: "",
  type: activeFolder.value,
  permission_type: "1",
  file: null,
});
const uploadRules = reactive({
  type: [{ required: true, message: "请选择资料分类文件夹", trigger: "change" }],
});

const currentFolder = computed(() => {
  return folderOptions.find((item) => item.value === activeFolder.value) || folderOptions[0];
});

function resetFolderCounts() {
  folderOptions.forEach((item) => {
    folderCounts[item.value] = 0;
  });
}

function typeLabel(val) {
  return folderOptions.find((item) => item.value === String(val))?.label || val;
}

function typeTag(val) {
  return folderOptions.find((item) => item.value === String(val))?.tagType || "info";
}

function applyTask(row) {
  if (!row) return;
  currentTask.value = row;
  matQuery.taskId = row.id;
  matQuery.pageNum = 1;
  refreshMaterialData();
}

function getTaskList() {
  taskLoading.value = true;
  listMyTask({ pageNum: 1, pageSize: 999 })
    .then((res) => {
      taskList.value = res.data.data || [];
      const initTaskId = route.query.taskId;
      const defaultTask = initTaskId
        ? taskList.value.find((item) => String(item.id) === String(initTaskId))
        : taskList.value[0];
      if (defaultTask) {
        applyTask(defaultTask);
      } else {
        resetFolderCounts();
      }
    })
    .finally(() => {
      taskLoading.value = false;
    });
}

function handleTaskChange(row) {
  if (!row) return;
  applyTask(row);
}

function handleFolderSelect(value) {
  activeFolder.value = value;
  matQuery.type = value;
  matQuery.pageNum = 1;
  uploadForm.type = value;
  getMatList();
}

function getMatList() {
  if (!matQuery.taskId) {
    matList.value = [];
    matTotal.value = 0;
    return;
  }
  matLoading.value = true;
  listMaterial(matQuery)
    .then((res) => {
      matList.value = res.data.data || [];
      matTotal.value = res.data.total || 0;
    })
    .finally(() => {
      matLoading.value = false;
    });
}

function getFolderSummary() {
  if (!matQuery.taskId) {
    resetFolderCounts();
    return;
  }
  listMaterial({ pageNum: 1, pageSize: 999, taskId: matQuery.taskId })
    .then((res) => {
      resetFolderCounts();
      (res.data.data || []).forEach((item) => {
        const key = String(item.type || "1");
        if (Object.prototype.hasOwnProperty.call(folderCounts, key)) {
          folderCounts[key] += 1;
        }
      });
    })
    .catch(() => {
      resetFolderCounts();
    });
}

function refreshMaterialData() {
  getMatList();
  getFolderSummary();
}

function openUploadDialog() {
  if (!currentTask.value) {
    proxy.$modal.msgWarning("请先选择课程");
    return;
  }
  resetUploadForm();
  uploadForm.type = activeFolder.value;
  uploadOpen.value = true;
}

function resetUploadForm() {
  uploadForm.title = "";
  uploadForm.type = activeFolder.value;
  uploadForm.permission_type = "1";
  uploadForm.file = null;
  uploading.value = false;
  if (uploadRef.value) {
    uploadRef.value.clearFiles();
  }
}

function handleFileChange(file) {
  uploadForm.file = file.raw;
}

function handleFileRemove() {
  uploadForm.file = null;
}

function submitUpload() {
  if (!currentTask.value) {
    proxy.$modal.msgWarning("请先选择课程");
    return;
  }
  if (!uploadForm.file) {
    proxy.$modal.msgWarning("请选择需要上传的文件");
    return;
  }

  const fd = new FormData();
  fd.append("taskId", currentTask.value.id);
  fd.append("title", uploadForm.title.trim());
  fd.append("type", uploadForm.type);
  fd.append("permission_type", uploadForm.permission_type);
  fd.append("file", uploadForm.file);

  uploading.value = true;
  uploadMaterial(fd)
    .then(() => {
      proxy.$modal.msgSuccess("资料已上传到对应分类文件夹");
      activeFolder.value = uploadForm.type;
      matQuery.type = uploadForm.type;
      matQuery.pageNum = 1;
      uploadOpen.value = false;
      resetUploadForm();
      refreshMaterialData();
    })
    .catch(() => {
      uploading.value = false;
    });
}

function handleDownload(row) {
  const link = document.createElement("a");
  link.href = row.file_url;
  link.download = row.title || "material";
  link.click();
}

function handleDelete(row) {
  proxy.$modal
    .confirm(`确认删除资料“${row.title}”吗？`)
    .then(() => delMaterial(row.id))
    .then(() => {
      proxy.$modal.msgSuccess("删除成功");
      if (matList.value.length === 1 && matQuery.pageNum > 1) {
        matQuery.pageNum -= 1;
      }
      refreshMaterialData();
    })
    .catch(() => {});
}

getTaskList();
</script>

<style scoped>
.task-card {
  margin-bottom: 16px;
}

.header-bar {
  display: flex;
  justify-content: space-between;
  align-items: flex-start;
  gap: 16px;
  flex-wrap: wrap;
}

.header-title {
  font-size: 16px;
  font-weight: 600;
  color: #303133;
}

.header-subtitle {
  margin-top: 6px;
  font-size: 13px;
  color: #909399;
}

.mb12 {
  margin-bottom: 12px;
}

.folder-grid {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(180px, 1fr));
  gap: 12px;
  margin-bottom: 16px;
}

.folder-card {
  padding: 16px;
  border: 1px solid #ebeef5;
  border-radius: 12px;
  background: linear-gradient(135deg, #ffffff 0%, #f8fbff 100%);
  cursor: pointer;
  transition: all 0.2s ease;
}

.folder-card:hover {
  border-color: #409eff;
  box-shadow: 0 8px 24px rgba(64, 158, 255, 0.12);
  transform: translateY(-1px);
}

.folder-card.is-active {
  border-color: #409eff;
  background: linear-gradient(135deg, #ecf5ff 0%, #f4f9ff 100%);
  box-shadow: 0 10px 26px rgba(64, 158, 255, 0.16);
}

.folder-card__top {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 12px;
}

.folder-card__title {
  font-size: 15px;
  font-weight: 600;
  color: #303133;
}

.folder-card__desc {
  margin-top: 10px;
  min-height: 40px;
  font-size: 13px;
  line-height: 1.5;
  color: #606266;
}

.folder-toolbar {
  display: flex;
  align-items: center;
  gap: 8px;
  margin-bottom: 12px;
  font-size: 13px;
  color: #606266;
}
</style>
