<template>
  <div class="app-container home-page">
    <AdminDashboardPanel v-if="showAdminDashboard" />
    <TeacherDashboardPanel v-else-if="showTeacherDashboard" />
    <StudentDashboardPanel v-else-if="showStudentDashboard" />
    <div v-else class="home-placeholder">
      <div class="home-title">\u9ad8\u6821\u6559\u5e08\u6559\u52a1\u5de5\u4f5c\u8f85\u52a9\u7cfb\u7edf</div>
      <div class="home-subtitle">\u6b22\u8fce\u56de\u6765\uff0c{{ userStore.name || '\u7528\u6237' }}</div>
    </div>
  </div>
</template>

<script setup>
import { computed } from 'vue'
import AdminDashboardPanel from '@/views/teaching/admin/dashboard/AdminDashboardPanel.vue'
import TeacherDashboardPanel from '@/views/teaching/teacher/dashboard/TeacherDashboardPanel.vue'
import StudentDashboardPanel from '@/views/teaching/student/dashboard/StudentDashboardPanel.vue'
import useUserStore from '@/store/modules/user'

const userStore = useUserStore()
const showAdminDashboard = computed(() =>
  userStore.permissions.includes('teaching:admin:dashboard') ||
  userStore.permissions.includes('*:*:*') ||
  userStore.roles.includes('superAdmin')
)
const showTeacherDashboard = computed(() => userStore.permissions.includes('teaching:teacher:dashboard'))
const showStudentDashboard = computed(() => userStore.permissions.includes('teaching:student:dashboard'))
</script>

<style scoped lang="scss">
.home-page {
  width: 100%;
  min-height: calc(100vh - 84px);
}

.home-placeholder {
  min-height: calc(100vh - 132px);
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  border-radius: 20px;
  background: linear-gradient(135deg, #f8fafc 0%, #eef5ff 100%);
  color: #1f2d3d;
}

.home-title {
  font-size: 36px;
  font-weight: 700;
  letter-spacing: 2px;
}

.home-subtitle {
  margin-top: 16px;
  font-size: 16px;
  color: #606266;
}
</style>
