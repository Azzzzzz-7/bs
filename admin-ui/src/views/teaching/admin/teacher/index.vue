<template>
  <AccountManagePanel
    user-label="教师"
    username-label="工号"
    :permissions="permissions"
    :api="api"
    import-path="/teaching/admin/teacher/import"
    export-path="teaching/admin/teacher/export"
    export-prefix="教师列表"
  />
</template>

<script setup name="TeachingAdminTeacher">
import AccountManagePanel from '../account/AccountManagePanel.vue'
import {
  addTeacher,
  changeTeacherStatus,
  delTeacher,
  getTeacherDetail,
  listTeacher,
  resetTeacherPwd,
  updateTeacher
} from '@/api/teaching/admin'

const permissions = {
  add: 'teaching:admin:teacher:add',
  edit: 'teaching:admin:teacher:edit',
  remove: 'teaching:admin:teacher:remove',
  import: 'teaching:admin:teacher:import',
  export: 'teaching:admin:teacher:export',
  resetPwd: 'teaching:admin:teacher:resetPwd'
}

const api = {
  list: listTeacher,
  add: addTeacher,
  update: updateTeacher,
  remove: delTeacher,
  detail: getTeacherDetail,
  changeStatus: changeTeacherStatus,
  resetPwd: resetTeacherPwd
}
</script>
