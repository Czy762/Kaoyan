// 通用小工具
function pad(n) {
  return n < 10 ? '0' + n : '' + n
}

function formatTime(value) {
  if (!value) return ''
  const d = new Date(value)
  if (isNaN(d.getTime())) return String(value)
  const now = new Date()
  const sameDay = d.toDateString() === now.toDateString()
  const hm = pad(d.getHours()) + ':' + pad(d.getMinutes())
  if (sameDay) return hm
  if (d.getFullYear() === now.getFullYear()) {
    return (d.getMonth() + 1) + '-' + d.getDate() + ' ' + hm
  }
  return d.getFullYear() + '-' + (d.getMonth() + 1) + '-' + d.getDate()
}

function formatFullTime(value) {
  if (!value) return ''
  const d = new Date(value)
  if (isNaN(d.getTime())) return String(value)
  return d.getFullYear() + '-' + pad(d.getMonth() + 1) + '-' + pad(d.getDate()) + ' ' +
    pad(d.getHours()) + ':' + pad(d.getMinutes())
}

// 与 Web 端一致的对话 ID 生成
function createConversationId() {
  return 'conversation-' + Date.now() + '-' + Math.random().toString(36).slice(2, 8)
}

function showError(err, fallback) {
  const msg = (err && err.detail) || fallback || '操作失败，请稍后重试'
  wx.showToast({ title: String(msg).slice(0, 30), icon: 'none', duration: 2500 })
}

function showSuccess(title) {
  wx.showToast({ title: title || '成功', icon: 'success' })
}

module.exports = {
  formatTime,
  formatFullTime,
  createConversationId,
  showError,
  showSuccess
}
