<template>
  <div class="app-container">
    <el-form :model="queryParams" ref="queryRef" :inline="true" v-show="showSearch" label-width="76px">
      <el-form-item label="课程名" prop="name">
        <el-input v-model="queryParams.name" placeholder="请输入课程名称" clearable style="width: 200px" @keyup.enter="handleQuery" />
      </el-form-item>
      <el-form-item label="课程代码" prop="code">
        <el-input v-model="queryParams.code" placeholder="请输入课程代码" clearable style="width: 180px" @keyup.enter="handleQuery" />
      </el-form-item>
      <el-form-item label="状态" prop="status">
        <el-select
          v-model="queryParams.status"
          placeholder="全部"
          clearable
          style="width: 120px"
          @change="handleQuery"
          @clear="handleQuery"
        >
          <el-option label="开设" value="1" />
          <el-option label="停开" value="0" />
        </el-select>
      </el-form-item>
      <el-form-item label="课程分类" prop="category_id">
        <el-tree-select
          v-model="queryParams.category_id"
          :data="categoryOptions"
          :props="{ value: 'id', label: 'name', children: 'children' }"
          value-key="id"
          check-strictly
          clearable
          filterable
          @change="handleQuery"
          @clear="handleQuery"
          placeholder="请选择分类"
          style="width: 220px"
        />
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
      <el-col :span="2">
        <el-button
          type="warning"
          plain
          icon="Collection"
          @click="openCategoryManager"
          v-hasPermi="['teaching:admin:courseCategory:list']"
        >分类管理</el-button>
      </el-col>
      <right-toolbar v-model:showSearch="showSearch" @queryTable="getList"></right-toolbar>
    </el-row>

    <el-table v-loading="loading" :data="dataList" @selection-change="handleSelectionChange">
      <el-table-column type="selection" width="50" align="center" />
      <el-table-column label="课程代码" align="center" prop="code" width="140" />
      <el-table-column label="课程名称" align="center" prop="name" :show-overflow-tooltip="true" />
      <el-table-column label="学分" align="center" prop="credit" width="80" />
      <el-table-column label="学时" align="center" prop="hours" width="80" />
      <el-table-column label="分类" align="center" width="160">
        <template #default="scope">
          <span>{{ scope.row.category_name || scope.row.category || '-' }}</span>
        </template>
      </el-table-column>
      <el-table-column label="先修课程" align="center" prop="prerequisite" :show-overflow-tooltip="true" width="180" />
      <el-table-column label="适用专业" align="center" prop="major" :show-overflow-tooltip="true" width="160" />
      <el-table-column label="开课院系" align="center" prop="dept_name" />
      <el-table-column label="状态" align="center" width="80">
        <template #default="scope">
          <el-tag :type="scope.row.status === '1' ? 'success' : 'danger'">{{ scope.row.status === '1' ? '开设' : '停开' }}</el-tag>
        </template>
      </el-table-column>
      <el-table-column label="创建时间" align="center" prop="create_time" width="170" />
      <el-table-column label="操作" align="center" width="160">
        <template #default="scope">
          <el-button link type="primary" icon="Edit" @click="handleUpdate(scope.row)" v-hasPermi="['teaching:admin:course:edit']">修改</el-button>
          <el-button link type="primary" icon="Delete" @click="handleDelete(scope.row)" v-hasPermi="['teaching:admin:course:remove']">删除</el-button>
        </template>
      </el-table-column>
    </el-table>

    <pagination v-show="total > 0" :total="total" v-model:page="queryParams.pageNum" v-model:limit="queryParams.pageSize" @pagination="getList" />

    <el-dialog :title="title" v-model="open" width="560px" append-to-body>
      <el-form :model="form" :rules="rules" ref="formRef" label-width="90px">
        <el-form-item label="课程代码" prop="code">
          <el-input v-model="form.code" placeholder="请输入课程代码" />
        </el-form-item>
        <el-form-item label="课程名称" prop="name">
          <el-input v-model="form.name" placeholder="请输入课程名称" />
        </el-form-item>
        <el-row :gutter="12">
          <el-col :span="12">
            <el-form-item label="学分" prop="credit">
              <el-input-number v-model="form.credit" :min="0" :max="20" :precision="1" :step="0.5" style="width: 100%" />
            </el-form-item>
          </el-col>
          <el-col :span="12">
            <el-form-item label="学时" prop="hours">
              <el-input-number v-model="form.hours" :min="0" :max="300" :step="2" style="width: 100%" />
            </el-form-item>
          </el-col>
        </el-row>
        <el-form-item label="开课院系" prop="dept">
          <el-tree-select
            v-model="form.dept"
            :data="deptOptions"
            :props="{ value: 'id', label: 'label', children: 'children' }"
            value-key="id"
            placeholder="请选择院系"
            check-strictly
            filterable
          />
        </el-form-item>
        <el-form-item label="课程分类" prop="category_id">
          <el-tree-select
            v-model="form.category_id"
            :data="categoryOptions"
            :props="{ value: 'id', label: 'name', children: 'children' }"
            value-key="id"
            placeholder="请选择课程分类"
            check-strictly
            clearable
            filterable
          />
        </el-form-item>
        <el-form-item label="状态" prop="status">
          <el-radio-group v-model="form.status">
            <el-radio label="1">开设</el-radio>
            <el-radio label="0">停开</el-radio>
          </el-radio-group>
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

    <el-dialog title="课程分类管理" v-model="categoryOpen" width="980px" append-to-body>
      <el-form :model="categoryQueryParams" ref="queryCategoryRef" :inline="true" label-width="76px">
        <el-form-item label="分类名" prop="name">
          <el-input v-model="categoryQueryParams.name" placeholder="请输入分类名称" clearable style="width: 220px" @keyup.enter="handleCategoryQuery" />
        </el-form-item>
        <el-form-item label="状态" prop="status">
          <el-select
            v-model="categoryQueryParams.status"
            placeholder="全部"
            clearable
            style="width: 120px"
            @change="handleCategoryQuery"
            @clear="handleCategoryQuery"
          >
            <el-option label="启用" value="1" />
            <el-option label="停用" value="0" />
          </el-select>
        </el-form-item>
        <el-form-item>
          <el-button type="primary" icon="Search" @click="handleCategoryQuery">搜索</el-button>
          <el-button icon="Refresh" @click="resetCategoryQuery">重置</el-button>
        </el-form-item>
      </el-form>

      <el-row :gutter="10" class="mb8">
        <el-col :span="2">
          <el-button type="primary" plain icon="Plus" @click="handleAddCategory" v-hasPermi="['teaching:admin:courseCategory:add']">新增分类</el-button>
        </el-col>
      </el-row>

      <el-table v-loading="categoryLoading" :data="categoryList" row-key="id">
        <el-table-column label="编码" align="center" prop="code" width="140" />
        <el-table-column label="分类名称" align="center" prop="name" min-width="180" />
        <el-table-column label="父级分类" align="center" min-width="180">
          <template #default="scope">{{ scope.row.parent_name || '-' }}</template>
        </el-table-column>
        <el-table-column label="排序" align="center" prop="sort" width="80" />
        <el-table-column label="状态" align="center" width="90">
          <template #default="scope">
            <el-tag :type="scope.row.status === '1' ? 'success' : 'info'">{{ scope.row.status === '1' ? '启用' : '停用' }}</el-tag>
          </template>
        </el-table-column>
        <el-table-column label="备注" align="center" prop="remark" :show-overflow-tooltip="true" />
        <el-table-column label="操作" align="center" width="170">
          <template #default="scope">
            <el-button link type="primary" icon="Edit" @click="handleUpdateCategory(scope.row)" v-hasPermi="['teaching:admin:courseCategory:edit']">修改</el-button>
            <el-button link type="primary" icon="Delete" @click="handleDeleteCategory(scope.row)" v-hasPermi="['teaching:admin:courseCategory:remove']">删除</el-button>
          </template>
        </el-table-column>
      </el-table>

      <pagination
        v-show="categoryTotal > 0"
        :total="categoryTotal"
        v-model:page="categoryQueryParams.pageNum"
        v-model:limit="categoryQueryParams.pageSize"
        @pagination="getCategoryList"
      />
    </el-dialog>

    <el-dialog :title="categoryTitle" v-model="categoryFormOpen" width="520px" append-to-body>
      <el-form :model="categoryForm" :rules="categoryRules" ref="categoryFormRef" label-width="90px">
        <el-form-item label="分类编码" prop="code">
          <el-input v-model="categoryForm.code" placeholder="请输入分类编码" />
        </el-form-item>
        <el-form-item label="分类名称" prop="name">
          <el-input v-model="categoryForm.name" placeholder="请输入分类名称" />
        </el-form-item>
        <el-form-item label="父级分类">
          <el-tree-select
            v-model="categoryForm.parent_id"
            :data="categoryParentOptions"
            :props="{ value: 'id', label: 'name', children: 'children' }"
            value-key="id"
            placeholder="请选择父级分类"
            check-strictly
            clearable
            filterable
          />
        </el-form-item>
        <el-row :gutter="12">
          <el-col :span="12">
            <el-form-item label="状态" prop="status">
              <el-radio-group v-model="categoryForm.status">
                <el-radio label="1">启用</el-radio>
                <el-radio label="0">停用</el-radio>
              </el-radio-group>
            </el-form-item>
          </el-col>
          <el-col :span="12">
            <el-form-item label="排序" prop="sort">
              <el-input-number v-model="categoryForm.sort" :min="0" :max="999" style="width: 100%" />
            </el-form-item>
          </el-col>
        </el-row>
        <el-form-item label="备注">
          <el-input v-model="categoryForm.remark" type="textarea" :rows="3" placeholder="备注信息" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button type="primary" @click="submitCategoryForm">确 定</el-button>
        <el-button @click="categoryFormOpen = false">取 消</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup name="TeachingAdminCourse">
import {
  listCourse,
  addCourse,
  updateCourse,
  delCourse,
  listCourseCategoryTree,
  listCourseCategory,
  addCourseCategory,
  updateCourseCategory,
  delCourseCategory
} from "@/api/teaching/admin";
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
const categoryOptions = ref([]);

const categoryOpen = ref(false);
const categoryLoading = ref(false);
const categoryList = ref([]);
const categoryTotal = ref(0);
const categoryFormOpen = ref(false);
const categoryTitle = ref("");
const categoryParentOptions = ref([]);

const data = reactive({
  form: {},
  queryParams: { pageNum: 1, pageSize: 10, name: undefined, code: undefined, status: undefined, category_id: undefined },
  rules: {
    code: [{ required: true, message: "课程代码不能为空", trigger: "blur" }],
    name: [{ required: true, message: "课程名称不能为空", trigger: "blur" }],
    credit: [{ required: true, message: "学分不能为空", trigger: "blur" }],
    dept: [{ required: true, message: "开课院系不能为空", trigger: "change" }]
  },
  categoryQueryParams: { pageNum: 1, pageSize: 10, name: undefined, status: undefined },
  categoryForm: {},
  categoryRules: {
    code: [{ required: true, message: "分类编码不能为空", trigger: "blur" }],
    name: [{ required: true, message: "分类名称不能为空", trigger: "blur" }]
  }
});
const { queryParams, form, rules, categoryQueryParams, categoryForm, categoryRules } = toRefs(data);

function normalizeTreeData(list) {
  const rows = (list || []).map(item => ({
    ...item,
    parent_id: item.parent_id || 0
  }));
  return proxy.handleTree(rows, "id", "parent_id");
}

function getDeptTree() {
  deptTreeSelect().then(res => {
    deptOptions.value = res.data;
  });
}

function getCategoryTree(includeDisabled = true) {
  listCourseCategoryTree({ include_disabled: includeDisabled ? 1 : 0 }).then(res => {
    const tree = normalizeTreeData(res.data || []);
    categoryOptions.value = tree;
    categoryParentOptions.value = tree;
  });
}

function normalizeQueryValue(value) {
  if (Array.isArray(value)) {
    return value.length ? value[value.length - 1] : undefined;
  }
  if (value && typeof value === "object") {
    if (Object.prototype.hasOwnProperty.call(value, "id")) {
      return value.id;
    }
    if (Object.prototype.hasOwnProperty.call(value, "value")) {
      return value.value;
    }
  }
  return value;
}

function getList() {
  loading.value = true;
  const params = {
    ...queryParams.value,
    status: normalizeQueryValue(queryParams.value.status),
    category_id: normalizeQueryValue(queryParams.value.category_id)
  };
  listCourse(params).then(res => {
    loading.value = false;
    dataList.value = res.data.data;
    total.value = res.data.total;
  }).catch(() => {
    loading.value = false;
  });
}

function handleQuery() {
  queryParams.value.pageNum = 1;
  getList();
}

function resetQuery() {
  proxy.resetForm("queryRef");
  queryParams.value.status = undefined;
  queryParams.value.category_id = undefined;
  handleQuery();
}

function handleSelectionChange(selection) {
  ids.value = selection.map(item => item.id);
  multiple.value = !selection.length;
}

function reset() {
  form.value = {
    id: undefined,
    code: undefined,
    name: undefined,
    credit: 2.0,
    dept: undefined,
    status: "1",
    category_id: undefined,
    hours: 32,
    prerequisite: "",
    major: ""
  };
  proxy.resetForm("formRef");
}

function handleAdd() {
  reset();
  getDeptTree();
  getCategoryTree(true);
  open.value = true;
  title.value = "新增课程";
}

function handleUpdate(row) {
  reset();
  getDeptTree();
  getCategoryTree(true);
  form.value = {
    ...row,
    dept: row.dept,
    category: undefined,
    category_id: row.category_id || row.category_ref || undefined
  };
  open.value = true;
  title.value = "修改课程";
}

function submitForm() {
  proxy.$refs["formRef"].validate(valid => {
    if (!valid) {
      return;
    }
    const payload = {
      ...form.value,
      category_id: form.value.category_id || undefined
    };

    if (payload.id != undefined) {
      updateCourse(payload).then(() => {
        proxy.$modal.msgSuccess("修改成功");
        open.value = false;
        getList();
      });
      return;
    }

    addCourse(payload).then(() => {
      proxy.$modal.msgSuccess("新增成功");
      open.value = false;
      getList();
    });
  });
}

function handleDelete(row) {
  const delIds = row.id || ids.value.join(",");
  proxy.$modal.confirm("确认删除所选课程吗？").then(() => {
    return delCourse(delIds);
  }).then(() => {
    getList();
    proxy.$modal.msgSuccess("删除成功");
  }).catch(() => {});
}

function getCategoryList() {
  categoryLoading.value = true;
  listCourseCategory(categoryQueryParams.value).then(res => {
    categoryLoading.value = false;
    categoryList.value = res.data.data;
    categoryTotal.value = res.data.total;
  }).catch(() => {
    categoryLoading.value = false;
  });
}

function openCategoryManager() {
  categoryOpen.value = true;
  getCategoryList();
  getCategoryTree(true);
}

function handleCategoryQuery() {
  categoryQueryParams.value.pageNum = 1;
  getCategoryList();
}

function resetCategoryQuery() {
  proxy.resetForm("queryCategoryRef");
  handleCategoryQuery();
}

function resetCategoryForm() {
  categoryForm.value = {
    id: undefined,
    code: undefined,
    name: undefined,
    parent_id: undefined,
    status: "1",
    sort: 0,
    remark: ""
  };
  proxy.resetForm("categoryFormRef");
}

function handleAddCategory() {
  resetCategoryForm();
  getCategoryTree(true);
  categoryFormOpen.value = true;
  categoryTitle.value = "新增课程分类";
}

function handleUpdateCategory(row) {
  resetCategoryForm();
  getCategoryTree(true);
  categoryForm.value = {
    ...row,
    parent_id: row.parent_id || row.parent || undefined
  };
  categoryFormOpen.value = true;
  categoryTitle.value = "修改课程分类";
}

function submitCategoryForm() {
  proxy.$refs["categoryFormRef"].validate(valid => {
    if (!valid) {
      return;
    }
    const payload = {
      ...categoryForm.value,
      parent_id: categoryForm.value.parent_id || undefined
    };

    const callback = () => {
      categoryFormOpen.value = false;
      getCategoryList();
      getCategoryTree(true);
      getList();
    };

    if (payload.id != undefined) {
      updateCourseCategory(payload).then(() => {
        proxy.$modal.msgSuccess("修改成功");
        callback();
      });
      return;
    }

    addCourseCategory(payload).then(() => {
      proxy.$modal.msgSuccess("新增成功");
      callback();
    });
  });
}

function handleDeleteCategory(row) {
  proxy.$modal.confirm(`确认删除分类【${row.name}】吗？`).then(() => {
    return delCourseCategory(row.id);
  }).then(() => {
    proxy.$modal.msgSuccess("删除成功");
    getCategoryList();
    getCategoryTree(true);
    getList();
  }).catch(() => {});
}

getList();
getDeptTree();
getCategoryTree(true);
</script>
