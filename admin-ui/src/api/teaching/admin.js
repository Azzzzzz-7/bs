import request from '@/utils/request'

export function getAdminDashboard() {
  return request({ url: '/teaching/admin/dashboard', method: 'get' })
}

export function listTeacher(query) {
  return request({ url: '/teaching/admin/teacher', method: 'get', params: query })
}

export function addTeacher(data) {
  return request({ url: '/teaching/admin/teacher', method: 'post', data })
}

export function updateTeacher(data) {
  return request({ url: '/teaching/admin/teacher', method: 'put', data })
}

export function delTeacher(userId) {
  return request({ url: '/teaching/admin/teacher/' + userId, method: 'delete' })
}

export function getTeacherDetail(userId) {
  return request({ url: '/teaching/admin/teacher/' + userId, method: 'get' })
}

export function changeTeacherStatus(userId, status) {
  return request({
    url: '/teaching/admin/teacher/changeStatus',
    method: 'put',
    data: { userId, status }
  })
}

export function resetTeacherPwd(userId, password) {
  return request({
    url: '/teaching/admin/teacher/resetPwd',
    method: 'put',
    data: { userId, password }
  })
}

export function listStudent(query) {
  return request({ url: '/teaching/admin/student', method: 'get', params: query })
}

export function addStudent(data) {
  return request({ url: '/teaching/admin/student', method: 'post', data })
}

export function updateStudent(data) {
  return request({ url: '/teaching/admin/student', method: 'put', data })
}

export function delStudent(userId) {
  return request({ url: '/teaching/admin/student/' + userId, method: 'delete' })
}

export function getStudentDetail(userId) {
  return request({ url: '/teaching/admin/student/' + userId, method: 'get' })
}

export function changeStudentStatus(userId, status) {
  return request({
    url: '/teaching/admin/student/changeStatus',
    method: 'put',
    data: { userId, status }
  })
}

export function resetStudentPwd(userId, password) {
  return request({
    url: '/teaching/admin/student/resetPwd',
    method: 'put',
    data: { userId, password }
  })
}

export function listCourse(query) {
  return request({ url: '/teaching/admin/course', method: 'get', params: query })
}

export function addCourse(data) {
  return request({ url: '/teaching/admin/course', method: 'post', data })
}

export function updateCourse(data) {
  return request({ url: '/teaching/admin/course', method: 'put', data })
}

export function delCourse(id) {
  return request({ url: '/teaching/admin/course/' + id, method: 'delete' })
}

export function listCourseCategoryTree(query) {
  return request({ url: '/teaching/admin/course/category/tree', method: 'get', params: query })
}

export function listCourseCategory(query) {
  return request({ url: '/teaching/admin/course/category', method: 'get', params: query })
}

export function addCourseCategory(data) {
  return request({ url: '/teaching/admin/course/category', method: 'post', data })
}

export function updateCourseCategory(data) {
  return request({ url: '/teaching/admin/course/category', method: 'put', data })
}

export function delCourseCategory(id) {
  return request({ url: '/teaching/admin/course/category/' + id, method: 'delete' })
}

export function listTask(query) {
  return request({ url: '/teaching/admin/task', method: 'get', params: query })
}

export function addTask(data) {
  return request({ url: '/teaching/admin/task', method: 'post', data })
}

export function updateTask(data) {
  return request({ url: '/teaching/admin/task', method: 'put', data })
}

export function delTask(id) {
  return request({ url: '/teaching/admin/task/' + id, method: 'delete' })
}

export function assignTaskPlan(data) {
  return request({ url: '/teaching/admin/task/assign', method: 'post', data })
}

export function getTaskProgress(query) {
  return request({ url: '/teaching/admin/task/progress', method: 'get', params: query })
}

export function matchTaskTeacher(query) {
  return request({ url: '/teaching/admin/task/match-teacher', method: 'get', params: query })
}

export function reassignTask(data) {
  return request({ url: '/teaching/admin/task/reassign', method: 'post', data })
}

export function listAdminAdjustment(query) {
  return request({ url: '/teaching/admin/adjustment', method: 'get', params: query })
}

export function auditAdminAdjustment(id, data) {
  return request({ url: '/teaching/admin/adjustment/' + id + '/audit', method: 'post', data })
}

export function listNotice(query) {
  return request({ url: '/teaching/admin/notice', method: 'get', params: query })
}

export function addNotice(data) {
  return request({ url: '/teaching/admin/notice', method: 'post', data })
}

export function updateNotice(data) {
  return request({ url: '/teaching/admin/notice', method: 'put', data })
}

export function delNotice(id) {
  return request({ url: '/teaching/admin/notice/' + id, method: 'delete' })
}

export function getNotice(id) {
  return request({ url: '/teaching/admin/notice/' + id, method: 'get' })
}

export function getNoticeReadStats(id) {
  return request({ url: '/teaching/admin/notice/' + id + '/stats', method: 'get' })
}

export function publishNotice(id) {
  return request({ url: '/teaching/admin/notice/' + id + '/publish', method: 'put' })
}

export function autoSchedule(data) {
  return request({ url: '/teaching/admin/task/schedule', method: 'post', data })
}

export function suggestSchedule(data) {
  return request({ url: '/teaching/admin/task/schedule/suggest', method: 'post', data })
}

export function getSchedulePreference(query) {
  return request({ url: '/teaching/admin/task/schedule/preference', method: 'get', params: query })
}

export function saveSchedulePreference(data) {
  return request({ url: '/teaching/admin/task/schedule/preference', method: 'put', data })
}
