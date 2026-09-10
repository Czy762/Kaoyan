<!-- 错题本 - 记录错题与错因，按复习节奏回看（本地存储） -->
<template>
  <div class="wrongbook-page">
    <div class="page-header">
      <h2>📓 错题本</h2>
      <p>记录做错的题与错因，定期回看；不懂的题直接去问答大厅问解析。</p>
    </div>

    <!-- 添加错题 -->
    <section class="add-card" aria-labelledby="add-title">
      <h3 id="add-title">添加错题</h3>
      <el-form :model="form" label-position="top" @submit.prevent>
        <div class="form-grid">
          <el-form-item label="科目">
            <el-select v-model="form.subject" placeholder="选择科目" class="full">
              <el-option v-for="s in subjects" :key="s" :label="s" :value="s" />
            </el-select>
          </el-form-item>
          <el-form-item label="错因">
            <el-select v-model="form.errorReason" placeholder="选择错因" class="full">
              <el-option v-for="r in reasons" :key="r" :label="r" :value="r" />
            </el-select>
          </el-form-item>
        </div>
        <el-form-item label="题目 / 知识点（简述）">
          <el-input v-model="form.question" type="textarea" :rows="2" resize="none" placeholder="例如：lim(x→0) (1-cosx)/x² 的值" />
        </el-form-item>
        <el-form-item label="我的错误答案（可选）">
          <el-input v-model="form.myAnswer" type="textarea" :rows="1" resize="none" placeholder="记录当时做错的原因或答案" />
        </el-form-item>
        <el-form-item>
          <el-button type="primary" :disabled="!form.question.trim() || !form.subject" @click="addItem">
            <el-icon><Plus /></el-icon>加入错题本
          </el-button>
        </el-form-item>
      </el-form>
    </section>

    <!-- 错题列表 -->
    <section class="list-section" aria-labelledby="list-title">
      <div class="list-head">
        <h3 id="list-title">错题列表（{{ filteredItems.length }}）</h3>
        <div class="filter-bar">
          <el-radio-group v-model="statusFilter" size="small">
            <el-radio-button label="">全部</el-radio-button>
            <el-radio-button label="未掌握">未掌握</el-radio-button>
            <el-radio-button label="复习中">复习中</el-radio-button>
            <el-radio-button label="已掌握">已掌握</el-radio-button>
          </el-radio-group>
          <el-select v-model="subjectFilter" placeholder="科目" size="small" clearable class="subject-filter">
            <el-option v-for="s in subjects" :key="s" :label="s" :value="s" />
          </el-select>
        </div>
      </div>

      <el-empty v-if="filteredItems.length === 0" description="还没有错题记录，加油做题吧" />

      <article v-for="item in filteredItems" :key="item.id" class="item-card" :class="item.status">
        <div class="item-main">
          <div class="item-top">
            <el-tag size="small" effect="plain" :type="subjectTagType(item.subject)">{{ item.subject }}</el-tag>
            <el-tag size="small" :type="statusTagType(item.status)" effect="light">{{ item.status }}</el-tag>
            <span class="item-time">{{ formatTime(item.created_at) }}</span>
          </div>
          <h4>{{ item.question }}</h4>
          <p v-if="item.myAnswer" class="item-answer">我的作答：{{ item.myAnswer }}</p>
          <div class="item-meta">
            <span>错因：{{ item.errorReason }}</span>
            <span>复习 {{ item.reviewCount }} 次</span>
          </div>
        </div>
        <div class="item-actions">
          <el-button size="small" text type="primary" @click="askExplain(item)">
            <el-icon><ChatDotRound /></el-icon>问解析
          </el-button>
          <el-button v-if="item.status !== '已掌握'" size="small" @click="markReviewing(item)">复习一次</el-button>
          <el-button v-if="item.status !== '已掌握'" size="small" type="success" plain @click="markMastered(item)">标记掌握</el-button>
          <el-button size="small" text type="danger" @click="removeItem(item.id)">
            <el-icon><Delete /></el-icon>
          </el-button>
        </div>
      </article>
    </section>
  </div>
</template>

<script setup>
import { computed, onMounted, reactive, ref } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import { ChatDotRound, Delete, Plus } from '@element-plus/icons-vue'

const router = useRouter()

const STORAGE_KEY = 'kaoyan_wrong_book'
const subjects = ['政治', '英语', '数学', '专业课']
const reasons = ['知识点薄弱', '粗心大意', '审题偏差', '方法不会', '时间不足', '计算错误', '其他']

const form = reactive({ subject: '', errorReason: '知识点薄弱', question: '', myAnswer: '' })
const items = ref([])
const statusFilter = ref('')
const subjectFilter = ref('')

const filteredItems = computed(() => items.value.filter(item => {
  const matchStatus = !statusFilter.value || item.status === statusFilter.value
  const matchSubject = !subjectFilter.value || item.subject === subjectFilter.value
  return matchStatus && matchSubject
}))

function load() {
  try {
    items.value = JSON.parse(localStorage.getItem(STORAGE_KEY) || '[]')
  } catch {
    items.value = []
  }
}

function save() {
  localStorage.setItem(STORAGE_KEY, JSON.stringify(items.value))
}

function addItem() {
  items.value.unshift({
    id: `wb-${Date.now()}`,
    subject: form.subject,
    errorReason: form.errorReason,
    question: form.question.trim(),
    myAnswer: form.myAnswer.trim(),
    status: '未掌握',
    reviewCount: 0,
    created_at: new Date().toISOString(),
  })
  save()
  form.question = ''
  form.myAnswer = ''
  ElMessage.success('已加入错题本')
}

function markReviewing(item) {
  item.reviewCount += 1
  item.status = '复习中'
  save()
  ElMessage.success('已记录一次复习')
}

function markMastered(item) {
  item.status = '已掌握'
  save()
  ElMessage.success('已标记掌握')
}

function removeItem(id) {
  items.value = items.value.filter(item => item.id !== id)
  save()
}

function askExplain(item) {
  router.push({ path: '/front/chat', query: { prompt: `这道题我不会，帮我讲讲思路和答案：${item.question}（${item.subject}）` } })
}

const formatTime = (iso) => iso ? new Date(iso).toLocaleDateString('zh-CN') : ''
const statusTagType = (s) => ({ 未掌握: 'danger', 复习中: 'warning', 已掌握: 'success' }[s] || 'info')
const subjectTagType = (s) => ({ 政治: 'warning', 英语: 'primary', 数学: 'danger', 专业课: 'success' }[s] || 'info')

onMounted(load)
</script>

<style scoped lang="scss">
.wrongbook-page { max-width: 980px; margin: 0 auto; }
.page-header { margin-bottom: var(--space-5); }
.page-header h2 { margin: 0; color: var(--color-text-primary); font-size: 24px; }
.page-header p { margin: 6px 0 0; color: var(--color-text-secondary); }

.add-card { padding: var(--space-5); border: 1px solid var(--color-border); border-radius: var(--radius-lg); background: var(--color-surface); box-shadow: var(--shadow-card); margin-bottom: var(--space-6); }
.add-card h3 { margin: 0 0 var(--space-4); color: var(--color-text-primary); font-size: 17px; }
.form-grid { display: grid; grid-template-columns: 1fr 1fr; gap: 0 var(--space-4); }
.full { width: 100%; }

.list-section { display: grid; gap: var(--space-3); }
.list-head { display: flex; align-items: center; justify-content: space-between; flex-wrap: wrap; gap: 12px; margin-bottom: var(--space-3); }
.list-head h3 { margin: 0; color: var(--color-text-primary); font-size: 17px; }
.filter-bar { display: flex; align-items: center; gap: 10px; }
.subject-filter { width: 110px; }

.item-card { display: flex; align-items: center; justify-content: space-between; gap: var(--space-4); padding: var(--space-4); border: 1px solid var(--color-border); border-radius: var(--radius-md); background: var(--color-surface); }
.item-card.已掌握 { opacity: 0.72; }
.item-main { min-width: 0; flex: 1; }
.item-top { display: flex; align-items: center; gap: 8px; margin-bottom: 8px; }
.item-time { color: var(--color-text-muted); font-size: 12px; margin-left: auto; }
.item-main h4 { margin: 0 0 6px; color: var(--color-text-primary); font-size: 15px; line-height: 1.55; }
.item-answer { margin: 0 0 6px; color: #b4552d; font-size: 13px; }
.item-meta { display: flex; gap: 16px; color: var(--color-text-secondary); font-size: 12px; }
.item-actions { display: flex; flex-wrap: wrap; align-items: center; justify-content: flex-end; gap: 6px; flex: 0 0 auto; }

@media (max-width: 720px) {
  .form-grid { grid-template-columns: 1fr; }
  .item-card { flex-direction: column; align-items: stretch; }
  .item-actions { justify-content: flex-start; }
}
</style>
