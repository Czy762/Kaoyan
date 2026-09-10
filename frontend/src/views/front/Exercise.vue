<!-- 真题刷题 - 按科目浏览真题资料 + 拍题问解析 -->
<template>
  <div class="exercise-page">
    <div class="page-header">
      <h2>✍️ 真题刷题</h2>
      <p>按科目浏览知识库中的真题与讲义资料；遇到不会的题，上传图片到问答大厅让助手讲解。</p>
    </div>

    <!-- 科目分类 -->
    <div class="toolbar">
      <div class="category-bar">
        <span
          class="cat-chip"
          :class="{ active: activeCategory === '' }"
          @click="activeCategory = ''"
        >全部</span>
        <span
          v-for="cat in categories"
          :key="cat"
          class="cat-chip"
          :class="{ active: activeCategory === cat }"
          @click="activeCategory = cat"
        >{{ catIcon(cat) }} {{ cat }}</span>
      </div>
      <el-input
        v-model="searchKeyword"
        placeholder="搜索题目或资料..."
        clearable
        class="search-input"
      >
        <template #prefix><el-icon><Search /></el-icon></template>
      </el-input>
    </div>

    <!-- 资料卡片 -->
    <div class="doc-grid" v-loading="loading">
      <article v-for="doc in filteredDocs" :key="doc.document_id" class="doc-card" @click="openDoc(doc)">
        <div class="doc-cover" :class="coverClass(doc.category)">
          <span class="cover-icon">{{ catIcon(doc.category) }}</span>
        </div>
        <div class="doc-body">
          <h3 class="doc-title" :title="displayName(doc)">{{ displayName(doc) }}</h3>
          <p class="doc-desc">{{ cleanDescription(doc.content) }}</p>
          <div class="doc-meta">
            <el-tag size="small" effect="plain" :type="tagType(doc.category)">{{ doc.category || 'general' }}</el-tag>
            <span v-if="doc.page_count">共 {{ doc.page_count }} 页</span>
            <span v-else-if="doc.page">第 {{ doc.page }} 页</span>
          </div>
        </div>
      </article>
    </div>

    <el-empty v-if="!loading && filteredDocs.length === 0" description="知识库还没有这类资料，先到知识库上传或导入" />

    <!-- 拍题入口 -->
    <section class="photo-section">
      <div class="photo-copy">
        <strong>遇到不会的题？</strong>
        <p>在问答大厅上传题目截图，多模态模型直接识别题干，先讲思路再给答案。</p>
      </div>
      <el-button type="primary" size="large" @click="router.push('/front/chat')">
        <el-icon><Camera /></el-icon>去问答大厅拍题
      </el-button>
    </section>

    <!-- 预览弹窗 -->
    <el-dialog v-model="dialogVisible" :title="displayName(currentDoc)" width="900px" destroy-on-close>
      <div class="guide-detail">
        <div v-if="currentDoc?.category || currentDoc?.source_file" class="detail-meta">
          <el-tag v-if="currentDoc?.category" effect="light">{{ currentDoc.category }}</el-tag>
          <span v-if="currentDoc?.source_file" class="source-tag">📄 {{ currentDoc.source_file }}</span>
        </div>
        <div v-loading="previewLoading" class="detail-loading-wrap">
          <el-alert v-if="previewError" type="error" :title="previewError" :closable="false" show-icon />
          <template v-else-if="previewInfo">
            <iframe
              v-if="previewInfo.preview_strategy === 'iframe'"
              :src="previewInfo.file_url + (currentDoc?.page ? `#page=${currentDoc.page}` : '')"
              class="pdf-iframe" title="文件预览" frameborder="0"
            ></iframe>
            <pre v-else-if="previewInfo.preview_strategy === 'text'" class="detail-content">{{ currentDoc?.preview_content || currentDoc?.content }}</pre>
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
        <el-button type="primary" @click="askAboutDoc">去问答大厅提问</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup>
import { computed, onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import { Camera, Document, Search } from '@element-plus/icons-vue'
import { knowledgeApi } from '@/api/knowledge'

const router = useRouter()
const activeCategory = ref('')
const searchKeyword = ref('')
const docs = ref([])
const loading = ref(false)
const dialogVisible = ref(false)
const currentDoc = ref(null)
const previewInfo = ref(null)
const previewError = ref('')
const previewLoading = ref(false)

const categories = ['政治', '英语', '数学', '专业课']

const filteredDocs = computed(() => docs.value.filter(doc => {
  const matchCategory = !activeCategory.value || doc.category === activeCategory.value
  const matchSearch = !searchKeyword.value ||
    displayName(doc).includes(searchKeyword.value) ||
    (doc.content || '').includes(searchKeyword.value)
  return matchCategory && matchSearch
}))

const downloadUrl = computed(() => currentDoc.value?.document_id
  ? knowledgeApi.getDownloadUrl(currentDoc.value.document_id)
  : '')

const displayName = (doc) => {
  if (!doc) return '未命名文档'
  const name = doc.guide_name || ''
  const fileStem = (doc.source_file || '').replace(/\.[^.]+$/, '')
  if (/^[0-9a-f]{8}$/i.test(name)) return fileStem || '未命名文档'
  return name || fileStem || '未命名文档'
}

const cleanDescription = (content) => {
  if (!content) return '暂无内容简介'
  const cleaned = String(content).replace(/---\s*第\s*\d+\s*页\s*---/g, '').replace(/\n{3,}/g, '\n\n').trim()
  return cleaned.length > 120 ? cleaned.slice(0, 120) + '...' : cleaned
}

const catIcon = (cat) => ({ 政治: '📗', 英语: '📘', 数学: '📐', 专业课: '📙' }[cat] || '📄')
const coverClass = (cat) => ({ 政治: 'cover-politics', 英语: 'cover-english', 数学: 'cover-math', 专业课: 'cover-major' }[cat] || 'cover-general')
const tagType = (cat) => ({ 政治: 'warning', 英语: 'primary', 数学: 'danger', 专业课: 'success' }[cat] || 'info')

async function openDoc(doc) {
  previewLoading.value = true
  previewError.value = ''
  previewInfo.value = null
  dialogVisible.value = true
  try {
    const [detail, fileInfo] = await Promise.all([
      knowledgeApi.getPreview(doc.document_id).catch(() => doc),
      knowledgeApi.getFilePreview(doc.document_id).catch(() => null),
    ])
    currentDoc.value = detail
    previewInfo.value = fileInfo
    if (!fileInfo) previewError.value = '无法加载文件预览信息'
  } catch (e) {
    currentDoc.value = doc
    previewError.value = e.message || '加载预览失败'
  } finally {
    previewLoading.value = false
  }
}

function askAboutDoc() {
  const name = displayName(currentDoc.value)
  dialogVisible.value = false
  router.push({ path: '/front/chat', query: { prompt: `请结合《${name}》给我讲一讲其中的重点题目和易错点` } })
}

async function loadDocs() {
  loading.value = true
  try {
    const res = await knowledgeApi.list({ page: 1, page_size: 200 })
    docs.value = res.items || []
  } catch (e) {
    console.error('加载资料失败', e)
  } finally {
    loading.value = false
  }
}

onMounted(loadDocs)
</script>

<style scoped lang="scss">
.exercise-page { max-width: 1100px; margin: 0 auto; }
.page-header { margin-bottom: var(--space-5); }
.page-header h2 { margin: 0; color: var(--color-text-primary); font-size: 24px; }
.page-header p { margin: 6px 0 0; color: var(--color-text-secondary); }

.toolbar { display: flex; flex-wrap: wrap; align-items: center; gap: 12px; margin-bottom: var(--space-5); }
.category-bar { display: flex; flex-wrap: wrap; gap: 8px; }
.cat-chip {
  padding: 7px 14px; border: 1px solid var(--color-border); border-radius: var(--radius-pill);
  background: #fff; color: var(--color-text-regular); cursor: pointer; font-size: 13px;
}
.cat-chip.active { background: var(--color-primary); border-color: var(--color-primary); color: #fff; }
.search-input { width: 260px; }

.doc-grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(300px, 1fr)); gap: var(--space-4); }
.doc-card { display: grid; grid-template-columns: 96px minmax(0, 1fr); border: 1px solid var(--color-border); border-radius: var(--radius-md); background: var(--color-surface); overflow: hidden; cursor: pointer; transition: box-shadow .2s, transform .2s; }
.doc-card:hover { box-shadow: var(--shadow-md); transform: translateY(-2px); }
.doc-cover { display: grid; place-items: center; font-size: 34px; color: #fff; }
.cover-politics { background: #c0392b; }
.cover-english { background: #2f6fd0; }
.cover-math { background: #0f9d8f; }
.cover-major { background: #7b5cd6; }
.cover-general { background: #8a97a5; }
.doc-body { padding: var(--space-4); min-width: 0; }
.doc-title { margin: 0 0 6px; font-size: 15px; color: var(--color-text-primary); overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.doc-desc { margin: 0 0 10px; color: var(--color-text-secondary); font-size: 13px; line-height: 1.6; display: -webkit-box; -webkit-line-clamp: 2; -webkit-box-orient: vertical; overflow: hidden; }
.doc-meta { display: flex; align-items: center; gap: 10px; color: var(--color-text-muted); font-size: 12px; }

.photo-section {
  margin-top: var(--space-6); padding: var(--space-5); display: flex; align-items: center; justify-content: space-between; gap: var(--space-4);
  border: 1px dashed var(--color-primary-300); border-radius: var(--radius-lg); background: var(--color-primary-50);
}
.photo-copy strong { color: var(--color-text-primary); font-size: 16px; }
.photo-copy p { margin: 5px 0 0; color: var(--color-text-secondary); font-size: 13px; }

.detail-meta { display: flex; flex-wrap: wrap; align-items: center; gap: 10px; margin-bottom: var(--space-4); }
.source-tag { color: var(--color-text-secondary); font-size: 13px; }
.detail-loading-wrap { min-height: 40vh; }
.pdf-iframe { width: 100%; height: 70vh; border: 0; }
.detail-content { white-space: pre-wrap; word-break: break-word; max-height: 70vh; overflow: auto; padding: 12px; background: #f7f9fb; border-radius: 4px; }
.download-box { display: flex; flex-direction: column; align-items: center; justify-content: center; gap: 12px; height: 30vh; color: var(--color-text-secondary); }

@media (max-width: 640px) {
  .doc-grid { grid-template-columns: 1fr; }
  .photo-section { flex-direction: column; align-items: stretch; text-align: center; }
}
</style>
