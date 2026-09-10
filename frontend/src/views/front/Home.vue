<!-- 首页 - 用户端导航入口 -->
<template>
  <div class="home-page">
    <section class="agent-hero" aria-labelledby="agent-title">
      <div class="agent-lead">
        <div class="agent-label"><el-icon><Service /></el-icon>今日膳食助手</div>
        <h1 id="agent-title">{{ historyList.length ? '从最近的方案继续，按需要做局部调整' : '先建立健康依据，再开始今天的膳食规划' }}</h1>
        <p>助手会优先读取健康档案与近期偏好，遇到体检指标不明确时先请你确认，再给出饮食建议。</p>
        <div class="agent-actions">
          <el-button type="primary" size="large" @click="router.push(historyList.length ? '/front/history' : '/front/archive')">
            <el-icon><ArrowRight /></el-icon>{{ historyList.length ? '继续最近方案' : '完善健康档案' }}
          </el-button>
          <el-button size="large" @click="router.push('/front/chat')">
            <el-icon><ChatDotRound /></el-icon>告诉助手新变化
          </el-button>
        </div>
      </div>

      <div class="today-plan" aria-labelledby="today-plan-title">
        <div class="panel-heading">
          <div>
            <span>下一步</span>
            <h2 id="today-plan-title">今日建议顺序</h2>
          </div>
          <el-icon aria-hidden="true"><Calendar /></el-icon>
        </div>
        <ol>
          <li>
            <span class="step-icon"><el-icon><User /></el-icon></span>
            <div><strong>确认健康档案</strong><p>检查慢病、过敏原与近期体征是否有变化。</p></div>
          </li>
          <li>
            <span class="step-icon"><el-icon><Food /></el-icon></span>
            <div><strong>生成或继续计划</strong><p>营养值以估算结果展示，可在方案中继续微调。</p></div>
          </li>
          <li>
            <span class="step-icon"><el-icon><ChatDotRound /></el-icon></span>
            <div><strong>只修改需要变化的部分</strong><p>通过对话说明替换范围，尽量保留满意内容。</p></div>
          </li>
        </ol>
      </div>
    </section>

    <section class="planning-section" aria-labelledby="planning-title">
      <div class="section-header">
        <div>
          <h2 id="planning-title">选择规划方式</h2>
          <p>约束先行，生成后仍可查看营养依据并做局部修改。</p>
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

    <section class="recent-section" aria-labelledby="recent-title">
      <div class="section-header compact">
        <div>
          <h2 id="recent-title">近期变化</h2>
          <p>最近生成的方案会显示在这里，方便继续查看或调整。</p>
        </div>
        <el-button text type="primary" @click="router.push('/front/history')">查看全部<el-icon><ArrowRight /></el-icon></el-button>
      </div>

      <el-skeleton v-if="historyLoading" :rows="3" animated aria-label="正在加载近期方案" />
      <el-alert v-else-if="historyError" type="error" :closable="false" show-icon>
        <template #title>近期方案暂时无法加载</template>
        <el-button text type="danger" @click="loadHistory"><el-icon><Refresh /></el-icon>重新加载</el-button>
      </el-alert>
      <div v-else-if="historyList.length" class="history-list">
        <article v-for="item in historyList" :key="item.id" class="history-item">
          <span class="history-icon"><el-icon><component :is="item.type === '单人餐' ? Food : Dish" /></el-icon></span>
          <div class="history-info">
            <strong>{{ item.name }}</strong>
            <div><el-tag type="success" effect="plain" size="small">{{ item.type }}</el-tag><time>{{ item.time }}</time></div>
          </div>
          <el-button plain @click="router.push('/front/history')">查看</el-button>
        </article>
      </div>
      <el-empty v-else description="还没有膳食方案">
        <el-button type="primary" @click="router.push('/front/single-diet')">创建第一个方案</el-button>
      </el-empty>
    </section>

    <el-alert class="estimate-note" type="info" :closable="false" show-icon title="营养数据为基于菜谱与份量的估算值，不替代医疗诊断或个体化医嘱。" />
  </div>
</template>

<script setup>
import { onMounted, markRaw, ref } from 'vue'
import { useRouter } from 'vue-router'
import dietApi from '@/api/diet'
import {
  User,
  Food,
  Dish,
  ChatDotRound,
  ArrowRight,
  Calendar,
  Refresh,
  Service
} from '@element-plus/icons-vue'

const router = useRouter()

const features = [
  {
    key: 'single',
    title: '单人餐规划',
    desc: '按档案、餐次、目标热量和临时忌口生成。',
    icon: markRaw(Food),
    path: '/front/single-diet'
  },
  {
    key: 'period',
    title: '周期计划',
    desc: '规划 3、7 或 30 天，并锁定满意餐次。',
    icon: markRaw(Calendar),
    path: '/front/period-plan'
  },
  {
    key: 'banquet',
    title: '多人宴席规划',
    desc: '合并参与者禁忌，同时保留个人营养核算。',
    icon: markRaw(Dish),
    path: '/front/banquet'
  },
  {
    key: 'chat',
    title: '对话修改',
    desc: '补充新情况，只调整受影响的菜品或餐次。',
    icon: markRaw(ChatDotRound),
    path: '/front/chat'
  },
  {
    key: 'knowledge',
    title: '营养指南',
    desc: '浏览卫健委发布的营养指南和膳食知识。',
    icon: markRaw(Service),
    path: '/front/knowledge'
  }
]

const historyList = ref([])
const historyLoading = ref(false)
const historyError = ref(false)

async function loadHistory() {
  historyLoading.value = true
  historyError.value = false
  try {
    const res = await dietApi.getHistory({ page: 1, page_size: 5 })
    historyList.value = (res.items || []).map(item => ({
      id: item.id,
      name: item.kind === 'single' ? '单人餐方案' : '多人宴席',
      type: item.kind === 'single' ? '单人餐' : '多人宴席',
      time: item.created_at
    }))
  } catch (err) {
    console.error('获取历史方案失败:', err)
    historyError.value = true
  } finally {
    historyLoading.value = false
  }
}

onMounted(loadHistory)
</script>

<style scoped lang="scss">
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
  max-width: 17ch;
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

.today-plan {
  padding: var(--space-5);
  border-radius: var(--radius-md);
  background: var(--color-surface-soft);
  border: 1px solid var(--color-border);
}

.panel-heading {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: var(--space-4);
  padding-bottom: var(--space-4);
  border-bottom: 1px solid var(--color-border);
}

.panel-heading span {
  color: var(--color-text-secondary);
  font-size: 13px;
}

.panel-heading h2 {
  margin: 3px 0 0;
  color: var(--color-text-primary);
  font-size: 18px;
}

.panel-heading > .el-icon {
  width: 44px;
  height: 44px;
  border-radius: var(--radius-sm);
  background: var(--color-primary-100);
  color: var(--color-primary-700);
  font-size: 22px;
}

.today-plan ol {
  display: grid;
  gap: var(--space-4);
  margin: var(--space-4) 0 0;
  list-style: none;
}

.today-plan li {
  display: grid;
  grid-template-columns: 36px minmax(0, 1fr);
  gap: var(--space-3);
}

.step-icon {
  width: 36px;
  height: 36px;
  display: grid;
  place-items: center;
  border: 1px solid var(--color-primary-200);
  border-radius: var(--radius-sm);
  color: var(--color-primary-700);
  background: var(--color-surface);
}

.today-plan strong { color: var(--color-text-primary); }
.today-plan p { margin: 3px 0 0; color: var(--color-text-secondary); font-size: 13px; line-height: 1.55; }

.planning-section,
.recent-section {
  margin-top: var(--space-8);
}

.section-header {
  display: flex;
  align-items: flex-end;
  justify-content: space-between;
  gap: var(--space-4);
  margin-bottom: var(--space-4);
}

.section-header h2 { margin: 0; color: var(--color-text-primary); font-size: 22px; }
.section-header p { margin: 5px 0 0; color: var(--color-text-secondary); font-size: 14px; }

.feature-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: var(--space-4);
}

.feature-card {
  min-height: 112px;
  display: grid;
  grid-template-columns: 48px minmax(0, 1fr) 44px;
  align-items: center;
  gap: var(--space-4);
  padding: var(--space-5);
  border: 1px solid var(--color-border);
  border-radius: var(--radius-md);
  background: var(--color-surface);
  color: inherit;
  text-align: left;
  transition: border-color var(--motion-base) var(--ease-standard), box-shadow var(--motion-base) var(--ease-standard), transform var(--motion-fast) var(--ease-standard);
}

.feature-card:hover,
.feature-card:focus-visible {
  border-color: var(--color-primary-200);
  box-shadow: var(--shadow-md);
}

.feature-card:active { transform: scale(0.99); }
.feature-icon { width: 48px; height: 48px; display: grid; place-items: center; border-radius: var(--radius-sm); background: var(--color-primary-50); color: var(--color-primary-700); font-size: 22px; }
.feature-copy { min-width: 0; display: grid; gap: 5px; }
.feature-copy strong { color: var(--color-text-primary); font-size: 16px; }
.feature-copy span { color: var(--color-text-secondary); font-size: 13px; line-height: 1.55; }
.feature-arrow { justify-self: end; color: var(--color-primary-700); }

.recent-section {
  padding: var(--space-6);
  border: 1px solid var(--color-border);
  border-radius: var(--radius-lg);
  background: var(--color-surface);
}

.history-list { display: grid; gap: var(--space-2); }
.history-item { min-height: 68px; display: grid; grid-template-columns: 44px minmax(0, 1fr) auto; align-items: center; gap: var(--space-3); padding: var(--space-3); border-radius: var(--radius-sm); }
.history-item + .history-item { border-top: 1px solid var(--color-border); border-radius: 0; }
.history-icon { width: 44px; height: 44px; display: grid; place-items: center; border-radius: var(--radius-sm); background: var(--color-primary-50); color: var(--color-primary-700); }
.history-info { min-width: 0; }
.history-info strong { display: block; margin-bottom: 5px; color: var(--color-text-primary); }
.history-info div { display: flex; align-items: center; gap: var(--space-2); color: var(--color-text-secondary); font-size: 12px; }
.estimate-note { margin-top: var(--space-5); }

@media (max-width: 900px) {
  .agent-hero { grid-template-columns: 1fr; }
  .agent-lead h1 { max-width: 22ch; }
}

@media (max-width: 640px) {
  .home-page { padding: 0 0 var(--space-6); }
  .agent-hero { padding: var(--space-5); border-radius: var(--radius-md); }
  .agent-actions { display: grid; }
  .agent-actions .el-button { width: 100%; margin-left: 0; }
  .feature-grid { grid-template-columns: 1fr; }
  .feature-card { grid-template-columns: 44px minmax(0, 1fr) 24px; padding: var(--space-4); }
  .recent-section { padding: var(--space-4); border-radius: var(--radius-md); }
  .section-header.compact { align-items: flex-start; }
  .section-header.compact > .el-button { flex: 0 0 auto; }
  .history-item { grid-template-columns: 44px minmax(0, 1fr); }
  .history-item > .el-button { grid-column: 2; justify-self: start; margin-left: 0; }
}
</style>
