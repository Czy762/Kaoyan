<!-- 首页 - 考研备考助手入口 -->
<template>
  <div class="home-page">
    <section class="agent-hero" aria-labelledby="agent-title">
      <div class="agent-lead">
        <div class="agent-label"><el-icon><Reading /></el-icon>考研智学助手</div>
        <h1 id="agent-title">知识点答疑、真题讲解、备考规划，一站搞定</h1>
        <p>助手基于你的考研资料库（政治 / 英语 / 数学 / 专业课）回答，引用《资料名》页码可溯源；支持上传题目图片直接识别讲解。</p>
        <div class="agent-actions">
          <el-button type="primary" size="large" @click="router.push('/front/chat')">
            <el-icon><ChatDotRound /></el-icon>去问答大厅
          </el-button>
          <el-button size="large" @click="router.push('/front/study-plan')">
            <el-icon><Calendar /></el-icon>制定学习计划
          </el-button>
        </div>
      </div>

      <div class="countdown-card" aria-labelledby="countdown-title">
        <p class="cd-label" id="countdown-title">距全国硕士研究生招生考试</p>
        <div class="cd-ring">
          <svg viewBox="0 0 152 152" aria-hidden="true">
            <circle class="ring-bg" cx="76" cy="76" r="66" fill="none" stroke-width="8" />
            <circle
              class="ring-fg"
              cx="76" cy="76" r="66" fill="none" stroke-width="8"
              stroke-linecap="round"
              :stroke-dasharray="ringDash"
              :transform="'rotate(-90 76 76)'"
            />
          </svg>
          <div class="cd-center">
            <strong>{{ countdown.days }}</strong>
            <span>天</span>
          </div>
        </div>
        <p class="cd-target">{{ countdown.targetLabel }}</p>
        <div class="cd-foot">
          <template v-if="latestPlan">
            <span class="cd-plan">{{ latestPlan.title }} · 进度 {{ latestPlan.progress || 0 }}%</span>
            <el-button size="small" plain type="primary" @click="router.push('/front/study-plan')">查看计划</el-button>
          </template>
          <template v-else>
            <span class="cd-plan">还没有学习计划</span>
            <el-button size="small" plain type="primary" @click="router.push('/front/study-plan')">去制定计划</el-button>
          </template>
        </div>
      </div>
    </section>

    <!-- 备考数据条：倒计时 + 知识库/错题/进度 -->
    <section class="stat-strip" aria-label="备考关键数据">
      <button class="stat-card stat-card--countdown" @click="router.push('/front/study-plan')">
        <span class="stat-card-label">距考研还有</span>
        <span class="stat-card-value countdown">
          {{ countdown.days }}<small>天</small>
        </span>
        <span class="stat-card-sub">{{ countdown.targetLabel }}</span>
      </button>
      <button class="stat-card" @click="router.push('/front/knowledge')">
        <span class="stat-card-label">知识库资料</span>
        <span class="stat-card-value">{{ kbStats ? kbStats.total : '—' }}<small>篇</small></span>
        <span class="stat-card-sub">已入库可问答</span>
      </button>
      <button class="stat-card" @click="router.push('/front/exercise')">
        <span class="stat-card-label">待复习错题</span>
        <span class="stat-card-value stat-value--warn">{{ reviewCount }}<small>道</small></span>
        <span class="stat-card-sub">未掌握 + 复习中</span>
      </button>
      <button class="stat-card" @click="router.push('/front/exercise')">
        <span class="stat-card-label">今日待办</span>
        <span class="stat-card-value">{{ todoLeft }}<small>项</small></span>
        <span class="stat-card-sub">错题 {{ reviewCount }} · 计划 {{ planUndone }}</span>
      </button>
    </section>

    <!-- 今日待办：把复习 / 计划 / 自测串成每天打开就能学的入口 -->
    <section class="today-section" aria-labelledby="today-title">
      <div class="section-header">
        <div>
          <h2 id="today-title">今日待办</h2>
          <p>每天三件事：清错题、推计划、练一练。</p>
        </div>
      </div>
      <div class="todo-grid">
        <button class="todo-card" :class="todoClasses(reviewCount)" @click="router.push('/front/exercise')">
          <span class="todo-icon"><el-icon><RefreshLeft /></el-icon></span>
          <span class="todo-copy">
            <strong>{{ reviewCount > 0 ? `复习 ${reviewCount} 道错题` : '错题已清完 ✓' }}</strong>
            <span>{{ reviewCount > 0 ? '未掌握与复习中的题在等你' : '保持节奏，答错的题会自动进复习队列' }}</span>
          </span>
          <el-icon class="todo-arrow" aria-hidden="true"><ArrowRight /></el-icon>
        </button>
        <button class="todo-card" :class="todoClasses(planUndone)" @click="router.push('/front/study-plan')">
          <span class="todo-icon"><el-icon><Calendar /></el-icon></span>
          <span class="todo-copy">
            <strong>{{ planTodoText }}</strong>
            <span>{{ planTodoSub }}</span>
          </span>
          <el-icon class="todo-arrow" aria-hidden="true"><ArrowRight /></el-icon>
        </button>
        <button class="todo-card" :class="todoClasses(null)" @click="router.push('/front/exercise?tab=practice')">
          <span class="todo-icon"><el-icon><MagicStick /></el-icon></span>
          <span class="todo-copy">
            <strong>AI 出题练 5 道</strong>
            <span>基于你的知识库现场出题，答错自动进错题本</span>
          </span>
          <el-icon class="todo-arrow" aria-hidden="true"><ArrowRight /></el-icon>
        </button>
      </div>
    </section>

    <section class="planning-section" aria-labelledby="planning-title">
      <div class="section-header">
        <div>
          <h2 id="planning-title">选择学习方式</h2>
          <p>把资料上传知识库后，助手就能基于你的资料答疑与出题。</p>
        </div>
      </div>
      <div class="feature-grid">
        <button v-for="feature in features" :key="feature.key" class="feature-card" @click="router.push(feature.path)">
          <span class="feature-icon"><el-icon><component :is="feature.icon" /></el-icon></span>
          <span class="feature-copy"><strong>{{ feature.title }}</strong><span>{{ feature.desc }}</span></span>
          <el-icon class="feature-arrow" aria-hidden="true"><ArrowRight /></el-icon>
        </button>
      </div>
    </section>

    <section class="recent-section" aria-labelledby="tips-title">
      <div class="section-header compact">
        <div>
          <h2 id="tips-title">使用小贴士</h2>
          <p>让助手更懂你的备考情况。</p>
        </div>
      </div>
      <div class="tip-list">
        <article class="tip-item">
          <span class="tip-icon"><el-icon><Files /></el-icon></span>
          <div>
            <strong>先建知识库</strong>
            <p>在「考研知识库」上传你的讲义、真题或笔记（PDF / Word / TXT / MD），助手回答时会引用其中内容并标注出处。</p>
          </div>
        </article>
        <article class="tip-item">
          <span class="tip-icon"><el-icon><Camera /></el-icon></span>
          <div>
            <strong>拍题识别</strong>
            <p>在问答大厅上传题目图片，多模态模型直接识别题干并讲解思路与答案。</p>
          </div>
        </article>
        <article class="tip-item">
          <span class="tip-icon"><el-icon><ChatDotRound /></el-icon></span>
          <div>
            <strong>记住你的目标</strong>
            <p>告诉助手你的目标院校、专业和薄弱科目（例如「记住我要考 408，线代是弱项」），后续回答会结合这些信息。</p>
          </div>
        </article>
      </div>
    </section>
  </div>
</template>

<script setup>
import { ref, computed, markRaw, onMounted } from 'vue'
import { useRouter } from 'vue-router'
import {
  Reading,
  ChatDotRound,
  Calendar,
  Files,
  EditPen,
  Notebook,
  Camera,
  Timer,
  ArrowRight
} from '@element-plus/icons-vue'
import studyPlanApi from '@/api/studyPlan'
import wrongBookApi from '@/api/wrongBook'
import { knowledgeApi } from '@/api/knowledge'
import { RefreshLeft, MagicStick } from '@element-plus/icons-vue'

const router = useRouter()

const latestPlan = ref(null)
const reviewCount = ref(0)
const kbStats = ref(null)

// 备考倒计时：按全国统考惯例取当年/次年的 12 月下旬（12-26）为默认目标日；
// 若用户在学习计划里设置了 exam_date 则优先用它（当前计划结构暂未暴露该字段，预留）
const countdown = computed(() => {
  const now = new Date()
  let target = new Date(now.getFullYear(), 11, 26) // 12 月 26 日
  if (target < now) target = new Date(now.getFullYear() + 1, 11, 26)
  const days = Math.max(0, Math.ceil((target - now) / 86400000))
  return { days, targetLabel: `目标日 ${target.getFullYear()}-12-26` }
})

// 今日待办剩余项数（错题 + 计划未完成任务）
const todoLeft = computed(() => reviewCount.value + planUndone.value)

// 圆环：2π×r ≈ 414.7，展示一年备考周期内已流逝比例
const ringDash = computed(() => {
  const ratio = Math.min(1, Math.max(0.02, 1 - countdown.value.days / 365))
  return `${(ratio * 414.7).toFixed(1)} 414.7`
})

// ---------- 今日待办 ----------
// 计划未完成任务数
const planUndone = computed(() => {
  const tasks = latestPlan.value?.tasks || []
  return tasks.filter(t => !t.done).length
})

const planTodoText = computed(() => {
  if (!latestPlan.value) return '制定学习计划'
  return planUndone.value > 0 ? `推进计划：还剩 ${planUndone.value} 项任务` : '计划任务全部完成 ✓'
})

const planTodoSub = computed(() => {
  if (!latestPlan.value) return '选好目标院校和每日时长，让助手排一个'
  return latestPlan.value.title || '基础 → 强化 → 冲刺'
})

// 待办完成态样式：数值为 0 视为完成（第三张引导卡恒为待办）
const todoClasses = (count) => (count === 0 ? 'todo-done' : '')

const phaseStats = computed(() => {
  const tasks = latestPlan.value?.tasks || []
  if (!tasks.length) return []
  const groups = {}
  for (const task of tasks) {
    const phase = task.phase || '基础'
    ;(groups[phase] ||= []).push(task)
  }
  return Object.entries(groups).map(([phase, list]) => ({
    phase,
    done: list.filter(t => t.done).length,
    total: list.length
  }))
})

onMounted(async () => {
  // 最近的学习计划 -> 首页进度
  try {
    const res = await studyPlanApi.list({ page: 1, page_size: 1 })
    latestPlan.value = (res.items || [])[0] || null
  } catch {
    latestPlan.value = null
  }
  // 待复习错题数（复习中 + 未掌握）
  try {
    const [reviewing, unmastered] = await Promise.all([
      wrongBookApi.list({ status: '复习中', page_size: 1 }),
      wrongBookApi.list({ status: '未掌握', page_size: 1 })
    ])
    reviewCount.value = (reviewing.total || 0) + (unmastered.total || 0)
  } catch {
    reviewCount.value = 0
  }
  // 知识库资料总数 -> 数据条
  try {
    kbStats.value = await knowledgeApi.getStatistics()
  } catch {
    kbStats.value = null
  }
})

const features = [
  {
    key: 'chat',
    title: 'AI 问答大厅',
    desc: '知识点答疑、真题讲解、备考规划，证据可溯源。',
    icon: markRaw(ChatDotRound),
    path: '/front/chat'
  },
  {
    key: 'knowledge',
    title: '考研知识库',
    desc: '浏览按科目分类的资料，支持在线预览。',
    icon: markRaw(Files),
    path: '/front/knowledge'
  },
  {
    key: 'plan',
    title: '学习计划',
    desc: '基础 / 强化 / 冲刺三阶段备考路线。',
    icon: markRaw(Calendar),
    path: '/front/study-plan'
  },
  {
    key: 'exercise',
    title: '我的题目本',
    desc: '上传自己的题目、练习判分、错题复习，统一管理。',
    icon: markRaw(EditPen),
    path: '/front/exercise'
  }
]
</script>

<style scoped lang="scss">
@import '@/styles/front.scss';

.home-page {
  max-width: 1280px;
  margin: 0 auto;
  padding: 0 4px var(--space-10);
}

.agent-hero {
  display: grid;
  grid-template-columns: minmax(0, 1.2fr) minmax(320px, 0.8fr);
  gap: var(--space-6);
  padding: clamp(24px, 4vw, 44px);
  border: 1px solid var(--color-primary-200);
  border-radius: var(--radius-lg);
  background: var(--color-surface);
  box-shadow: var(--shadow-card);
}

.agent-lead {
  align-self: center;
  max-width: 700px;
}

.agent-label {
  display: inline-flex;
  align-items: center;
  gap: var(--space-2);
  margin-bottom: var(--space-4);
  color: var(--color-primary-700);
  font-size: 14px;
  font-weight: 650;
}

.agent-lead h1 {
  max-width: 18ch;
  margin: 0 0 var(--space-4);
  color: var(--color-text-primary);
  font-size: clamp(28px, 3.4vw, 42px);
  line-height: 1.25;
  letter-spacing: -0.02em;
}

.agent-lead > p {
  max-width: 62ch;
  margin: 0;
  color: var(--color-text-regular);
  line-height: 1.75;
}

.agent-actions {
  display: flex;
  flex-wrap: wrap;
  gap: var(--space-3);
  margin-top: var(--space-6);
}

.countdown-card {
  align-self: center;
  display: flex;
  flex-direction: column;
  align-items: center;
  padding: var(--space-6) var(--space-5);
  border-radius: var(--radius-md);
  background: var(--color-surface-soft);
  border: 1px solid var(--color-border);
}

.cd-label {
  margin: 0;
  font-size: 13px;
  letter-spacing: 0.14em;
  color: var(--color-text-secondary);
}

.cd-ring {
  position: relative;
  width: 168px;
  height: 168px;
  margin: 18px 0 10px;

  svg { width: 100%; height: 100%; display: block; }

  .ring-bg { stroke: var(--color-primary-100); }
  .ring-fg { stroke: var(--color-primary); transition: stroke-dasharray 0.6s var(--ease-standard); }
}

.cd-center {
  position: absolute;
  inset: 0;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  line-height: 1;

  strong {
    font-family: var(--font-serif);
    font-size: 44px;
    font-weight: var(--weight-normal);
    color: var(--ink-1);
    font-variant-numeric: tabular-nums;
  }

  span { margin-top: 6px; font-size: 12px; letter-spacing: 0.4em; text-indent: 0.4em; color: var(--color-text-secondary); }
}

.cd-target {
  margin: 0;
  font-size: 12.5px;
  color: var(--color-text-muted);
  font-variant-numeric: tabular-nums;
}

.cd-foot {
  display: flex;
  align-items: center;
  gap: 12px;
  margin-top: 16px;
  padding-top: 14px;
  border-top: 1px dashed var(--color-border);
  width: 100%;
  justify-content: space-between;

  .cd-plan {
    font-size: 13px;
    color: var(--color-text-secondary);
    overflow: hidden;
    text-overflow: ellipsis;
    white-space: nowrap;
  }
}

.planning-section, .recent-section { margin-top: var(--space-8); }

/* 今日待办：三张横条卡，完成态变绿勾 */
.today-section { margin-top: var(--space-8); }
.todo-grid {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(240px, 1fr));
  gap: var(--space-4);
}
.todo-card {
  display: flex;
  align-items: center;
  gap: var(--space-4);
  padding: var(--space-4) var(--space-5);
  border: 1px solid var(--color-border);
  border-radius: var(--radius-lg);
  background: var(--color-surface);
  cursor: pointer;
  text-align: left;
  transition: border-color var(--motion-fast) var(--ease-standard), transform var(--motion-fast) var(--ease-standard);
}
.todo-card:hover { border-color: var(--color-primary-200); transform: translateY(-1px); }
.todo-card:active { transform: scale(0.99); }
.todo-icon {
  flex: 0 0 auto;
  width: 44px;
  height: 44px;
  display: grid;
  place-items: center;
  border-radius: var(--radius-sm);
  background: var(--red-soft);
  border: 1px solid var(--red-line);
  color: var(--red-deep);
  font-size: 20px;
}
.todo-copy { flex: 1; min-width: 0; display: flex; flex-direction: column; gap: 3px; }
.todo-copy strong { color: var(--color-text-primary); font-size: 14.5px; font-weight: var(--weight-semibold); }
.todo-copy span:not(.todo-icon) { color: var(--color-text-secondary); font-size: 12.5px; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.todo-arrow { color: var(--color-text-muted); flex: 0 0 auto; }
.todo-card.todo-done { border-color: var(--green-line, #BFD8C2); background: var(--green-soft, #F0F7F1); }
.todo-card.todo-done .todo-icon {
  background: var(--green-soft, #F0F7F1);
  border-color: var(--green-line, #BFD8C2);
  color: var(--green-deep, #2F6B3C);
}
.todo-card.todo-done .todo-copy strong { color: var(--green-deep, #2F6B3C); }

/* 备考数据条：四格横向仪表条，用竖发丝线分隔，不再做成四张独立卡片 */
.stat-strip {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 0;
  margin-top: var(--space-6);
  border: 1px solid var(--color-border);
  border-radius: var(--radius-md);
  background: var(--color-surface);
  overflow: hidden;
}
.stat-card {
  position: relative;
  display: flex;
  flex-direction: column;
  align-items: flex-start;
  gap: 5px;
  padding: 20px 22px;
  border: none;
  border-left: 1px solid var(--color-border);
  border-radius: 0;
  background: transparent;
  cursor: pointer;
  text-align: left;
  transition: background-color var(--motion-fast) var(--ease-standard);
}
.stat-card:first-child { border-left: none; }
.stat-card:hover,
.stat-card:focus-visible {
  background: var(--color-surface-soft);
  outline: none;
}
.stat-card:focus-visible {
  box-shadow: inset 0 0 0 2px var(--color-primary-200);
}
/* 倒计时格：不换底色，只用顶部一道朱砂短线点出主次 */
.stat-card--countdown::before {
  content: '';
  position: absolute;
  top: 0;
  left: 22px;
  width: 28px;
  height: 2px;
  background: var(--color-primary);
}
.stat-card-label {
  font-size: var(--text-xs);
  font-weight: var(--weight-medium);
  color: var(--color-text-secondary);
  letter-spacing: 0.02em;
}
.stat-card-value {
  font-family: var(--font-serif);
  font-size: 32px;
  font-weight: var(--weight-semibold);
  line-height: 1.1;
  color: var(--color-text-primary);
  font-variant-numeric: tabular-nums;
}
.stat-card-value small { font-size: 13px; font-weight: var(--weight-normal); color: var(--color-text-secondary); margin-left: 3px; }
.stat-card-value.countdown { color: var(--color-primary-700); }
.stat-card-value.stat-value--warn { color: var(--gold-deep); }
.stat-card-sub {
  margin-top: 2px;
  font-size: var(--text-xs);
  color: var(--color-text-muted);
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  max-width: 100%;
}

.section-header { display: flex; align-items: flex-end; justify-content: space-between; gap: var(--space-4); margin-bottom: var(--space-5); }
.section-header h2 { margin: 0; color: var(--color-text-primary); font-size: var(--text-xl); }
.section-header p { margin: 6px 0 0; color: var(--color-text-secondary); font-size: var(--text-base); }

/* 四个入口：等宽四列、图标上置，避免四张同尺寸横条卡堆成两行 */
.feature-grid { display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: var(--space-4); }
.feature-card {
  position: relative;
  min-height: 148px;
  display: flex;
  flex-direction: column;
  align-items: flex-start;
  gap: 12px;
  padding: var(--space-5);
  border: 1px solid var(--color-border);
  border-radius: var(--radius-md);
  background: var(--color-surface);
  color: inherit;
  text-align: left;
  transition: border-color var(--motion-base) var(--ease-standard), background-color var(--motion-base) var(--ease-standard);
}
.feature-card:hover, .feature-card:focus-visible {
  border-color: var(--color-primary-200);
  background: var(--color-surface-soft);
  outline: none;
}
.feature-card:active { transform: scale(0.995); }
.feature-icon { width: 44px; height: 44px; display: grid; place-items: center; border-radius: var(--radius-sm); background: var(--color-primary-50); color: var(--color-primary-700); font-size: 21px; }
.feature-copy { min-width: 0; display: grid; gap: 5px; }
.feature-copy strong { color: var(--color-text-primary); font-size: var(--text-md); font-weight: var(--weight-semibold); }
.feature-copy span { color: var(--color-text-secondary); font-size: var(--text-sm); line-height: 1.6; }
.feature-arrow {
  position: absolute;
  top: var(--space-5);
  right: var(--space-5);
  color: var(--color-text-muted);
  transition: color var(--motion-fast) var(--ease-standard), transform var(--motion-fast) var(--ease-standard);
}
.feature-card:hover .feature-arrow { color: var(--color-primary-700); transform: translateX(2px); }

/* 提示区：从三行竖排改为三列并置，减少纵向堆叠 */
.recent-section { margin-top: var(--space-10); }
.tip-list { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: var(--space-4); }
.tip-item {
  display: flex;
  flex-direction: column;
  gap: var(--space-3);
  padding: var(--space-5);
  border: 1px solid var(--color-border);
  border-radius: var(--radius-md);
  background: var(--color-surface-soft);
}
.tip-icon { width: 38px; height: 38px; display: grid; place-items: center; border-radius: var(--radius-sm); background: var(--color-primary-50); color: var(--color-primary-700); font-size: 18px; }
.tip-item strong { display: block; margin-bottom: 5px; color: var(--color-text-primary); font-size: var(--text-base); font-weight: var(--weight-semibold); }
.tip-item p { margin: 0; color: var(--color-text-secondary); font-size: var(--text-sm); line-height: 1.65; }

@media (max-width: 1180px) {
  .feature-grid { grid-template-columns: repeat(2, minmax(0, 1fr)); }
  .tip-list { grid-template-columns: 1fr; }
}
@media (max-width: 900px) {
  .agent-hero { grid-template-columns: 1fr; }
  .agent-lead h1 { max-width: 22ch; }
  .stat-strip { grid-template-columns: repeat(2, minmax(0, 1fr)); }
  .stat-card:nth-child(odd) { border-left: none; }
  .stat-card:nth-child(n + 3) { border-top: 1px solid var(--color-border); }
}
@media (max-width: 640px) {
  .home-page { padding: 0 0 var(--space-6); }
  .agent-hero { padding: var(--space-5); border-radius: var(--radius-md); }
  .agent-actions { display: grid; }
  .agent-actions .el-button { width: 100%; margin-left: 0; }
  .feature-grid { grid-template-columns: 1fr; }
  .feature-card { min-height: 0; padding: var(--space-4); }
  .stat-card { padding: var(--space-4); }
  .stat-card-value { font-size: 26px; }
}
</style>
