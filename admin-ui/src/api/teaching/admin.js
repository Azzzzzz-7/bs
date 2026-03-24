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

export function publishNotice(id) {
  return request({ url: '/teaching/admin/notice/' + id + '/publish', method: 'put' })
}

export function autoSchedule(data) {
  return request({ url: '/teaching/admin/task/schedule', method: 'post', data })
}
