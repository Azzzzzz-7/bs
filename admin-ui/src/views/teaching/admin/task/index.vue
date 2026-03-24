<template>
  <div class="app-container">
    <el-form :model="queryParams" ref="queryRef" :inline="true" v-show="showSearch" label-width="68px">
      <el-form-item label="学期" prop="semester">
        <el-input v-model="queryParams.semester" placeholder="请输入学期" clearable style="width: 160px" @keyup.enter="handleQuery" />
      </el-form-item>
      <el-form-item label="课程名" prop="courseName">
        <el-input v-model="queryParams.courseName" placeholder="请输入课程名" clearable style="width: 160px" @keyup.enter="handleQuery" />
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
      <el-col :span="1.5">
        <el-button type="success" plain icon="MagicStick" @click="handleAutoSchedule" v-hasPermi="['teaching:admin:task:edit']">智能排课</el-button>
      </el-col>
      <right-toolbar v-model:showSearch="showSearch" @queryTable="getList"></right-toolbar>
    </el-row>

    <el-table v-loading="loading" :data="dataList" @selection-change="handleSelectionChange">
      <el-table-column type="selection" width="50" align="center" />
      <el-table-column label="学期" align="center" prop="semester" width="130" />
      <el-table-column label="课程名称" align="center" prop="course_name" :show-overflow-tooltip="true" />
      <el-table-column label="课程代码" align="center" prop="course_code" width="120" />
      <el-table-column label="授课教师" align="center" prop="teacher_name" width="120" />
      <el-table-column label="上课时间" align="center" prop="timeSlot" :show-overflow-tooltip="true" />
      <el-table-column label="教室" align="center" prop="location" width="150" />
      <el-table-column label="操作" align="center" width="160">
        <template #default="scope">
          <el-button link type="primary" icon="Edit" @click="handleUpdate(scope.row)" v-hasPermi="['teaching:admin:task:edit']">修改</el-button>
          <el-button link type="primary" icon="Delete" @click="handleDelete(scope.row)" v-hasPermi="['teaching:admin:task:remove']">删除</el-button>
        </template>
      </el-table-column>
    </el-table>

    <pagination v-show="total > 0" :total="total" v-model:page="queryParams.pageNum" v-model:limit="queryParams.pageSize" @pagination="getList" />

    <el-dialog :title="title" v-model="open" width="550px" append-to-body>
      <el-form :model="form" :rules="rules" ref="formRef" label-width="80px">
        <el-form-item label="学期" prop="semester">
          <el-input v-model="form.semester" placeholder="如：2025-1" />
        </el-form-item>
        <el-form-item label="课程" prop="course">
          <el-select v-model="form.course" filterable placeholder="请选择课程" style="width: 100%">
            <el-option v-for="item in courseOptions" :key="item.id" :label="item.name + ' (' + item.code + ')'" :value="item.id" />
          </el-select>
        </el-form-item>
        <el-form-item label="授课教师" prop="teacher">
          <el-select v-model="form.teacher" filterable placeholder="请选择教师" style="width: 100%">
            <el-option v-for="item in teacherOptions" :key="item.id" :label="item.nickName + ' (' + item.username + ')'" :value="item.id" />
          </el-select>
        </el-form-item>
        <el-form-item label="上课时间" prop="timeSlot">
          <el-input v-model="form.timeSlot" placeholder="如：周一 1-2节" />
        </el-form-item>
        <el-form-item label="教室" prop="location">
          <el-input v-model="form.location" placeholder="请输入教室" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button type="primary" @click="submitForm">确 定</el-button>
        <el-button @click="open = false">取 消</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup name="TeachingAdminTask">
import { listTask, addTask, updateTask, delTask, listCourse, listTeacher, autoSchedule } from "@/api/teaching/admin";

const { proxy } = getCurrentInstance();
const dataList = ref([]);
const loading = ref(true);
const showSearch = ref(true);
const total = ref(0);
const open = ref(false);
const title = ref("");
const ids = ref([]);
const multiple = ref(true);
const courseOptions = ref([]);
const teacherOptions = ref([]);

const data = reactive({
  form: {},
  queryParams: { pageNum: 1, pageSize: 10, semester: undefined, courseName: undefined },
  rules: {
    semester: [{ required: true, message: "学期不能为空", trigger: "blur" }],
    course: [{ required: true, message: "请选择课程", trigger: "change" }],
    teacher: [{ required: true, message: "请选择教师", trigger: "change" }]
  }
});
const { queryParams, form, rules } = toRefs(data);

function loadOptions() {
  listCourse({ pageNum: 1, pageSize: 999 }).then(res => { courseOptions.value = res.data.data; });
  listTeacher({ pageNum: 1, pageSize: 999 }).then(res => { teacherOptions.value = res.data.data; });
}

function getList() {
  loading.value = true;
  listTask(queryParams.value).then(res => {
    loading.value = false;
    dataList.value = res.data.data;
    total.value = res.data.total;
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

function handleSelectionChange(selection) {
  ids.value = selection.map(item => item.id);
  multiple.value = !selection.length;
}

function reset() {
  form.value = { id: undefined, semester: undefined, course: undefined, teacher: undefined, timeSlot: undefined, location: undefined };
  proxy.resetForm("formRef");
}

function handleAdd() {
  reset();
  loadOptions();
  open.value = true;
  title.value = "新增教学任务";
}

function handleUpdate(row) {
  reset();
  loadOptions();
  form.value = { ...row };
  open.value = true;
  title.value = "修改教学任务";
}

function submitForm() {
  proxy.$refs["formRef"].validate(valid => {
    if (valid) {
      if (form.value.id != undefined) {
        updateTask(form.value).then(() => {
          proxy.$modal.msgSuccess("修改成功");
          open.value = false;
          getList();
        });
      } else {
        addTask(form.value).then(() => {
          proxy.$modal.msgSuccess("新增成功");
          open.value = false;
          getList();
        });
      }
    }
  });
}

function handleDelete(row) {
  const delIds = row.id || ids.value.join(',');
  proxy.$modal.confirm("确认删除所选任务吗？").then(() => {
    return delTask(delIds);
  }).then(() => {
    getList();
    proxy.$modal.msgSuccess("删除成功");
  }).catch(() => {});
}

function handleAutoSchedule() {
  if (!queryParams.value.semester) {
    proxy.$modal.msgWarning("请先在搜索栏输入要排课的学期");
    return;
  }
  proxy.$modal.confirm(`确认要对 [${queryParams.value.semester}] 学期的任务进行自动排课吗？这将覆盖现有安排。`).then(() => {
    const loadingInstance = proxy.$loading({ text: "正在运行遗传算法进行排课...", background: "rgba(0, 0, 0, 0.7)" });
    autoSchedule({ semester: queryParams.value.semester }).then(res => {
      loadingInstance.close();
      proxy.$modal.msgSuccess(res.data);
      getList();
    }).catch(() => {
      loadingInstance.close();
    });
  }).catch(() => {});
}

getList();
</script>
