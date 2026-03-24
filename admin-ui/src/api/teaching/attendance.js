import request from '@/utils/request'

export function startSign(data) {
  return request({ url: '/teaching/teacher/attendance/start', method: 'post', data })
}

export function getSignState(query) {
  return request({ url: '/teaching/teacher/attendance/start', method: 'get', params: query })
}

export function listAttendance(query) {
  return request({ url: '/teaching/teacher/attendance/list', method: 'get', params: query })
}

export function updateAttendance(data) {
  return request({ url: '/teaching/teacher/attendance/list', method: 'put', data })
}

export function studentSign(data) {
  return request({ url: '/teaching/student/attendance/sign', method: 'post', data })
}

export function getMyAttendance(query) {
  return request({ url: '/teaching/student/attendance/log', method: 'get', params: query })
}

export function importAttendance(data) {
  return request({ url: '/teaching/teacher/attendance/import', method: 'post', data, headers: { 'Content-Type': 'multipart/form-data' } })
}

export function getAttendanceStats(query) {
  return request({ url: '/teaching/teacher/attendance/stats', method: 'get', params: query })
}
