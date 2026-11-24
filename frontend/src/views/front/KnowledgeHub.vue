<!-- Frontend Knowledge Base Hub - User-facing page -->
<template>
  <div class="knowledge-page">
    <div class="page-header">
      <div class="page-title-row">
        <span class="page-seal" aria-hidden="true">库</span>
        <div>
          <h2>考研知识库</h2>
          <p>上传并浏览你的考研资料（讲义、真题、笔记），按科目分类；问答助手会引用其中的内容回答。</p>
        </div>
      </div>
    </div>

    <!-- 资料范围：公共资料 / 我的笔记 -->
    <div class="scope-tabs">
      <button class="scope-tab" :class="{ active: docScope === 'public' }" @click="switchScope('public')">
        公共资料
      </button>
      <button class="scope-tab" :class="{ active: docScope === 'mine' }" @click="switchScope('mine')">
        我的笔记
      </button>
      <span class="scope-hint">{{ docScope === 'mine' ? '只有你能看到自己的笔记，提问时会与公共资料一起检索' : '管理员上传的真题与讲义，所有同学可见' }}</span>
    </div>

    <!-- 分类标签 + 搜索（分两行） -->
    <div class="toolbar">
      <div class="category-bar">
        <span
          class="cat-chip"
          :class="{ active: selectedCategories.length === 0 }"
          @click="selectedCategories = []"
        >全部</span>
        <span
          v-for="cat in categoryOptions"
          :key="cat.value"
          class="cat-chip"
          :class="catChipClass(cat.value)"
          @click="toggleCategory(cat.value)"
        >
          {{ getCategoryIcon(cat.value) }} {{ cat.label }}
          <span v-if="selectedCategories.includes(cat.value)" class="chip-check">✓</span>
        </span>
        <el-button
          v-if="selectedCategories.length > 0"
          class="clear-btn"
          size="small"
          text
          @click="clearCategories"
        >清除 ({{ selectedCategories.length }})</el-button>
      </div>
      <el-input
        v-model="searchKeyword"
        placeholder="搜索资料名称或内容..."
        clearable
        class="search-input"
        @input="handleSearch"
      >
        <template #prefix>
          <el-icon><Search /></el-icon>
        </template>
      </el-input>
    </div>

    <!-- 首次加载：骨架屏（刷新时仍走 v-loading 遮罩） -->
    <div v-if="loading && !guides.length" class="guide-grid" aria-busy="true" aria-label="资料加载中">
      <div v-for="i in 9" :key="'sk' + i" class="guide-card skel-card">
        <span class="skel-band"></span>
        <div class="skel-body">
          <span class="skel-line" style="width: 62%"></span>
          <span class="skel-line" style="width: 92%"></span>
          <span class="skel-line" style="width: 84%"></span>
          <span class="skel-line" style="width: 38%"></span>
        </div>
      </div>
    </div>

    <!-- 指南卡片网格 -->
    <div v-else class="guide-grid" v-loading="loading">
      <div
        v-for="guide in filteredGuides"
        :key="guide.document_id"
        class="guide-card"
        @click="openGuide(guide)"
      >
        <!-- 封面色块 + 图标（按科目的白色线性 SVG，配半透明圆环底） -->
        <div class="guide-cover" :class="coverClass(guide.category)">
          <span class="cover-icon" aria-hidden="true" v-html="coverIconSvg(guide.category)"></span>
        </div>

        <div class="guide-body">
          <div class="guide-title-row">
            <h3 class="guide-title" :title="displayName(guide)">{{ displayName(guide) }}</h3>
          </div>
          <p class="guide-desc">{{ cleanDescription(guide.content) }}</p>
          <div class="guide-meta">
            <el-tag size="small" :type="getCategoryType(guide.category)" effect="plain">
              {{ guide.category || 'general' }}
            </el-tag>
            <el-tag v-if="guide.sub_category && guide.sub_category !== guide.category" size="small" type="info" effect="plain">{{ guide.sub_category }}</el-tag>
            <template v-if="guide.page_count && guide.page_count > 0">
              <el-icon :size="12"><Document /></el-icon>
              <span>{{ guide.page_count }} 页</span>
            </template>
            <template v-else-if="guide.page && guide.page > 0">
              <span>第 {{ guide.page }} 页</span>
            </template>
            <span v-if="docScope === 'mine'" class="note-owner">我的笔记</span>
            <button v-if="docScope === 'mine'" class="note-delete" type="button" @click.stop="deleteNote(guide)">
              <el-icon :size="12"><Delete /></el-icon>删除
            </button>
          </div>
        </div>
      </div>
    </div>

    <!-- 我的笔记：上传入口 -->
    <div v-if="docScope === 'mine'" class="note-upload-bar">
      <input ref="noteFileInput" type="file" accept=".pdf,.docx,.doc,.txt,.md,.markdown" style="display:none" @change="onNoteFileChosen" />
      <el-button type="primary" :loading="noteUploading" @click="pickNoteFile">
        <el-icon><Plus /></el-icon>上传我的笔记
      </el-button>
      <span class="note-hint">支持 PDF / Word / TXT / MD，仅自己可见</span>
    </div>

    <!-- 空状态 -->
    <EmptyState v-if="!loading && filteredGuides.length === 0" :subject="emptySubject"
      :title="docScope === 'mine' ? '还没有个人笔记' : '知识库暂无资料'"
      :sub="docScope === 'mine' ? '点上方「上传我的笔记」，把自己整理的笔记喂给助手，提问时会与公共资料一起检索' : '上传讲义、真题或笔记（PDF / Word / TXT / MD），助手就能基于你的资料答疑'">
      <el-button v-if="isAdmin" type="primary" plain @click="router.push('/admin/knowledge-hub')">去上传资料</el-button>
      <el-button v-else type="primary" plain @click="router.push('/front/chat')">去问答大厅提问</el-button>
    </EmptyState>

    <!-- 加载更多 -->
    <div v-if="hasMore && filteredGuides.length > 0" class="load-more">
      <el-button :loading="loadingMore" plain @click="loadMore">
        {{ loadingMore ? '加载中…' : '加载更多' }}
      </el-button>
    </div>
    <p v-else-if="!loading && filteredGuides.length > 0" class="load-end">已加载全部 {{ total }} 份资料</p>

    <!-- 指南详情对话框 -->
    <el-dialog v-model="dialogVisible" :title="displayName(currentGuide)" width="900px" destroy-on-close>
      <div class="guide-detail">
        <div v-if="currentGuide?.category || currentGuide?.source_file" class="detail-meta">
          <el-tag v-if="currentGuide?.category" :type="getCategoryType(currentGuide.category)" effect="light">
            {{ currentGuide.category }}
          </el-tag>
          <el-tag v-if="currentGuide?.sub_category" type="info" effect="light">{{ currentGuide.sub_category }}</el-tag>
          <span v-if="currentGuide?.source_file" class="source-tag">📄 {{ currentGuide.source_file }}</span>
          <span v-if="currentGuide?.page_count" class="page-tag">共 {{ currentGuide.page_count }} 页</span>
        </div>
        <div v-loading="previewLoading" class="detail-loading-wrap">
          <el-alert v-if="previewError" type="error" :title="previewError" :closable="false" show-icon />
          <template v-else-if="previewInfo">
            <!-- PDF: iframe 直接渲染（隐藏浏览器查看器工具栏/缩略图，最大化预览区） -->
            <div v-if="previewInfo.preview_strategy === 'iframe'" class="pdf-preview-box">
              <iframe
                :src="pdfIframeSrc"
                class="pdf-iframe"
                title="文件预览"
                frameborder="0"
              ></iframe>
            </div>
            <!-- TXT/MD: 文本渲染 -->
            <div v-else-if="previewInfo.preview_strategy === 'text'" class="detail-content">
              <pre>{{ cleanTextContent(currentGuide?.preview_content || currentGuide?.content) }}</pre>
            </div>
            <!-- Word/Excel: 仅管理员可下载 -->
            <div v-else class="download-box">
              <el-icon :size="36"><Document /></el-icon>
              <p>该文件类型不支持在线预览</p>
              <el-button v-if="isAdmin" type="primary" tag="a" :href="downloadUrl" download>下载原文件</el-button>
              <p v-else class="no-download-tip">普通用户暂无下载权限</p>
            </div>
          </template>
        </div>
      </div>
      <template #footer>
        <el-button @click="dialogVisible = false">关闭</el-button>
        <el-button v-if="isAdmin && currentGuide?.source_file" @click="downloadPDF">下载原文件</el-button>
        <el-button type="primary" @click="applyToChat">去问答大厅提问</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup>
import { ref, computed, onMounted, onUnmounted } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage, ElMessageBox } from 'element-plus'
import { Document, Search, Plus, Delete } from '@element-plus/icons-vue'
import { knowledgeApi } from '@/api/knowledge'
import { useUserStore } from '@/pinia/userStore'

const router = useRouter()
const userStore = useUserStore()
const isAdmin = computed(() => userStore.userInfo?.role === 'admin')
const selectedCategories = ref([])
const searchKeyword = ref('')
const dialogVisible = ref(false)
const currentGuide = ref(null)
const guides = ref([])
const loading = ref(false)
const loadingMore = ref(false)
const page = ref(1)
const pageSize = 30
const total = ref(0)
const hasMore = ref(true)
const previewInfo = ref(null)
const previewError = ref('')
const previewLoading = ref(false)

// PDF 预览地址：隐藏浏览器 PDF 查看器的顶部工具栏与左侧缩略图，最大化内容区
const pdfIframeSrc = computed(() => {
  const raw = previewInfo.value?.file_url || ''
  const base = raw.split('#')[0]
  const page = currentGuide.value?.page
  return `${base}#toolbar=0&navpanes=0${page ? `&page=${page}` : ''}`
})

// 与 admin 上传端一致的分类选项
// 空状态插画主题：当前只筛了一科时用该科配色
const SUBJECT_KEY = { 政治: 'politics', 英语: 'english', 数学: 'math', 专业课: 'major' }
const emptySubject = computed(() =>
  selectedCategories.value.length === 1 ? (SUBJECT_KEY[selectedCategories.value[0]] || '') : ''
)

const categoryOptions = [
  { label: '政治', value: '政治' },
  { label: '英语', value: '英语' },
  { label: '数学', value: '数学' },
  { label: '专业课', value: '专业课' },
  { label: '通用', value: 'general' },
]
// 用于 radio-button 渲染（取 value）
const categories = computed(() => categoryOptions.map(c => c.value))

const downloadUrl = computed(() => {
  return currentGuide.value?.document_id
    ? knowledgeApi.getDownloadUrl(currentGuide.value.document_id)
    : ''
})

const filteredGuides = computed(() => {
  return guides.value.filter(g => {
    const matchCategory = selectedCategories.value.length === 0 || selectedCategories.value.includes(g.category)
    const matchSearch = !searchKeyword.value ||
      displayName(g).includes(searchKeyword.value) ||
      cleanRaw(g.content || '').includes(searchKeyword.value)
    return matchCategory && matchSearch
  })
})

// 展示名称：优先指南名；旧数据 guide_name 是 uuid 重命名后的 8 位 hex 编号，回退原文件名
const displayName = (doc) => {
  if (!doc) return '未命名文档'
  const name = doc.guide_name || ''
  const fileStem = (doc.source_file || '').replace(/\.[^.]+$/, '')
  if (/^[0-9a-f]{8}$/i.test(name)) return fileStem || '未命名文档'
  return name || fileStem || '未命名文档'
}

// 清除原始文本里的页面标记和多余空行
const cleanRaw = (text) => {
  if (!text) return ''
  return text
    .replace(/---\s*第\s*\d+\s*页\s*---/g, '')
    .replace(/\n{3,}/g, '\n\n')
    .trim()
}

// 卡片描述：过滤页面标记后截取前 120 字
const cleanDescription = (content) => {
  const cleaned = cleanRaw(content)
  if (!cleaned) return '暂无内容简介'
  return cleaned.length > 140 ? cleaned.slice(0, 140) + '...' : cleaned
}

// 详情文本：完整清理但保留段落结构
const cleanTextContent = (content) => {
  const cleaned = cleanRaw(content)
  // 按页面标记分段时，去掉标记但保留内容
  return cleaned
}

const getCategoryIcon = (cat) => {
  const icons = {
    '政治': '📗', '英语': '📘', '数学': '📐', '专业课': '📙', 'general': '📖',
  }
  return icons[cat] || '📄'
}

const catChipClass = (cat) => {
  if (!selectedCategories.value.includes(cat)) return []
  const t = getCategoryType(cat)
  return ['active', t ? `active-${t}` : 'active-']
}

const toggleCategory = (cat) => {
  const idx = selectedCategories.value.indexOf(cat)
  if (idx >= 0) selectedCategories.value.splice(idx, 1)
  else selectedCategories.value.push(cat)
  loadGuides(true)
}

const clearCategories = () => {
  selectedCategories.value = []
  loadGuides(true)
}

let searchTimer = null
const handleSearch = () => {
  clearTimeout(searchTimer)
  searchTimer = setTimeout(() => loadGuides(true), 300)
}

const coverClass = (cat) => {
  const cls = {
    '政治': 'cover-politics', '英语': 'cover-english', '数学': 'cover-math',
    '专业课': 'cover-major', 'general': 'cover-general',
  }
  return cls[cat] || 'cover-general'
}

// 封面图标：按科目区分（白色线性 SVG，配半透明圆环底），通用科目用书本
const SVG_OPEN = `<svg viewBox="0 0 48 48" width="34" height="34" fill="none" xmlns="http://www.w3.org/2000/svg">`
const SVG_CLOSE = `</svg>`
const BOOK_LINES = `
  <path d="M9 13c4-2 8-2 11 0v22c-3-2-7-2-11 0V13Z" stroke="#fff" stroke-width="2.4" stroke-linejoin="round"/>
  <path d="M39 13c-4-2-8-2-11 0v22c3-2 7-2 11 0V13Z" stroke="#fff" stroke-width="2.4" stroke-linejoin="round"/>
  <line x1="24" y1="12" x2="24" y2="36" stroke="#fff" stroke-width="2.4" stroke-linecap="round" opacity="0.85"/>
  <path d="M13 19h5M13 24h5M30 19h5M30 24h5" stroke="#fff" stroke-width="2" stroke-linecap="round" opacity="0.7"/>`

const COVER_ICONS = {
  // 政治：政府建筑（三角屋顶 + 三根柱子 + 台阶）
  '政治': `${SVG_OPEN}
    <path d="M24 7L6 19h36L24 7Z" stroke="#fff" stroke-width="2.2" stroke-linejoin="round"/>
    <line x1="14" y1="19" x2="14" y2="34" stroke="#fff" stroke-width="2.4" stroke-linecap="round"/>
    <line x1="24" y1="19" x2="24" y2="34" stroke="#fff" stroke-width="2.4" stroke-linecap="round"/>
    <line x1="34" y1="19" x2="34" y2="34" stroke="#fff" stroke-width="2.4" stroke-linecap="round"/>
    <line x1="10" y1="34" x2="38" y2="34" stroke="#fff" stroke-width="2.4" stroke-linecap="round"/>
    <line x1="8" y1="38" x2="40" y2="38" stroke="#fff" stroke-width="2.4" stroke-linecap="round"/>
  ${SVG_CLOSE}`,
  // 英语：对话气泡 + 字母 A（语言翻译）
  '英语': `${SVG_OPEN}
    <path d="M8 10h32a4 4 0 014 4v18a4 4 0 01-4 4H26l-8 7v-7H8a4 4 0 01-4-4V14a4 4 0 014-4Z" stroke="#fff" stroke-width="2.2" stroke-linejoin="round"/>
    <path d="M18 31L24 15l6 16" stroke="#fff" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round"/>
    <line x1="20.5" y1="26" x2="27.5" y2="26" stroke="#fff" stroke-width="2" stroke-linecap="round"/>
  ${SVG_CLOSE}`,
  // 数学：坐标轴 + 抛物线
  '数学': `${SVG_OPEN}
    <line x1="10" y1="40" x2="10" y2="6" stroke="#fff" stroke-width="2.2" stroke-linecap="round"/>
    <line x1="10" y1="40" x2="42" y2="40" stroke="#fff" stroke-width="2.2" stroke-linecap="round"/>
    <path d="M10 6l-2 4M10 6l2 4" stroke="#fff" stroke-width="1.6" stroke-linecap="round"/>
    <path d="M42 40l-4-2M42 40l-4 2" stroke="#fff" stroke-width="1.6" stroke-linecap="round"/>
    <path d="M14 34C18 20 26 13 38 14" stroke="#fff" stroke-width="2.6" stroke-linecap="round"/>
  ${SVG_CLOSE}`,
  // 专业课：显示器 + 代码括号
  '专业课': `${SVG_OPEN}
    <rect x="6" y="7" width="36" height="26" rx="3" stroke="#fff" stroke-width="2.2"/>
    <line x1="24" y1="33" x2="24" y2="40" stroke="#fff" stroke-width="2.2" stroke-linecap="round"/>
    <line x1="16" y1="40" x2="32" y2="40" stroke="#fff" stroke-width="2.2" stroke-linecap="round"/>
    <path d="M17 16l-4 6 4 6" stroke="#fff" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/>
    <path d="M31 16l4 6-4 6" stroke="#fff" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/>
    <line x1="27" y1="15" x2="21" y2="31" stroke="#fff" stroke-width="2" stroke-linecap="round"/>
  ${SVG_CLOSE}`,
  // 通用 / 默认：翻开的书
  'general': `${SVG_OPEN}${BOOK_LINES}${SVG_CLOSE}`,
}

const coverIconSvg = (cat) => COVER_ICONS[cat] || COVER_ICONS['general']

const getCategoryType = (cat) => {
  const types = {
    '政治': 'warning', '英语': 'primary', '数学': 'danger', '专业课': 'success', 'general': 'info',
  }
  return types[cat] || 'info'
}

const openGuide = async (guide) => {
  previewLoading.value = true
  previewError.value = ''
  previewInfo.value = null
  dialogVisible.value = true
  try {
    const [detail, fileInfo] = await Promise.all([
      knowledgeApi.getPreview(guide.document_id).catch(() => guide),
      knowledgeApi.getFilePreview(guide.document_id).catch(() => null),
    ])
    currentGuide.value = detail
    previewInfo.value = fileInfo
    if (!fileInfo) previewError.value = '无法加载文件预览信息'
  } catch (e) {
    currentGuide.value = guide
    previewError.value = e.message || '加载预览失败'
  } finally {
    previewLoading.value = false
  }
}

const downloadPDF = () => {
  if (currentGuide.value?.document_id) {
    window.open(knowledgeApi.getDownloadUrl(currentGuide.value.document_id), '_blank')
  }
}

const applyToChat = () => {
  const doc = currentGuide.value
  dialogVisible.value = false
  if (doc?.document_id) {
    router.push({
      path: '/front/chat',
      query: { doc: doc.document_id, guide: doc.guide_name || '' },
    })
  } else {
    router.push('/front/chat')
  }
}

// ---------- 资料范围：公共资料 / 我的笔记 ----------
const docScope = ref('public')
const noteUploading = ref(false)
const noteFileInput = ref(null)

function switchScope(scope) {
  if (docScope.value === scope) return
  docScope.value = scope
  loadGuides(true)
}

// 学生上传个人笔记（管理员在此 tab 上传即为公共资料，与后端 owner 规则一致）
function pickNoteFile() {
  noteFileInput.value?.click()
}

async function onNoteFileChosen(event) {
  const file = event.target.files?.[0]
  event.target.value = ''
  if (!file) return
  const category = selectedCategories.value[0] || 'general'
  noteUploading.value = true
  try {
    const fd = new FormData()
    fd.append('file', file)
    fd.append('category', ['政治', '英语', '数学', '专业课'].includes(category) ? category : 'general')
    const res = await knowledgeApi.uploadSingle(fd)
    ElMessage.success(`《${res.document?.guide_name || file.name}》已存入我的笔记，提问时会自动检索`)
    await loadGuides(true)
  } catch (e) {
    ElMessage.error(e.response?.data?.detail || '上传失败，请重试')
  } finally {
    noteUploading.value = false
  }
}

async function deleteNote(g) {
  try {
    await ElMessageBox.confirm(`确定删除笔记《${g.guide_name}》吗？删除后不可恢复。`, '删除笔记', { type: 'warning' })
  } catch { return }
  try {
    await knowledgeApi.deleteNote(g.document_id)
    ElMessage.success('笔记已删除')
    await loadGuides(true)
  } catch (e) {
    ElMessage.error(e.response?.data?.detail || '删除失败')
  }
}

const loadGuides = async (reset = true) => {
  if (reset) {
    page.value = 1
    guides.value = []
    hasMore.value = true
    loading.value = true
  } else {
    if (loadingMore.value || !hasMore.value) return
    loadingMore.value = true
  }
  try {
    const params = { page: page.value, page_size: pageSize, scope: docScope.value }
    if (selectedCategories.value.length) {
      params.category = selectedCategories.value.join(',')
    }
    if (searchKeyword.value.trim()) {
      params.keyword = searchKeyword.value.trim()
    }
    const res = await knowledgeApi.list(params)
    const items = res.items || []
    guides.value.push(...items)
    total.value = res.total || 0
    hasMore.value = guides.value.length < total.value
  } catch (e) {
    console.error('加载指南失败', e)
  } finally {
    loading.value = false
    loadingMore.value = false
  }
}

const loadMore = () => loadGuides(false)

const onScroll = () => {
  const doc = document.documentElement
  if (doc.scrollHeight - doc.scrollTop - doc.clientHeight < 320) loadMore()
}

onMounted(async () => {
  window.addEventListener('scroll', onScroll, { passive: true })
  await loadGuides(true)
  const docId = router.currentRoute.value.query.doc
  if (docId) {
    setTimeout(() => {
      const guide = guides.value.find(g => g.document_id === docId)
      if (guide) openGuide(guide)
    }, 500)
  }
})

onUnmounted(() => {
  window.removeEventListener('scroll', onScroll)
})
</script>

<style scoped lang="scss">
.knowledge-page {
  max-width: 1200px;
  margin: 0 auto;
  padding: 24px 4px;
}

.page-header {
  margin-bottom: 28px;

  .page-title-row {
    display: flex;
    align-items: center;
    gap: 14px;
  }

  .page-seal {
    flex: 0 0 auto;
    width: 46px;
    height: 46px;
    display: grid;
    place-items: center;
    border-radius: var(--radius-sm);
    background: var(--color-primary);
    color: var(--color-text-inverse);
    font-family: var(--font-serif);
    font-size: 22px;
    font-weight: var(--weight-semibold);
    box-shadow: none;
  }

  h2 { margin: 0 0 6px; font-size: 26px; color: var(--color-text-primary); }
  p { margin: 0; color: var(--color-text-secondary); font-size: 14px; }
}

.toolbar {
  display: flex;
  align-items: center;
  gap: 14px;
  flex-wrap: wrap;
  margin-bottom: 22px;

  .category-bar { flex: 1 1 auto; min-width: 0; }

  .search-input {
    width: 260px;
    flex: 0 0 260px;
    margin-left: auto;
  }

  .category-bar {
    display: flex;
    flex-wrap: wrap;
    gap: 10px;
  }
}

.cat-chip {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  padding: 7px 16px;
  font-size: 14px;
  font-weight: 500;
  color: var(--color-text-regular);
  background: var(--color-surface-muted);
  border: 1px solid var(--color-border);
  border-radius: var(--radius-pill);
  cursor: pointer;
  user-select: none;
  transition: all var(--motion-base) var(--ease-standard);

  .chip-check {
    margin-left: 2px;
    font-size: 12px;
    font-weight: 700;
  }

  &:hover {
    background: var(--color-primary-50);
    color: var(--color-primary-700);
    border-color: var(--color-primary-200);
  }

  &.active {
    background: linear-gradient(135deg, var(--color-primary), var(--color-primary-700));
    color: #fff;
    border-color: transparent;
    box-shadow: 0 4px 12px rgba(156, 58, 49, 0.30);
  }
}

.clear-btn {
  color: var(--color-text-secondary) !important;
  font-size: 13px;
  padding: 0 8px;

  &:hover { color: var(--color-danger) !important; text-decoration: underline; }
}

.guide-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(320px, 1fr));
  gap: 20px;
  min-height: 200px;
}

/* 资料范围 tab */
.scope-tabs {
  display: flex;
  align-items: center;
  gap: 8px;
  margin-bottom: 16px;
}
.scope-tab {
  padding: 7px 18px;
  border: 1px solid var(--color-border);
  border-radius: var(--radius-pill);
  background: var(--color-surface);
  color: var(--color-text-regular);
  font-size: 13.5px;
  cursor: pointer;
  transition: all var(--motion-fast) var(--ease-standard);
}
.scope-tab:hover { border-color: var(--color-primary-200); }
.scope-tab.active {
  background: var(--color-primary);
  border-color: var(--color-primary);
  color: var(--color-text-inverse);
}
.scope-hint {
  margin-left: 6px;
  font-size: 12px;
  color: var(--color-text-muted);
}

.note-upload-bar {
  display: flex;
  align-items: center;
  gap: 12px;
  padding: 12px 16px;
  margin-bottom: 18px;
  border: 1px dashed var(--color-primary-200);
  border-radius: var(--radius-md);
  background: var(--color-primary-50);
}
.note-hint { font-size: 12px; color: var(--color-text-muted); }
.note-owner {
  padding: 1px 8px;
  border: 1px solid var(--color-primary-200);
  border-radius: var(--radius-pill);
  color: var(--color-primary-700);
  font-size: 11px;
}
.note-delete {
  display: inline-flex;
  align-items: center;
  gap: 3px;
  margin-left: auto;
  border: none;
  background: none;
  color: var(--color-text-muted);
  font-size: 12px;
  cursor: pointer;
}
.note-delete:hover { color: var(--red-deep); }

/* 骨架卡 */
.skel-card { pointer-events: none; }
.skel-band { display: block; height: 4px; background: var(--color-surface-muted); }
.skel-body { padding: 18px 18px 16px; display: grid; gap: 12px; }
.skel-line {
  display: block;
  height: 12px;
  border-radius: var(--radius-xs);
  background: linear-gradient(90deg, var(--color-surface-muted) 25%, var(--color-surface-soft) 45%, var(--color-surface-muted) 65%);
  background-size: 200% 100%;
  animation: skel-wave 1.4s ease-in-out infinite;
}
@keyframes skel-wave { from { background-position: 120% 0; } to { background-position: -80% 0; } }

.guide-card {
  background: var(--color-surface);
  border-radius: var(--radius-md);
  border: 1px solid var(--color-border);
  overflow: hidden;
  cursor: pointer;
  transition: border-color var(--motion-base) var(--ease-standard), background-color var(--motion-base) var(--ease-standard);
  display: flex;
  flex-direction: column;
  box-shadow: none;

  &:hover {
    border-color: var(--color-border-strong);
    background: var(--color-surface-soft);
  }

  .guide-cover {
    height: 4px;
    flex: 0 0 4px;
    position: relative;

    .cover-icon { display: none; }
  }

  .cover-general       { background: linear-gradient(135deg, var(--gold), var(--gold-deep)); }
  .cover-politics      { background: linear-gradient(135deg, var(--color-primary), var(--color-primary-700)); }
  .cover-english       { background: linear-gradient(135deg, var(--blue), var(--blue-deep)); }
  .cover-math          { background: linear-gradient(135deg, var(--green), var(--green-deep)); }
  .cover-major         { background: linear-gradient(135deg, #5E564B, #3A342C); }

  .guide-body {
    padding: 18px 18px 16px;
    display: flex;
    flex-direction: column;
    flex: 1;
  }

  .guide-title-row {
    display: flex;
    justify-content: space-between;
    align-items: flex-start;
    margin-bottom: 8px;
  }

  .guide-title {
    margin: 0;
    font-size: 16px;
    font-weight: 600;
    color: var(--color-text-primary);
    line-height: 1.4;
    display: -webkit-box;
    -webkit-line-clamp: 2;
    -webkit-box-orient: vertical;
    overflow: hidden;
  }

  .guide-desc {
    margin: 0 0 14px;
    font-size: 13px;
    color: var(--color-text-secondary);
    line-height: 1.6;
    flex: 1;
    display: -webkit-box;
    -webkit-line-clamp: 3;
    -webkit-box-orient: vertical;
    overflow: hidden;
  }

  .guide-meta {
    display: flex;
    align-items: center;
    gap: 8px;
    font-size: 12px;
    color: var(--color-text-muted);
  }
}

/* 详情对话框 */
.guide-detail {
  .detail-meta {
    display: flex;
    gap: 12px;
    align-items: center;
    margin-bottom: 16px;
    font-size: 13px;
    color: var(--color-text-secondary);

    .source-tag, .page-tag {
      display: inline-flex;
      align-items: center;
      gap: 4px;
    }
  }

  .pdf-preview-box {
    border: 1px solid var(--color-border);
    border-radius: var(--radius-sm);
    overflow: hidden;
    background: var(--color-surface-soft);
  }

  .pdf-iframe {
    width: 100%;
    height: min(68vh, 640px);
    min-height: 420px;
    border: none;
    display: block;
  }

  .no-download-tip {
    margin: 4px 0 0;
    color: var(--color-text-tertiary);
    font-size: 13px;
  }

  .detail-content {
    pre {
      white-space: pre-wrap;
      word-break: break-word;
      background: var(--color-surface-soft);
      padding: 20px;
      border-radius: var(--radius-sm);
      max-height: 520px;
      overflow-y: auto;
      line-height: 1.85;
      font-size: 14px;
      color: var(--color-text-regular);
    }
  }

  .download-box {
    display: flex;
    flex-direction: column;
    align-items: center;
    justify-content: center;
    gap: 12px;
    height: 30vh;
    color: var(--color-text-muted);
  }

  .detail-loading-wrap { min-height: 400px; }
}

/* 响应式 */
.empty-hint { margin: -6px 0 14px; color: var(--color-text-secondary); font-size: 13px; }
.load-more { display: flex; justify-content: center; padding: 20px 0 4px; }
.load-end { text-align: center; color: var(--color-text-muted); font-size: 13px; padding: 18px 0 4px; }

@media (max-width: 768px) {
  .knowledge-page { padding: 16px 0; }
  .toolbar { flex-direction: column; align-items: stretch; }
  .toolbar .search-input { width: 100%; flex: 0 0 auto; margin-left: 0; }
  .guide-grid { grid-template-columns: 1fr; }
}
</style>
