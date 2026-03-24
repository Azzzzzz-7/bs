<template>
  <div class="teaching-history">
    <el-skeleton v-if="loading" :rows="10" animated />

    <el-empty v-else-if="!historyList.length" description="暂无授课历史记录" />

    <el-collapse v-else v-model="activeSemesters" class="history-collapse">
      <el-collapse-item
        v-for="semesterItem in historyList"
        :key="semesterItem.semester"
        :name="semesterItem.semester"
        :title="`${semesterItem.semester}（${semesterItem.taskCount || 0} 个任务）`"
      >
        <el-table :data="semesterItem.courses || []" border stripe size="small">
          <el-table-column prop="courseName" label="课程名称" min-width="180" />
          <el-table-column prop="courseCode" label="课程代码" width="120" />
          <el-table-column prop="deptName" label="开课院系" min-width="140" />
          <el-table-column prop="credit" label="学分" width="90" />
          <el-table-column prop="hours" label="学时" width="90" />
          <el-table-column prop="timeSlot" label="上课时间" min-width="150" />
          <el-table-column prop="location" label="授课地点" min-width="120" />
          <el-table-column prop="studentCount" label="学生人数" width="100" />
          <el-table-column label="平均成绩" width="100">
            <template #default="scope">
              {{ formatScore(scope.row.avgScore) }}
            </template>
          </el-table-column>
          <el-table-column label="确认状态" width="100">
            <template #default="scope">
              <el-tag :type="scope.row.confirmed ? 'success' : 'warning'" effect="plain">
                {{ scope.row.confirmed ? "已确认" : "待确认" }}
              </el-tag>
            </template>
          </el-table-column>
        </el-table>
      </el-collapse-item>
    </el-collapse>
  </div>
</template>

<script setup>
import { computed, ref, watch } from "vue";

const props = defineProps({
  loading: { type: Boolean, default: false },
  history: { type: Array, default: () => [] },
});

const historyList = computed(() => props.history || []);
const activeSemesters = ref([]);

watch(
  historyList,
  (list) => {
    activeSemesters.value = list.slice(0, 2).map((item) => item.semester);
  },
  { immediate: true, deep: true }
);

function formatScore(value) {
  if (value === null || value === undefined || value === "") {
    return "--";
  }
  const num = Number(value);
  return Number.isFinite(num) ? num.toFixed(2) : "--";
}
</script>

<style scoped>
.history-collapse {
  margin-top: 4px;
}
</style>
