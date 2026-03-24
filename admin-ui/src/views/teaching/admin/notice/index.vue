<template>
  <div class="app-container">
    <el-form :model="queryParams" ref="queryRef" :inline="true" v-show="showSearch" label-width="68px">
      <el-form-item label="标题" prop="title">
        <el-input v-model="queryParams.title" placeholder="请输入标题" clearable style="width: 200px" @keyup.enter="handleQuery" />
      </el-form-item>
      <el-form-item label="类型" prop="type">
        <el-select v-model="queryParams.type" placeholder="请选择" clearable style="width: 140px">
          <el-option label="通知" value="1" />
          <el-option label="公告" value="2" />
          <el-option label="会议" value="3" />
        </el-select>
      </el-form-item>
      <el-form-item label="状态" prop="status">
        <el-select v-model="queryParams.status" placeholder="请选择" clearable style="width: 120px">
          <el-option label="草稿" value="0" />
          <el-option label="已发布" value="1" />
        </el-select>
      </el-form-item>
      <el-form-item>
        <el-button type="primary" icon="Search" @click="handleQuery">搜索</el-button>
        <el-button icon="Refresh" @click="resetQuery">重置</el-button>
      </el-form-item>
    </el-form>

    <el-row :gutter="10" class="mb8">
      <el-col :span="1.5">
        <el-button type="primary" plain icon="Plus" @click="handleAdd" v-hasPermi="['teaching:admin:notice:add']">新增</el-button>
      </el-col>
      <el-col :span="1.5">
        <el-button type="danger" plain icon="Delete" :disabled="multiple" @click="handleDelete" v-hasPermi="['teaching:admin:notice:remove']">删除</el-button>
      </el-col>
      <right-toolbar v-model:showSearch="showSearch" @queryTable="getList"></right-toolbar>
    </el-row>

    <el-table v-loading="loading" :data="dataList" @selection-change="handleSelectionChange">
      <el-table-column type="selection" width="50" align="center" />
      <el-table-column label="标题" align="center" prop="title" :show-overflow-tooltip="true" />
      <el-table-column label="类型" align="center" prop="type" width="80">
        <template #default="scope">
          <el-tag v-if="scope.row.type === '1'">通知</el-tag>
          <el-tag v-else-if="scope.row.type === '2'" type="success">公告</el-tag>
          <el-tag v-else-if="scope.row.type === '3'" type="warning">会议</el-tag>
        </template>
      </el-table-column>
      <el-table-column label="优先级" align="center" prop="priority" width="80">
        <template #default="scope">
          <el-tag v-if="scope.row.priority === 'L'" type="info">普通</el-tag>
          <el-tag v-else-if="scope.row.priority === 'M'" type="warning">紧急</el-tag>
          <el-tag v-else-if="scope.row.priority === 'H'" type="danger">特急</el-tag>
        </template>
      </el-table-column>
      <el-table-column label="接收院系" align="center" prop="dept_name" width="140">
        <template #default="scope">
          <span>{{ scope.row.dept_name || '全校' }}</span>
        </template>
      </el-table-column>
      <el-table-column label="状态" align="center" prop="status" width="80">
        <template #default="scope">
          <el-tag v-if="scope.row.status === '0'" type="info">草稿</el-tag>
          <el-tag v-else type="success">已发布</el-tag>
        </template>
      </el-table-column>
      <el-table-column label="阅读量" align="center" prop="read_count" width="80" />
      <el-table-column label="发布时间" align="center" prop="publish_time" width="180" />
      <el-table-column label="操作" align="center" width="220">
        <template #default="scope">
          <el-button v-if="scope.row.status === '0'" link type="primary" icon="Promotion" @click="handlePublish(scope.row)" v-hasPermi="['teaching:admin:notice:edit']">发布</el-button>
          <el-button link type="primary" icon="Edit" @click="handleUpdate(scope.row)" v-hasPermi="['teaching:admin:notice:edit']">修改</el-button>
          <el-button link type="primary" icon="Delete" @click="handleDelete(scope.row)" v-hasPermi="['teaching:admin:notice:remove']">删除</el-button>
        </template>
      </el-table-column>
    </el-table>

    <pagination v-show="total > 0" :total="total" v-model:page="queryParams.pageNum" v-model:limit="queryParams.pageSize" @pagination="getList" />

    <el-dialog :title="title" v-model="open" width="780px" append-to-body>
      <el-form :model="form" :rules="rules" ref="formRef" label-width="80px">
        <el-form-item label="标题" prop="title">
          <el-input v-model="form.title" placeholder="请输入标题" />
        </el-form-item>
        <el-row :gutter="20">
          <el-col :span="8">
            <el-form-item label="类型" prop="type">
              <el-select v-model="form.type" placeholder="请选择">
                <el-option label="通知" value="1" />
                <el-option label="公告" value="2" />
                <el-option label="会议" value="3" />
              </el-select>
            </el-form-item>
          </el-col>
          <el-col :span="8">
            <el-form-item label="优先级" prop="priority">
              <el-select v-model="form.priority" placeholder="请选择">
                <el-option label="普通" value="L" />
                <el-option label="紧急" value="M" />
                <el-option label="特急" value="H" />
              </el-select>
            </el-form-item>
          </el-col>
          <el-col :span="8">
            <el-form-item label="接收院系" prop="target_dept">
              <el-tree-select v-model="form.target_dept" :data="deptOptions" :props="{ value: 'id', label: 'label', children: 'children' }" value-key="id" placeholder="空=全校" clearable check-strictly />
            </el-form-item>
          </el-col>
        </el-row>
        <el-form-item label="内容" prop="content">
          <editor v-model="form.content" :min-height="192" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button type="primary" @click="submitForm">确 定</el-button>
        <el-button @click="open = false">取 消</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup name="TeachingAdminNotice">
import { listNotice, addNotice, updateNotice, delNotice, getNotice, publishNotice } from "@/api/teaching/admin";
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
  queryParams: { pageNum: 1, pageSize: 10, title: undefined, type: undefined, status: undefined },
  rules: {
    title: [{ required: true, message: "标题不能为空", trigger: "blur" }],
    type: [{ required: true, message: "请选择类型", trigger: "change" }]
  }
});
const { queryParams, form, rules } = toRefs(data);

function getDeptTree() {
  deptTreeSelect().then(res => { deptOptions.value = res.data; });
}

function getList() {
  loading.value = true;
  listNotice(queryParams.value).then(res => {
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
  form.value = { id: undefined, title: undefined, content: "", type: "1", priority: "L", target_dept: undefined, status: "0" };
  proxy.resetForm("formRef");
}

function handleAdd() {
  reset();
  getDeptTree();
  open.value = true;
  title.value = "新增通知";
}

function handleUpdate(row) {
  reset();
  getDeptTree();
  getNotice(row.id).then(res => {
    form.value = res.data;
    open.value = true;
    title.value = "修改通知";
  });
}

function submitForm() {
  proxy.$refs["formRef"].validate(valid => {
    if (valid) {
      if (form.value.id != undefined) {
        updateNotice(form.value).then(() => {
          proxy.$modal.msgSuccess("修改成功");
          open.value = false;
          getList();
        });
      } else {
        addNotice(form.value).then(() => {
          proxy.$modal.msgSuccess("新增成功");
          open.value = false;
          getList();
        });
      }
    }
  });
}

function handlePublish(row) {
  proxy.$modal.confirm('确认发布通知"' + row.title + '"吗？').then(() => {
    return publishNotice(row.id);
  }).then(() => {
    proxy.$modal.msgSuccess("发布成功");
    getList();
  }).catch(() => {});
}

function handleDelete(row) {
  const delIds = row.id || ids.value.join(',');
  proxy.$modal.confirm("确认删除所选通知吗？").then(() => {
    return delNotice(delIds);
  }).then(() => {
    getList();
    proxy.$modal.msgSuccess("删除成功");
  }).catch(() => {});
}

getList();
</script>
