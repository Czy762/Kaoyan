<!-- 我的题目本：上传题目 / 练习判分 / 错题复习 三合一，数据按用户隔离 -->
<template>
  <div class="exercise-page">
    <header class="page-header">
      <div class="page-title-row">
        <span class="page-seal" aria-hidden="true">题</span>
        <div>
          <h2>我的题目本</h2>
          <p>上传自己的题目、练习与错题统一管理，所有数据仅自己可见。</p>
        </div>
      </div>
    </header>

    <!-- 统计条 -->
    <section class="stats-bar">
      <button class="stat-item" :class="{ active: statFilter === '' }" @click="setStat('')">
        <span class="stat-num">{{ items.length }}</span>
        <span class="stat-label">全部题目</span>
      </button>
      <button class="stat-item" :class="{ active: statFilter === '未掌握' }" @click="setStat('未掌握')">
        <span class="stat-num stat-red">{{ countByStatus('未掌握') }}</span>
        <span class="stat-label">未掌握</span>
      </button>
      <button class="stat-item" :class="{ active: statFilter === '复习中' }" @click="setStat('复习中')">
        <span class="stat-num stat-gold">{{ countByStatus('复习中') }}</span>
        <span class="stat-label">复习中</span>
      </button>
      <button class="stat-item" :class="{ active: statFilter === '已掌握' }" @click="setStat('已掌握')">
        <span class="stat-num stat-green">{{ countByStatus('已掌握') }}</span>
        <span class="stat-label">已掌握</span>
      </button>
      <button class="stat-item" :class="{ active: statFilter === 'due' }" @click="setStat('due')">
        <span class="stat-num stat-gold">{{ dueCount }}</span>
        <span class="stat-label">今日待复习</span>
      </button>
    </section>

    <el-tabs v-model="tab" class="main-tabs">
      <!-- ============ 我的题目列表 ============ -->
      <el-tab-pane label="我的题目" name="list">
        <div class="toolbar">
          <el-select v-model="statusFilter" placeholder="状态" clearable size="default" class="filter-select">
            <el-option v-for="s in statuses" :key="s" :label="s" :value="s" />
          </el-select>
          <el-select v-model="subjectFilter" placeholder="科目" clearable class="filter-select">
            <el-option v-for="s in subjects" :key="s" :label="s" :value="s" />
          </el-select>
          <el-select v-model="sourceFilter" placeholder="来源" clearable class="filter-select">
            <el-option label="上传 / 录入" value="upload" />
            <el-option label="练习错题" value="practice" />
          </el-select>
          <el-input v-model="searchKeyword" placeholder="搜索题干..." clearable class="search-input">
            <template #prefix><el-icon><Search /></el-icon></template>
          </el-input>
          <el-button type="primary" plain @click="tab = 'upload'">
            <el-icon><Plus /></el-icon>上传题目
          </el-button>
        </div>

        <div v-if="loading && !items.length" class="list-wrap" aria-busy="true" aria-label="题目加载中">
          <div v-for="i in 4" :key="'sk' + i" class="skel-row">
            <span class="skel-line" style="width: 18%"></span>
            <span class="skel-line" style="width: 76%"></span>
            <span class="skel-line" style="width: 46%"></span>
          </div>
        </div>
        <div v-else v-loading="loading" class="list-wrap">
          <EmptyState v-if="!loading && filteredItems.length === 0" :subject="emptySubject" title="题目本还是空的" sub="上传或录入几道题目，答错的会自动进这里复习">
            <el-button type="primary" plain @click="tab = 'upload'">去录入第一道题</el-button>
          </EmptyState>
          <article v-for="item in filteredItems" :key="item.id" class="item-card" :class="item.status">
            <div class="item-top">
              <el-tag size="small" effect="plain" :type="subjectTagType(item.subject)">{{ item.subject }}</el-tag>
              <el-tag size="small" effect="light" :type="statusTagType(item.status)">{{ item.status }}</el-tag>
              <el-tag size="small" effect="plain" type="info">{{ sourceLabel(item.source) }}</el-tag>
              <span class="item-time">{{ formatTime(item.created_at) }}</span>
            </div>

            <h4 class="q-stem" v-html="renderMath(item.question_text)"></h4>

            <div v-if="item.options && Object.keys(item.options).length" class="q-options readonly">
              <p v-for="(text, key) in item.options" :key="key" class="opt-line">{{ key }}. {{ text }}</p>
            </div>
            <el-image
              v-if="item.image_url"
              :src="item.image_url"
              :preview-src-list="[item.image_url]"
              preview-teleported
              fit="cover"
              class="q-image"
            />

            <div class="q-detail">
              <p v-if="item.correct_answer" class="detail-line">正确答案：<b>{{ item.correct_answer }}</b></p>
              <p v-if="item.user_answer" class="detail-line">我的作答：{{ item.user_answer }}</p>
              <p v-if="item.analysis" class="detail-line analysis" v-html="renderMath(item.analysis)"></p>
            </div>

            <div class="item-meta">
              <span v-if="item.knowledge_points?.length">知识点：{{ item.knowledge_points.join(' / ') }}</span>
              <span v-if="item.error_reason">错因：{{ item.error_reason }}</span>
              <span>复习 {{ item.review_count }} 次</span>
              <span v-if="item.next_review_at" class="next-review">下次复习：{{ formatTime(item.next_review_at) }}</span>
            </div>

            <div class="item-actions">
              <el-button v-if="item.status !== '已掌握'" size="small" @click="reviewOnce(item)">
                <el-icon><Refresh /></el-icon>复习一次
              </el-button>
              <el-button v-if="item.status !== '已掌握'" size="small" type="success" plain @click="markMastered(item)">标记掌握</el-button>
              <el-button size="small" text type="primary" :loading="analyzingId === item.id" @click="analyzeItem(item)">
                <el-icon><MagicStick /></el-icon>AI 分析
              </el-button>
              <el-button size="small" text type="primary" @click="askExplain(item)">
                <el-icon><ChatDotRound /></el-icon>问解析
              </el-button>
              <el-button size="small" text type="danger" @click="removeItem(item.id)">
                <el-icon><Delete /></el-icon>
              </el-button>
            </div>
          </article>
        </div>
      </el-tab-pane>

      <!-- ============ 上传题目 ============ -->
      <el-tab-pane label="上传题目" name="upload">
        <section class="upload-card">
          <div class="upload-head">
            <h3>添加题目到我的题目本</h3>
            <el-radio-group v-model="uploadMode" size="small">
              <el-radio-button label="image">📷 拍照 / 截图识别</el-radio-button>
              <el-radio-button label="manual">✍️ 手动录入</el-radio-button>
            </el-radio-group>
          </div>

          <!-- 图片识别 -->
          <template v-if="uploadMode === 'image'">
            <el-upload
              drag
              accept="image/jpeg,image/png,image/webp"
              :auto-upload="false"
              :limit="1"
              :on-change="handleImageChange"
              :on-remove="clearImage"
              :file-list="imageList"
            >
              <el-icon class="el-icon--upload"><UploadFilled /></el-icon>
              <div class="el-upload__text">拖拽题目截图到这里，或 <em>点击选择图片</em></div>
              <template #tip>
                <div class="el-upload__tip">支持 JPG / PNG / WebP，AI 自动识别题干、选项与答案，识别后可编辑再保存</div>
              </template>
            </el-upload>

            <div v-if="recognizing" class="recognizing">
              <el-icon class="is-loading"><Loading /></el-icon>
              <span>AI 正在识别题目…</span>
            </div>
            <el-alert
              v-else-if="recognizeMsg"
              :type="recognized ? 'success' : 'warning'"
              :title="recognizeMsg"
              :closable="false"
              show-icon
              class="recognize-alert"
            />
          </template>

          <!-- 统一录入表单 -->
          <el-form :model="form" label-position="top" class="q-form" @submit.prevent>
            <div class="form-row">
              <el-form-item label="科目" required>
                <el-select v-model="form.subject" placeholder="选择科目" class="full">
                  <el-option v-for="s in subjects" :key="s" :label="s" :value="s" />
                </el-select>
              </el-form-item>
              <el-form-item label="错因（可留空）">
                <el-select v-model="form.errorReason" placeholder="选择错因" class="full" clearable>
                  <el-option v-for="r in reasons" :key="r" :label="r" :value="r" />
                </el-select>
              </el-form-item>
            </div>
            <el-form-item label="题干" required>
              <el-input
                v-model="form.questionText" type="textarea" :rows="3" resize="none"
                placeholder="输入题目完整内容；数学公式可用 $...$ 包裹，如 $\lim_{x\to0}\frac{\sin x}{x}=1$"
              />
            </el-form-item>

            <div class="opt-grid">
              <el-form-item v-for="key in ['A', 'B', 'C', 'D']" :key="key" :label="`选项 ${key}（可留空）`">
                <el-input v-model="form.options[key]" :placeholder="`选项 ${key} 内容`" />
              </el-form-item>
            </div>

            <div class="form-row">
              <el-form-item label="正确答案">
                <el-input v-model="form.correctAnswer" placeholder="如 A 或直接填答案要点" class="full" />
              </el-form-item>
              <el-form-item label="我的作答（错题可记录当时答案）">
                <el-input v-model="form.myAnswer" placeholder="可留空" class="full" />
              </el-form-item>
            </div>
            <el-form-item label="解析（可留空）">
              <el-input v-model="form.analysis" type="textarea" :rows="2" resize="none" placeholder="解题思路 / 考点说明" />
            </el-form-item>
            <el-form-item label="知识点（用顿号或逗号分隔）">
              <el-input v-model="form.knowledgePoints" placeholder="如 极限 / 重要极限" />
            </el-form-item>

            <div class="form-actions">
              <el-button type="primary" size="large" :loading="saving" :disabled="!canSave" @click="saveQuestion">
                <el-icon><Check /></el-icon>保存到我的题目本
              </el-button>
              <span v-if="imageDataUrl" class="img-keep">
                <el-image :src="imageDataUrl" fit="cover" class="keep-thumb" />
                将随题目保存原图
              </span>
            </div>
          </el-form>
        </section>
      </el-tab-pane>

      <!-- ============ 开始练习 ============ -->
      <el-tab-pane label="开始练习" name="practice">
        <!-- 模式选择 -->
        <div v-if="!practiceQuestions.length && !practiceGraded" class="practice-modes">
          <div class="mode-grid">
            <button class="mode-card" :class="{ active: practiceMode === 'mine' }" @click="practiceMode = 'mine'">
              <span class="mode-icon">🗂️</span>
              <strong>练我的题</strong>
              <p>从你的题目本里抽「未掌握 / 复习中」的题重练，答对自动升级状态</p>
            </button>
            <button class="mode-card" :class="{ active: practiceMode === 'bank' }" @click="practiceMode = 'bank'">
              <span class="mode-icon">📚</span>
              <strong>内置题库</strong>
              <p>按科目随机抽题练习，答错的题自动加入你的题目本</p>
            </button>
            <button class="mode-card mode-card--ai" :class="{ active: practiceMode === 'ai' }" @click="practiceMode = 'ai'">
              <span class="mode-icon"><el-icon><MagicStick /></el-icon></span>
              <strong>AI 智能出题</strong>
              <p>基于你的知识库资料现场出题，每题带溯源，答错自动进题目本</p>
            </button>
          </div>

          <section v-if="practiceMode" class="practice-setup">
            <h3>{{ practiceMode === 'mine' ? '从我的题目中抽题' : '选择练习科目' }}</h3>
            <div v-if="practiceMode === 'mine'" class="subject-grid">
              <button class="subject-btn" :class="{ active: practiceSubject === '' }" @click="practiceSubject = ''">全部</button>
              <button
                v-for="s in subjects" :key="s" class="subject-btn"
                :class="{ active: practiceSubject === s }" @click="practiceSubject = s"
              >{{ catIcon(s) }} {{ s }}</button>
            </div>
            <div v-else class="subject-grid">
              <button
                v-for="s in subjects" :key="s" class="subject-btn"
                :class="{ active: practiceSubject === s }" @click="practiceSubject = s"
              >{{ catIcon(s) }} {{ s }}</button>
            </div>
            <div v-if="practiceMode === 'ai'" class="ai-setup">
              <div class="setup-row">
                <span>考点方向</span>
                <el-input
                  v-model="aiTopic" class="topic-input" clearable
                  placeholder="可选，如：极限、线性代数；留空则全科覆盖"
                />
              </div>
              <div class="setup-row">
                <span>难度</span>
                <el-radio-group v-model="aiDifficulty" size="small">
                  <el-radio-button :label="1">基础</el-radio-button>
                  <el-radio-button :label="2">中等</el-radio-button>
                  <el-radio-button :label="3">较难</el-radio-button>
                </el-radio-group>
              </div>
              <div class="setup-row">
                <span>题型</span>
                <el-checkbox-group v-model="aiTypes" size="small">
                  <el-checkbox-button label="single">单选题</el-checkbox-button>
                  <el-checkbox-button label="judge">判断题</el-checkbox-button>
                </el-checkbox-group>
              </div>
              <p class="setup-tip">出题基于知识库检索证据，每题标注依据的资料与页码，可回溯核对。</p>
            </div>
            <div class="setup-row">
              <span>题目数量</span>
              <el-radio-group v-model="practiceCount" size="small">
                <el-radio-button :label="3">3 题</el-radio-button>
                <el-radio-button :label="5">5 题</el-radio-button>
              </el-radio-group>
            </div>
            <p v-if="practiceMode === 'mine' && minePool.length === 0" class="setup-tip">
              暂无可练题目（需「未掌握 / 复习中」且已填正确答案），先上传或录入几题吧
            </p>
            <el-button
              type="primary" size="large" :loading="starting" :disabled="practiceMode === 'mine' && minePool.length === 0"
              @click="startPractice"
            >
              <el-icon><EditPen /></el-icon>{{ starting && practiceMode === 'ai' ? '正在基于知识库出题…' : '开始答题' }}
            </el-button>
          </section>
        </div>

        <!-- 答题 -->
        <section v-else-if="practiceQuestions.length && !practiceGraded" class="practice-questions">
          <div class="practice-head">
            <h3>{{ practiceMode === 'mine' ? '练我的题' : practiceSubject }} · 共 {{ practiceQuestions.length }} 题
              <el-tag v-if="practiceSourceLabel" size="small" effect="plain" class="source-tag">{{ practiceSourceLabel }}</el-tag>
            </h3>
            <el-button size="small" text @click="resetPractice">重新抽题</el-button>
          </div>
          <div class="practice-progress" aria-label="答题进度">
            <el-progress :percentage="Math.round(practiceAnsweredCount / Math.max(1, practiceTotal) * 100)" :show-text="false" :stroke-width="8" />
            <span class="practice-progress-label">已答 {{ practiceAnsweredCount }} / {{ practiceTotal }}</span>
          </div>
          <article v-for="(q, index) in practiceQuestions" :key="q.id || q.question_id" class="question-card">
            <div class="q-head">
              <span class="q-no">{{ index + 1 }}</span>
              <el-tag size="small" effect="plain">{{ q.question_type || '自建题' }}</el-tag>
              <span v-if="q.knowledge_points?.length" class="q-points">{{ q.knowledge_points.join(' / ') }}</span>
              <span v-if="q.source_title" class="q-source" :title="'出题依据：' + q.source_title">
                依据《{{ q.source_title }}》{{ q.source_page ? 'p' + q.source_page : '' }}
              </span>
            </div>
            <p class="q-stem" v-html="renderMath(q.question_text || q.stem)"></p>
            <div v-if="q.options && Object.keys(q.options).length" class="q-options">
              <el-radio-group v-model="practiceAnswers[q.id || q.question_id]" class="opt-group">
                <el-radio v-for="(text, key) in q.options" :key="key" :label="key" class="q-option">
                  {{ key }}. {{ text }}
                </el-radio>
              </el-radio-group>
            </div>
            <el-input
              v-else
              v-model="practiceAnswers[q.id || q.question_id]"
              placeholder="输入你的答案"
              class="q-input"
              clearable
            />
          </article>
          <div class="submit-row">
            <el-button
              type="primary" size="large" :loading="grading"
              :disabled="practiceAnsweredCount < practiceQuestions.length"
              @click="submitPractice"
            >
              提交判分（已答 {{ practiceAnsweredCount }}/{{ practiceQuestions.length }}）
            </el-button>
          </div>
        </section>

        <!-- 判分结果 -->
        <section v-else-if="practiceGraded" class="practice-result">
          <div class="score-box" :class="scoreClass">
            <div class="score-ring">
              <svg viewBox="0 0 100 100" class="score-ring-svg" aria-hidden="true">
                <circle class="score-ring-bg" cx="50" cy="50" :r="ring.r" />
                <circle
                  class="score-ring-fg" cx="50" cy="50" :r="ring.r"
                  :stroke-dasharray="ring.c" :stroke-dashoffset="ring.offset"
                />
                <text class="score-ring-num" x="50" y="50" text-anchor="middle" dominant-baseline="central">
                  {{ practiceScore }}<tspan class="score-ring-unit">分</tspan>
                </text>
              </svg>
            </div>
            <p class="score-detail">答对 {{ practiceCorrect }} / {{ practiceTotal }} 题</p>
            <p v-if="practiceMode === 'ai'" class="score-source">
              本次题目来自{{ quizSource === 'ai' ? ' AI 智能出题（基于你的知识库）' : '内置经典题库（智能出题暂不可用）' }}，错题已自动回流题目本
            </p>
            <p v-if="topErrorPoints.length" class="score-advice">
              本次错点集中在 <b>{{ topErrorPoints.join('、') }}</b>，建议优先复习
            </p>
            <div class="score-actions">
              <el-button size="small" @click="resetPractice">再练一组</el-button>
              <el-button size="small" plain @click="tab = 'list'; reloadList()">去题目本看看</el-button>
            </div>
          </div>
          <article
            v-for="(r, index) in practiceResults" :key="r.id || r.question_id"
            class="result-card" :class="r.gradable === false ? '' : (r.correct ? 'correct' : 'wrong')"
          >
            <div class="q-head">
              <span class="q-no">{{ index + 1 }}</span>
              <el-tag size="small" :type="r.gradable === false ? 'info' : (r.correct ? 'success' : 'danger')" effect="light">
                {{ r.gradable === false ? '无法判分' : (r.correct ? '✓ 答对' : '✗ 答错') }}
              </el-tag>
              <span v-if="r.status" class="q-points">状态：{{ r.status }}（复习 {{ r.review_count }} 次）</span>
            </div>
            <p class="q-stem" v-html="renderMath(r.question_text)"></p>
            <template v-if="r.gradable !== false">
              <p class="q-answer-line">正确答案：<b>{{ r.correct_answer }}</b> ｜ 你的答案：{{ practiceAnswers[r.id || r.question_id] }}</p>
              <p v-if="r.analysis" class="q-analysis" v-html="renderMath(r.analysis)"></p>
            </template>
            <p v-else class="q-analysis">{{ r.message }}</p>
          </article>
        </section>
      </el-tab-pane>
    </el-tabs>

    <!-- AI 错因分析弹窗 -->
    <el-dialog v-model="analyzeVisible" title="AI 错因诊断" width="560px" destroy-on-close>
      <div v-loading="analyzing" class="analyze-body">
        <template v-if="analyzeResult">
          <div class="ana-row"><span class="ana-label">错因</span><b>{{ analyzeResult.error_reason }}</b></div>
          <div v-if="analyzeResult.knowledge_points?.length" class="ana-row">
            <span class="ana-label">知识点</span>
            <span>{{ analyzeResult.knowledge_points.join(' / ') }}</span>
          </div>
          <div class="ana-row"><span class="ana-label">建议</span><p>{{ analyzeResult.suggestion }}</p></div>
          <div class="ana-row"><span class="ana-label">复习提示</span><p>{{ analyzeResult.review_advice }}</p></div>
        </template>
      </div>
      <template #footer>
        <el-button @click="analyzeVisible = false">关闭</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup>
import { computed, onMounted, reactive, ref } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage, ElMessageBox } from 'element-plus'
import { ChatDotRound, Check, Delete, EditPen, Loading, MagicStick, Plus, Refresh, Search, UploadFilled } from '@element-plus/icons-vue'
import wrongBookApi from '@/api/wrongBook'
import exerciseApi from '@/api/exercise'
import { formatContentWithMath } from '@/utils/format'

const router = useRouter()

const subjects = ['政治', '英语', '数学', '专业课']
const statuses = ['未掌握', '复习中', '已掌握']
const reasons = ['知识点薄弱', '粗心大意', '审题偏差', '方法不会', '时间不足', '计算错误', '其他']

const tab = ref('list')
const items = ref([])
const loading = ref(false)
const statFilter = ref('')
const statusFilter = ref('')
const subjectFilter = ref('')

// 空状态插画主题：按当前科目筛选上色
const SUBJECT_KEY = { 政治: 'politics', 英语: 'english', 数学: 'math', 专业课: 'major' }
const emptySubject = computed(() => (SUBJECT_KEY[subjectFilter.value] || ''))
const sourceFilter = ref('')
const searchKeyword = ref('')

const catIcon = (cat) => ({ 政治: '📗', 英语: '📘', 数学: '📐', 专业课: '📙' }[cat] || '📄')
const subjectTagType = (cat) => ({ 政治: 'warning', 英语: 'primary', 数学: 'danger', 专业课: 'success' }[cat] || 'info')
const statusTagType = (st) => ({ 未掌握: 'danger', 复习中: 'warning', 已掌握: 'success' }[st] || 'info')
const sourceLabel = (src) => ({ upload: '上传 / 录入', practice: '练习错题', manual: '手动录入' }[src] || '题目')

const renderMath = (text) => formatContentWithMath(text || '')
const formatTime = (t) => {
  if (!t) return ''
  return new Date(t).toLocaleString('zh-CN', { hour12: false, month: '2-digit', day: '2-digit', hour: '2-digit', minute: '2-digit' })
}

/* ---------- 统计 ---------- */
const countByStatus = (s) => items.value.filter(i => i.status === s).length
const dueCount = computed(() => items.value.filter(i => {
  if (i.status === '已掌握' || !i.next_review_at) return false
  return new Date(i.next_review_at).getTime() <= Date.now()
}).length)
function setStat(v) {
  statFilter.value = v
  statusFilter.value = v === 'due' || v === '' ? '' : v
}

/* ---------- 列表 ---------- */
const filteredItems = computed(() => items.value.filter(item => {
  if (statFilter.value === 'due') {
    if (item.status === '已掌握' || !item.next_review_at) return false
    if (new Date(item.next_review_at).getTime() > Date.now()) return false
  }
  if (statusFilter.value && item.status !== statusFilter.value) return false
  if (subjectFilter.value && item.subject !== subjectFilter.value) return false
  if (sourceFilter.value && item.source !== sourceFilter.value) return false
  if (searchKeyword.value && !(item.question_text || '').includes(searchKeyword.value)) return false
  return true
}))

async function reloadList() {
  loading.value = true
  try {
    const res = await wrongBookApi.list({ page: 1, page_size: 200 })
    items.value = res.items || []
  } catch {
    ElMessage.error('加载题目失败')
  } finally {
    loading.value = false
  }
}

/* ---------- 列表操作 ---------- */
async function reviewOnce(item) {
  try {
    await wrongBookApi.update(item.id, { action: 'review' })
    ElMessage.success('已复习一次，按艾宾浩斯节奏安排下次复习')
    reloadList()
  } catch {
    ElMessage.error('操作失败')
  }
}

async function markMastered(item) {
  try {
    await wrongBookApi.update(item.id, { status: '已掌握' })
    ElMessage.success('已标记掌握')
    reloadList()
  } catch {
    ElMessage.error('操作失败')
  }
}

async function removeItem(id) {
  try {
    await ElMessageBox.confirm('确定删除这道题吗？', '删除确认', { type: 'warning' })
  } catch {
    return
  }
  try {
    await wrongBookApi.remove(id)
    ElMessage.success('已删除')
    reloadList()
  } catch {
    ElMessage.error('删除失败')
  }
}

const analyzingId = ref('')
const analyzeVisible = ref(false)
const analyzing = ref(false)
const analyzeResult = ref(null)

async function analyzeItem(item) {
  analyzingId.value = item.id
  analyzeVisible.value = true
  analyzing.value = true
  analyzeResult.value = null
  try {
    analyzeResult.value = await wrongBookApi.analyze(item.id)
  } catch {
    analyzeResult.value = { error_reason: '分析失败', knowledge_points: [], suggestion: '请稍后重试或去问答大厅提问。', review_advice: '' }
  } finally {
    analyzingId.value = ''
    analyzing.value = false
  }
}

function askExplain(item) {
  router.push({ path: '/front/chat', query: { prompt: `请给我讲一讲这道${item.subject}题：${(item.question_text || '').slice(0, 200)}` } })
}

/* ---------- 上传题目 ---------- */
const uploadMode = ref('image')
const imageList = ref([])
const imageDataUrl = ref('')
const recognizing = ref(false)
const recognized = ref(false)
const recognizeMsg = ref('')

const form = reactive({
  subject: '',
  errorReason: '',
  questionText: '',
  options: { A: '', B: '', C: '', D: '' },
  correctAnswer: '',
  myAnswer: '',
  analysis: '',
  knowledgePoints: ''
})

const canSave = computed(() => form.subject && form.questionText.trim())

// 压缩图片到最长边 900px，控制存储体积
function compressImage(file, maxSize = 900, quality = 0.75) {
  return new Promise((resolve) => {
    const reader = new FileReader()
    reader.onload = (e) => {
      const img = new Image()
      img.onload = () => {
        let { width, height } = img
        if (width > maxSize || height > maxSize) {
          const ratio = Math.min(maxSize / width, maxSize / height)
          width = Math.round(width * ratio)
          height = Math.round(height * ratio)
        }
        const canvas = document.createElement('canvas')
        canvas.width = width
        canvas.height = height
        const ctx = canvas.getContext('2d')
        ctx.drawImage(img, 0, 0, width, height)
        resolve(canvas.toDataURL('image/jpeg', quality))
      }
      img.onerror = () => resolve(e.target.result)
      img.src = e.target.result
    }
    reader.onerror = () => resolve('')
    reader.readAsDataURL(file)
  })
}

async function handleImageChange(file) {
  const raw = file.raw
  if (!raw) return
  imageDataUrl.value = await compressImage(raw)
  recognizing.value = true
  recognized.value = false
  recognizeMsg.value = ''
  try {
    const res = await wrongBookApi.recognize(raw)
    recognized.value = !!res.recognized
    recognizeMsg.value = res.message || ''
    if (res.fields) {
      form.subject = res.fields.subject || form.subject
      form.questionText = res.fields.question_text || form.questionText
      if (res.fields.options && typeof res.fields.options === 'object') {
        form.options = { A: '', B: '', C: '', D: '', ...res.fields.options }
      }
      form.correctAnswer = res.fields.correct_answer || form.correctAnswer
      form.analysis = res.fields.analysis || form.analysis
    }
  } catch {
    recognized.value = false
    recognizeMsg.value = '识别失败，请手动填写'
  } finally {
    recognizing.value = false
  }
}

function clearImage() {
  imageList.value = []
  imageDataUrl.value = ''
  recognized.value = false
  recognizeMsg.value = ''
}

const saving = ref(false)

async function saveQuestion() {
  saving.value = true
  const kps = form.knowledgePoints.split(/[，,、]/).map(s => s.trim()).filter(Boolean)
  const payload = {
    subject: form.subject,
    question_text: form.questionText.trim(),
    options: Object.fromEntries(Object.entries(form.options).filter(([, v]) => String(v).trim())),
    correct_answer: form.correctAnswer.trim(),
    user_answer: form.myAnswer.trim(),
    error_reason: form.errorReason || '其他',
    analysis: form.analysis.trim(),
    knowledge_points: kps,
    source: uploadMode.value === 'manual' ? 'manual' : 'upload',
    image_url: imageDataUrl.value || ''
  }
  try {
    await wrongBookApi.create(payload)
    ElMessage.success('已保存到我的题目本')
    resetForm()
    clearImage()
    tab.value = 'list'
    reloadList()
  } catch (e) {
    ElMessage.error(e?.message || '保存失败')
  } finally {
    saving.value = false
  }
}

function resetForm() {
  form.subject = ''
  form.errorReason = ''
  form.questionText = ''
  form.options = { A: '', B: '', C: '', D: '' }
  form.correctAnswer = ''
  form.myAnswer = ''
  form.analysis = ''
  form.knowledgePoints = ''
}

/* ---------- 练习 ---------- */
const practiceMode = ref('')
const practiceSubject = ref('数学')
const practiceCount = ref(5)
// AI 智能出题
const aiTopic = ref('')
const aiDifficulty = ref(2)
const aiTypes = ref(['single', 'judge'])
const quizSessionId = ref('')
const quizSource = ref('')
const starting = ref(false)
const practiceQuestions = ref([])
const practiceAnswers = ref({})
const grading = ref(false)
const practiceGraded = ref(false)
const practiceResults = ref([])

const minePool = computed(() => items.value.filter(i =>
  (i.status === '未掌握' || i.status === '复习中') && i.correct_answer
))

const practiceAnsweredCount = computed(() => practiceQuestions.value.filter(q => {
  const id = q.id || q.question_id
  return practiceAnswers.value[id]
}).length)

const practiceTotal = computed(() => practiceQuestions.value.length)
const practiceSourceLabel = computed(() => {
  if (practiceMode.value !== 'ai') return ''
  return quizSource.value === 'ai' ? 'AI 智能出题' : '内置题库（降级）'
})
const practiceCorrect = computed(() => practiceResults.value.filter(r => r.correct).length)
const practiceScore = computed(() => practiceTotal.value ? Math.round(practiceCorrect.value / practiceTotal.value * 100) : 0)
const scoreClass = computed(() => {
  if (practiceScore.value >= 80) return 'score-good'
  if (practiceScore.value >= 60) return 'score-mid'
  return 'score-bad'
})

// 本次练习错误集中在哪些知识点（从错题的 knowledge_points 统计，取前 2）
const topErrorPoints = computed(() => {
  const wrong = practiceResults.value.filter(r => r.correct === false && r.knowledge_points?.length)
  if (!wrong.length) return []
  const freq = {}
  wrong.forEach(r => (r.knowledge_points || []).forEach(p => { freq[p] = (freq[p] || 0) + 1 }))
  return Object.entries(freq).sort((a, b) => b[1] - a[1]).slice(0, 2).map(([name]) => name)
})

// 环形进度几何：周长与偏移量（stroke-dasharray 动画用）
const ring = computed(() => {
  const r = 42
  const c = 2 * Math.PI * r
  const pct = Math.min(100, Math.round(practiceScore.value))
  return { r, c, offset: c * (1 - pct / 100) }
})

async function startPractice() {
  starting.value = true
  try {
    if (practiceMode.value === 'mine') {
      let pool = items.value.filter(i =>
        (i.status === '未掌握' || i.status === '复习中') && i.correct_answer &&
        (!practiceSubject.value || i.subject === practiceSubject.value)
      )
      pool = [...pool].sort(() => Math.random() - 0.5).slice(0, practiceCount.value)
      if (!pool.length) {
        ElMessage.warning('该科目暂无可练的自建题目')
        return
      }
      practiceQuestions.value = pool.map(i => ({
        id: i.id,
        question_text: i.question_text,
        options: i.options,
        knowledge_points: i.knowledge_points,
        question_type: i.source === 'practice' ? '错题' : '自建题'
      }))
    } else if (practiceMode.value === 'ai') {
      const res = await exerciseApi.quizGenerate({
        subject: practiceSubject.value,
        topic: aiTopic.value,
        difficulty: aiDifficulty.value,
        count: practiceCount.value,
        types: aiTypes.value
      })
      quizSessionId.value = res.session_id
      quizSource.value = res.source
      practiceQuestions.value = res.questions
      if (res.warnings?.length) ElMessage.warning(res.warnings[0])
    } else {
      const res = await exerciseApi.generate({ subject: practiceSubject.value, count: practiceCount.value })
      if (!res.questions || !res.questions.length) {
        ElMessage.warning('该科目暂时没有可用的练习题')
        return
      }
      practiceQuestions.value = res.questions
    }
    practiceAnswers.value = {}
    practiceGraded.value = false
    practiceResults.value = []
  } catch {
    ElMessage.error('抽题失败，请稍后再试')
  } finally {
    starting.value = false
  }
}

async function submitPractice() {
  grading.value = true
  try {
    if (practiceMode.value === 'mine') {
      const res = await wrongBookApi.grade({
        answers: practiceQuestions.value.map(q => ({
          id: q.id,
          answer: practiceAnswers.value[q.id] || ''
        }))
      })
      const byId = {}
      res.results.forEach(r => { byId[r.id] = r })
      practiceResults.value = practiceQuestions.value.map(q => ({
        ...(byId[q.id] || { gradable: false, message: '未返回结果' }),
        question_text: q.question_text
      }))
    } else if (practiceMode.value === 'ai') {
      const res = await exerciseApi.quizGrade({
        session_id: quizSessionId.value,
        save_wrong: true,
        answers: practiceQuestions.value.map(q => ({
          question_id: q.question_id,
          answer: practiceAnswers.value[q.question_id] || ''
        }))
      })
      practiceResults.value = res.results.map(r => ({ ...r, question_text: r.stem, question_type: r.question_type }))
      if (res.saved_wrong > 0) ElMessage.success(`${res.saved_wrong} 道错题已自动加入你的题目本`)
    } else {
      const res = await exerciseApi.grade({
        answers: practiceQuestions.value.map(q => ({
          question_id: q.question_id,
          answer: practiceAnswers.value[q.question_id] || ''
        }))
      })
      practiceResults.value = res.results.map(r => ({ ...r, question_text: r.stem }))
      // 答错自动加入题目本
      const wrongs = res.results.filter(r => !r.correct)
      for (const r of wrongs) {
        try {
          await wrongBookApi.create({
            subject: practiceSubject.value,
            question_text: r.stem,
            user_answer: `选 ${practiceAnswers.value[r.question_id] || '未作答'}`,
            error_reason: '知识点薄弱',
            knowledge_points: r.knowledge_points || [],
            correct_answer: r.correct_answer,
            analysis: r.analysis,
            source: 'practice'
          })
        } catch { /* 单条失败不影响整体 */ }
      }
      if (wrongs.length) ElMessage.success(`${wrongs.length} 道错题已自动加入你的题目本`)
    }
    practiceGraded.value = true
  } catch {
    ElMessage.error('判分失败，请稍后再试')
  } finally {
    grading.value = false
  }
}

function resetPractice() {
  practiceQuestions.value = []
  practiceAnswers.value = {}
  practiceResults.value = []
  practiceGraded.value = false
  quizSessionId.value = ''
}

onMounted(reloadList)
</script>

<style scoped lang="scss">
.exercise-page { max-width: none; }
.page-header { margin-bottom: var(--space-5); }
.page-title-row { display: flex; align-items: center; gap: 14px; }
.page-seal {
  flex: 0 0 auto; width: 46px; height: 46px; display: grid; place-items: center;
  border-radius: var(--radius-sm); background: var(--color-primary); color: var(--color-text-inverse);
  font-family: var(--font-serif); font-size: 22px; font-weight: var(--weight-semibold);
  box-shadow: none;
}
.page-header h2 { margin: 0; color: var(--color-text-primary); font-size: var(--text-2xl); }
.page-header p { margin: 6px 0 0; color: var(--color-text-secondary); }

/* 统计条：五格一体化，竖线分隔，不再是五张独立小卡 */
.stats-bar {
  display: grid;
  grid-template-columns: repeat(5, minmax(0, 1fr));
  gap: 0;
  margin-bottom: var(--space-5);
  border: 1px solid var(--color-border);
  border-radius: var(--radius-md);
  background: var(--color-surface);
  overflow: hidden;
}
.stat-item {
  display: flex; flex-direction: column; align-items: center; gap: 3px;
  padding: 14px 10px;
  border: none; border-left: 1px solid var(--color-border); border-radius: 0;
  background: transparent; cursor: pointer;
  transition: background-color var(--motion-fast) var(--ease-standard);
}
.stat-item:first-child { border-left: none; }
.stat-item:hover { background: var(--color-surface-soft); }
.stat-item.active { background: var(--color-primary-50); }
.stat-num { font-family: var(--font-serif); font-size: 22px; font-weight: var(--weight-semibold); color: var(--color-text-primary); font-variant-numeric: tabular-nums; }
.stat-num.stat-red { color: var(--color-danger); }
.stat-num.stat-gold { color: var(--gold-deep); }
.stat-num.stat-green { color: var(--color-success); }
.stat-label { font-size: var(--text-xs); color: var(--color-text-secondary); }

.main-tabs :deep(.el-tabs__item.is-active) { color: var(--color-primary); font-weight: 600; }
.main-tabs :deep(.el-tabs__active-bar) { background: linear-gradient(90deg, var(--color-primary), var(--color-gold, var(--color-accent))); }

/* 列表 */
.toolbar { display: flex; flex-wrap: wrap; align-items: center; gap: 10px; margin-bottom: var(--space-4); }
.filter-select { width: 130px; }
.search-input { width: 220px; flex: 1; min-width: 160px; }
.list-wrap { min-height: 120px; }

/* 骨架行 */
.skel-row {
  display: grid;
  gap: 12px;
  padding: 16px 18px;
  border: 1px solid var(--color-border);
  border-radius: var(--radius-md);
  margin-bottom: var(--space-3);
  pointer-events: none;
}
.skel-line {
  display: block;
  height: 12px;
  border-radius: var(--radius-xs);
  background: linear-gradient(90deg, var(--color-surface-muted) 25%, var(--color-surface-soft) 45%, var(--color-surface-muted) 65%);
  background-size: 200% 100%;
  animation: skel-wave 1.4s ease-in-out infinite;
}
@keyframes skel-wave { from { background-position: 120% 0; } to { background-position: -80% 0; } }
/* 题目列表：行式排列，靠发丝线分隔，避免每道题都包一层厚卡 */
.item-card {
  padding: var(--space-5) var(--space-4) var(--space-5) calc(var(--space-4) + 10px);
  border: none;
  border-bottom: 1px solid var(--color-border);
  border-left: 3px solid transparent;
  border-radius: 0;
  margin-bottom: 0;
  background: transparent;
  transition: background-color var(--motion-fast) var(--ease-standard);
}
.item-card:hover { background: var(--color-surface-soft); }
.item-card.未掌握 { border-left-color: var(--color-danger); }
.item-card.复习中 { border-left-color: var(--color-accent); }
.item-card.已掌握 { border-left-color: var(--color-success); }
.item-top { display: flex; align-items: center; gap: 8px; flex-wrap: wrap; margin-bottom: 10px; }
.item-time { margin-left: auto; color: var(--color-text-muted); font-size: var(--text-xs); }
.q-stem { margin: 0 0 10px; color: var(--color-text-primary); font-size: var(--text-md); line-height: 1.8; word-break: break-word; }
.q-stem :deep(.katex) { font-size: 1.05em; }
.q-options.readonly { display: grid; gap: 4px; margin-bottom: 8px; }
.opt-line { margin: 0; color: var(--color-text-regular); font-size: var(--text-base); line-height: 1.7; }
.q-image { width: 100%; max-width: 420px; max-height: 260px; border-radius: var(--radius-sm); border: 1px solid var(--color-border); margin-bottom: 8px; }
.q-detail { margin-bottom: 8px; }
.detail-line { margin: 3px 0; color: var(--color-text-regular); font-size: var(--text-sm); line-height: 1.7; }
.detail-line.analysis { color: var(--color-text-secondary); }
.detail-line :deep(.katex) { font-size: 1em; }
.item-meta { display: flex; flex-wrap: wrap; gap: 6px 14px; color: var(--color-text-muted); font-size: var(--text-xs); margin-bottom: 8px; }
.next-review { color: var(--gold-deep); }
.item-actions { display: flex; flex-wrap: wrap; gap: 6px; }

/* 上传 */
.upload-card { padding: var(--space-5); border: 1px solid var(--color-border); border-radius: var(--radius-lg); background: var(--color-surface); }
.upload-head { display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: 10px; margin-bottom: var(--space-4); }
.upload-head h3 { margin: 0; color: var(--color-text-primary); font-size: 17px; }
.recognizing { display: flex; align-items: center; gap: 8px; padding: 12px 0; color: var(--color-primary); font-size: 14px; }
.recognize-alert { margin: 12px 0 4px; }
.q-form { margin-top: var(--space-4); max-width: 720px; }
.form-row { display: grid; grid-template-columns: 1fr 1fr; gap: 14px; }
.opt-grid { display: grid; grid-template-columns: repeat(4, 1fr); gap: 12px; }
.full { width: 100%; }
.form-actions { display: flex; align-items: center; gap: 16px; }
.img-keep { display: inline-flex; align-items: center; gap: 8px; color: var(--color-text-secondary); font-size: 13px; }
.keep-thumb { width: 44px; height: 44px; border-radius: 6px; border: 1px solid var(--color-border); }

/* 练习 */
.practice-modes { margin-bottom: var(--space-4); }
.mode-grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(200px, 1fr)); gap: var(--space-4); margin-bottom: var(--space-5); }
.mode-card {
  padding: var(--space-5); text-align: left; border: 1px solid var(--color-border); border-radius: var(--radius-lg);
  background: var(--color-surface); cursor: pointer; transition: border-color .2s, transform .2s;
}
.mode-card--ai { border-color: var(--color-primary-200); }
.mode-card--ai .mode-icon { color: var(--color-primary); }
.mode-card:hover { transform: translateY(-2px); border-color: var(--color-primary-300); }
.mode-card.active { border-color: var(--color-primary); background: var(--color-primary-50); }
.mode-icon { display: block; font-size: 28px; margin-bottom: 8px; }
.mode-card strong { color: var(--color-text-primary); font-size: 16px; }
.mode-card p { margin: 6px 0 0; color: var(--color-text-secondary); font-size: 13px; line-height: 1.6; }

.practice-setup, .practice-questions, .practice-result { padding: var(--space-6); border: 1px solid var(--color-border); border-radius: var(--radius-lg); background: var(--color-surface); }
.practice-setup h3 { margin: 0 0 var(--space-4); color: var(--color-text-primary); font-size: 17px; }
.subject-grid { display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: var(--space-3); margin-bottom: var(--space-4); }
.subject-btn { padding: var(--space-4); border: 1px solid var(--color-border); border-radius: var(--radius-md); background: #fff; font-size: 15px; cursor: pointer; color: var(--color-text-regular); }
.subject-btn.active { border-color: var(--color-primary); background: var(--color-primary-50); color: var(--color-primary); font-weight: 600; }
.setup-row { display: flex; align-items: center; gap: 14px; margin-bottom: var(--space-4); color: var(--color-text-regular); font-size: 14px; }
.setup-tip { margin: 0 0 var(--space-4); color: var(--color-text-muted); font-size: 13px; }

.practice-head { display: flex; align-items: center; justify-content: space-between; margin-bottom: var(--space-3); }
.practice-head h3 { margin: 0; color: var(--color-text-primary); font-size: 18px; }
.practice-progress {
  display: flex;
  align-items: center;
  gap: 12px;
  margin-bottom: var(--space-4);
}
.practice-progress :deep(.el-progress) { flex: 1; }
.practice-progress :deep(.el-progress-bar__inner) { background: linear-gradient(90deg, var(--color-primary), var(--color-accent)); }
.practice-progress-label { flex: 0 0 auto; font-size: 12px; color: var(--color-text-secondary); white-space: nowrap; }
.question-card, .result-card { padding: var(--space-4); border: 1px solid var(--color-border); border-radius: var(--radius-md); margin-bottom: var(--space-4); background: #fff; }
.q-head { display: flex; align-items: center; gap: 10px; margin-bottom: 10px; flex-wrap: wrap; }
.q-no { width: 26px; height: 26px; display: grid; place-items: center; border-radius: 50%; background: var(--color-primary); color: #fff; font-size: 13px; font-weight: 600; }
.q-points { color: var(--color-text-muted); font-size: 12px; margin-left: auto; }
.q-options { margin-bottom: 8px; }
.opt-group { display: grid; gap: 8px; }
.q-option { display: flex; align-items: center; height: auto; padding: 8px 12px; border: 1px solid var(--color-border); border-radius: var(--radius-sm); background: var(--color-surface); }
.q-input { max-width: 320px; }

/* AI 智能出题 */
.ai-setup {
  margin: var(--space-3) 0;
  padding: var(--space-3) var(--space-4);
  border: 1px dashed var(--color-primary-200);
  border-radius: var(--radius-md);
  background: var(--color-primary-50);
  display: grid;
  gap: 10px;
}
.ai-setup .setup-row { align-items: center; }
.topic-input { max-width: 320px; }

/* 溯源 chip */
.q-source {
  margin-left: auto;
  padding: 2px 9px;
  border: 1px solid var(--color-border);
  border-radius: var(--radius-pill);
  background: var(--color-surface);
  color: var(--color-text-secondary);
  font-size: 11px;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
  max-width: 40%;
}
.source-tag { margin-left: 8px; }
.score-source {
  margin: 6px 0 0;
  color: var(--color-text-muted);
  font-size: 12px;
}
.submit-row { text-align: center; margin-top: var(--space-4); }
.result-card.correct { border-left: 4px solid var(--color-success); }
.result-card.wrong { border-left: 4px solid var(--color-danger, var(--color-danger)); }
.q-answer-line { margin: 0 0 8px; color: var(--color-text-regular); font-size: 14px; }
.q-analysis { margin: 0; color: var(--color-text-secondary); font-size: 13px; line-height: 1.8; }
.q-analysis :deep(.katex) { font-size: 1em; }
.score-box { text-align: center; padding: var(--space-6); margin-bottom: var(--space-5); border-radius: var(--radius-lg); background: var(--color-primary-50); }
.score-ring { position: relative; width: 108px; height: 108px; margin: 0 auto 12px; }
.score-ring-svg { width: 100%; height: 100%; transform: rotate(-90deg); }
.score-ring-bg { fill: none; stroke: var(--color-primary-100); stroke-width: 8; }
.score-ring-fg {
  fill: none; stroke: var(--color-primary); stroke-width: 8; stroke-linecap: round;
  transition: stroke-dashoffset 0.6s var(--ease-standard, ease);
}
.score-ring-num { fill: var(--color-primary); font-size: 30px; font-weight: 700; }
.score-ring-unit { font-size: 13px; font-weight: 600; fill: var(--color-text-secondary); }
.score-detail { margin: 0 0 6px; color: var(--color-text-secondary); font-size: 13px; }
.score-advice {
  margin: 0 0 14px; padding: 8px 12px; display: inline-block;
  background: var(--color-surface); border: 1px solid var(--color-primary-200); border-radius: var(--radius-sm);
  color: var(--color-text-regular); font-size: 13px; line-height: 1.6;
}
.score-advice b { color: var(--color-primary-700); }
.score-actions { display: flex; justify-content: center; gap: 10px; }
.score-good .score-ring-fg { stroke: var(--color-success); }
.score-good .score-ring-num { fill: var(--color-success); }
.score-mid .score-ring-fg { stroke: var(--gold-deep); }
.score-mid .score-ring-num { fill: var(--gold-deep); }
.score-bad .score-ring-fg { stroke: var(--color-danger, var(--color-danger)); }
.score-bad .score-ring-num { fill: var(--color-danger, var(--color-danger)); }

/* 分析弹窗 */
.analyze-body { min-height: 120px; }
.ana-row { display: flex; gap: 10px; margin-bottom: 12px; align-items: flex-start; }
.ana-label { flex: 0 0 64px; color: var(--color-text-muted); font-size: 13px; padding-top: 2px; }
.ana-row p { margin: 0; color: var(--color-text-regular); font-size: 14px; line-height: 1.7; }

@media (max-width: 640px) {
  .form-row { grid-template-columns: 1fr; }
  .opt-grid { grid-template-columns: 1fr 1fr; }
  .mode-grid { grid-template-columns: 1fr; }
  .subject-grid { grid-template-columns: 1fr 1fr; }
}
</style>
