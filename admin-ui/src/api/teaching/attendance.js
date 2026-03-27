import request from '@/utils/request'

function requestWithTrailingSlashFallback(config) {
  return request({ ...config, silentHttpStatus: [404] }).catch((error) => {
    if (error?.response?.status !== 404) {
      return Promise.reject(error)
    }

    const url = String(config?.url || '')
    if (!url || url.endsWith('/')) {
      return Promise.reject(error)
    }

    return request({ ...config, url: `${url}/`, silentHttpStatus: [404] })
  })
}

export function startSign(data) {
  return request({ url: '/teaching/teacher/attendance/start', method: 'post', data })
}

export function getSignState(query) {
  return requestWithTrailingSlashFallback({ url: '/teaching/teacher/attendance/start', method: 'get', params: query })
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

export function getStudentSignState(query) {
  return request({ url: '/teaching/student/attendance/state', method: 'get', params: query })
}

export function generateAttendanceQr(data) {
  return request({ url: '/teaching/teacher/attendance/qr/generate', method: 'post', data })
}

export function scanAttendanceQr(data) {
  return request({ url: '/teaching/student/attendance/qr/scan', method: 'post', data })
}

export function importAttendance(data) {
  return request({ url: '/teaching/teacher/attendance/import', method: 'post', data, headers: { 'Content-Type': 'multipart/form-data' } })
}

export function getAttendanceStats(query) {
  return request({ url: '/teaching/teacher/attendance/stats', method: 'get', params: query })
}

export function getAttendanceAnomalyAnalysis(query) {
  return requestWithTrailingSlashFallback({ url: '/teaching/teacher/attendance/anomaly-analysis', method: 'get', params: query })
}

export function getStudentAttendanceWarning(query) {
  return request({ url: '/teaching/student/attendance/warning', method: 'get', params: query })
}
