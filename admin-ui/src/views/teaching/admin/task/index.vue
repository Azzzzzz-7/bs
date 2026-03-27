<template>
  <div class="app-container">
    <el-form :model="queryParams" ref="queryRef" :inline="true" v-show="showSearch" label-width="80px">
      <el-form-item label="学期" prop="semester">
        <div class="semester-select-group">
          <el-select
            v-model="queryYear"
            style="width: 180px"
            placeholder="请选择年份"
            @change="syncQuerySemester"
          >
            <el-option
              v-for="item in yearOptions"
              :key="item.value"
              :label="item.label"
              :value="item.value"
            />
          </el-select>
          <el-select
            v-model="queryTerm"
            style="width: 120px"
            placeholder="请选择学期"
            @change="syncQuerySemester"
          >
            <el-option
              v-for="item in termOptions"
              :key="item.value"
              :label="item.label"
              :value="item.value"
            />
          </el-select>
        </div>
      </el-form-item>
      <el-form-item label="课程名称" prop="courseName">
        <el-input
          v-model="queryParams.courseName"
          placeholder="请输入课程名称"
          clearable
          style="width: 200px"
          @keyup.enter="handleQuery"
        />
      </el-form-item>
      <el-form-item>
        <el-button type="primary" icon="Search" @click="handleQuery">搜索</el-button>
        <el-button icon="Refresh" @click="resetQuery">重置</el-button>
      </el-form-item>
    </el-form>

    <el-row :gutter="10" class="mb8">
      <el-col :span="1.5">
        <el-button type="primary" plain icon="Plus" @click="handleAdd" v-hasPermi="['teaching:admin:task:add']">新增</el-button>
      </el-col>
      <el-col :span="1.5">
        <el-button type="danger" plain icon="Delete" :disabled="multiple" @click="handleDelete" v-hasPermi="['teaching:admin:task:remove']">删除</el-button>
      </el-col>
      <el-col :span="2.2">
        <el-button type="success" plain icon="Connection" @click="openAutoAssignDialog" v-hasPermi="['teaching:admin:task:add']">自动匹配分配</el-button>
      </el-col>
      <el-col :span="2">
        <el-button type="warning" plain icon="DataAnalysis" @click="loadProgress(true)" v-hasPermi="['teaching:admin:task:list']">分配进度</el-button>
      </el-col>
      <el-col :span="2.2">
        <el-button type="info" plain icon="MagicStick" @click="openScheduleDialog" v-hasPermi="['teaching:admin:task:edit']">智能排课建议</el-button>
      </el-col>
      <right-toolbar v-model:showSearch="showSearch" @queryTable="getList"></right-toolbar>
    </el-row>

    <el-card v-if="progress.semester" class="mb8 progress-card" shadow="never">
      <template #header>
        <div class="progress-header">
          <span>学期分配进度（{{ progress.semester }}）</span>
          <el-button link type="primary" @click="loadProgress(false)">刷新</el-button>
        </div>
      </template>
      <el-row :gutter="16">
        <el-col :span="6">
          <div class="kpi-item">
            <div class="kpi-label">课程总数</div>
            <div class="kpi-value">{{ progress.total_courses || 0 }}</div>
          </div>
        </el-col>
        <el-col :span="6">
          <div class="kpi-item">
            <div class="kpi-label">已分配课程</div>
            <div class="kpi-value">{{ progress.assigned_course_count || 0 }}</div>
          </div>
        </el-col>
        <el-col :span="6">
          <div class="kpi-item">
            <div class="kpi-label">未分配课程</div>
            <div class="kpi-value">{{ progress.unassigned_course_count || 0 }}</div>
          </div>
        </el-col>
        <el-col :span="6">
          <div class="kpi-item">
            <div class="kpi-label">教师待确认任务</div>
            <div class="kpi-value">{{ progress.pending_confirm_task_count || 0 }}</div>
          </div>
        </el-col>
      </el-row>
      <el-progress
        style="margin-top: 12px"
        :percentage="progress.progress_rate || 0"
        :stroke-width="16"
        :status="(progress.progress_rate || 0) >= 100 ? 'success' : ''"
      />
      <div class="progress-tip">
        分配覆盖率 {{ progress.progress_rate || 0 }}%，当前共有 {{ progress.assigned_task_count || 0 }} 条教学任务。
      </div>
    </el-card>

    <el-table v-loading="loading" :data="dataList" @selection-change="handleSelectionChange">
      <el-table-column type="selection" width="50" align="center" />
      <el-table-column label="学期" align="center" prop="semester" width="120" />
      <el-table-column label="课程名称" align="center" prop="course_name" min-width="180" show-overflow-tooltip />
      <el-table-column label="课程代码" align="center" prop="course_code" width="120" />
      <el-table-column label="授课教师" align="center" prop="teacher_name" width="130" />
      <el-table-column label="上课时间" align="center" prop="timeSlot" min-width="140" show-overflow-tooltip />
      <el-table-column label="教室" align="center" prop="location" width="130" />
      <el-table-column label="教师确认" align="center" width="100">
        <template #default="scope">
          <el-tag :type="scope.row.confirmed ? 'success' : 'warning'">
            {{ scope.row.confirmed ? "已确认" : "待确认" }}
          </el-tag>
        </template>
      </el-table-column>
      <el-table-column label="操作" align="center" width="240">
        <template #default="scope">
          <el-button link type="primary" icon="Edit" @click="handleUpdate(scope.row)" v-hasPermi="['teaching:admin:task:edit']">修改</el-button>
          <el-button link type="primary" icon="Switch" @click="openReassignDialog(scope.row)" v-hasPermi="['teaching:admin:task:edit']">重分配</el-button>
          <el-button link type="danger" icon="Delete" @click="handleDelete(scope.row)" v-hasPermi="['teaching:admin:task:remove']">删除</el-button>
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

    <el-dialog :title="title" v-model="open" width="560px" append-to-body>
      <el-form :model="form" :rules="rules" ref="formRef" label-width="90px">
        <el-form-item label="学期" prop="semester">
          <div class="semester-select-group">
            <el-select
              v-model="formYear"
              style="width: 60%"
              placeholder="请选择年份"
              @change="syncFormSemester"
            >
              <el-option
                v-for="item in yearOptions"
                :key="item.value"
                :label="item.label"
                :value="item.value"
              />
            </el-select>
            <el-select
              v-model="formTerm"
              style="width: 40%"
              placeholder="请选择学期"
              @change="syncFormSemester"
            >
              <el-option
                v-for="item in termOptions"
                :key="item.value"
                :label="item.label"
                :value="item.value"
              />
            </el-select>
          </div>
        </el-form-item>
        <el-form-item label="课程" prop="course">
          <el-select v-model="form.course" filterable placeholder="请选择课程" style="width: 100%">
            <el-option
              v-for="item in courseOptions"
              :key="item.id"
              :label="item.name + ' (' + item.code + ')'"
              :value="item.id"
            />
          </el-select>
        </el-form-item>
        <el-form-item label="授课教师" prop="teacher">
          <el-select v-model="form.teacher" filterable placeholder="请选择授课教师" style="width: 100%">
            <el-option
              v-for="item in teacherOptions"
              :key="item.id"
              :label="item.nickName + ' (' + item.username + ')'"
              :value="item.id"
            />
          </el-select>
        </el-form-item>
        <el-form-item label="上课时间" prop="timeSlot">
          <el-input v-model="form.timeSlot" placeholder="如 Mon 3-4 或 周三 3-4节" />
        </el-form-item>
        <el-form-item label="教室" prop="location">
          <el-input v-model="form.location" placeholder="请输入教室" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button type="primary" @click="submitForm">确定</el-button>
        <el-button @click="open = false">取消</el-button>
      </template>
    </el-dialog>

    <el-dialog title="自动匹配分配" v-model="autoAssignOpen" width="620px" append-to-body>
      <el-form :model="autoAssignForm" label-width="120px">
        <el-form-item label="学期">
          <div class="semester-select-group">
            <el-select
              v-model="autoAssignYear"
              style="width: 60%"
              placeholder="请选择年份"
              @change="syncAutoAssignSemester"
            >
              <el-option
                v-for="item in yearOptions"
                :key="item.value"
                :label="item.label"
                :value="item.value"
              />
            </el-select>
            <el-select
              v-model="autoAssignTerm"
              style="width: 40%"
              placeholder="请选择学期"
              @change="syncAutoAssignSemester"
            >
              <el-option
                v-for="item in termOptions"
                :key="item.value"
                :label="item.label"
                :value="item.value"
              />
            </el-select>
          </div>
        </el-form-item>
        <el-form-item label="目标课程">
          <el-select
            v-model="autoAssignForm.courseIds"
            multiple
            filterable
            clearable
            collapse-tags
            placeholder="不选则自动覆盖所有未分配课程"
            style="width: 100%"
          >
            <el-option
              v-for="item in courseOptions"
              :key="item.id"
              :label="item.name + ' (' + item.code + ')'"
              :value="item.id"
            />
          </el-select>
        </el-form-item>
        <el-form-item label="覆盖已分配任务">
          <el-switch v-model="autoAssignForm.overwrite" />
        </el-form-item>
      </el-form>
      <el-alert
        type="info"
        :closable="false"
        show-icon
        title="系统会按院系/专业匹配、历史授课表现、当前工作量综合评分，自动选择最合适教师。"
      />
      <template #footer>
        <el-button type="primary" @click="submitAutoAssign">开始分配</el-button>
        <el-button @click="autoAssignOpen = false">取消</el-button>
      </template>
    </el-dialog>

    <el-dialog title="教学任务重分配" v-model="reassignOpen" width="620px" append-to-body>
      <el-form :model="reassignForm" :rules="reassignRules" ref="reassignRef" label-width="110px">
        <el-form-item label="课程任务">
          <el-input :value="reassignTaskTitle" disabled />
        </el-form-item>
        <el-form-item label="新授课教师" prop="newTeacherId">
          <el-select v-model="reassignForm.newTeacherId" filterable placeholder="请选择新教师" style="width: 100%">
            <el-option
              v-for="item in teacherOptions"
              :key="item.id"
              :label="item.nickName + ' (' + item.username + ')'"
              :value="item.id"
            />
          </el-select>
        </el-form-item>
        <el-form-item label="建议候选教师" v-if="reassignCandidates.length">
          <div class="candidate-list">
            <el-tag
              v-for="item in reassignCandidates.slice(0, 5)"
              :key="item.id"
              type="success"
              class="candidate-tag"
              @click="reassignForm.newTeacherId = item.id"
            >
              {{ item.name }} (评分 {{ item.score }})
            </el-tag>
          </div>
        </el-form-item>
        <el-form-item label="新上课时间">
          <el-input v-model="reassignForm.newTimeSlot" placeholder="不填则保持原时间" />
        </el-form-item>
        <el-form-item label="新教室">
          <el-input v-model="reassignForm.newLocation" placeholder="不填则保持原教室" />
        </el-form-item>
        <el-form-item label="调整原因">
          <el-input v-model="reassignForm.reason" type="textarea" :rows="3" placeholder="如：教师外出培训/产假等" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button type="primary" @click="submitReassign">确认重分配</el-button>
        <el-button @click="reassignOpen = false">取消</el-button>
      </template>
    </el-dialog>

    <el-dialog title="智能排课辅助建议" v-model="scheduleOpen" width="1080px" append-to-body>
      <el-form :model="scheduleForm" label-width="130px">
        <el-row :gutter="16">
          <el-col :span="8">
            <el-form-item label="学期">
              <div class="semester-select-group">
                <el-select
                  v-model="scheduleYear"
                  style="width: 60%"
                  placeholder="请选择年份"
                  @change="syncScheduleSemester"
                >
                  <el-option
                    v-for="item in yearOptions"
                    :key="item.value"
                    :label="item.label"
                    :value="item.value"
                  />
                </el-select>
                <el-select
                  v-model="scheduleTerm"
                  style="width: 40%"
                  placeholder="请选择学期"
                  @change="syncScheduleSemester"
                >
                  <el-option
                    v-for="item in termOptions"
                    :key="item.value"
                    :label="item.label"
                    :value="item.value"
                  />
                </el-select>
              </div>
            </el-form-item>
          </el-col>
          <el-col :span="8">
            <el-form-item label="作用任务">
              <el-select
                v-model="scheduleForm.taskIds"
                multiple
                clearable
                collapse-tags
                filterable
                placeholder="不选则优化该学期全部任务"
                style="width: 100%"
              >
                <el-option
                  v-for="item in taskOptions"
                  :key="item.id"
                  :label="item.course_name + ' - ' + item.teacher_name"
                  :value="item.id"
                />
              </el-select>
            </el-form-item>
          </el-col>
          <el-col :span="8">
            <el-form-item label="直接应用到任务">
              <el-switch v-model="scheduleForm.applyNow" />
            </el-form-item>
          </el-col>
        </el-row>

        <el-divider>教师个性化偏好</el-divider>
        <el-row :gutter="16">
          <el-col :span="8">
            <el-form-item label="教师">
              <el-select v-model="scheduleForm.teacherId" clearable filterable placeholder="可选" style="width: 100%">
                <el-option
                  v-for="item in teacherOptions"
                  :key="item.id"
                  :label="item.nickName + ' (' + item.username + ')'"
                  :value="item.id"
                />
              </el-select>
            </el-form-item>
          </el-col>
          <el-col :span="8">
            <el-form-item label="避免周五下午">
              <el-switch v-model="scheduleForm.avoidFridayAfternoon" />
            </el-form-item>
          </el-col>
          <el-col :span="8">
            <el-form-item label="优先多媒体教室">
              <el-switch v-model="scheduleForm.preferMultimediaRoom" />
            </el-form-item>
          </el-col>
        </el-row>
        <el-row :gutter="16">
          <el-col :span="12">
            <el-form-item label="偏好时间段">
              <el-select v-model="scheduleForm.preferredTimeSlots" multiple clearable filterable style="width: 100%">
                <el-option v-for="item in timeSlotOptions" :key="item" :label="item" :value="item" />
              </el-select>
            </el-form-item>
          </el-col>
          <el-col :span="12">
            <el-form-item label="避免时间段">
              <el-select v-model="scheduleForm.avoidTimeSlots" multiple clearable filterable style="width: 100%">
                <el-option v-for="item in timeSlotOptions" :key="item + '-avoid'" :label="item" :value="item" />
              </el-select>
            </el-form-item>
          </el-col>
        </el-row>
        <el-row :gutter="16">
          <el-col :span="12">
            <el-form-item label="偏好教室">
              <el-select v-model="scheduleForm.preferredRooms" multiple clearable filterable style="width: 100%">
                <el-option v-for="item in roomOptions" :key="item" :label="item" :value="item" />
              </el-select>
            </el-form-item>
          </el-col>
          <el-col :span="12">
            <el-form-item label="保存偏好">
              <el-switch v-model="scheduleForm.savePreferences" />
              <el-button style="margin-left: 12px" @click="loadTeacherPreference">读取已保存偏好</el-button>
            </el-form-item>
          </el-col>
        </el-row>
      </el-form>

      <div class="mb8">
        <el-button type="primary" @click="submitScheduleSuggest">生成建议</el-button>
      </div>

      <el-card v-if="scheduleResult" shadow="never">
        <template #header>
          <div class="progress-header">
            <span>推荐结果</span>
            <el-tag type="success">Fitness {{ scheduleResult.best_fitness || 0 }}</el-tag>
          </div>
        </template>
        <el-descriptions :column="4" border>
          <el-descriptions-item label="任务数">{{ scheduleResult.task_count || 0 }}</el-descriptions-item>
          <el-descriptions-item label="已应用">{{ scheduleResult.applied ? "是" : "否" }}</el-descriptions-item>
          <el-descriptions-item label="更新任务">{{ scheduleResult.update_count || 0 }}</el-descriptions-item>
          <el-descriptions-item label="冲突对数">{{ scheduleResult.student_conflict_pairs || 0 }}</el-descriptions-item>
        </el-descriptions>

        <el-table :data="scheduleResult.best_assignments || []" style="margin-top: 12px">
          <el-table-column label="课程" prop="course_name" min-width="180" />
          <el-table-column label="教师" prop="teacher_name" width="120" />
          <el-table-column label="推荐时间" prop="time_slot" width="120" />
          <el-table-column label="推荐教室" prop="location" width="140" />
          <el-table-column label="教室类型" width="120">
            <template #default="scope">
              <el-tag :type="scope.row.is_multimedia_room ? 'success' : 'info'">
                {{ scope.row.is_multimedia_room ? "多媒体" : "普通" }}
              </el-tag>
            </template>
          </el-table-column>
        </el-table>
      </el-card>

      <template #footer>
        <el-button @click="scheduleOpen = false">关闭</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup name="TeachingAdminTask">
import {
  listTask,
  addTask,
  updateTask,
  delTask,
  listCourse,
  listTeacher,
  autoSchedule,
  assignTaskPlan,
  getTaskProgress,
  matchTaskTeacher,
  reassignTask,
  suggestSchedule,
  getSchedulePreference
} from "@/api/teaching/admin";

const semesterOptions = [
  { year: "2025", schoolYear: "2025-2026", term: "1", value: "2025-1" },
  { year: "2025", schoolYear: "2025-2026", term: "2", value: "2025-2" },
  { year: "2026", schoolYear: "2026-2027", term: "1", value: "2026-1" },
  { year: "2026", schoolYear: "2026-2027", term: "2", value: "2026-2" },
  { year: "2027", schoolYear: "2027-2028", term: "1", value: "2027-1" },
  { year: "2027", schoolYear: "2027-2028", term: "2", value: "2027-2" },
  { year: "2028", schoolYear: "2028-2029", term: "1", value: "2028-1" },
  { year: "2028", schoolYear: "2028-2029", term: "2", value: "2028-2" }
].map(item => ({
  ...item,
  label: `${item.year}年 / ${item.schoolYear}学年 / 第${item.term}学期`
}));

const yearOptions = Array.from(
  new Map(
    semesterOptions.map(item => [
      item.year,
      {
        value: item.year,
        label: `${item.year}年 / ${item.schoolYear}学年`
      }
    ])
  ).values()
);

const termOptions = [
  { value: "1", label: "第1学期" },
  { value: "2", label: "第2学期" }
];

const defaultSemester = semesterOptions[0].value;
const defaultYear = semesterOptions[0].year;
const defaultTerm = semesterOptions[0].term;

const { proxy } = getCurrentInstance();
const loading = ref(true);
const showSearch = ref(true);
const total = ref(0);
const dataList = ref([]);
const ids = ref([]);
const multiple = ref(true);
const courseOptions = ref([]);
const teacherOptions = ref([]);
const taskOptions = ref([]);
const roomOptions = ref([]);

const open = ref(false);
const title = ref("");
const autoAssignOpen = ref(false);
const reassignOpen = ref(false);
const scheduleOpen = ref(false);
const scheduleResult = ref(null);
const progress = ref({});
const reassignCandidates = ref([]);
const reassignTaskTitle = ref("");
const queryYear = ref(defaultYear);
const queryTerm = ref(defaultTerm);
const formYear = ref(defaultYear);
const formTerm = ref(defaultTerm);
const autoAssignYear = ref(defaultYear);
const autoAssignTerm = ref(defaultTerm);
const scheduleYear = ref(defaultYear);
const scheduleTerm = ref(defaultTerm);

const timeSlotOptions = [
  "Mon 1-2", "Mon 3-4", "Mon 5-6", "Mon 7-8",
  "Tue 1-2", "Tue 3-4", "Tue 5-6", "Tue 7-8",
  "Wed 1-2", "Wed 3-4", "Wed 5-6", "Wed 7-8",
  "Thu 1-2", "Thu 3-4", "Thu 5-6", "Thu 7-8",
  "Fri 1-2", "Fri 3-4", "Fri 5-6", "Fri 7-8"
];

const data = reactive({
  form: {},
  queryParams: {
    pageNum: 1,
    pageSize: 10,
    semester: defaultSemester,
    courseName: undefined
  },
  rules: {
    semester: [{ required: true, message: "学期不能为空", trigger: "change" }],
    course: [{ required: true, message: "请选择课程", trigger: "change" }],
    teacher: [{ required: true, message: "请选择教师", trigger: "change" }]
  },
  autoAssignForm: {
    semester: defaultSemester,
    courseIds: [],
    overwrite: false
  },
  reassignForm: {
    taskId: undefined,
    newTeacherId: undefined,
    newTimeSlot: "",
    newLocation: "",
    reason: ""
  },
  reassignRules: {
    newTeacherId: [{ required: true, message: "请选择新教师", trigger: "change" }]
  },
  scheduleForm: {
    semester: defaultSemester,
    taskIds: [],
    applyNow: false,
    teacherId: undefined,
    avoidFridayAfternoon: false,
    preferMultimediaRoom: false,
    preferredTimeSlots: [],
    avoidTimeSlots: [],
    preferredRooms: [],
    savePreferences: false
  }
});

const { queryParams, form, rules, autoAssignForm, reassignForm, reassignRules, scheduleForm } = toRefs(data);

function buildSemesterValue(year, term) {
  if (!year || !term) {
    return "";
  }
  return `${year}-${term}`;
}

function parseSemesterValue(semester) {
  const matched = semesterOptions.find(item => item.value === semester);
  if (matched) {
    return { year: matched.year, term: matched.term };
  }
  const [yearPart, termPart] = String(semester || "").split("-");
  const year = yearOptions.some(item => item.value === yearPart) ? yearPart : defaultYear;
  const term = termOptions.some(item => item.value === termPart) ? termPart : defaultTerm;
  return { year, term };
}

function syncQuerySemester() {
  queryParams.value.semester = buildSemesterValue(queryYear.value, queryTerm.value);
}

function syncFormSemester() {
  form.value.semester = buildSemesterValue(formYear.value, formTerm.value);
}

function syncAutoAssignSemester() {
  autoAssignForm.value.semester = buildSemesterValue(autoAssignYear.value, autoAssignTerm.value);
}

function syncScheduleSemester() {
  scheduleForm.value.semester = buildSemesterValue(scheduleYear.value, scheduleTerm.value);
}

function setQuerySemesterParts(semester) {
  const { year, term } = parseSemesterValue(semester);
  queryYear.value = year;
  queryTerm.value = term;
  syncQuerySemester();
}

function setFormSemesterParts(semester) {
  const { year, term } = parseSemesterValue(semester);
  formYear.value = year;
  formTerm.value = term;
  syncFormSemester();
}

function setAutoAssignSemesterParts(semester) {
  const { year, term } = parseSemesterValue(semester);
  autoAssignYear.value = year;
  autoAssignTerm.value = term;
  syncAutoAssignSemester();
}

function setScheduleSemesterParts(semester) {
  const { year, term } = parseSemesterValue(semester);
  scheduleYear.value = year;
  scheduleTerm.value = term;
  syncScheduleSemester();
}

function normalizeTaskOptions() {
  taskOptions.value = (dataList.value || []).map(item => ({
    id: item.id,
    course_name: item.course_name,
    teacher_name: item.teacher_name
  }));
  const rooms = new Set();
  (dataList.value || []).forEach(item => {
    if (item.location) {
      rooms.add(item.location);
    }
  });
  roomOptions.value = Array.from(rooms);
}

function loadBaseOptions() {
  listCourse({ pageNum: 1, pageSize: 999 }).then(res => {
    courseOptions.value = res.data.data || [];
  });
  listTeacher({ pageNum: 1, pageSize: 999 }).then(res => {
    teacherOptions.value = res.data.data || [];
  });
}

function getList() {
  loading.value = true;
  listTask(queryParams.value).then(res => {
    dataList.value = res.data.data || [];
    total.value = res.data.total || 0;
    normalizeTaskOptions();
    loading.value = false;
    if (queryParams.value.semester) {
      loadProgress(false);
    }
  }).catch(() => {
    loading.value = false;
  });
}

function loadProgress(showMessage = false) {
  if (!queryParams.value.semester) {
    if (showMessage) {
      proxy.$modal.msgWarning("请先选择学期，再查看分配进度");
    }
    return;
  }
  getTaskProgress({ semester: queryParams.value.semester }).then(res => {
    progress.value = res.data || {};
    if (showMessage) {
      proxy.$modal.msgSuccess("分配进度已更新");
    }
  });
}

function handleQuery() {
  queryParams.value.pageNum = 1;
  getList();
}

function resetQuery() {
  proxy.resetForm("queryRef");
  setQuerySemesterParts(defaultSemester);
  handleQuery();
}

function handleSelectionChange(selection) {
  ids.value = selection.map(item => item.id);
  multiple.value = selection.length === 0;
}

function resetFormModel() {
  proxy.resetForm("formRef");
  form.value = {
    id: undefined,
    semester: queryParams.value.semester || defaultSemester,
    course: undefined,
    teacher: undefined,
    timeSlot: "",
    location: ""
  };
  setFormSemesterParts(form.value.semester);
}

function handleAdd() {
  resetFormModel();
  open.value = true;
  title.value = "新增教学任务";
}

function handleUpdate(row) {
  resetFormModel();
  form.value = {
    ...row,
    course: row.course,
    teacher: row.teacher
  };
  setFormSemesterParts(form.value.semester);
  open.value = true;
  title.value = "修改教学任务";
}

function submitForm() {
  proxy.$refs.formRef.validate(valid => {
    if (!valid) {
      return;
    }
    if (form.value.id) {
      updateTask(form.value).then(() => {
        proxy.$modal.msgSuccess("修改成功");
        open.value = false;
        getList();
      });
      return;
    }
    addTask(form.value).then(() => {
      proxy.$modal.msgSuccess("新增成功");
      open.value = false;
      getList();
    });
  });
}

function handleDelete(row) {
  const delIds = row?.id || ids.value.join(",");
  if (!delIds) {
    return;
  }
  proxy.$modal.confirm("确认删除所选教学任务吗？").then(() => {
    return delTask(delIds);
  }).then(() => {
    proxy.$modal.msgSuccess("删除成功");
    getList();
  }).catch(() => {});
}

function openAutoAssignDialog() {
  setAutoAssignSemesterParts(queryParams.value.semester || defaultSemester);
  autoAssignForm.value.courseIds = [];
  autoAssignForm.value.overwrite = false;
  autoAssignOpen.value = true;
}

function submitAutoAssign() {
  if (!autoAssignForm.value.semester) {
    proxy.$modal.msgWarning("请选择学期");
    return;
  }
  const payload = {
    semester: autoAssignForm.value.semester,
    autoMatch: true,
    overwrite: autoAssignForm.value.overwrite
  };
  if (autoAssignForm.value.courseIds?.length) {
    payload.courseIds = autoAssignForm.value.courseIds;
  }

  assignTaskPlan(payload).then(res => {
    const summary = res.data.summary || {};
    proxy.$modal.msgSuccess(`分配完成：成功 ${summary.success || 0}，失败 ${summary.failed || 0}，跳过 ${summary.skipped || 0}`);
    autoAssignOpen.value = false;
    setQuerySemesterParts(autoAssignForm.value.semester);
    progress.value = res.data.progress || {};
    getList();
  });
}

function openReassignDialog(row) {
  reassignForm.value = {
    taskId: row.id,
    newTeacherId: undefined,
    newTimeSlot: row.timeSlot || "",
    newLocation: row.location || "",
    reason: ""
  };
  reassignTaskTitle.value = `${row.course_name} (${row.semester}) / 原教师：${row.teacher_name || "-"}`;
  reassignCandidates.value = [];
  reassignOpen.value = true;

  matchTaskTeacher({
    courseId: row.course,
    semester: row.semester,
    timeSlot: row.timeSlot,
    top: 5
  }).then(res => {
    reassignCandidates.value = res.data.candidates || [];
  }).catch(() => {
    reassignCandidates.value = [];
  });
}

function submitReassign() {
  proxy.$refs.reassignRef.validate(valid => {
    if (!valid) {
      return;
    }
    reassignTask({
      taskId: reassignForm.value.taskId,
      newTeacherId: reassignForm.value.newTeacherId,
      reason: reassignForm.value.reason,
      newTimeSlot: reassignForm.value.newTimeSlot,
      newLocation: reassignForm.value.newLocation
    }).then(() => {
      proxy.$modal.msgSuccess("重分配成功");
      reassignOpen.value = false;
      getList();
    });
  });
}

function openScheduleDialog() {
  setScheduleSemesterParts(queryParams.value.semester || defaultSemester);
  scheduleForm.value.taskIds = [];
  scheduleForm.value.applyNow = false;
  scheduleForm.value.teacherId = undefined;
  scheduleForm.value.avoidFridayAfternoon = false;
  scheduleForm.value.preferMultimediaRoom = false;
  scheduleForm.value.preferredTimeSlots = [];
  scheduleForm.value.avoidTimeSlots = [];
  scheduleForm.value.preferredRooms = [];
  scheduleForm.value.savePreferences = false;
  scheduleResult.value = null;
  scheduleOpen.value = true;
}

function loadTeacherPreference() {
  if (!scheduleForm.value.teacherId) {
    proxy.$modal.msgWarning("请先选择教师");
    return;
  }
  if (!scheduleForm.value.semester) {
    proxy.$modal.msgWarning("请先选择学期");
    return;
  }
  getSchedulePreference({
    teacherId: scheduleForm.value.teacherId,
    semester: scheduleForm.value.semester
  }).then(res => {
    const pref = res.data || {};
    scheduleForm.value.avoidFridayAfternoon = !!pref.avoid_friday_afternoon;
    scheduleForm.value.preferMultimediaRoom = !!pref.prefer_multimedia_room;
    scheduleForm.value.preferredTimeSlots = pref.preferred_slots || [];
    scheduleForm.value.avoidTimeSlots = pref.avoid_slots || [];
    scheduleForm.value.preferredRooms = pref.preferred_rooms || [];
    proxy.$modal.msgSuccess("已加载教师偏好");
  });
}

function buildPreferencePayload() {
  if (!scheduleForm.value.teacherId) {
    return [];
  }
  return [{
    teacherId: scheduleForm.value.teacherId,
    avoidFridayAfternoon: scheduleForm.value.avoidFridayAfternoon,
    preferMultimediaRoom: scheduleForm.value.preferMultimediaRoom,
    preferredTimeSlots: scheduleForm.value.preferredTimeSlots,
    avoidTimeSlots: scheduleForm.value.avoidTimeSlots,
    preferredRooms: scheduleForm.value.preferredRooms
  }];
}

function submitScheduleSuggest() {
  if (!scheduleForm.value.semester) {
    proxy.$modal.msgWarning("请选择学期");
    return;
  }
  const payload = {
    semester: scheduleForm.value.semester,
    taskIds: scheduleForm.value.taskIds,
    teacherPreferences: buildPreferencePayload(),
    savePreferences: scheduleForm.value.savePreferences
  };

  const requestPromise = scheduleForm.value.applyNow
    ? autoSchedule({ ...payload, preview: false, apply: true })
    : suggestSchedule({ ...payload, preview: true });

  requestPromise.then(res => {
    if (typeof res.data === "string") {
      proxy.$modal.msgSuccess(res.data);
      scheduleResult.value = null;
    } else {
      scheduleResult.value = res.data;
      if (scheduleForm.value.applyNow) {
        proxy.$modal.msgSuccess(`已应用推荐方案，更新 ${res.data.update_count || 0} 条任务`);
      } else {
        proxy.$modal.msgSuccess("智能排课建议已生成");
      }
    }
    setQuerySemesterParts(scheduleForm.value.semester);
    getList();
  });
}

setQuerySemesterParts(defaultSemester);
loadBaseOptions();
getList();
</script>

<style scoped>
.semester-select-group {
  display: flex;
  gap: 8px;
  width: 100%;
}

.progress-card {
  border: 1px solid #ebeef5;
}

.progress-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
}

.kpi-item {
  padding: 6px 0;
}

.kpi-label {
  font-size: 12px;
  color: #909399;
}

.kpi-value {
  font-size: 24px;
  color: #303133;
  font-weight: 600;
  margin-top: 4px;
}

.progress-tip {
  margin-top: 8px;
  color: #606266;
  font-size: 13px;
}

.candidate-list {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
}

.candidate-tag {
  cursor: pointer;
}
</style>
