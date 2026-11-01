import katex from 'katex'
import 'katex/dist/katex.min.css'

// 将消息中的 LaTeX 公式（$$...$$ 块级 / $...$ 行内）渲染为可读公式，
// 其余内容做 HTML 转义，保证安全且公式不乱码。
export function formatContentWithMath(content) {
  if (!content) return ''
  // 清理冗余引用标注：正文中《资料名》第X页（含“及 X 节”后缀）、末尾【来源】行
  const cleaned = content
    .replace(/《[^》]*》\s*第\s*[\d.]+\s*页[^\n，。；]*[。；]?/g, '')
    .replace(/【来源】[^\n]*/g, '')
    .replace(/[ \t]+\n/g, '\n')
    .replace(/\n{3,}/g, '\n\n')
    .replace(/^\n+/, '')   // 裁掉 LLM 输出正文前导空行（避免气泡顶部一大块空白）
    .replace(/\n+$/, '')   // 裁掉尾部多余空行
  const placeholders = []
  let raw = cleaned
    // 先提取块级公式
    .replace(/\$\$([\s\S]+?)\$\$/g, (m, math) => {
      placeholders.push({ math: math.trim(), display: true })
      return `\u0000MATH${placeholders.length - 1}\u0000`
    })
    // 再提取行内公式（单行，避免与货币符号冲突）
    .replace(/\$([^\$\n]+?)\$/g, (m, math) => {
      placeholders.push({ math: math.trim(), display: false })
      return `\u0000MATH${placeholders.length - 1}\u0000`
    })
  const escaped = raw
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/\n/g, '<br>')
  return escaped.replace(/\u0000MATH(\d+)\u0000/g, (m, idx) => {
    const item = placeholders[Number(idx)]
    if (!item) return ''
    try {
      return katex.renderToString(item.math, {
        displayMode: item.display,
        throwOnError: false,
        strict: false
      })
    } catch (e) {
      return item.math
    }
  })
}

export function formatDateTime(datetime) {
  if (!datetime) return ''
  const date = new Date(datetime)
  return date.toLocaleString('zh-CN', { hour12: false })
}

export function formatNumber(num, decimals = 1) {
  if (num === null || num === undefined) return '-'
  return parseFloat(num).toFixed(decimals)
}
