import axios from 'axios'
import { ElMessage } from 'element-plus'

const apiBaseUrl = import.meta.env.VITE_API_BASE_URL || '/api'

export const getAccessToken = () => localStorage.getItem('token') || ''

const request = axios.create({
  baseURL: apiBaseUrl,
  timeout: 30000
})

request.interceptors.request.use((config) => {
  const token = getAccessToken()
  if (token) config.headers.Authorization = `Bearer ${token}`
  return config
})

request.interceptors.response.use(
  response => response.data,
  error => {
    // 用户主动取消（AbortController）不视为错误，不弹全局错误提示
    if (axios.isCancel(error) || error.code === 'ERR_CANCELED') {
      return Promise.reject(error)
    }
    const status = error.response?.status
    const detail = error.response?.data?.detail

    if (status === 401) {
      localStorage.removeItem('token')
      localStorage.removeItem('user')
      localStorage.removeItem('userInfo')
      if (window.location.pathname !== '/login') window.location.assign('/login')
    } else if (status === 409) {
      const conflict = detail?.conflicts?.[0] || detail?.message || detail
      ElMessage.warning(typeof conflict === 'string' ? conflict : '数据版本已更新，请刷新后重试')
    } else if (status !== 422 && status !== 404) {
      ElMessage.error(typeof detail === 'string' ? detail : '请求失败，请稍后重试')
    }

    return Promise.reject(error)
  }
)

const absoluteApiUrl = (path) => {
  if (/^https?:\/\//i.test(path)) return path
  const normalizedBase = apiBaseUrl.replace(/\/$/, '')
  const normalizedPath = path.startsWith('/') ? path : `/${path}`
  return `${normalizedBase}${normalizedPath}`
}

const parseSseFrame = (frame) => {
  let event = 'message'
  const dataLines = []

  frame.split('\n').forEach((line) => {
    if (!line || line.startsWith(':')) return
    const separator = line.indexOf(':')
    const field = separator === -1 ? line : line.slice(0, separator)
    const value = separator === -1 ? '' : line.slice(separator + 1).replace(/^ /, '')
    if (field === 'event') event = value
    if (field === 'data') dataLines.push(value)
  })

  const raw = dataLines.join('\n')
  if (!raw) return { event, data: null }
  if (raw === '[DONE]') return { event: 'completed', data: { type: 'completed' } }

  try {
    const data = JSON.parse(raw)
    return { event: data.type || event, data }
  } catch {
    return { event, data: { type: event, content: raw } }
  }
}

export async function postSse(path, body, { signal, onEvent, headers = {} } = {}) {
  const token = getAccessToken()
  const response = await fetch(absoluteApiUrl(path), {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
      Accept: 'text/event-stream',
      ...(token ? { Authorization: `Bearer ${token}` } : {}),
      ...headers
    },
    body: JSON.stringify(body),
    signal
  })

  if (!response.ok) {
    let detail = `请求失败 (${response.status})`
    try {
      const payload = await response.json()
      detail = payload.detail?.message || payload.detail || detail
    } catch {
      // The status code still provides a useful fallback when the body is not JSON.
    }
    const error = new Error(typeof detail === 'string' ? detail : JSON.stringify(detail))
    error.status = response.status
    throw error
  }

  if (!response.body) throw new Error('当前浏览器不支持流式响应')

  const reader = response.body.getReader()
  const decoder = new TextDecoder('utf-8')
  let buffer = ''
  let terminalEvent = null

  while (true) {
    const { value, done } = await reader.read()
    buffer += decoder.decode(value || new Uint8Array(), { stream: !done }).replace(/\r\n/g, '\n')

    let boundary = buffer.indexOf('\n\n')
    while (boundary !== -1) {
      const frame = buffer.slice(0, boundary)
      buffer = buffer.slice(boundary + 2)
      if (frame.trim()) {
        const parsed = parseSseFrame(frame)
        if (parsed.event === 'completed' || parsed.event === 'error') terminalEvent = parsed
        onEvent?.(parsed.event, parsed.data)
      }
      boundary = buffer.indexOf('\n\n')
    }

    if (done) break
  }

  if (buffer.trim()) {
    const parsed = parseSseFrame(buffer)
    if (parsed.event === 'completed' || parsed.event === 'error') terminalEvent = parsed
    onEvent?.(parsed.event, parsed.data)
  }

  return terminalEvent?.data
}

export default request
