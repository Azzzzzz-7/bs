<template>
  <div class="app-container teacher-homework-page">
    <el-row :gutter="20">
      <el-col :xl="5" :lg="6" :md="8" :sm="24" :xs="24">
        <el-card shadow="never" class="page-card task-card">
          <template #header>
            <div class="card-header">
              <span>我的课程</span>
              <el-tag v-if="currentTask" type="success" effect="plain">已选中</el-tag>
            </div>
          </template>
          <el-table
            :data="taskList"
            highlight-current-row
            size="small"
            height="680"
            row-key="id"
            @current-change="handleTaskChange"
            v-loading="taskLoading"
          >
            <el-table-column label="课程" prop="course_name" :show-overflow-tooltip="true" />
            <el-table-column label="学期" prop="semester" width="92" />
          </el-table>
        </el-card>
      </el-col>

      <el-col :xl="19" :lg="18" :md="16" :sm="24" :xs="24">
        <el-card shadow="never" class="page-card">
          <template #header>
            <div class="card-header card-header--space">
              <div>
                <div class="section-title">{{ currentTask ? `${currentTask.course_name} 作业列表` : '请选择课程' }}</div>
                <div class="section-subtitle">老师可在这里发布作业、在线批改，并在截止后发布批改结果与优秀示例。</div>
              </div>
              <el-button
                type="primary"
                plain
                icon="Plus"
                size="small"
                :disabled="!currentTask"
                @click="handleAdd"
                v-hasPermi="['teaching:teacher:homework:add']"
              >
                发布作业
              </el-button>
            </div>
          </template>

            <el-table v-loading="hwLoading" :data="hwList" row-key="id">
              <el-table-column type="index" label="序号" width="60" align="center" />
              <el-table-column label="作业标题" prop="title" min-width="220" :show-overflow-tooltip="true" />
              <el-table-column label="截止时间" prop="deadline" width="180" align="center" />
              <el-table-column label="提交进度" width="120" align="center">
              <template #default="scope">
                <el-tag :type="scope.row.submit_count === scope.row.total_count ? 'success' : 'warning'" effect="light">
                  {{ scope.row.submit_count }} / {{ scope.row.total_count }}
                </el-tag>
              </template>
            </el-table-column>
            <el-table-column label="批改进度" width="120" align="center">
              <template #default="scope">
                <el-tag :type="scope.row.graded_count === scope.row.submit_count && scope.row.submit_count ? 'success' : 'info'" effect="light">
                  {{ scope.row.graded_count }} / {{ scope.row.submit_count }}
                </el-tag>
              </template>
            </el-table-column>
            <el-table-column label="结果状态" width="150" align="center">
              <template #default="scope">
                <el-tag :type="getPublishStatusType(scope.row)" effect="light">
                  {{ getPublishStatusLabel(scope.row) }}
                </el-tag>
              </template>
            </el-table-column>
            <el-table-column label="操作" width="360" align="center">
              <template #default="scope">
                <el-button link type="primary" icon="Edit" @click="handleUpdate(scope.row)" v-hasPermi="['teaching:teacher:homework:edit']">修改</el-button>
                <el-button link type="primary" icon="Delete" @click="handleDelete(scope.row)" v-hasPermi="['teaching:teacher:homework:remove']">删除</el-button>
                <el-button link type="primary" icon="Finished" @click="handleGrade(scope.row)">在线批改</el-button>
                <el-button
                  link
                  type="success"
                  icon="Promotion"
                  :disabled="!isHomeworkEnded(scope.row)"
                  @click="handlePublishResult(scope.row)"
                  v-hasPermi="['teaching:teacher:homework:edit']"
                >
                  {{ scope.row.result_published ? '重新发布' : '发布结果' }}
                </el-button>
              </template>
            </el-table-column>
          </el-table>

          <pagination
            v-show="hwTotal > 0"
            :total="hwTotal"
            v-model:page="hwQuery.pageNum"
            v-model:limit="hwQuery.pageSize"
            @pagination="getHwList"
          />
        </el-card>
      </el-col>
    </el-row>

    <el-dialog :title="hwTitle" v-model="hwOpen" width="720px" append-to-body>
      <el-form :model="hwForm" :rules="hwRules" ref="hwFormRef" label-width="92px">
        <el-form-item label="标题" prop="title">
          <el-input v-model="hwForm.title" placeholder="请输入作业标题" />
        </el-form-item>
        <el-form-item label="截止时间" prop="deadline">
          <el-date-picker
            v-model="hwForm.deadline"
            type="datetime"
            placeholder="选择截止时间"
            value-format="YYYY-MM-DD HH:mm:ss"
            style="width: 100%"
          />
        </el-form-item>
        <el-form-item label="附件链接" prop="file_url">
          <el-input v-model="hwForm.file_url" placeholder="附件 URL（可选）" clearable />
        </el-form-item>
        <el-form-item label="作业要求" prop="content">
          <editor v-model="hwForm.content" :min-height="220" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button type="primary" @click="submitHwForm">确定</el-button>
        <el-button @click="hwOpen = false">取消</el-button>
      </template>
    </el-dialog>

    <el-dialog
      v-model="gradeOpen"
      title="作业在线批改"
      width="1280px"
      top="4vh"
      append-to-body
      class="grade-dialog"
    >
      <div class="review-layout">
        <div class="review-sidebar">
          <div class="review-sidebar__header">
            <div>
              <div class="section-title">{{ currentHomework?.title || '作业批改' }}</div>
              <div class="section-subtitle">
                {{ currentHomework ? `已收到 ${subList.length} 份提交，点选学生后可直接查看作业并批改。` : '请先选择一份作业。' }}
              </div>
            </div>
            <div class="review-sidebar__actions" v-if="currentHomework">
              <el-tag :type="getPublishStatusType(currentHomework)" effect="light">
                {{ getPublishStatusLabel(currentHomework) }}
              </el-tag>
              <el-button type="success" link icon="Promotion" :disabled="!isHomeworkEnded(currentHomework)" @click="handlePublishResult(currentHomework)">
                {{ currentHomework.result_published ? '重新发布' : '发布结果' }}
              </el-button>
              <el-button type="primary" link icon="Refresh" @click="refreshSubmissionList">刷新</el-button>
            </div>
          </div>

          <el-empty v-if="!subLoading && !subList.length" description="暂时还没有学生提交作业" />

          <el-scrollbar v-else height="640px">
            <div
              v-for="item in subList"
              :key="item.id"
              class="submission-card"
              :class="{ 'is-active': item.id === selectedSubmissionId }"
              @click="selectSubmission(item)"
            >
              <div class="submission-card__top">
                <span class="submission-card__name">{{ item.student_name }}</span>
                <div class="submission-card__tags">
                  <el-tag v-if="item.is_excellent" type="warning" effect="light">优秀示例</el-tag>
                  <el-tag :type="item.status === '1' ? 'success' : 'warning'" effect="light">
                    {{ item.status === '1' ? '已批改' : '待批改' }}
                  </el-tag>
                </div>
              </div>
              <div class="submission-card__meta">学号：{{ item.username || item.student_id || '—' }}</div>
              <div class="submission-card__meta">提交时间：{{ item.create_time || '—' }}</div>
              <div class="submission-card__meta">当前得分：{{ item.score ?? '—' }}</div>
            </div>
          </el-scrollbar>
        </div>

        <div class="review-main" v-loading="subLoading">
          <el-empty v-if="!currentSubmission" description="请选择左侧学生提交记录" />

          <template v-else>
            <el-row :gutter="16">
              <el-col :xl="14" :lg="14" :md="24" :sm="24" :xs="24">
                <el-card shadow="never" class="review-card">
                  <template #header>
                    <div class="card-header">
                      <span>学生作业</span>
                      <el-tag type="info" effect="plain">直接查看提交内容</el-tag>
                    </div>
                  </template>

                  <el-descriptions :column="2" border class="compact-descriptions">
                    <el-descriptions-item label="学生">{{ currentSubmission.student_name }}</el-descriptions-item>
                    <el-descriptions-item label="学号">{{ currentSubmission.username || currentSubmission.student_id || '—' }}</el-descriptions-item>
                    <el-descriptions-item label="提交时间">{{ currentSubmission.create_time || '—' }}</el-descriptions-item>
                    <el-descriptions-item label="批改状态">
                      <el-tag :type="currentSubmission.status === '1' ? 'success' : 'warning'" effect="light">
                        {{ currentSubmission.status === '1' ? '已批改' : '待批改' }}
                      </el-tag>
                    </el-descriptions-item>
                  </el-descriptions>

                  <div class="review-block">
                    <div class="review-block__label">提交内容</div>
                    <div class="submission-content">{{ currentSubmission.content || '学生未填写文字内容。' }}</div>
                  </div>

                  <div class="review-block">
                    <div class="review-block__label">学生附件</div>
                    <div v-if="currentSubmission.file_url" class="attachment-box">
                      <div class="attachment-box__tools">
                        <span class="attachment-name">{{ getFileName(currentSubmission.file_url) }}</span>
                        <el-link :href="currentSubmission.file_url" target="_blank" type="primary">打开附件</el-link>
                      </div>
                      <div v-if="getPreviewType(currentSubmission.file_url) === 'image'" class="attachment-preview">
                        <img :src="currentSubmission.file_url" class="attachment-image" alt="学生作业附件" />
                      </div>
                      <div v-else-if="isFramePreview(currentSubmission.file_url)" class="attachment-preview">
                        <iframe :src="currentSubmission.file_url" class="attachment-frame"></iframe>
                      </div>
                      <div v-else class="attachment-fallback">
                        当前文件类型暂不支持页内预览，请点击“打开附件”查看原文件。
                      </div>
                    </div>
                    <el-empty v-else description="学生未上传附件" :image-size="72" />
                  </div>
                </el-card>

                <el-card shadow="never" class="review-card review-card--spaced">
                  <template #header>
                    <div class="card-header">
                      <span>作业要求</span>
                      <el-tag type="success" effect="plain">老师发布内容</el-tag>
                    </div>
                  </template>

                  <el-descriptions :column="2" border class="compact-descriptions">
                    <el-descriptions-item label="作业标题">{{ currentHomework?.title || currentSubmission.homework_title || '—' }}</el-descriptions-item>
                    <el-descriptions-item label="截止时间">{{ currentSubmission.homework_deadline || currentHomework?.deadline || '—' }}</el-descriptions-item>
                  </el-descriptions>

                  <div class="review-block">
                    <div class="review-block__label">要求说明</div>
                    <div class="rich-content" v-html="currentSubmission.homework_content || currentHomework?.content || '<p>暂无作业说明</p>'"></div>
                  </div>

                  <div class="review-block">
                    <div class="review-block__label">作业附件</div>
                    <div v-if="currentSubmission.homework_file_url || currentHomework?.file_url" class="attachment-box">
                      <div class="attachment-box__tools">
                        <span class="attachment-name">{{ getFileName(currentSubmission.homework_file_url || currentHomework?.file_url) }}</span>
                        <el-link :href="currentSubmission.homework_file_url || currentHomework?.file_url" target="_blank" type="primary">打开附件</el-link>
                      </div>
                    </div>
                    <el-empty v-else description="该作业未附带模板或参考文件" :image-size="72" />
                  </div>
                </el-card>
              </el-col>

              <el-col :xl="10" :lg="10" :md="24" :sm="24" :xs="24">
                <el-card shadow="never" class="review-card sticky-review-card">
                  <template #header>
                    <div class="card-header card-header--space">
                      <div>
                        <div class="section-title">在线批改</div>
                        <div class="section-subtitle">支持评语、分点批注和打分。</div>
                      </div>
                      <el-tag v-if="currentSubmission.review_time" type="success" effect="plain">
                        上次批改：{{ currentSubmission.review_time }}
                      </el-tag>
                    </div>
                  </template>

                  <el-form label-width="82px">
                    <el-form-item label="得分">
                      <el-input-number
                        v-model="reviewForm.score"
                        :min="0"
                        :max="100"
                        :precision="1"
                        controls-position="right"
                        style="width: 100%"
                      />
                    </el-form-item>
                    <el-form-item label="优秀示例">
                      <el-switch v-model="reviewForm.isExcellent" inline-prompt active-text="是" inactive-text="否" />
                      <span class="switch-tip">发布结果后，该提交会作为优秀作业示例展示给学生。</span>
                    </el-form-item>
                    <el-form-item label="评语">
                      <editor v-model="reviewForm.reviewComment" :min-height="220" />
                    </el-form-item>
                  </el-form>

                  <div class="annotation-header">
                    <div>
                      <div class="section-title">分点批注</div>
                      <div class="section-subtitle">可逐条写出问题、亮点和修改建议。</div>
                    </div>
                    <el-button type="primary" plain icon="Plus" @click="addAnnotation">新增批注</el-button>
                  </div>

                  <div v-if="reviewForm.reviewAnnotations.length" class="annotation-list">
                    <div v-for="(item, index) in reviewForm.reviewAnnotations" :key="index" class="annotation-item">
                      <div class="annotation-item__top">
                        <span>批注 {{ index + 1 }}</span>
                        <el-button link type="danger" icon="Delete" @click="removeAnnotation(index)">删除</el-button>
                      </div>
                      <el-input v-model="item.title" placeholder="批注标题，如：结构、格式、思路" maxlength="50" show-word-limit />
                      <el-input
                        v-model="item.content"
                        type="textarea"
                        :rows="4"
                        placeholder="请输入具体批注内容"
                        maxlength="300"
                        show-word-limit
                      />
                    </div>
                  </div>
                  <el-empty v-else description="还没有分点批注，可点击右上角新增。" :image-size="72" />

                  <div class="review-actions">
                    <el-button type="primary" :loading="saveLoading" @click="saveReview">保存批改</el-button>
                    <el-button @click="resetReviewToCurrent">恢复当前内容</el-button>
                  </div>
                </el-card>
              </el-col>
            </el-row>
          </template>
        </div>
      </div>
    </el-dialog>
  </div>
</template>

<script setup name="TeachingTeacherHomework">
import {
  addHomework,
  delHomework,
  getSubmissionList,
  gradeHomework,
  listHomework,
  listMyTask,
  publishHomeworkResult,
  updateHomework
} from "@/api/teaching/teacher";

const route = useRoute();
const { proxy } = getCurrentInstance();

const taskList = ref([]);
const taskLoading = ref(false);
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

const currentHomework = ref(null);
const gradeOpen = ref(false);
const subLoading = ref(false);
const saveLoading = ref(false);
const subList = ref([]);
const selectedSubmissionId = ref(undefined);
const reviewForm = reactive({
  score: null,
  reviewComment: "",
  reviewAnnotations: [],
  isExcellent: false
});

const currentSubmission = computed(() => {
  return subList.value.find((item) => item.id === selectedSubmissionId.value) || null;
});

function createEmptyAnnotation() {
  return { title: "", content: "" };
}

function normalizeAnnotations(list) {
  if (!Array.isArray(list)) {
    return [];
  }
  return list.map((item) => ({
    title: item?.title || item?.label || "",
    content: item?.content || item?.comment || ""
  }));
}

function resetHwForm() {
  hwForm.value = {
    id: undefined,
    task: currentTask.value?.id,
    title: "",
    content: "",
    deadline: undefined,
    file_url: ""
  };
  nextTick(() => proxy.resetForm("hwFormRef"));
}

function resetReviewForm() {
  reviewForm.score = null;
  reviewForm.reviewComment = "";
  reviewForm.reviewAnnotations = [];
  reviewForm.isExcellent = false;
}

function fillReviewForm(submission) {
  if (!submission) {
    resetReviewForm();
    return;
  }
  reviewForm.score = submission.score != null ? Number(submission.score) : null;
  reviewForm.reviewComment = submission.review_comment || "";
  reviewForm.reviewAnnotations = normalizeAnnotations(submission.review_annotations);
  reviewForm.isExcellent = Boolean(submission.is_excellent);
}

function resetReviewToCurrent() {
  fillReviewForm(currentSubmission.value);
}

function getTaskList() {
  taskLoading.value = true;
  listMyTask({ pageNum: 1, pageSize: 999 })
    .then((res) => {
      taskList.value = res.data.data || [];
      const initTaskId = route.query.taskId;
      const targetTask = initTaskId
        ? taskList.value.find((item) => String(item.id) === String(initTaskId))
        : taskList.value[0];

      if (targetTask) {
        currentTask.value = targetTask;
        hwQuery.taskId = targetTask.id;
        getHwList();
      }
    })
    .finally(() => {
      taskLoading.value = false;
    });
}

function handleTaskChange(row) {
  if (!row) {
    return;
  }
  currentTask.value = row;
  hwQuery.taskId = row.id;
  hwQuery.pageNum = 1;
  getHwList();
}

function getHwList() {
  if (!hwQuery.taskId) {
    return;
  }
  hwLoading.value = true;
  listHomework(hwQuery)
    .then((res) => {
      hwList.value = res.data.data || [];
      hwTotal.value = res.data.total || 0;
      if (currentHomework.value?.id) {
        currentHomework.value = hwList.value.find((item) => item.id === currentHomework.value.id) || currentHomework.value;
      }
    })
    .finally(() => {
      hwLoading.value = false;
    });
}

function handleAdd() {
  resetHwForm();
  hwTitle.value = "发布作业";
  hwOpen.value = true;
}

function handleUpdate(row) {
  hwForm.value = { ...row };
  hwTitle.value = "修改作业";
  hwOpen.value = true;
}

function submitHwForm() {
  proxy.$refs.hwFormRef.validate((valid) => {
    if (!valid) {
      return;
    }
    const request = hwForm.value.id ? updateHomework(hwForm.value) : addHomework(hwForm.value);
    request.then(() => {
      proxy.$modal.msgSuccess(hwForm.value.id ? "修改成功" : "发布成功");
      hwOpen.value = false;
      getHwList();
    });
  });
}

function handleDelete(row) {
  proxy.$modal
    .confirm(`确认删除作业“${row.title}”吗？`)
    .then(() => delHomework(row.id))
    .then(() => {
      proxy.$modal.msgSuccess("删除成功");
      getHwList();
    })
    .catch(() => {});
}

function handleGrade(row) {
  currentHomework.value = row;
  gradeOpen.value = true;
  refreshSubmissionList();
}

function selectSubmission(row) {
  selectedSubmissionId.value = row.id;
  fillReviewForm(row);
}

function refreshSubmissionList() {
  if (!currentHomework.value?.id) {
    return;
  }
  subLoading.value = true;
  const previousId = selectedSubmissionId.value;
  getSubmissionList(currentHomework.value.id, { pageNum: 1, pageSize: 999 })
    .then((res) => {
      subList.value = (res.data.data || []).map((item) => ({
        ...item,
        review_annotations: normalizeAnnotations(item.review_annotations)
      }));
      const nextSelected = subList.value.find((item) => item.id === previousId) || subList.value[0];
      selectedSubmissionId.value = nextSelected?.id;
      fillReviewForm(nextSelected || null);
    })
    .finally(() => {
      subLoading.value = false;
    });
}

function addAnnotation() {
  reviewForm.reviewAnnotations.push(createEmptyAnnotation());
}

function removeAnnotation(index) {
  reviewForm.reviewAnnotations.splice(index, 1);
}

function formatDateTime(date) {
  const pad = (value) => String(value).padStart(2, "0");
  return `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(date.getDate())} ${pad(date.getHours())}:${pad(date.getMinutes())}:${pad(date.getSeconds())}`;
}

function saveReview() {
  if (!currentSubmission.value) {
    proxy.$modal.msgWarning("请先选择一份学生提交记录");
    return;
  }
  if (reviewForm.score == null) {
    proxy.$modal.msgWarning("请输入本次批改分数");
    return;
  }

  const payload = {
    submissionId: currentSubmission.value.id,
    score: reviewForm.score,
    reviewComment: reviewForm.reviewComment || "",
    reviewAnnotations: reviewForm.reviewAnnotations.filter((item) => item.title || item.content),
    isExcellent: reviewForm.isExcellent
  };

  saveLoading.value = true;
  gradeHomework(payload)
    .then(() => {
      const submission = currentSubmission.value;
      if (submission) {
        submission.score = payload.score;
        submission.status = "1";
        submission.review_comment = payload.reviewComment;
        submission.review_annotations = payload.reviewAnnotations;
        submission.is_excellent = payload.isExcellent;
        submission.review_time = formatDateTime(new Date());
      }
      getHwList();
      proxy.$modal.msgSuccess("批改已保存");
    })
    .finally(() => {
      saveLoading.value = false;
    });
}

function parseDateTime(value) {
  if (!value) {
    return null;
  }
  const normalized = String(value).replace(/-/g, "/");
  const date = new Date(normalized);
  return Number.isNaN(date.getTime()) ? null : date;
}

function isHomeworkEnded(row) {
  const deadline = parseDateTime(row?.deadline);
  if (!deadline) {
    return false;
  }
  return deadline.getTime() <= Date.now();
}

function getPublishStatusType(row) {
  if (row?.result_published) {
    return "success";
  }
  return isHomeworkEnded(row) ? "warning" : "info";
}

function getPublishStatusLabel(row) {
  if (row?.result_published) {
    return "已发布";
  }
  return isHomeworkEnded(row) ? "待发布" : "未截止";
}

function handlePublishResult(row) {
  if (!row?.id) {
    return;
  }
  if (!isHomeworkEnded(row)) {
    proxy.$modal.msgWarning("作业截止后才能发布批改结果");
    return;
  }

  proxy.$modal
    .confirm(`确认发布作业“${row.title}”的批改结果和优秀示例吗？`)
    .then(() => publishHomeworkResult({ homeworkId: row.id }))
    .then(() => {
      proxy.$modal.msgSuccess("批改结果已发布");
      getHwList();
      if (currentHomework.value?.id === row.id) {
        refreshSubmissionList();
      }
    })
    .catch(() => {});
}

function getFileName(url) {
  if (!url) {
    return "未命名文件";
  }
  const cleanUrl = String(url).split("?")[0];
  const name = cleanUrl.split("/").pop();
  return decodeURIComponent(name || "未命名文件");
}

function getPreviewType(url) {
  if (!url) {
    return "none";
  }
  const cleanUrl = String(url).split("?")[0].toLowerCase();
  const ext = cleanUrl.includes(".") ? cleanUrl.split(".").pop() : "";
  if (["png", "jpg", "jpeg", "gif", "bmp", "webp"].includes(ext)) {
    return "image";
  }
  if (ext === "pdf") {
    return "pdf";
  }
  if (["txt", "md", "csv", "json", "log"].includes(ext)) {
    return "text";
  }
  return "other";
}

function isFramePreview(url) {
  return ["pdf", "text"].includes(getPreviewType(url));
}

getTaskList();
</script>

<style scoped>
.teacher-homework-page {
  min-height: calc(100vh - 84px);
}

.page-card {
  border-radius: 16px;
}

.task-card :deep(.el-card__body) {
  padding-top: 0;
}

.card-header {
  display: flex;
  align-items: center;
  gap: 12px;
}

.card-header--space {
  justify-content: space-between;
}

.section-title {
  font-size: 15px;
  font-weight: 600;
  color: #1f2a37;
}

.section-subtitle {
  margin-top: 4px;
  font-size: 12px;
  color: #7a8699;
  line-height: 1.6;
}

.review-layout {
  display: grid;
  grid-template-columns: 300px minmax(0, 1fr);
  gap: 16px;
  min-height: 680px;
}

.review-sidebar,
.review-main {
  min-height: 0;
}

.review-sidebar {
  padding: 18px;
  border-radius: 18px;
  background: linear-gradient(180deg, #f7fbff 0%, #eef4ff 100%);
  border: 1px solid #dce8f8;
}

.review-sidebar__header {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 12px;
  margin-bottom: 16px;
}

.review-sidebar__actions {
  display: flex;
  align-items: center;
  gap: 10px;
  flex-wrap: wrap;
  justify-content: flex-end;
}

.submission-card {
  margin-bottom: 12px;
  padding: 14px;
  border-radius: 14px;
  border: 1px solid #d6deea;
  background: #fff;
  cursor: pointer;
  transition: all 0.2s ease;
}

.submission-card:hover,
.submission-card.is-active {
  border-color: #409eff;
  box-shadow: 0 10px 24px rgba(64, 158, 255, 0.14);
  transform: translateY(-1px);
}

.submission-card__top {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  margin-bottom: 8px;
}

.submission-card__tags {
  display: flex;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
  justify-content: flex-end;
}

.submission-card__name {
  font-size: 15px;
  font-weight: 600;
  color: #1f2a37;
}

.submission-card__meta {
  font-size: 12px;
  color: #6b7280;
  line-height: 1.8;
}

.review-card {
  border-radius: 18px;
}

.review-card--spaced {
  margin-top: 16px;
}

.sticky-review-card {
  position: sticky;
  top: 0;
}

.compact-descriptions {
  margin-bottom: 18px;
}

.review-block + .review-block {
  margin-top: 18px;
}

.review-block__label {
  margin-bottom: 10px;
  font-size: 13px;
  font-weight: 600;
  color: #374151;
}

.submission-content {
  min-height: 140px;
  padding: 16px;
  border-radius: 14px;
  background: #f8fafc;
  border: 1px solid #e5eaf3;
  color: #334155;
  line-height: 1.8;
  white-space: pre-wrap;
}

.rich-content {
  min-height: 120px;
  padding: 16px;
  border-radius: 14px;
  background: #f8fafc;
  border: 1px solid #e5eaf3;
  color: #334155;
  line-height: 1.8;
}

.attachment-box {
  padding: 14px;
  border-radius: 14px;
  border: 1px solid #e4ebf5;
  background: #fff;
}

.attachment-box__tools {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  margin-bottom: 12px;
}

.attachment-name {
  font-size: 13px;
  color: #374151;
  word-break: break-all;
}

.attachment-preview {
  overflow: hidden;
  border-radius: 12px;
  border: 1px solid #e5eaf3;
  background: #f8fafc;
}

.attachment-image {
  display: block;
  width: 100%;
  max-height: 420px;
  object-fit: contain;
  background: #f8fafc;
}

.attachment-frame {
  width: 100%;
  height: 420px;
  border: 0;
  background: #fff;
}

.attachment-fallback {
  padding: 14px;
  border-radius: 12px;
  background: #f8fafc;
  color: #6b7280;
  line-height: 1.7;
}

.annotation-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  margin-bottom: 12px;
}

.switch-tip {
  margin-left: 10px;
  font-size: 12px;
  color: #7a8699;
  line-height: 1.6;
}

.annotation-list {
  display: grid;
  gap: 12px;
}

.annotation-item {
  display: grid;
  gap: 10px;
  padding: 14px;
  border-radius: 14px;
  background: #f8fafc;
  border: 1px solid #e5eaf3;
}

.annotation-item__top {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  font-size: 13px;
  font-weight: 600;
  color: #374151;
}

.review-actions {
  display: flex;
  justify-content: flex-end;
  gap: 12px;
  margin-top: 16px;
}

@media (max-width: 1200px) {
  .review-layout {
    grid-template-columns: 1fr;
  }

  .sticky-review-card {
    position: static;
  }
}
</style>
