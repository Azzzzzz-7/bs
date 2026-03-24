<template>
  <div class="teacher-qualification">
    <el-skeleton v-if="loading" :rows="8" animated />

    <el-empty v-else-if="!hasQualification" description="暂无任教资质信息" />

    <template v-else>
      <el-alert title="任教资质与教学能力概览" type="info" :closable="false" show-icon />

      <el-descriptions :column="2" border class="qualification-desc">
        <el-descriptions-item label="姓名">{{ showText(current.name) }}</el-descriptions-item>
        <el-descriptions-item label="职称">{{ showText(current.title) }}</el-descriptions-item>
        <el-descriptions-item label="工号/账号">{{ showText(current.username) }}</el-descriptions-item>
        <el-descriptions-item label="所属院系">{{ showText(current.deptName) }}</el-descriptions-item>
        <el-descriptions-item label="手机号">{{ showText(current.phone) }}</el-descriptions-item>
        <el-descriptions-item label="邮箱">{{ showText(current.email) }}</el-descriptions-item>
        <el-descriptions-item label="性别">{{ genderLabel }}</el-descriptions-item>
        <el-descriptions-item label="账号状态">{{ statusLabel }}</el-descriptions-item>
        <el-descriptions-item label="账号创建时间">{{ showText(current.createTime) }}</el-descriptions-item>
        <el-descriptions-item label="最近登录时间">{{ showText(current.lastLoginTime, '暂无记录') }}</el-descriptions-item>
      </el-descriptions>

      <el-row :gutter="12" class="metrics-row">
        <el-col :span="6" :xs="12">
          <el-statistic title="累计学期" :value="safeNumber(current.totalSemesters)" />
        </el-col>
        <el-col :span="6" :xs="12">
          <el-statistic title="授课任务" :value="safeNumber(current.totalTasks)" />
        </el-col>
        <el-col :span="6" :xs="12">
          <el-statistic title="覆盖课程" :value="safeNumber(current.totalCourses)" />
        </el-col>
        <el-col :span="6" :xs="12">
          <el-statistic title="授课学生数" :value="safeNumber(current.totalStudents)" />
        </el-col>
      </el-row>

      <el-row :gutter="12" class="metrics-row">
        <el-col :span="6" :xs="12">
          <el-statistic title="已确认任务" :value="safeNumber(current.confirmedTasks)" />
        </el-col>
        <el-col :span="6" :xs="12">
          <el-statistic title="平均总评成绩" :value="formatScore(current.avgTotalScore)" />
        </el-col>
      </el-row>

      <div class="tags-row">
        <el-tag v-for="tag in abilityTags" :key="tag" type="success" effect="plain">{{ tag }}</el-tag>
      </div>
    </template>
  </div>
</template>

<script setup>
import { computed } from "vue";

const props = defineProps({
  loading: { type: Boolean, default: false },
  qualification: { type: Object, default: () => ({}) },
});

const current = computed(() => props.qualification || {});

const hasQualification = computed(() => Object.keys(current.value).length > 0);

const statusLabel = computed(() => {
  if (current.value.status === "0") {
    return "正常";
  }
  if (current.value.status === "1") {
    return "停用";
  }
  return "未知";
});

const genderLabel = computed(() => {
  if (current.value.sex === "0") {
    return "男";
  }
  if (current.value.sex === "1") {
    return "女";
  }
  return "未设置";
});

const abilityTags = computed(() => {
  const tags = [];
  const semesters = safeNumber(current.value.totalSemesters);
  const tasks = safeNumber(current.value.totalTasks);
  const students = safeNumber(current.value.totalStudents);

  if (semesters >= 2) {
    tags.push("跨学期授课经验");
  }
  if (tasks >= 3) {
    tags.push("多任务教学组织能力");
  }
  if (students >= 50) {
    tags.push("大班教学经验");
  }
  if (!tags.length) {
    tags.push("教学资质已备案");
  }
  return tags;
});

function showText(value, fallback = "未填写") {
  if (value === null || value === undefined || value === "") {
    return fallback;
  }
  return value;
}

function safeNumber(value) {
  const num = Number(value || 0);
  return Number.isFinite(num) ? num : 0;
}

function formatScore(value) {
  if (value === null || value === undefined || value === "") {
    return "--";
  }
  const num = Number(value);
  return Number.isFinite(num) ? num.toFixed(2) : "--";
}
</script>

<style scoped>
.qualification-desc {
  margin-top: 12px;
}

.metrics-row {
  margin-top: 16px;
}

.tags-row {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
  margin-top: 16px;
}
</style>
