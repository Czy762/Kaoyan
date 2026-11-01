// SSE 流式对话（微信小程序版）
// 后端 /api/conversations/{id}/turns 以 text/event-stream 流式返回。
// 小程序 wx.request 支持 enableChunked + onChunkReceived 分块接收：
//   - 按字节累积，以 \n\n 为帧边界切分（0x0A 不会出现在 UTF-8 多字节字符内部，切分安全）
//   - 完整帧一次性 UTF-8 解码，避免跨块解码错乱
// 事件类型与 Web 端一致：accepted / token / clarification / warning / memory_candidate / completed / error
const config = require('../config')
const auth = require('./auth')

function ab2str(arrayBuffer) {
  const bytes = new Uint8Array(arrayBuffer)
  let str = ''
  const CHUNK = 0x8000
  for (let i = 0; i < bytes.length; i += CHUNK) {
    str += String.fromCharCode.apply(null, bytes.subarray(i, i + CHUNK))
  }
  try {
    return decodeURIComponent(escape(str))
  } catch (e) {
    return str
  }
}

function parseSseFrame(frame) {
  let event = 'message'
  const dataLines = []
  frame.split('\n').forEach((line) => {
    if (!line || line.startsWith(':')) return
    const idx = line.indexOf(':')
    const field = idx === -1 ? line : line.slice(0, idx)
    const value = idx === -1 ? '' : line.slice(idx + 1).replace(/^ /, '')
    if (field === 'event') event = value
    if (field === 'data') dataLines.push(value)
  })
  const raw = dataLines.join('\n')
  if (!raw) return { event, data: null }
  if (raw === '[DONE]') return { event: 'completed', data: { type: 'completed' } }
  try {
    return { event, data: JSON.parse(raw) }
  } catch (e) {
    return { event, data: { type: event, content: raw } }
  }
}

// path: '/conversations/xxx/turns'; body: 对话请求体
// options: { onEvent(type, data), onError(err), onFinally() }
// 返回 requestTask（可 task.abort() 中止）
function streamTurn(path, body, options) {
  const token = auth.getToken()
  let raw = new Uint8Array(0)
  let terminalEmitted = false

  function emitFrames() {
    while (true) {
      let idx = -1
      for (let i = 0; i + 1 < raw.length; i++) {
        if (raw[i] === 0x0a && raw[i + 1] === 0x0a) {
          idx = i
          break
        }
      }
      if (idx === -1) break
      const frameBytes = raw.slice(0, idx + 2)
      raw = raw.slice(idx + 2)
      const frame = ab2str(frameBytes).replace(/\r\n/g, '\n')
      const parsed = parseSseFrame(frame)
      if (!parsed.data) continue
      if (parsed.event === 'completed' || parsed.event === 'error') terminalEmitted = true
      if (options.onEvent) options.onEvent(parsed.event, parsed.data)
    }
  }

  const task = wx.request({
    url: config.API_BASE_URL.replace(/\/$/, '') + (path.startsWith('/') ? path : '/' + path),
    method: 'POST',
    data: body,
    enableChunked: true,
    responseType: 'arraybuffer',
    header: Object.assign(
      { 'Content-Type': 'application/json', Accept: 'text/event-stream' },
      token ? { Authorization: 'Bearer ' + token } : {}
    ),
    success(res) {
      if (res.statusCode >= 200 && res.statusCode < 300) {
        // 末尾可能没有 \n\n，兜底刷出剩余内容
        if (raw.length && !terminalEmitted) {
          const frame = ab2str(raw).replace(/\r\n/g, '\n')
          const parsed = parseSseFrame(frame)
          if (parsed.data && options.onEvent) options.onEvent(parsed.event, parsed.data)
        }
      } else if (res.statusCode === 401) {
        auth.clearToken()
        auth.redirectToLogin()
        if (options.onError) options.onError({ statusCode: 401, detail: '登录已过期，请重新登录' })
      } else {
        if (options.onError) options.onError({ statusCode: res.statusCode, detail: '对话请求失败(' + res.statusCode + ')' })
      }
      if (options.onFinally) options.onFinally()
    },
    fail(err) {
      if (err.errMsg && err.errMsg.indexOf('abort') > -1) {
        if (options.onError) options.onError({ aborted: true, statusCode: 0, detail: '已取消' })
      } else if (options.onError) {
        options.onError({ statusCode: 0, detail: err.errMsg || '网络错误，请检查后端服务' })
      }
      if (options.onFinally) options.onFinally()
    }
  })

  task.onChunkReceived((res) => {
    const chunk = res.data
    if (!chunk || !chunk.byteLength) return
    const next = new Uint8Array(raw.length + chunk.byteLength)
    next.set(raw, 0)
    next.set(new Uint8Array(chunk), raw.length)
    raw = next
    emitFrames()
  })

  return task
}

module.exports = { streamTurn }
