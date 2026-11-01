// 极简 Markdown -> HTML（供 rich-text 渲染）
// 覆盖：标题 / 粗体 / 斜体 / 行内代码 / 代码块 / 无序有序列表 / 引用 / 链接 / 表格 / 换行
// 先转义 HTML 特殊字符再应用格式，避免注入

function escapeHtml(s) {
  return String(s)
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;')
}

function inlineMd(s) {
  let out = escapeHtml(s)
  // 行内代码
  out = out.replace(/`([^`]+)`/g, '<code>$1</code>')
  // 加粗（先处理，避免与斜体冲突）
  out = out.replace(/\*\*([^*]+)\*\*/g, '<strong>$1</strong>')
  // 斜体：剩余的单星号成对
  out = out.replace(/\*([^*\n]+)\*/g, '<em>$1</em>')
  // 链接
  out = out.replace(/\[([^\]]+)\]\(([^)]+)\)/g, function (m, label, url) {
    if (/^(https?:|#|\/)/.test(url)) {
      return '<a href="' + url + '">' + label + '</a>'
    }
    return label + '（' + url + '）'
  })
  return out
}

function render(md) {
  if (!md) return ''
  const lines = String(md).split('\n')
  const out = []
  let inCode = false
  let codeBuf = []
  let listBuf = []
  let listOrdered = false
  let quoteBuf = []
  let lastPlain = null

  function flushList() {
    if (!listBuf.length) return
    const tag = listOrdered ? 'ol' : 'ul'
    out.push('<' + tag + '>')
    listBuf.forEach(function (item) { out.push('<li>' + item + '</li>') })
    out.push('</' + tag + '>')
    listBuf = []
  }

  function flushQuote() {
    if (!quoteBuf.length) return
    out.push('<blockquote>' + quoteBuf.join('<br/>') + '</blockquote>')
    quoteBuf = []
  }

  for (let i = 0; i < lines.length; i++) {
    const raw = lines[i]
    const s = raw.trim()

    if (s.startsWith('```')) {
      if (inCode) {
        out.push('<pre>' + codeBuf.map(escapeHtml).join('\n') + '</pre>')
        codeBuf = []
        inCode = false
      } else {
        flushList()
        flushQuote()
        inCode = true
      }
      continue
    }
    if (inCode) {
      codeBuf.push(raw)
      continue
    }

    if (!s) {
      flushList()
      flushQuote()
      lastPlain = null
      continue
    }

    // 标题
    const hm = s.match(/^(#{1,4})\s+(.*)$/)
    if (hm) {
      flushList()
      flushQuote()
      out.push('<h' + hm[1].length + '>' + inlineMd(hm[2]) + '</h' + hm[1].length + '>')
      lastPlain = null
      continue
    }

    // 引用
    if (s.startsWith('>')) {
      flushList()
      quoteBuf.push(inlineMd(s.slice(1).trim()))
      lastPlain = null
      continue
    }

    // 列表
    const lm = s.match(/^([-*+]|\d+\.)\s+(.*)$/)
    if (lm) {
      flushQuote()
      const ordered = lm[1].slice(-1) === '.'
      if (listBuf.length && ordered !== listOrdered) flushList()
      listOrdered = ordered
      listBuf.push(inlineMd(lm[2]))
      lastPlain = null
      continue
    }

    // 表格（简单支持）
    if (s.indexOf('|') > -1 && /^\s*\|?[\s:\-|]+\|?\s*$/.test(s) && lastPlain && lastPlain.indexOf('|') > -1) {
      const header = lastPlain
      const cols = header.split('|').map(function (c) { return c.trim() }).filter(Boolean)
      const rows = []
      while (i + 1 < lines.length) {
        const nr = lines[i + 1].trim()
        if (!nr.startsWith('|')) break
        const cells = nr.split('|').map(function (c) { return c.trim() }).filter(Boolean)
        rows.push(cells)
        i++
      }
      flushList()
      flushQuote()
      out.push('<table><thead><tr>' + cols.map(function (c) { return '<th>' + inlineMd(c) + '</th>' }).join('') + '</tr></thead><tbody>')
      rows.forEach(function (row) {
        out.push('<tr>' + row.map(function (c) { return '<td>' + inlineMd(c) + '</td>' }).join('') + '</tr>')
      })
      out.push('</tbody></table>')
      lastPlain = null
      continue
    }

    flushList()
    flushQuote()
    out.push('<p>' + inlineMd(raw) + '</p>')
    lastPlain = s
  }

  flushList()
  flushQuote()
  if (inCode && codeBuf.length) {
    out.push('<pre>' + codeBuf.map(escapeHtml).join('\n') + '</pre>')
  }
  return out.join('')
}

module.exports = { render, escapeHtml }
