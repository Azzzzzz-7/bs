<template>
  <div class="app-container teacher-material-page">
    <el-row :gutter="20">
      <el-col :xl="5" :lg="6" :md="8" :sm="24" :xs="24">
        <el-card shadow="never" class="task-card">
          <template #header>
            <div class="card-header">
              <span>我的课程</span>
            </div>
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

      <el-col :xl="19" :lg="18" :md="16" :sm="24" :xs="24">
        <el-card shadow="never">
          <template #header>
            <div class="card-header card-header--between">
              <div>
                <div class="section-title">{{ currentTask ? `${currentTask.course_name} 教学资料` : "请选择课程" }}</div>
                <div class="section-subtitle">支持上传文件、外部课程链接，并按课程共享给学生。</div>
              </div>
              <el-button
                type="primary"
                plain
                icon="Upload"
                size="small"
                :disabled="!currentTask"
                @click="openUploadDialog"
                v-hasPermi="['teaching:teacher:material:add']"
              >
                上传资料
              </el-button>
            </div>
          </template>

          <el-table v-loading="matLoading" :data="matList" border stripe>
            <el-table-column type="index" label="序号" width="55" align="center" />
            <el-table-column label="资料名称" prop="title" min-width="220" :show-overflow-tooltip="true" />
            <el-table-column label="类型" width="110" align="center">
              <template #default="scope">
                <el-tag :type="typeTag(scope.row.type)">{{ typeLabel(scope.row.type) }}</el-tag>
              </template>
            </el-table-column>
            <el-table-column label="资源形态" width="110" align="center">
              <template #default="scope">
                <el-tag :type="isExternal(scope.row) ? 'warning' : 'info'">
                  {{ isExternal(scope.row) ? "在线链接" : "文件" }}
                </el-tag>
              </template>
            </el-table-column>
            <el-table-column label="可见范围" width="120" align="center">
              <template #default="scope">
                <el-tag :type="scope.row.permission_type === '0' ? 'success' : ''">
                  {{ scope.row.permission_type === "0" ? "全体可见" : "仅本班可见" }}
                </el-tag>
              </template>
            </el-table-column>
            <el-table-column label="知识点" prop="knowledge_points" min-width="160" :show-overflow-tooltip="true" />
            <el-table-column label="大小" prop="file_size" width="100" align="center" />
            <el-table-column label="下载次数" prop="download_count" width="100" align="center" />
            <el-table-column label="上传时间" prop="create_time" width="170" align="center" />
            <el-table-column label="操作" width="180" align="center">
              <template #default="scope">
                <el-button link type="primary" icon="Link" @click="handleOpenResource(scope.row)">
                  {{ isExternal(scope.row) ? "打开链接" : "下载" }}
                </el-button>
                <el-button
                  link
                  type="danger"
                  icon="Delete"
                  @click="handleDelete(scope.row)"
                  v-hasPermi="['teaching:teacher:material:remove']"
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

    <el-card shadow="never" class="recommend-card" v-loading="recommendLoading">
      <template #header>
        <div class="card-header card-header--between">
          <div>
            <div class="section-title">智能教学资源推荐</div>
            <div class="section-subtitle">结合课程知识点、教学进度、学生学习数据与协同过滤结果。</div>
          </div>
          <div class="header-actions">
            <el-button type="primary" plain icon="Refresh" size="small" :disabled="!currentTask" @click="getRecommendList">
              刷新推荐
            </el-button>
            <el-button
              type="success"
              icon="Promotion"
              size="small"
              :disabled="!selectedRecommend.length || !currentTask || shareLoading"
              :loading="shareLoading"
              @click="handleShareSelected"
              v-hasPermi="['teaching:teacher:material:add']"
            >
              一键分享所选（{{ selectedRecommend.length }}）
            </el-button>
          </div>
        </div>
      </template>

      <el-empty v-if="!currentTask" description="请先在左侧选择课程后获取推荐" :image-size="80" />

      <template v-else>
        <el-descriptions :column="4" border class="mb12">
          <el-descriptions-item label="教学进度">{{ recommendProfile.progress_rate || 0 }}%</el-descriptions-item>
          <el-descriptions-item label="作业平均分">{{ recommendProfile.avg_homework_score ?? "--" }}</el-descriptions-item>
          <el-descriptions-item label="作业错误率">{{ recommendProfile.homework_error_rate || 0 }}%</el-descriptions-item>
          <el-descriptions-item label="风险学生占比">{{ recommendProfile.risk_student_rate || 0 }}%</el-descriptions-item>
        </el-descriptions>

        <div class="meta-block">
          <span class="meta-label">薄弱知识点：</span>
          <el-tag v-for="item in recommendProfile.weak_points || []" :key="item.homework_id || item.title" type="warning" class="mr8">
            {{ item.title }}
          </el-tag>
          <span v-if="!(recommendProfile.weak_points || []).length" class="meta-empty">暂无明显薄弱知识点</span>
        </div>
        <div class="meta-block">
          <span class="meta-label">常见疑问：</span>
          <el-tag v-for="(item, idx) in recommendProfile.common_doubts || []" :key="idx" type="info" class="mr8">
            {{ item }}
          </el-tag>
          <span v-if="!(recommendProfile.common_doubts || []).length" class="meta-empty">暂无明显疑问反馈</span>
        </div>

        <el-form :inline="true" class="mb12 filter-form">
          <el-form-item label="关键词">
            <el-input
              v-model="recommendFilters.keyword"
              placeholder="筛选标题/原因"
              clearable
              style="width: 220px"
            />
          </el-form-item>
          <el-form-item label="类型">
            <el-select v-model="recommendFilters.type" clearable placeholder="全部" style="width: 130px">
              <el-option v-for="item in typeOptions" :key="item.value" :label="item.label" :value="item.value" />
            </el-select>
          </el-form-item>
          <el-form-item>
            <el-switch v-model="recommendFilters.onlyUnshared" active-text="仅看未分享" inactive-text="显示全部" />
          </el-form-item>
        </el-form>

        <el-table
          :data="filteredRecommendList"
          border
          stripe
          :fit="false"
          scrollbar-always-on
          class="recommend-table"
          @selection-change="handleRecommendSelectionChange"
        >
          <el-table-column type="selection" width="56" align="center" />
          <el-table-column label="推荐资源" prop="title" width="460" :show-overflow-tooltip="true" />
          <el-table-column label="类型" width="140" align="center">
            <template #default="scope">
              <el-tag :type="typeTag(scope.row.type)">{{ typeLabel(scope.row.type) }}</el-tag>
            </template>
          </el-table-column>
          <el-table-column label="来源" width="320" :show-overflow-tooltip="true">
            <template #default="scope">
              <span>{{ scope.row.course_name || "外部资源" }}</span>
              <span v-if="scope.row.teacher_name"> / {{ scope.row.teacher_name }}</span>
            </template>
          </el-table-column>
          <el-table-column label="推荐分" width="110" align="center">
            <template #default="scope">
              <el-tag type="success">{{ scope.row.score }}</el-tag>
            </template>
          </el-table-column>
          <el-table-column label="推荐依据" prop="reason" width="620" :show-overflow-tooltip="true" />
          <el-table-column label="状态" width="130" align="center">
            <template #default="scope">
              <el-tag :type="scope.row.is_shared ? 'info' : 'success'">
                {{ scope.row.is_shared ? "已分享" : "未分享" }}
              </el-tag>
            </template>
          </el-table-column>
          <el-table-column label="操作" width="170" align="center">
            <template #default="scope">
              <el-button link type="primary" icon="Link" @click="handleOpenResource(scope.row)">
                {{ isExternal(scope.row) ? "打开链接" : "预览下载" }}
              </el-button>
            </template>
          </el-table-column>
        </el-table>
      </template>
    </el-card>

    <el-dialog title="上传教学资料" v-model="uploadOpen" width="560px" append-to-body @closed="resetUploadForm">
      <el-form ref="uploadFormRef" :model="uploadForm" label-width="94px" :rules="uploadRules">
        <el-form-item label="资料名称" prop="title">
          <el-input v-model="uploadForm.title" placeholder="可选，默认使用文件名或链接地址" />
        </el-form-item>
        <el-form-item label="资料类型" prop="type">
          <el-select v-model="uploadForm.type" style="width: 100%">
            <el-option v-for="item in typeOptions" :key="item.value" :label="item.label" :value="item.value" />
          </el-select>
        </el-form-item>
        <el-form-item label="可见范围" prop="permission_type">
          <el-radio-group v-model="uploadForm.permission_type">
            <el-radio label="1">仅本班可见</el-radio>
            <el-radio label="0">全体可见</el-radio>
          </el-radio-group>
        </el-form-item>
        <el-form-item label="知识点标签">
          <el-input v-model="uploadForm.knowledge_points" placeholder="多个用逗号分隔，如：函数、递归、复杂度" />
        </el-form-item>
        <el-form-item label="资源来源" prop="resource_mode">
          <el-radio-group v-model="uploadForm.resource_mode">
            <el-radio label="file">上传文件</el-radio>
            <el-radio label="link">外部链接</el-radio>
          </el-radio-group>
        </el-form-item>
        <el-form-item v-if="uploadForm.resource_mode === 'file'" label="选择文件" prop="file">
          <el-upload ref="uploadRef" :auto-upload="false" :limit="1" :on-change="handleFileChange" :on-remove="handleFileRemove">
            <el-button type="primary" plain>选择文件</el-button>
          </el-upload>
        </el-form-item>
        <el-form-item v-else label="课程链接" prop="link_url">
          <el-input v-model="uploadForm.link_url" placeholder="请输入 http(s):// 开头的课程链接" />
        </el-form-item>
      </el-form>

      <template #footer>
        <el-button type="primary" :loading="uploading" @click="submitUpload">确定</el-button>
        <el-button @click="uploadOpen = false">取消</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup name="TeachingTeacherMaterial">
import {
  delMaterial,
  getMaterialRecommendations,
  listMaterial,
  listMyTask,
  shareRecommendedMaterials,
  uploadMaterial,
} from "@/api/teaching/teacher";

const route = useRoute();
const { proxy } = getCurrentInstance();

const typeOptions = [
  { value: "1", label: "课件" },
  { value: "2", label: "作业模板" },
  { value: "3", label: "拓展阅读" },
];

const taskList = ref([]);
const taskLoading = ref(false);
const currentTask = ref(null);

const matList = ref([]);
const matLoading = ref(false);
const matTotal = ref(0);
const matQuery = reactive({ pageNum: 1, pageSize: 10, taskId: undefined });

const uploadOpen = ref(false);
const uploading = ref(false);
const uploadRef = ref(null);
const uploadForm = reactive({
  title: "",
  type: "1",
  permission_type: "1",
  knowledge_points: "",
  resource_mode: "file",
  file: null,
  link_url: "",
});
const uploadRules = reactive({
  type: [{ required: true, message: "请选择资料类型", trigger: "change" }],
  resource_mode: [{ required: true, message: "请选择资源来源", trigger: "change" }],
});

const recommendLoading = ref(false);
const shareLoading = ref(false);
const recommendProfile = ref({});
const recommendList = ref([]);
const recommendFilters = reactive({ keyword: "", type: "", onlyUnshared: true });
const selectedRecommend = ref([]);

const filteredRecommendList = computed(() => {
  const keyword = String(recommendFilters.keyword || "").trim().toLowerCase();
  return (recommendList.value || []).filter((item) => {
    if (recommendFilters.type && String(item.type) !== String(recommendFilters.type)) {
      return false;
    }
    if (recommendFilters.onlyUnshared && item.is_shared) {
      return false;
    }
    if (!keyword) {
      return true;
    }
    const text = `${item.title || ""} ${item.reason || ""} ${item.course_name || ""}`.toLowerCase();
    return text.includes(keyword);
  });
});

function typeLabel(val) {
  return typeOptions.find((item) => item.value === String(val))?.label || val;
}

function typeTag(val) {
  return { "1": "", "2": "success", "3": "warning" }[String(val)] || "info";
}

function isExternal(row) {
  return Boolean(row?.is_external_link) || /^https?:\/\//i.test(String(row?.file_url || ""));
}

function getTaskList() {
  taskLoading.value = true;
  listMyTask({ pageNum: 1, pageSize: 999 }).then((res) => {
    taskList.value = res.data.data || [];
    const initTaskId = route.query.taskId;
    const target = initTaskId
      ? taskList.value.find((item) => String(item.id) === String(initTaskId))
      : taskList.value[0];
    if (target) {
      applyCurrentTask(target);
    }
    taskLoading.value = false;
  }).catch(() => {
    taskLoading.value = false;
  });
}

function applyCurrentTask(task) {
  currentTask.value = task;
  matQuery.taskId = task.id;
  matQuery.pageNum = 1;
  getMatList();
  getRecommendList();
}

function handleTaskChange(row) {
  if (!row) return;
  applyCurrentTask(row);
}

function getMatList() {
  if (!matQuery.taskId) return;
  matLoading.value = true;
  listMaterial(matQuery).then((res) => {
    matList.value = res.data.data || [];
    matTotal.value = res.data.total || 0;
    matLoading.value = false;
  }).catch(() => {
    matLoading.value = false;
  });
}

function getRecommendList() {
  if (!currentTask.value?.id) return;
  recommendLoading.value = true;
  getMaterialRecommendations({ taskId: currentTask.value.id }).then((res) => {
    recommendProfile.value = res.data.profile || {};
    recommendList.value = res.data.list || [];
    selectedRecommend.value = [];
    recommendLoading.value = false;
  }).catch(() => {
    recommendLoading.value = false;
  });
}

function handleRecommendSelectionChange(selection) {
  selectedRecommend.value = selection || [];
}

function buildSharePayloadRows() {
  return selectedRecommend.value.map((item) => {
    if (item.source_type === "link") {
      return {
        source_type: "link",
        title: item.title,
        file_url: item.file_url,
        type: item.type || "3",
        knowledge_points: item.knowledge_points || "",
      };
    }
    return {
      source_type: "material",
      material_id: item.material_id,
    };
  });
}

function handleShareSelected() {
  if (!currentTask.value?.id) {
    proxy.$modal.msgWarning("请先选择课程");
    return;
  }
  if (!selectedRecommend.value.length) {
    proxy.$modal.msgWarning("请至少选择一条推荐资源");
    return;
  }

  shareLoading.value = true;
  shareRecommendedMaterials({
    taskId: currentTask.value.id,
    permission_type: "1",
    resources: buildSharePayloadRows(),
  }).then((res) => {
    const data = res.data || {};
    proxy.$modal.msgSuccess(`分享完成：新增 ${data.created || 0} 条，跳过 ${data.skipped || 0} 条`);
    shareLoading.value = false;
    getMatList();
    getRecommendList();
  }).catch(() => {
    shareLoading.value = false;
  });
}

function openUploadDialog() {
  if (!currentTask.value) {
    proxy.$modal.msgWarning("请先选择课程");
    return;
  }
  resetUploadForm();
  uploadOpen.value = true;
}

function resetUploadForm() {
  uploadForm.title = "";
  uploadForm.type = "1";
  uploadForm.permission_type = "1";
  uploadForm.knowledge_points = "";
  uploadForm.resource_mode = "file";
  uploadForm.file = null;
  uploadForm.link_url = "";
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
  if (!currentTask.value?.id) {
    proxy.$modal.msgWarning("请先选择课程");
    return;
  }

  if (uploadForm.resource_mode === "file" && !uploadForm.file) {
    proxy.$modal.msgWarning("请选择上传文件");
    return;
  }
  if (uploadForm.resource_mode === "link" && !uploadForm.link_url.trim()) {
    proxy.$modal.msgWarning("请输入课程链接");
    return;
  }

  const fd = new FormData();
  fd.append("taskId", currentTask.value.id);
  fd.append("title", uploadForm.title.trim());
  fd.append("type", uploadForm.type);
  fd.append("permission_type", uploadForm.permission_type);
  fd.append("knowledge_points", uploadForm.knowledge_points.trim());
  if (uploadForm.resource_mode === "file") {
    fd.append("file", uploadForm.file);
  } else {
    fd.append("link_url", uploadForm.link_url.trim());
  }

  uploading.value = true;
  uploadMaterial(fd).then(() => {
    proxy.$modal.msgSuccess("上传成功");
    uploading.value = false;
    uploadOpen.value = false;
    getMatList();
    getRecommendList();
    resetUploadForm();
  }).catch(() => {
    uploading.value = false;
  });
}

function handleOpenResource(row) {
  if (isExternal(row)) {
    window.open(row.file_url, "_blank");
    return;
  }
  const link = document.createElement("a");
  link.href = row.file_url;
  link.download = row.title || "material";
  link.click();
}

function handleDelete(row) {
  proxy.$modal.confirm(`确认删除资料“${row.title}”吗？`).then(() => {
    return delMaterial(row.id);
  }).then(() => {
    proxy.$modal.msgSuccess("删除成功");
    getMatList();
    getRecommendList();
  }).catch(() => {});
}

getTaskList();
</script>

<style scoped>
.teacher-material-page {
  min-height: calc(100vh - 84px);
}

.task-card {
  margin-bottom: 16px;
}

.recommend-card {
  margin-top: 18px;
}

.card-header {
  display: flex;
  align-items: center;
  gap: 10px;
}

.card-header--between {
  justify-content: space-between;
}

.section-title {
  font-size: 15px;
  font-weight: 600;
  color: #1f2a37;
}

.section-subtitle {
  margin-top: 4px;
  color: #7a8699;
  font-size: 12px;
}

.header-actions {
  display: flex;
  gap: 10px;
  flex-wrap: wrap;
}

.mb12 {
  margin-bottom: 12px;
}

.mr8 {
  margin-right: 8px;
  margin-bottom: 8px;
}

.meta-block {
  display: flex;
  align-items: flex-start;
  flex-wrap: wrap;
  margin-bottom: 10px;
}

.meta-label {
  color: #606266;
  margin-right: 8px;
  line-height: 28px;
}

.meta-empty {
  color: #909399;
  line-height: 28px;
}

.filter-form {
  margin-top: 2px;
}

.recommend-table {
  width: 100%;
  min-width: 100%;
}

.recommend-table :deep(.el-scrollbar__bar.is-horizontal) {
  height: 12px;
}

.recommend-table :deep(.el-scrollbar__thumb) {
  background-color: rgba(64, 158, 255, 0.45);
}
</style>
