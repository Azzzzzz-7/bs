<template>
  <div class="app-container student-homework-page">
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

    <el-table v-loading="loading" :data="dataList" row-key="id">
      <el-table-column type="index" label="序号" width="60" align="center" />
      <el-table-column label="课程名称" prop="course_name" min-width="180" :show-overflow-tooltip="true" />
      <el-table-column label="作业标题" prop="title" min-width="220" :show-overflow-tooltip="true" />
      <el-table-column label="客观题" width="120" align="center">
        <template #default="scope">
          <el-tag v-if="scope.row.objective_question_count" type="primary" effect="light">
            {{ scope.row.objective_question_count }} 题
          </el-tag>
          <span v-else>—</span>
        </template>
      </el-table-column>
      <el-table-column label="截止时间" prop="deadline" width="180" align="center" />
      <el-table-column label="状态" width="100" align="center">
        <template #default="scope">
          <el-tag v-if="scope.row.my_status === '0'" type="danger">未提交</el-tag>
          <el-tag v-else-if="scope.row.my_status === '2' || scope.row.my_status === '3'" type="warning">已提交</el-tag>
          <el-tag v-else type="success">已批改</el-tag>
        </template>
      </el-table-column>
      <el-table-column label="分数" width="90" align="center">
        <template #default="scope">
          <span
            v-if="scope.row.my_score"
            :style="{ fontWeight: 'bold', color: Number(scope.row.my_score) < 60 ? '#f56c6c' : '#67c23a' }"
          >
            {{ scope.row.my_score }}
          </span>
          <span v-else>—</span>
        </template>
      </el-table-column>
      <el-table-column label="提交时间" prop="my_submission_time" width="180" align="center">
        <template #default="scope">
          <span>{{ scope.row.my_submission_time || '—' }}</span>
        </template>
      </el-table-column>
      <el-table-column label="操作" width="140" align="center">
        <template #default="scope">
          <el-button v-if="scope.row.result_published" link type="primary" icon="View" @click="handleView(scope.row)">
            {{ scope.row.my_status === '1' ? '查看批改' : '查看示例' }}
          </el-button>
          <el-button v-else-if="scope.row.my_status === '0'" link type="primary" icon="Upload" @click="handleSubmit(scope.row)">提交</el-button>
          <el-button v-else-if="scope.row.my_status === '2' || scope.row.my_status === '3'" link type="primary" icon="Edit" @click="handleSubmit(scope.row)">修改</el-button>
          <el-button v-else link type="primary" icon="View" @click="handleView(scope.row)">查看批改</el-button>
        </template>
      </el-table-column>
    </el-table>

    <pagination v-show="total > 0" :total="total" v-model:page="queryParams.pageNum" v-model:limit="queryParams.pageSize" @pagination="getList" />

    <el-dialog :title="submitTitle" v-model="submitOpen" width="760px" append-to-body @close="handleSubmitDialogClose">
      <el-form :model="submitForm" :rules="submitRules" ref="submitFormRef" label-width="92px">
        <el-form-item label="作业标题">
          <el-tag type="info">{{ currentHw.title }}</el-tag>
        </el-form-item>
        <el-form-item label="作业要求">
          <div class="requirement-box" v-html="currentHw.content || '<p>老师暂未填写详细作业说明。</p>'"></div>
        </el-form-item>
        <el-form-item v-if="currentHw.file_url" label="作业附件">
          <el-link :href="currentHw.file_url" target="_blank" type="primary">打开老师附件</el-link>
        </el-form-item>
        <el-form-item v-if="currentObjectiveQuestions.length" label="客观题">
          <div class="objective-question-box">
            <div class="objective-question-box__header">
              <span>已发布 {{ currentObjectiveQuestions.length }} 道客观题，请直接在下方作答。</span>
            </div>
            <div v-for="item in currentObjectiveQuestions" :key="item.question_no" class="objective-question-item">
              <div class="objective-question-item__title">
                第{{ item.question_no }}题（{{ getQuestionTypeLabel(item.question_type) }}，{{ item.score }}分）
              </div>
              <div class="objective-question-item__stem">{{ item.stem || "老师未填写题干" }}</div>
              <div class="objective-answer-box">
                <el-radio-group
                  v-if="item.question_type === 'single_choice' && item.options?.length"
                  :model-value="getObjectiveAnswer(item.question_no)"
                  @update:model-value="(val) => setObjectiveAnswer(item.question_no, val)"
                >
                  <el-radio
                    v-for="(option, optionIndex) in item.options"
                    :key="optionIndex"
                    :label="String.fromCharCode(65 + optionIndex)"
                  >
                    {{ String.fromCharCode(65 + optionIndex) }}. {{ option }}
                  </el-radio>
                </el-radio-group>
                <el-input
                  v-else-if="item.question_type === 'fill_blank'"
                  :model-value="getObjectiveAnswer(item.question_no)"
                  @update:model-value="(val) => setObjectiveAnswer(item.question_no, val)"
                  placeholder="请输入本题答案"
                  clearable
                />
                <el-radio-group
                  v-else-if="item.question_type === 'judge'"
                  :model-value="getObjectiveAnswer(item.question_no)"
                  @update:model-value="(val) => setObjectiveAnswer(item.question_no, val)"
                >
                  <el-radio label="T">对</el-radio>
                  <el-radio label="F">错</el-radio>
                </el-radio-group>
              </div>
            </div>
          </div>
        </el-form-item>
        <el-form-item label="文字说明" prop="content">
          <el-input v-model="submitForm.content" type="textarea" :rows="7" placeholder="选填：可填写本次作业说明或补充内容" />
        </el-form-item>
        <el-form-item label="快捷模板">
          <div class="template-list">
            <el-button v-for="item in contentTemplates" :key="item.label" link type="primary" @click="useContentTemplate(item)">
              {{ item.label }}
            </el-button>
          </div>
        </el-form-item>
        <el-form-item v-if="submitForm.file_url" label="当前附件">
          <div class="attachment-actions">
            <el-link :href="submitForm.file_url" target="_blank" type="primary">查看当前附件</el-link>
            <el-button link type="danger" @click="clearSubmitAttachment">移除附件</el-button>
          </div>
        </el-form-item>
        <el-form-item label="本地附件">
          <el-upload
            ref="uploadRef"
            :auto-upload="false"
            :limit="1"
            :on-change="handleFileChange"
            :on-remove="handleFileRemove"
            :on-exceed="handleFileExceed"
          >
            <el-button type="primary" plain>选择文件</el-button>
            <template #tip>
              <div class="el-upload__tip">附件不是必填项；如果同时上传文件和填写链接，将优先使用上传文件。</div>
            </template>
          </el-upload>
        </el-form-item>
        <el-form-item label="附件链接" prop="file_url">
          <el-input v-model="submitForm.file_url" placeholder="不上传文件时，可直接填写附件 URL" clearable />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button type="primary" @click="doSubmit">提交</el-button>
        <el-button @click="submitOpen = false">取消</el-button>
      </template>
    </el-dialog>

    <el-dialog title="批改详情" v-model="viewOpen" width="860px" append-to-body>
      <div class="review-detail" v-if="currentHw.id">
        <el-descriptions :column="2" border>
          <el-descriptions-item label="作业标题">{{ currentHw.title }}</el-descriptions-item>
          <el-descriptions-item label="课程">{{ currentHw.course_name }}</el-descriptions-item>
          <el-descriptions-item label="提交时间">{{ currentHw.my_submission_time || '—' }}</el-descriptions-item>
          <el-descriptions-item label="批改时间">{{ currentHw.my_review_time || '—' }}</el-descriptions-item>
          <el-descriptions-item label="发布时间">{{ currentHw.result_publish_time || '—' }}</el-descriptions-item>
          <el-descriptions-item label="分数">
            <span class="score-text">{{ currentHw.my_score || '—' }}</span>
          </el-descriptions-item>
          <el-descriptions-item label="状态">
            <el-tag :type="currentHw.my_status === '1' ? 'success' : 'info'">
              {{ currentHw.my_status === '1' ? '已批改' : '已发布' }}
            </el-tag>
          </el-descriptions-item>
        </el-descriptions>

        <div class="detail-section" v-if="currentHw.my_objective_score || objectiveGradingDetails.length">
          <div class="detail-section__title">客观题自动批改</div>
          <div class="plain-box plain-box--compact">
            <div>客观题得分：{{ currentHw.my_objective_score || "—" }} / {{ currentHw.objective_total_score || 0 }}</div>
            <div v-if="currentHw.my_objective_grading?.accuracy != null">
              客观题正确率：{{ currentHw.my_objective_grading.accuracy }}%
            </div>
          </div>
          <div v-if="objectiveGradingDetails.length" class="objective-result-list">
            <div v-for="item in objectiveGradingDetails" :key="item.question_no" class="objective-result-item">
              <div class="objective-result-item__top">
                <span>第{{ item.question_no }}题（{{ getQuestionTypeLabel(item.question_type) }}）</span>
                <el-tag :type="item.is_correct ? 'success' : 'danger'" effect="light">
                  {{ item.is_correct ? "正确" : "错误" }}
                </el-tag>
              </div>
              <div class="objective-result-item__meta">你的答案：{{ formatAnswerForDisplay(item.question_type, item.student_answer) }}</div>
              <div class="objective-result-item__meta">标准答案：{{ formatAnswerForDisplay(item.question_type, item.standard_answer) }}</div>
              <div class="objective-result-item__meta">得分：{{ item.earned_score }} / {{ item.score }}</div>
            </div>
          </div>
        </div>

        <div class="detail-section">
          <div class="detail-section__title">我的提交内容</div>
          <div class="plain-box">{{ currentHw.my_content || '未填写文字内容。' }}</div>
        </div>

        <div class="detail-section">
          <div class="detail-section__title">我的附件</div>
          <div class="plain-box plain-box--compact">
            <el-link v-if="currentHw.my_file_url" :href="currentHw.my_file_url" target="_blank" type="primary">打开已提交附件</el-link>
            <span v-else>未上传附件</span>
          </div>
        </div>

        <div class="detail-section">
          <div class="detail-section__title">老师评语</div>
          <div
            class="requirement-box"
            v-html="currentHw.my_review_comment || (currentHw.my_status === '1' ? '<p>老师暂未填写详细评语。</p>' : '<p>当前暂无个人批改结果，可先参考下方优秀作业示例。</p>')"
          ></div>
        </div>

        <div class="detail-section">
          <div class="detail-section__title">老师分点批注</div>
          <div v-if="normalizedReviewAnnotations.length" class="annotation-list">
            <div v-for="(item, index) in normalizedReviewAnnotations" :key="index" class="annotation-item">
              <div class="annotation-item__title">{{ item.title || `批注 ${index + 1}` }}</div>
              <div class="annotation-item__content">{{ item.content || '老师未填写具体内容。' }}</div>
            </div>
          </div>
          <el-empty v-else description="老师暂未添加分点批注" :image-size="72" />
        </div>

        <div class="detail-section">
          <div class="detail-section__title">优秀作业示例</div>
          <div v-if="normalizedExcellentExamples.length" class="example-list">
            <div v-for="item in normalizedExcellentExamples" :key="item.id" class="example-item">
              <div class="example-item__header">
                <span class="example-item__title">{{ item.title }}</span>
                <el-tag v-if="item.score" type="success" effect="light">{{ item.score }} 分</el-tag>
              </div>
              <div class="plain-box">{{ item.content || '该优秀示例未填写文字内容。' }}</div>
              <div v-if="item.file_url" class="example-item__footer">
                <el-link :href="item.file_url" target="_blank" type="primary">打开示例附件</el-link>
              </div>
            </div>
          </div>
          <el-empty v-else description="老师暂未发布优秀作业示例" :image-size="72" />
        </div>
      </div>
    </el-dialog>
  </div>
</template>

<script setup name="TeachingStudentHomework">
import { listMyCourse, listStudentHomework, submitStudentHomework } from "@/api/teaching/student";

const { proxy } = getCurrentInstance();

const dataList = ref([]);
const loading = ref(false);
const showSearch = ref(true);
const total = ref(0);
const courseList = ref([]);
const submitOpen = ref(false);
const submitTitle = ref("");
const viewOpen = ref(false);
const currentHw = ref({});
const uploadRef = ref(null);
const submitFile = ref(null);
const contentTemplates = [
  { label: "简洁版", content: "已按要求完成本次作业，现提交文字内容，请老师查收。" },
  {
    label: "分点说明",
    content: "本次作业完成情况如下：\n1. 已完成题目要求的主要内容。\n2. 关键步骤和思路已整理在本次提交内容中。\n3. 如有需要，我可以根据老师意见继续修改完善。"
  },
  {
    label: "编程作业",
    content: "本次编程作业已完成，说明如下：\n1. 已根据题目要求完成功能实现。\n2. 已进行基本运行和结果检查。\n3. 目前提交的是文字说明版本，无附件。"
  },
  {
    label: "实验报告",
    content: "本次实验作业提交说明：\n1. 实验目的：已按课程要求完成。\n2. 实验过程：按照步骤独立完成操作与记录。\n3. 实验结论：已得到对应结果，并完成总结。"
  },
  {
    label: "反思总结",
    content: "本次作业已完成。通过本次练习，我进一步理解了课堂内容，也发现了自己还需要加强的部分，后续会继续优化和完善。"
  }
];

const submitForm = ref(createEmptySubmitForm());
const submitRules = reactive({});

const data = reactive({
  queryParams: { pageNum: 1, pageSize: 10, taskId: undefined }
});
const { queryParams } = toRefs(data);

const questionTypeAliasMap = {
  single_choice: "single_choice",
  choice: "single_choice",
  single: "single_choice",
  select: "single_choice",
  fill_blank: "fill_blank",
  fill: "fill_blank",
  blank: "fill_blank",
  judge: "judge",
  true_false: "judge",
  tf: "judge",
  "1": "single_choice",
  "2": "fill_blank",
  "3": "judge"
};

function normalizeQuestionType(value) {
  const token = String(value || "").trim().toLowerCase().replace(/-/g, "_").replace(/\s+/g, "_");
  return questionTypeAliasMap[token] || "single_choice";
}

function parseObjectiveQuestions(raw) {
  if (Array.isArray(raw)) {
    return raw;
  }
  if (!raw || typeof raw !== "string") {
    return [];
  }
  try {
    const parsed = JSON.parse(raw);
    return Array.isArray(parsed) ? parsed : [];
  } catch (error) {
    return [];
  }
}

function normalizeHomeworkRow(row) {
  if (!row || typeof row !== "object") {
    return row;
  }
  return {
    ...row,
    objective_questions: parseObjectiveQuestions(row.objective_questions)
  };
}

function parseObjectiveAnswers(raw) {
  if (raw && typeof raw === "object" && !Array.isArray(raw)) {
    return raw;
  }
  if (!raw || typeof raw !== "string") {
    return {};
  }
  try {
    const parsed = JSON.parse(raw);
    return parsed && typeof parsed === "object" && !Array.isArray(parsed) ? parsed : {};
  } catch (error) {
    return {};
  }
}

const normalizedReviewAnnotations = computed(() => {
  const list = currentHw.value?.my_review_annotations;
  if (!Array.isArray(list)) {
    return [];
  }
  return list.map((item) => ({
    title: item?.title || item?.label || "",
    content: item?.content || item?.comment || ""
  }));
});

const normalizedExcellentExamples = computed(() => {
  const list = currentHw.value?.excellent_examples;
  if (!Array.isArray(list)) {
    return [];
  }
  return list.map((item, index) => ({
    id: item?.id || `example-${index}`,
    title: item?.title || `优秀示例 ${index + 1}`,
    content: item?.content || "",
    file_url: item?.file_url || "",
    score: item?.score || ""
  }));
});

const currentObjectiveQuestions = computed(() => {
  const list = parseObjectiveQuestions(currentHw.value?.objective_questions);
  return list.map((item, index) => ({
    question_no: item?.question_no || index + 1,
    question_type: normalizeQuestionType(item?.question_type || item?.type),
    stem: item?.stem || "",
    options: Array.isArray(item?.options) ? item.options : [],
    score: item?.score ?? 0
  }));
});

const objectiveGradingDetails = computed(() => {
  const details = currentHw.value?.my_objective_grading?.details;
  return Array.isArray(details) ? details : [];
});

function createEmptySubmitForm() {
  return { homeworkId: undefined, content: "", file_url: "", objective_answers: {} };
}

function normalizeJudgeAnswer(value) {
  const token = String(value || "").trim().toUpperCase();
  if (["T", "TRUE", "1", "是", "对", "正确", "√"].includes(token)) {
    return "T";
  }
  if (["F", "FALSE", "0", "否", "错", "错误", "×"].includes(token)) {
    return "F";
  }
  return "";
}

function normalizeChoiceAnswer(value) {
  const token = String(value || "").toUpperCase();
  const match = token.match(/[A-Z]/);
  return match ? match[0] : "";
}

function normalizeObjectiveAnswerValue(questionType, value) {
  if (value == null) {
    return "";
  }
  if (questionType === "single_choice") {
    return normalizeChoiceAnswer(value);
  }
  if (questionType === "judge") {
    return normalizeJudgeAnswer(value);
  }
  return String(value).trim();
}

function extractObjectiveAnswersFromText(content) {
  const text = String(content || "");
  if (!text.trim()) {
    return {};
  }
  const answers = {};
  const lines = text.split(/\r?\n/).map((line) => line.trim()).filter(Boolean);
  const linePattern = /^(?:第\s*)?(\d{1,3})\s*(?:题)?\s*[.。:：、-]?\s*(.+)$/i;
  lines.forEach((line) => {
    const matched = line.match(linePattern);
    if (!matched) {
      return;
    }
    const questionNo = String(Number(matched[1]));
    const answer = String(matched[2] || "").trim();
    if (answer) {
      answers[questionNo] = answer;
    }
  });
  return answers;
}

function buildInitialObjectiveAnswerMap(row) {
  const questionList = parseObjectiveQuestions(row?.objective_questions);
  const fromSubmission = parseObjectiveAnswers(row?.my_objective_answers);
  const fromText = extractObjectiveAnswersFromText(row?.my_content || "");
  const merged = { ...fromText, ...fromSubmission };
  const normalized = {};
  questionList.forEach((item, index) => {
    const questionNo = String(item?.question_no || index + 1);
    const questionType = normalizeQuestionType(item?.question_type || item?.type);
    const answer = normalizeObjectiveAnswerValue(questionType, merged[questionNo]);
    if (answer) {
      normalized[questionNo] = answer;
    }
  });
  return normalized;
}

function getObjectiveAnswer(questionNo) {
  const answerMap = submitForm.value.objective_answers || {};
  return answerMap[String(questionNo)] || "";
}

function setObjectiveAnswer(questionNo, value) {
  const key = String(questionNo);
  const question = currentObjectiveQuestions.value.find((item) => String(item.question_no) === key);
  const questionType = question?.question_type || "single_choice";
  const answer = normalizeObjectiveAnswerValue(questionType, value);
  if (!submitForm.value.objective_answers || typeof submitForm.value.objective_answers !== "object") {
    submitForm.value.objective_answers = {};
  }
  if (!answer) {
    delete submitForm.value.objective_answers[key];
    return;
  }
  submitForm.value.objective_answers[key] = answer;
}

function buildObjectiveAnswersPayload() {
  const payload = {};
  const missingQuestions = [];
  currentObjectiveQuestions.value.forEach((item) => {
    const key = String(item.question_no);
    const answer = normalizeObjectiveAnswerValue(item.question_type, getObjectiveAnswer(key));
    if (!answer) {
      missingQuestions.push(key);
      return;
    }
    payload[key] = answer;
  });
  return { payload, missingQuestions };
}

function getCourseList() {
  listMyCourse({ pageNum: 1, pageSize: 999 }).then((res) => {
    courseList.value = res.data.data || [];
  });
}

function getList() {
  loading.value = true;
  listStudentHomework(queryParams.value)
    .then((res) => {
      dataList.value = (res.data.data || []).map((row) => normalizeHomeworkRow(row));
      total.value = res.data.total || 0;
    })
    .finally(() => {
      loading.value = false;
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
  currentHw.value = normalizeHomeworkRow(row);
  submitFile.value = null;
  if (uploadRef.value) {
    uploadRef.value.clearFiles();
  }
  submitForm.value = {
    homeworkId: row.id,
    content: row.my_content || "",
    file_url: row.my_file_url || "",
    objective_answers: buildInitialObjectiveAnswerMap(row)
  };
  submitTitle.value = row.my_status === "0" ? "提交作业" : "修改作业";
  submitOpen.value = true;

  nextTick(() => {
    const formRef = proxy.$refs.submitFormRef;
    if (formRef) {
      formRef.clearValidate();
    }
  });
}

function handleView(row) {
  currentHw.value = normalizeHomeworkRow(row);
  viewOpen.value = true;
}

function handleFileChange(file) {
  submitFile.value = file.raw;
}

function handleFileRemove() {
  submitFile.value = null;
}

function handleFileExceed() {
  proxy.$modal.msgWarning("一次只能上传 1 个附件");
}

function clearSubmitAttachment() {
  submitForm.value.file_url = "";
  submitFile.value = null;
  if (uploadRef.value) {
    uploadRef.value.clearFiles();
  }
}

function useContentTemplate(template) {
  const applyTemplate = () => {
    submitForm.value.content = template.content;
  };

  if (!submitForm.value.content || !submitForm.value.content.trim()) {
    applyTemplate();
    return;
  }

  proxy.$modal
    .confirm("套用模板会覆盖当前填写内容，是否继续？")
    .then(() => {
      applyTemplate();
    })
    .catch(() => {});
}

function getQuestionTypeLabel(type) {
  const normalizedType = normalizeQuestionType(type);
  if (normalizedType === "single_choice") {
    return "选择题";
  }
  if (normalizedType === "fill_blank") {
    return "填空题";
  }
  if (normalizedType === "judge") {
    return "判断题";
  }
  return "客观题";
}

function formatAnswerForDisplay(type, value) {
  if (value == null || value === "") {
    return "未识别";
  }
  if (type !== "judge") {
    return value;
  }
  const token = String(value).toUpperCase();
  if (token === "T") {
    return "对";
  }
  if (token === "F") {
    return "错";
  }
  return value;
}

function handleSubmitDialogClose() {
  submitFile.value = null;
  if (uploadRef.value) {
    uploadRef.value.clearFiles();
  }
  const formRef = proxy.$refs.submitFormRef;
  if (formRef) {
    formRef.clearValidate();
  }
}

function doSubmit() {
  proxy.$refs.submitFormRef.validate((valid) => {
    if (!valid) {
      return;
    }

    const { payload: objectiveAnswers, missingQuestions } = buildObjectiveAnswersPayload();
    if (currentObjectiveQuestions.value.length && missingQuestions.length) {
      proxy.$modal.msgWarning(`请先完成客观题作答，未作答题号：${missingQuestions.join("、")}`);
      return;
    }
    const hasTextContent = Boolean(String(submitForm.value.content || "").trim());
    const hasAttachment = Boolean(submitFile.value || String(submitForm.value.file_url || "").trim());
    if (!currentObjectiveQuestions.value.length && !hasTextContent && !hasAttachment) {
      proxy.$modal.msgWarning("请填写文字说明或上传附件后再提交");
      return;
    }

    const formData = new FormData();
    formData.append("homeworkId", submitForm.value.homeworkId);
    formData.append("content", submitForm.value.content);
    formData.append("file_url", submitForm.value.file_url || "");
    formData.append("objective_answers", JSON.stringify(objectiveAnswers));
    if (submitFile.value) {
      formData.append("file", submitFile.value);
    }

    submitStudentHomework(formData).then(() => {
      proxy.$modal.msgSuccess("提交成功");
      submitOpen.value = false;
      getList();
    });
  });
}

getCourseList();
getList();
</script>

<style scoped>
.student-homework-page {
  min-height: calc(100vh - 84px);
}

.requirement-box,
.plain-box {
  padding: 16px;
  border-radius: 14px;
  background: #f8fafc;
  border: 1px solid #e5eaf3;
  color: #334155;
  line-height: 1.8;
}

.plain-box {
  white-space: pre-wrap;
}

.plain-box--compact {
  padding: 14px 16px;
}

.template-list,
.attachment-actions {
  display: flex;
  flex-wrap: wrap;
  gap: 8px 12px;
}

.objective-question-box {
  width: 100%;
  display: grid;
  gap: 10px;
  padding: 12px;
  border-radius: 12px;
  border: 1px solid #dce6f5;
  background: #f8fbff;
}

.objective-question-box__header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  font-size: 12px;
  color: #475569;
}

.objective-question-item {
  padding: 10px;
  border-radius: 10px;
  border: 1px solid #e4ebf5;
  background: #fff;
}

.objective-question-item__title {
  margin-bottom: 6px;
  font-size: 13px;
  font-weight: 600;
  color: #1f2a37;
}

.objective-question-item__stem {
  font-size: 13px;
  color: #334155;
  line-height: 1.7;
}

.objective-answer-box {
  margin-top: 6px;
}

.objective-answer-box :deep(.el-radio-group) {
  display: grid;
  gap: 4px;
  align-items: flex-start;
}

.objective-answer-box :deep(.el-radio) {
  margin-right: 0;
  min-height: 28px;
  line-height: 1.6;
}

.objective-result-list {
  display: grid;
  gap: 10px;
}

.objective-result-item {
  padding: 12px;
  border-radius: 12px;
  border: 1px solid #e4ebf5;
  background: #fff;
}

.objective-result-item__top {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  margin-bottom: 6px;
  font-size: 13px;
  font-weight: 600;
  color: #1f2a37;
}

.objective-result-item__meta {
  font-size: 12px;
  color: #475569;
  line-height: 1.7;
}

.review-detail {
  display: grid;
  gap: 18px;
}

.detail-section {
  display: grid;
  gap: 10px;
}

.detail-section__title {
  font-size: 14px;
  font-weight: 600;
  color: #1f2a37;
}

.score-text {
  font-size: 20px;
  font-weight: 700;
  color: #67c23a;
}

.annotation-list {
  display: grid;
  gap: 12px;
}

.annotation-item {
  padding: 14px 16px;
  border-radius: 14px;
  background: linear-gradient(180deg, #f7fbff 0%, #eef6ff 100%);
  border: 1px solid #dbe7f7;
}

.annotation-item__title {
  margin-bottom: 8px;
  font-size: 14px;
  font-weight: 600;
  color: #1f2a37;
}

.annotation-item__content {
  color: #475569;
  line-height: 1.8;
  white-space: pre-wrap;
}

.example-list {
  display: grid;
  gap: 12px;
}

.example-item {
  display: grid;
  gap: 10px;
  padding: 14px 16px;
  border-radius: 14px;
  background: linear-gradient(180deg, #fffef5 0%, #fff8df 100%);
  border: 1px solid #f1e1a6;
}

.example-item__header,
.example-item__footer {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
}

.example-item__title {
  font-size: 14px;
  font-weight: 600;
  color: #1f2a37;
}
</style>
