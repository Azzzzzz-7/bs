<template>
  <AccountManagePanel
    user-label="学生"
    username-label="学号"
    :permissions="permissions"
    :api="api"
    import-path="/teaching/admin/student/import"
    export-path="teaching/admin/student/export"
    export-prefix="学生列表"
  />
</template>

<script setup name="TeachingAdminStudent">
import AccountManagePanel from '../account/AccountManagePanel.vue'
import {
  addStudent,
  changeStudentStatus,
  delStudent,
  listStudent,
  resetStudentPwd,
  updateStudent
} from '@/api/teaching/admin'

const permissions = {
  add: 'teaching:admin:student:add',
  edit: 'teaching:admin:student:edit',
  remove: 'teaching:admin:student:remove',
  import: 'teaching:admin:student:import',
  export: 'teaching:admin:student:export',
  resetPwd: 'teaching:admin:student:resetPwd'
}

const api = {
  list: listStudent,
  add: addStudent,
  update: updateStudent,
  remove: delStudent,
  changeStatus: changeStudentStatus,
  resetPwd: resetStudentPwd
}
</script>
