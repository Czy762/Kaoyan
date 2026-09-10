<template>
  <div>
    <!-- Hero Banner -->
    <el-card class="hero-banner" shadow="never">
      <div class="hero-content">
        <div class="hero-text">
          <h1>🥗 您的智能膳食规划助手</h1>
          <p>基于 AI + RAG 技术，为您量身定制个性化膳食方案</p>
          <p class="hero-sub">支持单人单餐 · 多人宴席 · 多轮对话 · 过敏原自动过滤</p>
        </div>
        <div class="hero-visual">
          <div class="hero-emoji">🍽️</div>
        </div>
      </div>
    </el-card>

    <!-- Quick Actions -->
    <div class="section-title">
      <h2>快捷功能</h2>
    </div>
    <el-row :gutter="16" class="mb-24">
      <el-col :xs="24" :sm="12" :md="6" v-for="card in quickCards" :key="card.title">
        <el-card class="quick-card" shadow="hover" @click="router.push(card.path)">
          <div class="quick-icon">{{ card.icon }}</div>
          <div class="quick-title">{{ card.title }}</div>
          <div class="quick-desc">{{ card.desc }}</div>
        </el-card>
      </el-col>
    </el-row>

    <!-- Recent Plans -->
    <div class="section-title flex-center gap-16" style="justify-content: space-between;">
      <h2>近期方案</h2>
      <router-link to="/front/history" class="link">查看全部</router-link>
    </div>
    <el-row :gutter="16" class="mb-24">
      <el-col :xs="24" :sm="12" :md="8" v-for="plan in recentPlans" :key="plan.id">
        <el-card class="plan-card" shadow="hover">
          <div class="plan-header">
            <el-tag :type="plan.kind === 'multi' ? 'warning' : 'success'" size="small">
              {{ plan.kind === 'multi' ? '多人宴席' : '单人餐' }}
            </el-tag>
            <span class="plan-time">{{ plan.created_at?.slice(0, 16) }}</span>
          </div>
          <div class="plan-dishes">
            <el-tag v-for="d in plan.dishes?.slice(0, 3)" :key="d.recipe_id || d.id" size="small" class="mt-8">
              {{ d.name }}
            </el-tag>
          </div>
          <div class="plan-nutrition" v-if="plan.total_nutrition?.calories">
            热量 {{ plan.total_nutrition.calories }} kcal ·
            蛋白 {{ plan.total_nutrition.protein }}g
          </div>
        </el-card>
      </el-col>
    </el-row>

    <!-- Tips Carousel -->
    <el-card class="tips-card" shadow="never">
      <template #header>
        <span>📚 饮食科普小贴士</span>
      </template>
      <el-carousel height="80px" :interval="5000">
        <el-carousel-item v-for="tip in dietTips" :key="tip">
          <div class="tip-text">{{ tip }}</div>
        </el-carousel-item>
      </el-carousel>
    </el-card>
  </div>
</template>

<script setup>
import { ref, onMounted } from 'vue'
import { useRouter } from 'vue-router'
import { recommendAPI } from '@/api/modules'

const router = useRouter()

const quickCards = [
  { icon: '🍚', title: '单人餐规划', desc: '根据健康档案生成专属膳食方案', path: '/front/single-diet' },
  { icon: '🎉', title: '多人宴席规划', desc: '多人约束统筹，全员过敏原过滤', path: '/front/banquet' },
  { icon: '💬', title: 'AI 对话大厅', desc: '多轮对话，最小改动调整菜单', path: '/front/chat' },
  { icon: '📖', title: '菜谱大全', desc: '2000+ 道菜，多条件筛选浏览', path: '/front/dish-list' },
  { icon: '📚', title: '营养指南', desc: '浏览卫健委发布的膳食知识', path: '/front/knowledge' },
]

const dietTips = ref([
  '每日盐摄入应少于5克，高血压患者更需严格控制',
  '糖尿病患者应选择低GI食物，避免精制糖',
  '痛风患者应限制高嘌呤食物：内脏、海鲜、啤酒',
  '每人每天应摄入300-500克蔬菜，种类多样化',
  '优质蛋白来源：鱼类、禽肉、豆制品',
  '每日饮水量建议1500-1700毫升',
])

const recentPlans = ref([])

onMounted(async () => {
  try {
    const res = await recommendAPI.history({ page: 1, page_size: 3 })
    recentPlans.value = res.items || []
  } catch (e) { /* ignore */ }
})
</script>

<style scoped>
.hero-banner { margin-bottom: 24px; }
.hero-content { display: flex; align-items: center; justify-content: space-between; padding: 8px 0; }
.hero-text h1 { font-size: 24px; color: var(--color-dark-green); margin-bottom: 8px; }
.hero-text p { color: var(--color-text-secondary); font-size: 14px; }
.hero-sub { font-size: 13px; color: var(--color-text-muted); margin-top: 4px; }
.hero-visual { font-size: 80px; }
.section-title h2 { font-size: 18px; color: var(--color-text-primary); }
.quick-card { cursor: pointer; transition: transform 0.2s; text-align: center; padding: 16px; }
.quick-card:hover { transform: translateY(-4px); }
.quick-icon { font-size: 40px; margin-bottom: 8px; }
.quick-title { font-size: 16px; font-weight: 600; color: var(--color-text-primary); }
.quick-desc { font-size: 12px; color: var(--color-text-muted); margin-top: 4px; }
.plan-card { margin-bottom: 16px; }
.plan-header { display: flex; align-items: center; justify-content: space-between; }
.plan-time { font-size: 12px; color: var(--color-text-muted); }
.plan-dishes { margin: 8px 0; }
.plan-nutrition { font-size: 12px; color: var(--color-text-secondary); }
.tips-card { margin-top: 8px; }
.tip-text { display: flex; align-items: center; height: 80px; font-size: 15px; color: var(--color-text-secondary); padding: 0 20px; }
.link { font-size: 13px; color: var(--color-primary); text-decoration: none; }
</style>
