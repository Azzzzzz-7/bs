import request from '@/utils/request'

export function listMyCourse(query) {
  return request({
    url: '/teaching/student/mycourse',
    method: 'get',
    params: query
  })
}

export function getStudentDashboard() {
  return request({
    url: '/teaching/student/dashboard',
    method: 'get'
  })
}

export function listMyScore(query) {
  return request({
    url: '/teaching/student/myscore',
    method: 'get',
    params: query
  })
}

export function listAvailableCourse(query) {
  return request({
    url: '/teaching/student/available',
    method: 'get',
    params: query
  })
}

export function selectCourse(data) {
  return request({
    url: '/teaching/student/select',
    method: 'post',
    data: data
  })
}

export function listStudentHomework(query) {
  return request({
    url: '/teaching/student/homework',
    method: 'get',
    params: query
  })
}

export function submitStudentHomework(data) {
  return request({
    url: '/teaching/student/homework/submit',
    method: 'post',
    data: data,
    headers: {
      'Content-Type': 'multipart/form-data',
      repeatSubmit: false
    }
  })
}

export function listStudentMaterial(query) {
  return request({ url: '/teaching/student/material', method: 'get', params: query })
}

export function downloadMaterial(id) {
  return request({
    url: '/teaching/student/material/' + id + '/download',
    method: 'put',
    responseType: 'blob',
    headers: {
      repeatSubmit: false
    }
  })
}

export function listNotice(query) {
  return request({ url: '/teaching/student/notice', method: 'get', params: query })
}

export function getNoticeSummary() {
  return request({ url: '/teaching/student/notice/summary', method: 'get' })
}

export function readNotice(data) {
  return request({ url: '/teaching/student/notice/read', method: 'post', data })
}

export function getRecommendMaterial() {
  return request({ url: '/teaching/student/material/recommend', method: 'get' })
}

export function listStudentEvaluation(query) {
  return request({
    url: '/teaching/student/evaluation',
    method: 'get',
    params: query
  })
}

export function submitStudentEvaluation(data) {
  return request({
    url: '/teaching/student/evaluation',
    method: 'post',
    data
  })
}
