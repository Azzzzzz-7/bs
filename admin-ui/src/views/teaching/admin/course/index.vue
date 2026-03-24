<template>
  <div class="app-container">
    <el-form :model="queryParams" ref="queryRef" :inline="true" v-show="showSearch" label-width="68px">
      <el-form-item label="课程名" prop="name">
        <el-input v-model="queryParams.name" placeholder="请输入课程名称" clearable style="width: 200px" @keyup.enter="handleQuery" />
      </el-form-item>
      <el-form-item label="代码" prop="code">
        <el-input v-model="queryParams.code" placeholder="请输入课程代码" clearable style="width: 160px" @keyup.enter="handleQuery" />
      </el-form-item>
      <el-form-item>
        <el-button type="primary" icon="Search" @click="handleQuery">搜索</el-button>
        <el-button icon="Refresh" @click="resetQuery">重置</el-button>
      </el-form-item>
    </el-form>

    <el-row :gutter="10" class="mb8">
      <el-col :span="1.5">
        <el-button type="primary" plain icon="Plus" @click="handleAdd" v-hasPermi="['teaching:admin:course:add']">新增</el-button>
      </el-col>
      <el-col :span="1.5">
        <el-button type="danger" plain icon="Delete" :disabled="multiple" @click="handleDelete" v-hasPermi="['teaching:admin:course:remove']">删除</el-button>
      </el-col>
      <right-toolbar v-model:showSearch="showSearch" @queryTable="getList"></right-toolbar>
    </el-row>

    <el-table v-loading="loading" :data="dataList" @selection-change="handleSelectionChange">
      <el-table-column type="selection" width="50" align="center" />
      <el-table-column label="课程代码" align="center" prop="code" width="140" />
      <el-table-column label="课程名称" align="center" prop="name" :show-overflow-tooltip="true" />
      <el-table-column label="学分" align="center" prop="credit" width="80" />
      <el-table-column label="学时" align="center" prop="hours" width="80" />
      <el-table-column label="分类" align="center" prop="category" width="100" />
      <el-table-column label="开课院系" align="center" prop="dept_name" />
      <el-table-column label="状态" align="center" width="80">
        <template #default="scope">
          <el-tag :type="scope.row.status === '1' ? 'success' : 'danger'">{{ scope.row.status === '1' ? '开设' : '停开' }}</el-tag>
        </template>
      </el-table-column>
      <el-table-column label="创建时间" align="center" prop="create_time" width="180" />
      <el-table-column label="操作" align="center" width="160">
        <template #default="scope">
          <el-button link type="primary" icon="Edit" @click="handleUpdate(scope.row)" v-hasPermi="['teaching:admin:course:edit']">修改</el-button>
          <el-button link type="primary" icon="Delete" @click="handleDelete(scope.row)" v-hasPermi="['teaching:admin:course:remove']">删除</el-button>
        </template>
      </el-table-column>
    </el-table>

    <pagination v-show="total > 0" :total="total" v-model:page="queryParams.pageNum" v-model:limit="queryParams.pageSize" @pagination="getList" />

    <el-dialog :title="title" v-model="open" width="500px" append-to-body>
      <el-form :model="form" :rules="rules" ref="formRef" label-width="80px">
        <el-form-item label="课程代码" prop="code">
          <el-input v-model="form.code" placeholder="请输入课程代码" />
        </el-form-item>
        <el-form-item label="课程名称" prop="name">
          <el-input v-model="form.name" placeholder="请输入课程名称" />
        </el-form-item>
        <el-form-item label="学分" prop="credit">
          <el-input-number v-model="form.credit" :min="0" :max="20" :precision="1" :step="0.5" />
        </el-form-item>
        <el-form-item label="开课院系" prop="dept">
          <el-tree-select v-model="form.dept" :data="deptOptions" :props="{ value: 'id', label: 'label', children: 'children' }" value-key="id" placeholder="请选择院系" check-strictly />
        </el-form-item>
        <el-form-item label="状态">
          <el-radio-group v-model="form.status">
            <el-radio label="1">开设</el-radio>
            <el-radio label="0">停开</el-radio>
          </el-radio-group>
        </el-form-item>
        <el-form-item label="课程分类">
          <el-select v-model="form.category" style="width:100%">
            <el-option label="公共课" value="公共课" />
            <el-option label="专业课" value="专业课" />
            <el-option label="选修课" value="选修课" />
          </el-select>
        </el-form-item>
        <el-form-item label="学时">
          <el-input-number v-model="form.hours" :min="0" :max="200" :step="2" />
        </el-form-item>
        <el-form-item label="先修课程">
          <el-input v-model="form.prerequisite" placeholder="先修课程名称或代码" />
        </el-form-item>
        <el-form-item label="适用专业">
          <el-input v-model="form.major" placeholder="适用专业" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button type="primary" @click="submitForm">确 定</el-button>
        <el-button @click="open = false">取 消</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup name="TeachingAdminCourse">
import { listCourse, addCourse, updateCourse, delCourse } from "@/api/teaching/admin";
import { deptTreeSelect } from "@/api/system/user";

const { proxy } = getCurrentInstance();
const dataList = ref([]);
const loading = ref(true);
const showSearch = ref(true);
const total = ref(0);
const open = ref(false);
const title = ref("");
const ids = ref([]);
const multiple = ref(true);
const deptOptions = ref([]);

const data = reactive({
  form: {},
  queryParams: { pageNum: 1, pageSize: 10, name: undefined, code: undefined },
  rules: {
    code: [{ required: true, message: "课程代码不能为空", trigger: "blur" }],
    name: [{ required: true, message: "课程名称不能为空", trigger: "blur" }],
    credit: [{ required: true, message: "学分不能为空", trigger: "blur" }]
  }
});
const { queryParams, form, rules } = toRefs(data);

function getDeptTree() {
  deptTreeSelect().then(res => { deptOptions.value = res.data; });
}

function getList() {
  loading.value = true;
  listCourse(queryParams.value).then(res => {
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
  form.value = { id: undefined, code: undefined, name: undefined, credit: 2.0, dept: undefined, status: '1', category: '专业课', hours: 32, prerequisite: '', major: '' };
  proxy.resetForm("formRef");
}

function handleAdd() {
  reset();
  getDeptTree();
  open.value = true;
  title.value = "新增课程";
}

function handleUpdate(row) {
  reset();
  getDeptTree();
  form.value = { ...row };
  open.value = true;
  title.value = "修改课程";
}

function submitForm() {
  proxy.$refs["formRef"].validate(valid => {
    if (valid) {
      if (form.value.id != undefined) {
        updateCourse(form.value).then(() => {
          proxy.$modal.msgSuccess("修改成功");
          open.value = false;
          getList();
        });
      } else {
        addCourse(form.value).then(() => {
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
  proxy.$modal.confirm("确认删除所选课程吗？").then(() => {
    return delCourse(delIds);
  }).then(() => {
    getList();
    proxy.$modal.msgSuccess("删除成功");
  }).catch(() => {});
}

getList();
</script>
