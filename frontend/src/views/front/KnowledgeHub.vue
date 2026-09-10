<!-- Frontend Knowledge Base Hub - User-facing page -->
<template>
  <div class="knowledge-page">
    <div class="page-header">
      <h2>📚 营养指南库</h2>
      <p>卫健委发布的膳食营养指南，为个性化推荐提供专业依据</p>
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
          @click="selectedCategories = []"
        >清除 ({{ selectedCategories.length }})</el-button>
      </div>
      <el-input
        v-model="searchKeyword"
        placeholder="搜索指南名称或内容..."
        clearable
        class="search-input"
        @input="handleSearch"
      >
        <template #prefix>
          <el-icon><Search /></el-icon>
        </template>
      </el-input>
    </div>

    <!-- 指南卡片网格 -->
    <div class="guide-grid" v-loading="loading">
      <div
        v-for="guide in filteredGuides"
        :key="guide.document_id"
        class="guide-card"
        @click="openGuide(guide)"
      >
        <!-- 封面色块 + 图标 -->
        <div class="guide-cover" :class="coverClass(guide.category)">
          <span class="cover-icon">{{ getCategoryIcon(guide.category) }}</span>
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
            <template v-if="guide.page_count && guide.page_count > 0">
              <el-icon :size="12"><Document /></el-icon>
              <span>{{ guide.page_count }} 页</span>
            </template>
            <template v-else-if="guide.page && guide.page > 0">
              <span>第 {{ guide.page }} 页</span>
            </template>
          </div>
        </div>
      </div>
    </div>

    <!-- 空状态 -->
    <el-empty v-if="!loading && filteredGuides.length === 0" description="暂无指南数据" />

    <!-- 指南详情对话框 -->
    <el-dialog v-model="dialogVisible" :title="displayName(currentGuide)" width="900px" destroy-on-close>
      <div class="guide-detail">
        <div v-if="currentGuide?.category || currentGuide?.source_file" class="detail-meta">
          <el-tag v-if="currentGuide?.category" :type="getCategoryType(currentGuide.category)" effect="light">
            {{ currentGuide.category }}
          </el-tag>
          <span v-if="currentGuide?.source_file" class="source-tag">📄 {{ currentGuide.source_file }}</span>
          <span v-if="currentGuide?.page_count" class="page-tag">共 {{ currentGuide.page_count }} 页</span>
        </div>
        <div v-loading="previewLoading" class="detail-loading-wrap">
          <el-alert v-if="previewError" type="error" :title="previewError" :closable="false" show-icon />
          <template v-else-if="previewInfo">
            <!-- PDF: iframe 直接渲染 -->
            <div v-if="previewInfo.preview_strategy === 'iframe'" class="pdf-preview-box">
              <iframe
                :src="previewInfo.file_url + (currentGuide?.page ? `#page=${currentGuide.page}` : '')"
                class="pdf-iframe"
                title="文件预览"
                frameborder="0"
              ></iframe>
            </div>
            <!-- TXT/MD: 文本渲染 -->
            <div v-else-if="previewInfo.preview_strategy === 'text'" class="detail-content">
              <pre>{{ cleanTextContent(currentGuide?.preview_content || currentGuide?.content) }}</pre>
            </div>
            <!-- Word/Excel: 仅下载 -->
            <div v-else class="download-box">
              <el-icon :size="36"><Document /></el-icon>
              <p>该文件类型不支持在线预览</p>
              <el-button type="primary" tag="a" :href="downloadUrl" download>下载原文件</el-button>
            </div>
          </template>
        </div>
      </div>
      <template #footer>
        <el-button @click="dialogVisible = false">关闭</el-button>
        <el-button v-if="currentGuide?.source_file" @click="downloadPDF">下载原文件</el-button>
        <el-button type="primary" @click="applyToDiet">应用到膳食规划</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup>
import { ref, computed, onMounted } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import { Document, Search } from '@element-plus/icons-vue'
import { knowledgeApi } from '@/api/knowledge'

const router = useRouter()
const selectedCategories = ref([])
const searchKeyword = ref('')
const dialogVisible = ref(false)
const currentGuide = ref(null)
const guides = ref([])
const loading = ref(false)
const previewInfo = ref(null)
const previewError = ref('')
const previewLoading = ref(false)

// 与 admin 上传端一致的分类选项
const categoryOptions = [
  { label: '糖尿病',     value: '糖尿病' },
  { label: '高血压',     value: '高血压' },
  { label: '高脂血症',   value: '高脂血症' },
  { label: '痛风',       value: '痛风' },
  { label: '肥胖',       value: '肥胖' },
  { label: '慢性肾脏病', value: '慢性肾脏病' },
  { label: '肿瘤',       value: '肿瘤' },
  { label: '成人',       value: '成人' },
  { label: '儿童',       value: '儿童' },
  { label: '通用',       value: 'general' },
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
    '糖尿病': '💉', '高血压': '🩺', '高脂血症': '💊', '痛风': '🦴',
    '肥胖': '⚖️', '慢性肾脏病': '🫘', '肿瘤': '🩹',
    '成人': '🧑', '儿童': '👶', 'general': '📖',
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
}

const coverClass = (cat) => {
  const cls = {
    '糖尿病': 'cover-diabetes', '高血压': 'cover-hypertension',
    '高脂血症': 'cover-lipid', '痛风': 'cover-gout',
    '肥胖': 'cover-obesity', '慢性肾脏病': 'cover-kidney',
    '肿瘤': 'cover-tumor', '成人': 'cover-adult',
    '儿童': 'cover-child', 'general': 'cover-general',
  }
  return cls[cat] || 'cover-general'
}

const getCategoryType = (cat) => {
  const types = {
    '糖尿病': 'danger', '高血压': 'warning', '高脂血症': 'warning',
    '痛风': 'danger', '肥胖': 'success', '慢性肾脏病': 'danger',
    '肿瘤': 'danger', '成人': '', '儿童': 'success', 'general': 'info',
  }
  return types[cat] || 'info'
}

const handleSearch = () => { /* computed 已响应 */ }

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

const applyToDiet = () => {
  ElMessage.success('已将指南建议添加到当前对话上下文')
  dialogVisible.value = false
  router.push('/front/chat')
}

const loadGuides = async () => {
  loading.value = true
  try {
    const res = await knowledgeApi.list({ page: 1, page_size: 100 })
    guides.value = res.items || []
  } catch (e) {
    console.error('加载指南失败', e)
  } finally {
    loading.value = false
  }
}

onMounted(async () => {
  await loadGuides()
  const docId = router.currentRoute.value.query.doc
  if (docId) {
    setTimeout(() => {
      const guide = guides.value.find(g => g.document_id === docId)
      if (guide) openGuide(guide)
    }, 500)
  }
})
</script>

<style scoped lang="scss">
.knowledge-page {
  max-width: 1200px;
  margin: 0 auto;
  padding: 24px;
}

.page-header {
  margin-bottom: 28px;
  h2 { margin: 0 0 8px; font-size: 26px; color: #1f2937; }
  p { margin: 0; color: #6b7280; font-size: 14px; }
}

.toolbar {
  display: flex;
  flex-direction: column;
  gap: 16px;
  margin-bottom: 24px;

  .search-input {
    width: 100%;
    max-width: 420px;
    :deep(.el-input__wrapper) { border-radius: 10px; }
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
  color: #4b5563;
  background: #f3f4f6;
  border: 1px solid transparent;
  border-radius: 22px;
  cursor: pointer;
  user-select: none;
  transition: all 0.2s ease;

  .chip-check {
    margin-left: 2px;
    font-size: 12px;
    font-weight: 700;
  }

  &:hover {
    background: #e5e7eb;
    color: #111827;
  }

  &.active {
    background: #10b981;
    color: #fff;
    border-color: #10b981;
    box-shadow: 0 2px 8px rgba(16, 185, 129, 0.35);

    &.active-danger   { background: #ef4444; border-color: #ef4444; box-shadow: 0 2px 8px rgba(239, 68, 68, .35); }
    &.active-warning   { background: #f59e0b; border-color: #f59e0b; box-shadow: 0 2px 8px rgba(245, 158, 11, .35); }
    &.active-success   { background: #059669; border-color: #059669; box-shadow: 0 2px 8px rgba(5, 150, 105, .35); }
    &.active-info      { background: #6b7280; border-color: #6b7280; box-shadow: 0 2px 8px rgba(107, 114, 128, .35); }
    &.active-          { background: #3b82f6; border-color: #3b82f6; box-shadow: 0 2px 8px rgba(59, 130, 246, .35); }
  }
}

.clear-btn {
  color: #6b7280 !important;
  font-size: 13px;
  padding: 0 8px;

  &:hover { color: #ef4444 !important; text-decoration: underline; }
}

.guide-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(320px, 1fr));
  gap: 20px;
  min-height: 200px;
}

.guide-card {
  background: #fff;
  border-radius: 12px;
  border: 1px solid #e5e7eb;
  overflow: hidden;
  cursor: pointer;
  transition: all 0.25s ease;
  display: flex;
  flex-direction: column;

  &:hover {
    transform: translateY(-3px);
    box-shadow: 0 8px 24px rgba(0, 0, 0, 0.10);
    border-color: #6ee7b7;
  }

  .guide-cover {
    height: 92px;
    display: flex;
    align-items: center;
    justify-content: center;

    .cover-icon { font-size: 40px; }
  }

  .cover-general       { background: linear-gradient(135deg, #34d399, #10b981); }
  .cover-diabetes      { background: linear-gradient(135deg, #f87171, #ef4444); }
  .cover-hypertension  { background: linear-gradient(135deg, #fbbf24, #f59e0b); }
  .cover-lipid         { background: linear-gradient(135deg, #fbbf24, #d97706); }
  .cover-gout          { background: linear-gradient(135deg, #fb7185, #e11d48); }
  .cover-obesity       { background: linear-gradient(135deg, #34d399, #059669); }
  .cover-kidney        { background: linear-gradient(135deg, #a78bfa, #7c3aed); }
  .cover-tumor         { background: linear-gradient(135deg, #fca5a5, #b91c1c); }
  .cover-adult         { background: linear-gradient(135deg, #60a5fa, #2563eb); }
  .cover-child         { background: linear-gradient(135deg, #f0abfc, #d946ef); }

  .guide-body {
    padding: 16px 18px 18px;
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
    color: #1f2937;
    line-height: 1.4;
    display: -webkit-box;
    -webkit-line-clamp: 2;
    -webkit-box-orient: vertical;
    overflow: hidden;
  }

  .guide-desc {
    margin: 0 0 14px;
    font-size: 13px;
    color: #6b7280;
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
    color: #9ca3af;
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
    color: #6b7280;

    .source-tag, .page-tag {
      display: inline-flex;
      align-items: center;
      gap: 4px;
    }
  }

  .pdf-preview-box {
    border: 1px solid #e5e7eb;
    border-radius: 8px;
    overflow: hidden;
    background: #f9fafb;
  }

  .pdf-iframe {
    width: 100%;
    height: 560px;
    border: none;
    display: block;
  }

  .detail-content {
    pre {
      white-space: pre-wrap;
      word-break: break-word;
      background: #f9fafb;
      padding: 20px;
      border-radius: 8px;
      max-height: 520px;
      overflow-y: auto;
      line-height: 1.85;
      font-size: 14px;
      color: #374151;
    }
  }

  .download-box {
    display: flex;
    flex-direction: column;
    align-items: center;
    justify-content: center;
    gap: 12px;
    height: 30vh;
    color: #9ca3af;
  }

  .detail-loading-wrap { min-height: 400px; }
}

/* 响应式 */
@media (max-width: 768px) {
  .knowledge-page { padding: 16px; }
  .toolbar { flex-direction: column; align-items: stretch; }
  .toolbar .search-input { max-width: none; }
  .guide-grid { grid-template-columns: 1fr; }
}
</style>
