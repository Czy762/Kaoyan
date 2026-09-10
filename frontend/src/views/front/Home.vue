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

      <div class="today-plan" aria-labelledby="phase-title">
        <div class="panel-heading">
          <div>
            <span>备考阶段</span>
            <h2 id="phase-title">基础 → 强化 → 冲刺</h2>
          </div>
          <el-icon aria-hidden="true"><Calendar /></el-icon>
        </div>
        <ol>
          <li>
            <span class="step-icon"><el-icon><Notebook /></el-icon></span>
            <div><strong>基础阶段</strong><p>通读教材、搭建知识框架、整理公式与概念。</p></div>
          </li>
          <li>
            <span class="step-icon"><el-icon><EditPen /></el-icon></span>
            <div><strong>强化阶段</strong><p>专项刷题、吃透真题、建立错题本。</p></div>
          </li>
          <li>
            <span class="step-icon"><el-icon><Timer /></el-icon></span>
            <div><strong>冲刺阶段</strong><p>限时套卷模拟、背诵高频考点、复盘错题。</p></div>
          </li>
        </ol>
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
import { markRaw } from 'vue'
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

const router = useRouter()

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
    title: '真题刷题',
    desc: '按科目浏览真题资料，拍题问解析。',
    icon: markRaw(EditPen),
    path: '/front/exercise'
  },
  {
    key: 'wrongbook',
    title: '错题本',
    desc: '记录错题与错因，按复习节奏回看。',
    icon: markRaw(Notebook),
    path: '/front/wrong-book'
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

.panel-heading span { color: var(--color-text-secondary); font-size: 13px; }
.panel-heading h2 { margin: 3px 0 0; color: var(--color-text-primary); font-size: 18px; }
.panel-heading > .el-icon { width: 44px; height: 44px; border-radius: var(--radius-sm); background: var(--color-primary-100); color: var(--color-primary-700); font-size: 22px; }

.today-plan ol { display: grid; gap: var(--space-4); margin: var(--space-4) 0 0; list-style: none; }
.today-plan li { display: grid; grid-template-columns: 36px minmax(0, 1fr); gap: var(--space-3); }
.step-icon { width: 36px; height: 36px; display: grid; place-items: center; border: 1px solid var(--color-primary-200); border-radius: var(--radius-sm); color: var(--color-primary-700); background: var(--color-surface); }
.today-plan strong { color: var(--color-text-primary); }
.today-plan p { margin: 3px 0 0; color: var(--color-text-secondary); font-size: 13px; line-height: 1.55; }

.planning-section, .recent-section { margin-top: var(--space-8); }
.section-header { display: flex; align-items: flex-end; justify-content: space-between; gap: var(--space-4); margin-bottom: var(--space-4); }
.section-header h2 { margin: 0; color: var(--color-text-primary); font-size: 22px; }
.section-header p { margin: 5px 0 0; color: var(--color-text-secondary); font-size: 14px; }

.feature-grid { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: var(--space-4); }
.feature-card {
  min-height: 112px; display: grid; grid-template-columns: 48px minmax(0, 1fr) 44px;
  align-items: center; gap: var(--space-4); padding: var(--space-5);
  border: 1px solid var(--color-border); border-radius: var(--radius-md); background: var(--color-surface);
  color: inherit; text-align: left;
  transition: border-color var(--motion-base) var(--ease-standard), box-shadow var(--motion-base) var(--ease-standard), transform var(--motion-fast) var(--ease-standard);
}
.feature-card:hover, .feature-card:focus-visible { border-color: var(--color-primary-200); box-shadow: var(--shadow-md); }
.feature-card:active { transform: scale(0.99); }
.feature-icon { width: 48px; height: 48px; display: grid; place-items: center; border-radius: var(--radius-sm); background: var(--color-primary-50); color: var(--color-primary-700); font-size: 22px; }
.feature-copy { min-width: 0; display: grid; gap: 5px; }
.feature-copy strong { color: var(--color-text-primary); font-size: 16px; }
.feature-copy span { color: var(--color-text-secondary); font-size: 13px; line-height: 1.55; }
.feature-arrow { justify-self: end; color: var(--color-primary-700); }

.recent-section { padding: var(--space-6); border: 1px solid var(--color-border); border-radius: var(--radius-lg); background: var(--color-surface); }
.tip-list { display: grid; gap: var(--space-3); }
.tip-item { min-height: 64px; display: grid; grid-template-columns: 44px minmax(0, 1fr); align-items: center; gap: var(--space-3); padding: var(--space-3); border-radius: var(--radius-sm); }
.tip-item + .tip-item { border-top: 1px solid var(--color-border); border-radius: 0; }
.tip-icon { width: 44px; height: 44px; display: grid; place-items: center; border-radius: var(--radius-sm); background: var(--color-primary-50); color: var(--color-primary-700); font-size: 20px; }
.tip-item strong { display: block; margin-bottom: 4px; color: var(--color-text-primary); }
.tip-item p { margin: 0; color: var(--color-text-secondary); font-size: 13px; line-height: 1.6; }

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
}
</style>
