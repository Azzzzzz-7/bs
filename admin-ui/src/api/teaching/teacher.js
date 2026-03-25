import request from '@/utils/request'

export function getTeacherProfile() {
  return request({ url: '/teaching/teacher/profile', method: 'get' })
}

export function listMyTask(query) {
  return request({ url: '/teaching/teacher/task', method: 'get', params: query })
}

export function getTaskStudents(taskId, query) {
  return request({ url: '/teaching/teacher/task/' + taskId + '/student', method: 'get', params: query })
}

export function getTaskClassInfo(taskId, query) {
  return request({ url: '/teaching/teacher/task/' + taskId + '/classinfo', method: 'get', params: query })
}

export function submitScore(data) {
  return request({ url: '/teaching/teacher/score', method: 'post', data })
}

export function listHomework(query) {
  return request({ url: '/teaching/teacher/homework', method: 'get', params: query })
}

export function addHomework(data) {
  return request({ url: '/teaching/teacher/homework', method: 'post', data })
}

export function updateHomework(data) {
  return request({ url: '/teaching/teacher/homework', method: 'put', data })
}

export function delHomework(id) {
  return request({ url: '/teaching/teacher/homework/' + id, method: 'delete' })
}

export function getSubmissionList(homeworkId, query) {
  return request({ url: '/teaching/teacher/homework/' + homeworkId + '/submission', method: 'get', params: query })
}

export function gradeHomework(data) {
  return request({ url: '/teaching/teacher/homework/grade', method: 'post', data })
}

export function publishHomeworkResult(data) {
  return request({ url: '/teaching/teacher/homework/result', method: 'post', data })
}

export function listMaterial(query) {
  return request({ url: '/teaching/teacher/material', method: 'get', params: query })
}

export function uploadMaterial(data) {
  return request({ url: '/teaching/teacher/material', method: 'post', data, headers: { 'Content-Type': 'multipart/form-data' } })
}

export function delMaterial(id) {
  return request({ url: '/teaching/teacher/material/' + id, method: 'delete' })
}

export function listAdjustment(query) {
  return request({ url: '/teaching/teacher/adjustment', method: 'get', params: query })
}

export function addAdjustment(data) {
  return request({ url: '/teaching/teacher/adjustment', method: 'post', data })
}

export function listPlan(query) {
  return request({ url: '/teaching/teacher/plan', method: 'get', params: query })
}

export function uploadPlan(data) {
  return request({
    url: '/teaching/teacher/plan/upload',
    method: 'post',
    data,
    headers: { 'Content-Type': 'multipart/form-data' }
  })
}

export function addPlan(data) {
  return request({ url: '/teaching/teacher/plan', method: 'post', data })
}

export function listEvaluation(query) {
  return request({ url: '/teaching/teacher/evaluation', method: 'get', params: query })
}

export function listTeacherNotice(query) {
  return request({ url: '/teaching/teacher/notice', method: 'get', params: query })
}

export function readTeacherNotice(data) {
  return request({ url: '/teaching/teacher/notice/read', method: 'post', data })
}

export function getTeacherDashboard() {
  return request({ url: '/teaching/teacher/dashboard', method: 'get' })
}

export function getScoreStats(query) {
  return request({ url: '/teaching/teacher/score/stats', method: 'get', params: query })
}
