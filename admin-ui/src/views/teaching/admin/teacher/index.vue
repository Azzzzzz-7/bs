<template>
  <div class="app-container">
    <el-form :model="queryParams" ref="queryRef" :inline="true" v-show="showSearch" label-width="68px">
      <el-form-item label="姓名" prop="nickName">
        <el-input v-model="queryParams.nickName" placeholder="请输入教师姓名" clearable style="width: 200px" @keyup.enter="handleQuery" />
      </el-form-item>
      <el-form-item>
        <el-button type="primary" icon="Search" @click="handleQuery">搜索</el-button>
        <el-button icon="Refresh" @click="resetQuery">重置</el-button>
      </el-form-item>
    </el-form>

    <el-row :gutter="10" class="mb8">
      <el-col :span="1.5">
        <el-button type="primary" plain icon="Plus" @click="handleAdd" v-hasPermi="['teaching:admin:teacher:add']">新增</el-button>
      </el-col>
      <el-col :span="1.5">
        <el-button type="danger" plain icon="Delete" :disabled="multiple" @click="handleDelete" v-hasPermi="['teaching:admin:teacher:remove']">删除</el-button>
      </el-col>
      <el-col :span="1.5">
        <el-button type="info" plain icon="Upload" @click="handleImport" v-hasPermi="['teaching:admin:teacher:import']">导入</el-button>
      </el-col>
      <el-col :span="1.5">
        <el-button type="warning" plain icon="Download" @click="handleExport" v-hasPermi="['teaching:admin:teacher:export']">导出</el-button>
      </el-col>
      <right-toolbar v-model:showSearch="showSearch" @queryTable="getList"></right-toolbar>
    </el-row>

    <el-table v-loading="loading" :data="dataList" @selection-change="handleSelectionChange">
      <el-table-column type="selection" width="50" align="center" />
      <el-table-column label="工号" align="center" prop="username" />
      <el-table-column label="姓名" align="center" prop="nickName" />
      <el-table-column label="院系" align="center" prop="deptName" />
      <el-table-column label="手机号码" align="center" prop="phone" width="120" />
      <el-table-column label="状态" align="center" width="80">
        <template #default="scope">
          <el-tag :type="scope.row.status === '0' ? 'success' : 'danger'">{{ scope.row.status === '0' ? '正常' : '停用' }}</el-tag>
        </template>
      </el-table-column>
      <el-table-column label="操作" align="center" width="160">
        <template #default="scope">
          <el-button link type="primary" icon="Edit" @click="handleUpdate(scope.row)" v-hasPermi="['teaching:admin:teacher:edit']">修改</el-button>
          <el-button link type="primary" icon="Delete" @click="handleDelete(scope.row)" v-hasPermi="['teaching:admin:teacher:remove']">删除</el-button>
        </template>
      </el-table-column>
    </el-table>

    <pagination v-show="total > 0" :total="total" v-model:page="queryParams.pageNum" v-model:limit="queryParams.pageSize" @pagination="getList" />

    <el-dialog :title="title" v-model="open" width="500px" append-to-body>
      <el-form :model="form" :rules="rules" ref="formRef" label-width="80px">
        <el-form-item label="工号" prop="username">
          <el-input v-model="form.username" placeholder="请输入工号" :disabled="form.userId != undefined" />
        </el-form-item>
        <el-form-item label="姓名" prop="nickName">
          <el-input v-model="form.nickName" placeholder="请输入姓名" />
        </el-form-item>
        <el-form-item label="归属院系" prop="deptId">
          <el-tree-select v-model="form.deptId" :data="deptOptions" :props="{ value: 'id', label: 'label', children: 'children' }" value-key="id" placeholder="请选择院系" check-strictly />
        </el-form-item>
        <el-form-item label="手机号码" prop="phone">
          <el-input v-model="form.phone" placeholder="请输入手机号码" maxlength="11" />
        </el-form-item>
        <el-form-item v-if="form.userId == undefined" label="密码" prop="password">
          <el-input v-model="form.password" placeholder="默认123456" type="password" show-password />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button type="primary" @click="submitForm">确 定</el-button>
        <el-button @click="open = false">取 消</el-button>
      </template>
    </el-dialog>
    <el-dialog title="教师导入" v-model="upload.open" width="400px" append-to-body>
      <div style="margin-bottom:12px;color:#999;font-size:13px;">
        Excel模板包含列：工号、姓名、院系、性别（可选）
      </div>
      <el-upload
        ref="uploadRef"
        :limit="1"
        accept=".xlsx,.xls"
        :action="upload.url"
        :headers="upload.headers"
        :auto-upload="false"
        :on-success="handleUploadSuccess"
        :on-error="handleUploadError"
        drag
      >
        <el-icon style="font-size:40px;color:#c0c4cc;"><UploadFilled /></el-icon>
        <div>将文件拖到此处，或<em>点击上传</em></div>
      </el-upload>
      <template #footer>
        <el-button @click="upload.open = false">取 消</el-button>
        <el-button type="primary" @click="submitUpload">确 定</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup name="TeachingAdminTeacher">
import { listTeacher, addTeacher, updateTeacher, delTeacher } from "@/api/teaching/admin";
import { deptTreeSelect } from "@/api/system/user";
import { getToken } from "@/utils/auth";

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
const uploadRef = ref(null);
const upload = reactive({
  open: false,
  url: import.meta.env.VITE_APP_BASE_API + '/teaching/admin/teacher/import',
  headers: { Authorization: "Bearer " + getToken() },
});

const data = reactive({
  form: {},
  queryParams: { pageNum: 1, pageSize: 10, nickName: undefined },
  rules: {
    username: [{ required: true, message: "工号不能为空", trigger: "blur" }],
    nickName: [{ required: true, message: "姓名不能为空", trigger: "blur" }]
  }
});
const { queryParams, form, rules } = toRefs(data);

function getDeptTree() {
  deptTreeSelect().then(res => { deptOptions.value = res.data; });
}

function getList() {
  loading.value = true;
  listTeacher(queryParams.value).then(res => {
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
  ids.value = selection.map(item => item.userId);
  multiple.value = !selection.length;
}

function reset() {
  form.value = { userId: undefined, username: undefined, nickName: undefined, deptId: undefined, phone: undefined, password: undefined };
  proxy.resetForm("formRef");
}

function handleAdd() {
  reset();
  getDeptTree();
  open.value = true;
  title.value = "新增教师";
}

function handleUpdate(row) {
  reset();
  getDeptTree();
  form.value = { ...row };
  open.value = true;
  title.value = "修改教师";
}

function submitForm() {
  proxy.$refs["formRef"].validate(valid => {
    if (valid) {
      if (form.value.userId != undefined) {
        updateTeacher(form.value).then(() => {
          proxy.$modal.msgSuccess("修改成功");
          open.value = false;
          getList();
        });
      } else {
        addTeacher(form.value).then(() => {
          proxy.$modal.msgSuccess("新增成功");
          open.value = false;
          getList();
        });
      }
    }
  });
}

function handleDelete(row) {
  const userIds = row.userId || ids.value.join(',');
  proxy.$modal.confirm("确认删除所选教师吗？").then(() => {
    return delTeacher(userIds);
  }).then(() => {
    getList();
    proxy.$modal.msgSuccess("删除成功");
  }).catch(() => {});
}

function handleImport() {
  upload.headers = { Authorization: "Bearer " + getToken() };
  upload.open = true;
}

function submitUpload() {
  uploadRef.value.submit();
}

function handleUploadSuccess(res) {
  upload.open = false;
  uploadRef.value.clearFiles();
  if (res.code === 200) {
    proxy.$modal.msgSuccess(`导入成功${res.data.success}条，失败${res.data.fail}条`);
    getList();
  } else {
    proxy.$modal.msgError(res.msg || "导入失败");
  }
}

function handleUploadError() {
  proxy.$modal.msgError("上传失败");
}

function handleExport() {
  proxy.download('teaching/admin/teacher/export', {}, `教师列表_${new Date().getTime()}.xlsx`);
}

getList();
</script>
