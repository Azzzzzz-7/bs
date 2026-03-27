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
            <el-table-column label="客观题" width="160" align="center">
              <template #default="scope">
                <el-tag v-if="scope.row.objective_question_count" type="primary" effect="light">
                  {{ scope.row.objective_question_count }} 题 / {{ scope.row.objective_total_score }} 分
                </el-tag>
                <span v-else class="text-muted">无</span>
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
        <el-divider content-position="left">客观题配置（可选）</el-divider>
        <div class="objective-config">
          <div class="objective-config__header">
            <span>支持选择题、填空题、判断题。学生端会同步展示题干和题型。</span>
            <div class="objective-config__actions">
              <el-button plain size="small" @click="addObjectiveQuestion('single_choice')">新增选择题</el-button>
              <el-button plain size="small" @click="addObjectiveQuestion('fill_blank')">新增填空题</el-button>
              <el-button plain size="small" @click="addObjectiveQuestion('judge')">新增判断题</el-button>
            </div>
          </div>

          <div v-if="hwForm.objective_questions?.length" class="objective-question-list">
            <div
              v-for="(question, questionIndex) in hwForm.objective_questions"
              :key="questionIndex"
              class="objective-question-item"
            >
              <div class="objective-question-item__top">
                <span>第 {{ questionIndex + 1 }} 题</span>
                <el-button link type="danger" icon="Delete" @click="removeObjectiveQuestion(questionIndex)">删除</el-button>
              </div>
              <el-row :gutter="12">
                <el-col :span="10">
                  <el-select v-model="question.question_type" style="width: 100%" @change="onQuestionTypeChange(question)">
                    <el-option
                      v-for="typeOption in objectiveQuestionTypeOptions"
                      :key="typeOption.value"
                      :label="typeOption.label"
                      :value="typeOption.value"
                    />
                  </el-select>
                </el-col>
                <el-col :span="14">
                  <el-input-number v-model="question.score" :min="0.5" :step="0.5" :precision="2" style="width: 100%" />
                </el-col>
              </el-row>

              <el-input
                v-model="question.stem"
                type="textarea"
                :rows="2"
                maxlength="300"
                show-word-limit
                placeholder="请输入题干"
              />

              <div v-if="question.question_type === 'single_choice'" class="choice-option-list">
                <div v-for="(option, optionIndex) in question.options" :key="optionIndex" class="choice-option-item">
                  <el-input v-model="question.options[optionIndex]" :placeholder="`${questionOptionLabel(optionIndex)} 选项内容`" />
                  <el-button
                    v-if="question.options.length > 2"
                    link
                    type="danger"
                    icon="Delete"
                    @click="removeQuestionOption(question, optionIndex)"
                  >
                    删除
                  </el-button>
                </div>
                <el-button size="small" plain @click="addQuestionOption(question)">新增选项</el-button>
                <el-select v-model="question.answer" placeholder="请选择正确答案" style="width: 100%; margin-top: 8px">
                  <el-option
                    v-for="(_, optionIndex) in question.options"
                    :key="optionIndex"
                    :label="questionOptionLabel(optionIndex)"
                    :value="questionOptionLabel(optionIndex)"
                  />
                </el-select>
              </div>

              <el-input
                v-else-if="question.question_type === 'fill_blank'"
                v-model="question.answer"
                placeholder="标准答案（多个答案使用 | 分隔）"
              />

              <el-radio-group v-else v-model="question.answer">
                <el-radio-button label="T">对</el-radio-button>
                <el-radio-button label="F">错</el-radio-button>
              </el-radio-group>
            </div>
          </div>
          <el-empty v-else description="未配置客观题，保持为空则仅支持主观题批改" :image-size="72" />
        </div>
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

          <el-scrollbar v-else height="460px">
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

          <div v-if="hasObjectiveQuestions" class="objective-stats">
            <div class="objective-stats__header">
              <span>客观题错因统计</span>
              <el-button link type="primary" icon="Refresh" @click="fetchObjectiveStats">更新</el-button>
            </div>
            <el-skeleton v-if="objectiveStatsLoading" :rows="3" animated />
            <template v-else>
              <el-empty v-if="!objectiveStats.length" description="暂未形成统计数据" :image-size="56" />
              <div v-else class="objective-stats__list">
                <div v-for="item in objectiveStats" :key="item.question_no" class="objective-stats__item">
                  <span>第{{ item.question_no }}题</span>
                  <el-tag :type="item.accuracy_rate != null && item.accuracy_rate < 60 ? 'danger' : 'success'" effect="light">
                    {{ item.accuracy_rate != null ? `${item.accuracy_rate}%` : "暂无数据" }}
                  </el-tag>
                </div>
              </div>
              <div v-if="objectiveWarnings.length" class="objective-warning-list">
                <el-alert
                  v-for="warning in objectiveWarnings"
                  :key="warning"
                  :title="warning"
                  type="warning"
                  :closable="false"
                  show-icon
                />
              </div>
            </template>
          </div>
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

                  <div v-if="hasObjectiveQuestions" class="ocr-panel">
                    <div class="annotation-header">
                      <div>
                        <div class="section-title">OCR 客观题批改</div>
                        <div class="section-subtitle">可上传答题卡图片，也可直接使用学生已提交内容。</div>
                      </div>
                      <el-button type="primary" :loading="ocrLoading" @click="runOcrGrading">智能批改</el-button>
                    </div>
                    <el-upload
                      ref="ocrUploadRef"
                      :auto-upload="false"
                      :limit="1"
                      :on-change="handleOcrFileChange"
                      :on-remove="handleOcrFileRemove"
                    >
                      <el-button plain>选择答题图片（可选）</el-button>
                      <template #tip>
                        <div class="el-upload__tip">不上传图片时，系统会优先识别学生附件，其次解析学生文本提交。</div>
                      </template>
                    </el-upload>
                    <el-descriptions :column="2" border class="compact-descriptions ocr-summary">
                      <el-descriptions-item label="客观题得分">
                        {{ currentSubmission.objective_score ?? "—" }} / {{ currentHomework?.objective_total_score || 0 }}
                      </el-descriptions-item>
                      <el-descriptions-item label="客观题正确率">
                        {{ currentSubmission.objective_grading?.accuracy != null ? `${currentSubmission.objective_grading.accuracy}%` : "—" }}
                      </el-descriptions-item>
                    </el-descriptions>
                  </div>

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

                  <div v-if="hasObjectiveQuestions" class="objective-detail">
                    <div class="annotation-header">
                      <div>
                        <div class="section-title">客观题逐题结果</div>
                        <div class="section-subtitle">OCR 批改后会展示每道题的对错和得分。</div>
                      </div>
                    </div>
                    <el-empty v-if="!currentObjectiveDetails.length" description="尚未执行客观题OCR批改" :image-size="72" />
                    <div v-else class="objective-detail__list">
                      <div v-for="item in currentObjectiveDetails" :key="item.question_no" class="objective-detail__item">
                        <div class="objective-detail__title">
                          <span>第{{ item.question_no }}题（{{ getQuestionTypeLabel(item.question_type) }}）</span>
                          <el-tag :type="item.is_correct ? 'success' : 'danger'" effect="light">
                            {{ item.is_correct ? "正确" : "错误" }}
                          </el-tag>
                        </div>
                        <div class="objective-detail__meta">
                          标准答案：{{ item.question_type === "judge" ? getJudgeLabel(item.standard_answer) : item.standard_answer || "—" }}
                        </div>
                        <div class="objective-detail__meta">
                          学生答案：{{ item.question_type === "judge" ? getJudgeLabel(item.student_answer) : item.student_answer || "未识别" }}
                        </div>
                        <div class="objective-detail__meta">得分：{{ item.earned_score }} / {{ item.score }}</div>
                      </div>
                    </div>
                  </div>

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
  getHomeworkObjectiveStats,
  getSubmissionList,
  gradeHomework,
  listHomework,
  listMyTask,
  ocrGradeHomework,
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
const ocrLoading = ref(false);
const ocrUploadRef = ref(null);
const ocrImageFile = ref(null);
const objectiveStatsLoading = ref(false);
const objectiveStats = ref([]);
const objectiveWarnings = ref([]);

const objectiveQuestionTypeOptions = [
  { label: "选择题", value: "single_choice" },
  { label: "填空题", value: "fill_blank" },
  { label: "判断题", value: "judge" }
];

const questionTypeLabelMap = {
  single_choice: "选择题",
  fill_blank: "填空题",
  judge: "判断题"
};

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

const currentSubmission = computed(() => {
  return subList.value.find((item) => item.id === selectedSubmissionId.value) || null;
});

const hasObjectiveQuestions = computed(() => {
  return parseObjectiveQuestions(currentHomework.value?.objective_questions).length > 0;
});

const currentObjectiveDetails = computed(() => {
  const details = currentSubmission.value?.objective_grading?.details;
  return Array.isArray(details) ? details : [];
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

function normalizeQuestionType(value) {
  const token = String(value || "").trim().toLowerCase().replace(/-/g, "_").replace(/\s+/g, "_");
  return questionTypeAliasMap[token] || "single_choice";
}

function createEmptyObjectiveQuestion(type = "single_choice") {
  const normalizedType = normalizeQuestionType(type);
  return {
    question_type: normalizedType,
    stem: "",
    options: normalizedType === "single_choice" ? ["", ""] : [],
    answer: normalizedType === "judge" ? "T" : "",
    score: 1
  };
}

function normalizeObjectiveQuestions(list) {
  return parseObjectiveQuestions(list).map((item) => {
    const questionType = normalizeQuestionType(item?.question_type || item?.type);
    const options = questionType === "single_choice"
      ? (Array.isArray(item?.options) ? item.options.map((option) => String(option || "")) : ["", ""])
      : [];
    const safeOptions = options.length >= 2 ? options : ["", ""];
    return {
      question_type: questionType,
      stem: item?.stem || "",
      options: safeOptions,
      answer: item?.answer || (questionType === "judge" ? "T" : ""),
      score: Number(item?.score || 1)
    };
  });
}

function addObjectiveQuestion(type = "single_choice") {
  hwForm.value.objective_questions.push(createEmptyObjectiveQuestion(type));
}

function removeObjectiveQuestion(index) {
  hwForm.value.objective_questions.splice(index, 1);
}

function onQuestionTypeChange(question) {
  question.question_type = normalizeQuestionType(question.question_type);
  if (question.question_type === "single_choice") {
    question.options = Array.isArray(question.options) && question.options.length >= 2 ? question.options : ["", ""];
    question.answer = "";
    return;
  }
  question.options = [];
  question.answer = question.question_type === "judge" ? "T" : "";
}

function addQuestionOption(question) {
  if (!Array.isArray(question.options)) {
    question.options = ["", ""];
  }
  question.options.push("");
}

function removeQuestionOption(question, index) {
  if (!Array.isArray(question.options)) {
    question.options = ["", ""];
    return;
  }
  question.options.splice(index, 1);
  if (question.options.length < 2) {
    question.options.push("");
  }
}

function questionOptionLabel(index) {
  return String.fromCharCode(65 + index);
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

function buildObjectiveQuestionsPayload() {
  const questions = Array.isArray(hwForm.value.objective_questions) ? hwForm.value.objective_questions : [];
  const payload = [];

  questions.forEach((item, index) => {
    const questionNo = index + 1;
    const questionType = normalizeQuestionType(item?.question_type);
    const stem = String(item?.stem || "").trim();
    if (!stem) {
      throw new Error(`第${questionNo}题题干不能为空`);
    }

    const score = Number(item?.score);
    if (!Number.isFinite(score) || score <= 0) {
      throw new Error(`第${questionNo}题分值必须大于 0`);
    }

    let answer = "";
    let options = [];
    if (questionType === "single_choice") {
      options = (Array.isArray(item?.options) ? item.options : [])
        .map((option) => String(option || "").trim())
        .filter(Boolean);
      if (options.length < 2) {
        throw new Error(`第${questionNo}题至少需要 2 个选项`);
      }
      answer = normalizeChoiceAnswer(item?.answer);
      const validAnswers = options.map((_, idx) => questionOptionLabel(idx));
      if (!answer || !validAnswers.includes(answer)) {
        throw new Error(`第${questionNo}题答案必须是 ${validAnswers.join(" / ")}`);
      }
    } else if (questionType === "judge") {
      answer = normalizeJudgeAnswer(item?.answer);
      if (!answer) {
        throw new Error(`第${questionNo}题判断题答案必须为“对”或“错”`);
      }
    } else {
      answer = String(item?.answer || "").trim();
      if (!answer) {
        throw new Error(`第${questionNo}题填空题答案不能为空`);
      }
    }

    payload.push({
      question_no: questionNo,
      question_type: questionType,
      stem,
      options,
      answer,
      score: Number(score.toFixed(2))
    });
  });

  return payload;
}

function resetHwForm() {
  hwForm.value = {
    id: undefined,
    task: currentTask.value?.id,
    title: "",
    content: "",
    deadline: undefined,
    file_url: "",
    objective_questions: []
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
      hwList.value = (res.data.data || []).map((row) => normalizeHomeworkRow(row));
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
  hwForm.value = {
    ...normalizeHomeworkRow(row),
    objective_questions: normalizeObjectiveQuestions(row.objective_questions)
  };
  hwTitle.value = "修改作业";
  hwOpen.value = true;
}

function submitHwForm() {
  proxy.$refs.hwFormRef.validate((valid) => {
    if (!valid) {
      return;
    }
    let objectiveQuestions = [];
    try {
      objectiveQuestions = buildObjectiveQuestionsPayload();
    } catch (error) {
      proxy.$modal.msgWarning(error.message || "客观题配置不完整");
      return;
    }

    const payload = {
      ...hwForm.value,
      objective_questions: objectiveQuestions
    };
    const request = payload.id ? updateHomework(payload) : addHomework(payload);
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
  currentHomework.value = normalizeHomeworkRow(row);
  gradeOpen.value = true;
  clearOcrUpload();
  refreshSubmissionList();
  fetchObjectiveStats();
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

function fetchObjectiveStats() {
  if (!currentHomework.value?.id || !hasObjectiveQuestions.value) {
    objectiveStats.value = [];
    objectiveWarnings.value = [];
    return;
  }

  objectiveStatsLoading.value = true;
  getHomeworkObjectiveStats(currentHomework.value.id)
    .then((res) => {
      objectiveStats.value = res.data.question_stats || [];
      objectiveWarnings.value = res.data.warnings || [];
    })
    .finally(() => {
      objectiveStatsLoading.value = false;
    });
}

function handleOcrFileChange(file) {
  ocrImageFile.value = file?.raw || null;
}

function handleOcrFileRemove() {
  ocrImageFile.value = null;
}

function clearOcrUpload() {
  ocrImageFile.value = null;
  if (ocrUploadRef.value) {
    ocrUploadRef.value.clearFiles();
  }
}

function runOcrGrading() {
  if (!currentSubmission.value) {
    proxy.$modal.msgWarning("请先选择一份学生提交记录");
    return;
  }
  if (!hasObjectiveQuestions.value) {
    proxy.$modal.msgWarning("当前作业未配置客观题");
    return;
  }

  const formData = new FormData();
  formData.append("submissionId", currentSubmission.value.id);
  if (ocrImageFile.value) {
    formData.append("image", ocrImageFile.value);
  }

  ocrLoading.value = true;
  ocrGradeHomework(formData)
    .then((res) => {
      const grading = res.data?.grading || {};
      const earnedScore = grading.earned_score != null ? Number(grading.earned_score) : null;
      if (earnedScore != null && !Number.isNaN(earnedScore)) {
        reviewForm.score = earnedScore;
      }
      if (currentSubmission.value) {
        currentSubmission.value.objective_grading = grading;
        currentSubmission.value.objective_score = earnedScore;
        currentSubmission.value.score = earnedScore;
        currentSubmission.value.status = "1";
      }

      const accuracy = grading.accuracy != null ? `${grading.accuracy}%` : "—";
      proxy.$modal.msgSuccess(`OCR批改完成，客观题正确率 ${accuracy}`);
      clearOcrUpload();
      refreshSubmissionList();
      fetchObjectiveStats();
    })
    .finally(() => {
      ocrLoading.value = false;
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

function getQuestionTypeLabel(type) {
  return questionTypeLabelMap[type] || "客观题";
}

function getJudgeLabel(value) {
  if (String(value || "").toUpperCase() === "T") {
    return "对";
  }
  if (String(value || "").toUpperCase() === "F") {
    return "错";
  }
  return value || "—";
}

watch(gradeOpen, (open) => {
  if (open) {
    return;
  }
  clearOcrUpload();
  objectiveStats.value = [];
  objectiveWarnings.value = [];
});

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

.text-muted {
  font-size: 12px;
  color: #98a2b3;
}

.objective-config {
  display: grid;
  gap: 12px;
}

.objective-config__header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  flex-wrap: wrap;
  font-size: 12px;
  color: #6b7280;
}

.objective-config__actions {
  display: flex;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
}

.objective-question-list {
  display: grid;
  gap: 12px;
}

.objective-question-item {
  display: grid;
  gap: 10px;
  padding: 14px;
  border-radius: 14px;
  border: 1px solid #dce6f5;
  background: #f8fbff;
}

.objective-question-item__top {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  font-size: 13px;
  font-weight: 600;
  color: #334155;
}

.choice-option-list {
  display: grid;
  gap: 8px;
}

.choice-option-item {
  display: flex;
  align-items: center;
  gap: 8px;
}

.objective-stats {
  margin-top: 12px;
  padding: 12px;
  border-radius: 12px;
  background: #fff;
  border: 1px solid #d6e2f3;
}

.objective-stats__header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  margin-bottom: 10px;
  font-size: 13px;
  font-weight: 600;
  color: #334155;
}

.objective-stats__list {
  display: grid;
  gap: 8px;
}

.objective-stats__item {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
  font-size: 12px;
  color: #4b5563;
}

.objective-warning-list {
  margin-top: 10px;
  display: grid;
  gap: 8px;
}

.ocr-panel {
  margin-bottom: 14px;
  padding: 14px;
  border-radius: 14px;
  border: 1px solid #dce6f5;
  background: #f8fbff;
}

.ocr-summary {
  margin-top: 12px;
  margin-bottom: 0;
}

.objective-detail {
  margin-top: 14px;
}

.objective-detail__list {
  display: grid;
  gap: 10px;
}

.objective-detail__item {
  padding: 12px;
  border-radius: 12px;
  border: 1px solid #e5eaf3;
  background: #fff;
}

.objective-detail__title {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
  margin-bottom: 8px;
  font-size: 13px;
  font-weight: 600;
  color: #1f2937;
}

.objective-detail__meta {
  font-size: 12px;
  line-height: 1.7;
  color: #4b5563;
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
