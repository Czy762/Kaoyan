<!-- 学习计划 - 三阶段备考路线 + 引导生成个性化计划 -->
<template>
  <div class="plan-page">
    <div class="page-header">
      <h2>📅 学习计划</h2>
      <p>备考按「基础 → 强化 → 冲刺」三阶段推进，让助手为你生成阶段化计划。</p>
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

    <section class="generate-section" aria-labelledby="generate-title">
      <div class="section-header">
        <div>
          <h2 id="generate-title">让助手生成你的计划</h2>
          <p>在问答大厅用一句话描述你的情况，助手会按科目、阶段、每日时长生成可执行计划。</p>
        </div>
      </div>
      <div class="prompt-list">
        <button v-for="p in prompts" :key="p" class="prompt-chip" @click="askAssistant(p)">
          <el-icon><ChatDotRound /></el-icon>{{ p }}
        </button>
      </div>
    </section>

    <el-alert class="plan-note" type="info" :closable="false" show-icon title="计划由规则化生成器产出（可复算），可在对话中说明科目、阶段月数与每日时长后重新生成。" />
  </div>
</template>

<script setup>
import { useRouter } from 'vue-router'
import { ChatDotRound } from '@element-plus/icons-vue'

const router = useRouter()

const phases = [
  {
    name: '基础',
    icon: '📖',
    months: 2,
    items: ['通读教材 / 基础讲义，搭建知识框架', '课后习题逐题完成', '公式、概念、单词整理成册'],
  },
  {
    name: '强化',
    icon: '✍️',
    months: 3,
    items: ['题型专项训练，习题册刷题', '历年真题逐题研究', '错题整理进错题本并定期复盘'],
  },
  {
    name: '冲刺',
    icon: '⏱️',
    months: 1,
    items: ['历年真题套卷限时模拟', '高频考点集中背诵', '答题规范与时间分配训练'],
  },
]

const prompts = [
  '帮我做个考研数学复习计划',
  '帮我做一份 6 个月的英语备考计划，每天 8 小时',
  '我专业课 408，基础阶段该看什么，帮我安排一下',
  '冲刺阶段只剩 1 个月，帮我排一个政治背诵计划',
]

function askAssistant(prompt) {
  router.push({ path: '/front/chat', query: { prompt } })
}
</script>

<style scoped lang="scss">
.plan-page {
  max-width: 1100px;
  margin: 0 auto;
}
.page-header { margin-bottom: var(--space-6); }
.page-header h2 { margin: 0; color: var(--color-text-primary); font-size: 24px; }
.page-header p { margin: 6px 0 0; color: var(--color-text-secondary); }

.phase-grid {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: var(--space-4);
}
.phase-card {
  padding: var(--space-5);
  border: 1px solid var(--color-border);
  border-radius: var(--radius-lg);
  background: var(--color-surface);
  box-shadow: var(--shadow-card);
}
.phase-head { display: flex; align-items: center; gap: var(--space-3); margin-bottom: var(--space-4); }
.phase-icon { font-size: 30px; }
.phase-head h3 { margin: 0; color: var(--color-text-primary); font-size: 18px; }
.phase-head p { margin: 3px 0 0; color: var(--color-text-secondary); font-size: 13px; }
.phase-card ul { margin: 0; padding-left: 18px; display: grid; gap: 8px; color: var(--color-text-regular); font-size: 14px; line-height: 1.6; }

.generate-section { margin-top: var(--space-8); padding: var(--space-6); border: 1px solid var(--color-border); border-radius: var(--radius-lg); background: var(--color-surface); }
.section-header { margin-bottom: var(--space-4); }
.section-header h2 { margin: 0; color: var(--color-text-primary); font-size: 20px; }
.section-header p { margin: 5px 0 0; color: var(--color-text-secondary); font-size: 14px; }
.prompt-list { display: flex; flex-wrap: wrap; gap: 10px; }
.prompt-chip {
  min-height: 42px; padding: 8px 16px; display: inline-flex; align-items: center; gap: 8px;
  border: 1px solid var(--color-primary-200); border-radius: var(--radius-pill);
  background: #fff; color: var(--color-primary-700); cursor: pointer; font-size: 14px;
}
.prompt-chip:hover { background: var(--color-primary-50); }

.plan-note { margin-top: var(--space-5); }

@media (max-width: 900px) {
  .phase-grid { grid-template-columns: 1fr; }
}
</style>
