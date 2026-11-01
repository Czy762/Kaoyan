// wx.request / wx.uploadFile 的 Promise 封装
// 统一：baseURL 拼接、Bearer token 注入、401 跳登录、错误 detail 提取
const config = require('../config')
const auth = require('./auth')

function fullUrl(path) {
  if (/^https?:\/\//i.test(path)) return path
  return config.API_BASE_URL.replace(/\/$/, '') + (path.startsWith('/') ? path : '/' + path)
}

function extractDetail(res) {
  const data = res.data || {}
  if (typeof data === 'string') {
    try {
      return JSON.parse(data).detail || '请求失败'
    } catch (e) {
      return '请求失败'
    }
  }
  const detail = data.detail
  if (typeof detail === 'string') return detail
  if (detail && detail.message) return detail.message
  if (detail && detail.conflicts && detail.conflicts.length) return detail.conflicts[0]
  return '请求失败，请稍后重试'
}

function request(options) {
  return new Promise((resolve, reject) => {
    const token = auth.getToken()
    const header = Object.assign(
      { 'Content-Type': 'application/json' },
      options.header || {},
      token ? { Authorization: 'Bearer ' + token } : {}
    )
    wx.request({
      url: fullUrl(options.url),
      method: options.method || 'GET',
      data: options.data,
      timeout: options.timeout || 30000,
      header,
      success(res) {
        if (res.statusCode >= 200 && res.statusCode < 300) {
          resolve(res.data)
        } else if (res.statusCode === 401) {
          auth.clearToken()
          auth.redirectToLogin()
          reject({ statusCode: 401, detail: '登录已过期，请重新登录' })
        } else {
          reject({ statusCode: res.statusCode, detail: extractDetail(res) })
        }
      },
      fail(err) {
        reject({ statusCode: 0, detail: err.errMsg || '网络错误，请检查后端服务' })
      }
    })
  })
}

// 文件上传（multipart/form-data），用于题目图片识别、对话附件等
function upload(options) {
  return new Promise((resolve, reject) => {
    const token = auth.getToken()
    wx.uploadFile({
      url: fullUrl(options.url),
      filePath: options.filePath,
      name: options.name || 'file',
      formData: options.formData || {},
      timeout: options.timeout || 60000,
      header: token ? { Authorization: 'Bearer ' + token } : {},
      success(res) {
        let data = {}
        try {
          data = JSON.parse(res.data)
        } catch (e) { /* ignore */ }
        if (res.statusCode >= 200 && res.statusCode < 300) {
          resolve(data)
        } else if (res.statusCode === 401) {
          auth.clearToken()
          auth.redirectToLogin()
          reject({ statusCode: 401, detail: '登录已过期，请重新登录' })
        } else {
          reject({ statusCode: res.statusCode, detail: (data && data.detail) || '上传失败' })
        }
      },
      fail(err) {
        reject({ statusCode: 0, detail: err.errMsg || '上传失败' })
      }
    })
  })
}

module.exports = { request, upload, fullUrl }
