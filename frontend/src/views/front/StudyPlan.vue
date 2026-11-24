<!-- 学习计划 - 三阶段备考路线 + 生成/保存/勾选进度 -->
<template>
  <div class="plan-page">
    <div class="page-header">
      <div class="page-title-row">
        <span class="page-seal" aria-hidden="true">划</span>
        <div>
          <h2>学习计划</h2>
          <p>备考按「基础 → 强化 → 冲刺」三阶段推进，点「生成计划」一键创建个性化任务清单。</p>
        </div>
        <el-button type="primary" plain class="gen-trigger" @click="genDrawerVisible = true">
          <el-icon><MagicStick /></el-icon>生成计划
        </el-button>
      </div>
    </div>

    <section class="phase-grid">
      <article v-for="phase in phases" :key="phase.name" class="phase-card">
        <header class="phase-head">
          <span class="phase-icon">{{ phase.icon }}</span>
          <div>
            <h3>{{ phase.name }}阶段</h3>
            <p>建议 {{ phase.months }} 个月</p>
          </div>
        </header>
        <ul>
          <li v-for="item in phase.items" :key="item">{{ item }}</li>
        </ul>
      </article>
    </section>

    <!-- 我的计划 -->
    <section class="my-plans" aria-labelledby="my-plans-title">
      <div class="section-header">
        <div>
          <h2 id="my-plans-title">我的计划（{{ savedPlans.length }}）</h2>
        </div>
        <el-button size="small" text @click="loadPlans">刷新</el-button>
      </div>
      <div v-if="plansLoading" class="list-loading"><el-skeleton :rows="3" animated /></div>
      <EmptyState v-else-if="savedPlans.length === 0" title="还没有保存的计划" sub="在上方选好目标院校、阶段和每日时长，点「生成计划」就有了" />

      <article v-for="plan in savedPlans" :key="plan.id" class="plan-item">
        <div class="plan-item-head">
          <div>
            <h4>{{ plan.title }}</h4>
            <p>{{ plan.subjects.join(' / ') }} · 每日 {{ plan.daily_hours }} 小时 · {{ plan.tasks.length }} 项任务</p>
          </div>
          <div class="progress-wrap">
            <el-progress :percentage="plan.progress" :stroke-width="10" />
          </div>
          <el-button size="small" text type="danger" @click="removePlan(plan.id)">
            <el-icon><Delete /></el-icon>删除
          </el-button>
        </div>
        <div v-if="expanded === plan.id" class="plan-tasks">
          <ol class="phase-timeline">
            <li
              v-for="phase in phases"
              :key="phase.name"
              class="tl-phase"
              :class="{ on: isPhaseActive(plan, phase.name), done: isPhaseDone(plan, phase.name) }"
            >
              <span class="tl-dot" aria-hidden="true">{{ phase.name.slice(0, 1) }}</span>
              <div class="tl-body">
                <div class="tl-head">
                  <h4>{{ phase.name }}阶段</h4>
                  <span class="tl-count">{{ phaseStat(plan, phase.name).done }} / {{ phaseStat(plan, phase.name).total }} 项</span>
                </div>
                <el-checkbox-group :model-value="plan.tasks.filter(t => t.phase === phase.name && t.done).map(t => t.key)" @change="keys => toggleTasks(plan, phase.name, keys)">
                  <el-checkbox v-for="task in plan.tasks.filter(t => t.phase === phase.name)" :key="task.key" :value="task.key">
                    <span class="task-text"><b>{{ task.subject }}</b> · {{ task.task }}</span>
                  </el-checkbox>
                </el-checkbox-group>
              </div>
            </li>
          </ol>
        </div>
        <div class="plan-item-foot">
          <el-button size="small" text type="primary" @click="expanded = expanded === plan.id ? '' : plan.id">
            {{ expanded === plan.id ? '收起任务' : '展开任务' }}
          </el-button>
          <span v-if="plan.updated_at" class="updated-at">更新于 {{ formatTime(plan.updated_at) }}</span>
        </div>
      </article>
    </section>

    <!-- 生成计划抽屉：表单与预览收纳，列表优先 -->
    <el-drawer
      v-model="genDrawerVisible"
      title="生成我的计划"
      direction="rtl"
      size="460px"
      append-to-body
    >
      <div class="gen-drawer-body">
      <el-form :model="form" label-position="top" class="gen-form">
        <el-form-item label="覆盖科目">
          <el-checkbox-group v-model="form.subjects">
            <el-checkbox v-for="s in subjects" :key="s" :value="s" :label="s" />
          </el-checkbox-group>
        </el-form-item>
        <div class="gen-grid">
          <el-form-item label="每日学习时长（小时）">
            <el-input-number v-model="form.dailyHours" :min="1" :max="16" :step="1" />
          </el-form-item>
          <el-form-item v-for="phase in phases" :key="phase.name" :label="`${phase.name}阶段（月）`">
            <el-input-number v-model="form.phaseMonths[phase.name]" :min="1" :max="12" :step="1" />
          </el-form-item>
        </div>
        <el-form-item>
          <el-button type="primary" :loading="generating" @click="generate">
            <el-icon><MagicStick /></el-icon>生成计划
          </el-button>
        </el-form-item>
      </el-form>

      <!-- 预览 -->
      <template v-if="preview">
        <el-divider content-position="left">计划预览（共 {{ preview.tasks.length }} 项任务）</el-divider>
        <div v-for="phase in phases" :key="phase.name" class="preview-phase">
          <h4>{{ phase.name }}阶段 · {{ phaseMonthsLabel(phase.name) }}</h4>
          <el-checkbox-group v-model="previewDoneKeys" class="preview-tasks">
            <el-checkbox
              v-for="task in tasksOfPhase(phase.name)"
              :key="task.key"
              :value="task.key"
            >
              <span class="task-text"><b>{{ task.subject }}</b> · {{ task.task }}</span>
            </el-checkbox>
          </el-checkbox-group>
        </div>
        <div class="preview-actions">
          <el-input v-model="planTitle" placeholder="计划名称（默认：我的备考计划）" class="title-input" />
          <el-button type="primary" :loading="saving" @click="savePlan">保存这份计划</el-button>
        </div>
      </template>
      </div>
    </el-drawer>
  </div>
</template>

<script setup>
import { computed, onMounted, reactive, ref } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { Delete, MagicStick } from '@element-plus/icons-vue'
import studyPlanApi from '@/api/studyPlan'

const subjects = ['数学', '英语', '政治', '专业课']
const phases = [
  { name: '基础', icon: '📖', months: 2, items: ['通读教材 / 基础讲义，搭建知识框架', '课后习题逐题完成', '公式、概念、单词整理成册'] },
  { name: '强化', icon: '✍️', months: 3, items: ['题型专项训练，习题册刷题', '历年真题逐题研究', '错题整理进错题本并定期复盘'] },
  { name: '冲刺', icon: '⏱️', months: 1, items: ['历年真题套卷限时模拟', '高频考点集中背诵', '答题规范与时间分配训练'] },
]

const form = reactive({
  subjects: [...subjects],
  dailyHours: 6,
  phaseMonths: { 基础: 2, 强化: 3, 冲刺: 1 }
})
const generating = ref(false)
const saving = ref(false)
const preview = ref(null)
const previewDoneKeys = ref([])
const planTitle = ref('')

const savedPlans = ref([])
const genDrawerVisible = ref(false)
const plansLoading = ref(false)
const expanded = ref('')

const tasksOfPhase = (phase) => (preview.value?.tasks || []).filter(t => t.phase === phase)
const phaseMonthsLabel = (phase) => `${form.phaseMonths[phase]} 个月`

async function generate() {
  generating.value = true
  previewDoneKeys.value = []
  try {
    const res = await studyPlanApi.generate({
      subjects: form.subjects,
      daily_hours: form.dailyHours,
      phase_months: { ...form.phaseMonths }
    })
    preview.value = res
    previewDoneKeys.value = []
    ElMessage.success(`已生成 ${res.total} 项任务`)
  } catch {
    ElMessage.error('生成失败，请稍后再试')
  } finally {
    generating.value = false
  }
}

async function savePlan() {
  saving.value = true
  try {
    const tasks = (preview.value?.tasks || []).map(task => ({
      ...task,
      done: previewDoneKeys.value.includes(task.key)
    }))
    const res = await studyPlanApi.save({
      title: planTitle.value,
      subjects: preview.value.subjects,
      daily_hours: preview.value.dailyHours,
      phase_months: preview.value.phaseMonths,
      tasks
    })
    savedPlans.value.unshift(res)
    preview.value = null
    planTitle.value = ''
    genDrawerVisible.value = false
    ElMessage.success('计划已保存')
  } catch {
    ElMessage.error('保存失败，请重试')
  } finally {
    saving.value = false
  }
}

async function loadPlans() {
  plansLoading.value = true
  try {
    const res = await studyPlanApi.list()
    savedPlans.value = res.items || []
  } catch {
    ElMessage.error('加载计划失败')
  } finally {
    plansLoading.value = false
  }
}

// 阶段任务统计
function phaseStat(plan, phase) {
  const list = (plan.tasks || []).filter(t => t.phase === phase)
  return { total: list.length, done: list.filter(t => t.done).length }
}
// 当前阶段：有任务、未全部完成、且前序阶段都已完成
function isPhaseActive(plan, phase) {
  const idx = phases.findIndex(p => p.name === phase)
  for (let i = 0; i < idx; i++) {
    const st = phaseStat(plan, phases[i].name)
    if (st.total > 0 && st.done < st.total) return false
  }
  const st = phaseStat(plan, phase)
  return st.total > 0 && st.done < st.total
}
function isPhaseDone(plan, phase) {
  const st = phaseStat(plan, phase)
  return st.total > 0 && st.done === st.total
}
async function toggleTasks(plan, phase, keys) {
  const next = plan.tasks.map(task => ({
    ...task,
    done: task.phase === phase ? keys.includes(task.key) : task.done
  }))
  try {
    const res = await studyPlanApi.update(plan.id, { tasks: next })
    Object.assign(plan, res)
  } catch {
    ElMessage.error('保存进度失败')
  }
}

async function removePlan(id) {
  try {
    await ElMessageBox.confirm('确定删除这份计划吗？', '删除确认', { type: 'warning' })
  } catch {
    return
  }
  try {
    await studyPlanApi.remove(id)
    savedPlans.value = savedPlans.value.filter(plan => plan.id !== id)
    ElMessage.success('已删除')
  } catch {
    ElMessage.error('删除失败')
  }
}

const formatTime = (iso) => iso ? new Date(iso).toLocaleDateString('zh-CN') : ''
onMounted(loadPlans)
</script>

<style scoped lang="scss">
.plan-page { max-width: none; }

/* 生成计划触发按钮（页头右侧） */
.gen-trigger { margin-left: auto; }

.gen-drawer-body {
  display: flex;
  flex-direction: column;
  gap: 8px;
  padding-bottom: 16px;
}
.gen-drawer-body .preview-phase {
  margin-top: var(--space-3);
}
.page-header { margin-bottom: var(--space-6); }
.page-title-row { display: flex; align-items: center; gap: 14px; }
.page-seal {
  flex: 0 0 auto; width: 46px; height: 46px; display: grid; place-items: center;
  border-radius: var(--radius-sm); background: var(--color-primary); color: var(--color-text-inverse);
  font-family: var(--font-serif); font-size: 22px; font-weight: var(--weight-semibold);
  box-shadow: none;
}
.page-header h2 { margin: 0; color: var(--color-text-primary); font-size: var(--text-2xl); }
.page-header p { margin: 6px 0 0; color: var(--color-text-secondary); }

/* 三阶段：左侧色带 + 右上序号，去掉大阴影，并列时不互相抢 */
.phase-grid { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: var(--space-4); counter-reset: phase; }
.phase-card {
  position: relative;
  padding: var(--space-5) var(--space-5) var(--space-5) calc(var(--space-5) + 6px);
  border: 1px solid var(--color-border);
  border-radius: var(--radius-md);
  background: var(--color-surface);
  counter-increment: phase;
  overflow: hidden;
}
.phase-card::before {
  content: '0' counter(phase);
  position: absolute;
  top: var(--space-4);
  right: var(--space-5);
  font-family: var(--font-serif);
  font-size: 26px;
  line-height: 1;
  color: var(--color-border-strong);
}
.phase-card::after {
  content: '';
  position: absolute;
  left: 0; top: 0; bottom: 0;
  width: 3px;
  background: var(--blue);
}
.phase-card:nth-child(2)::after { background: var(--gold); }
.phase-card:nth-child(3)::after { background: var(--color-primary); }
.phase-head { display: flex; align-items: center; gap: var(--space-3); margin-bottom: var(--space-4); }
.phase-icon { font-size: 24px; line-height: 1; }
.phase-head h3 { margin: 0; color: var(--color-text-primary); font-size: var(--text-md); }
.phase-head p { margin: 3px 0 0; color: var(--color-text-secondary); font-size: var(--text-xs); }
.phase-card ul { margin: 0; padding-left: 17px; display: grid; gap: 7px; color: var(--color-text-regular); font-size: var(--text-sm); line-height: 1.65; }

/* 区块不再套大卡片：用上分隔线 + 留白建立层次 */
.generate-section, .my-plans {
  margin-top: var(--space-10);
  padding: var(--space-6) 0 0;
  border: none;
  border-top: 1px solid var(--color-border);
  border-radius: 0;
  background: transparent;
}
.section-header { display: flex; align-items: flex-start; justify-content: space-between; margin-bottom: var(--space-5); }
.section-header h2 { margin: 0; color: var(--color-text-primary); font-size: var(--text-lg); }
.section-header p { margin: 5px 0 0; color: var(--color-text-secondary); font-size: var(--text-base); }
.gen-form { max-width: 720px; }
.gen-grid { display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: 0 var(--space-4); }

.preview-phase { margin-bottom: var(--space-4); }
.preview-phase h4 { margin: 0 0 var(--space-2); color: var(--color-text-primary); font-size: var(--text-base); }
.preview-tasks { display: grid; gap: 4px; }
.task-text { font-size: var(--text-base); color: var(--color-text-regular); }
.preview-actions { display: flex; align-items: center; gap: 12px; margin-top: var(--space-4); }
.title-input { max-width: 320px; }

/* 计划列表改为行式，靠发丝线分隔，不再每条都包一层卡 */
.plan-item {
  border: none;
  border-bottom: 1px solid var(--color-border);
  border-radius: 0;
  padding: var(--space-4) 0;
  margin-bottom: 0;
  transition: background-color var(--motion-fast) var(--ease-standard);
}
.plan-item:last-child { border-bottom: none; }
.plan-item-head { display: flex; align-items: center; gap: var(--space-4); }
.plan-item-head h4 { margin: 0; color: var(--color-text-primary); font-size: var(--text-base); }
.plan-item-head p { margin: 4px 0 0; color: var(--color-text-secondary); font-size: var(--text-xs); }
.progress-wrap { flex: 1; min-width: 160px; }
.plan-tasks { margin-top: var(--space-4); border-top: 1px dashed var(--color-border); padding-top: var(--space-4); }

/* 阶段任务：纵向时间轴 */
.phase-timeline {
  margin: 0;
  padding: 0 0 0 4px;
  list-style: none;
  position: relative;
}
.phase-timeline::before {
  content: '';
  position: absolute;
  left: 17px;
  top: 14px;
  bottom: 16px;
  width: 1px;
  background: var(--color-border);
}
.tl-phase { position: relative; display: flex; gap: 14px; }
.tl-phase + .tl-phase { margin-top: var(--space-4); }
.tl-dot {
  flex: 0 0 auto;
  width: 28px;
  height: 28px;
  display: grid;
  place-items: center;
  border-radius: 50%;
  border: 1px solid var(--color-border);
  background: var(--color-surface);
  color: var(--color-text-secondary);
  font-family: var(--font-serif);
  font-size: 12px;
  position: relative;
  z-index: 1;
}
.tl-phase.on .tl-dot {
  border-color: var(--color-primary);
  color: var(--red-deep);
  background: var(--red-soft);
}
.tl-phase.done .tl-dot {
  border-color: var(--green);
  color: var(--green-deep);
  background: var(--green-soft);
}
.tl-body { flex: 1; min-width: 0; padding-top: 3px; }
.tl-head {
  display: flex;
  align-items: baseline;
  gap: 10px;
  margin-bottom: var(--space-2);
}
.tl-head h4 { margin: 0; color: var(--color-text-primary); font-size: var(--text-base); font-weight: var(--weight-semibold); }
.tl-phase.on .tl-head h4 { color: var(--color-primary-700); }
.tl-count { font-size: var(--text-xs); color: var(--color-text-muted); font-variant-numeric: tabular-nums; }
.plan-item-foot { display: flex; align-items: center; justify-content: space-between; margin-top: var(--space-2); }
.updated-at { color: var(--color-text-muted); font-size: var(--text-xs); }
.list-loading { padding: var(--space-4); }

@media (max-width: 900px) {
  .phase-grid { grid-template-columns: 1fr; }
  .gen-grid { grid-template-columns: 1fr 1fr; }
  .plan-item-head { flex-wrap: wrap; }
  .progress-wrap { flex-basis: 100%; }
}
</style>
