<template>
  <div class="sidebar-inner">
    <section v-loading="historyLoading" class="panel-card history-panel">
      <header class="panel-header">
        <span class="panel-title"><el-icon><ChatDotRound /></el-icon>历史会话</span>
        <el-button type="primary" plain @click="emit('new-chat')">
          <el-icon><Plus /></el-icon>新会话
        </el-button>
      </header>
      <el-alert v-if="historyError" class="side-alert" type="warning" :closable="false" show-icon title="历史会话暂时无法加载" />
      <div v-if="historyItems.length" class="session-list">
        <div
          v-for="item in historyItems"
          :key="item.id"
          class="session-item"
          :class="{ active: currentSession === item.id }"
          @click="emit('select', item.id)"
          role="button"
          tabindex="0"
        >
          <div class="session-main">
            <span class="session-title">{{ item.title || '未命名会话' }}</span>
            <span class="session-time">{{ formatSessionTime(item.updated_at || item.created_at) }}</span>
          </div>
          <el-button
            class="delete-btn"
            size="small"
            text
            @click.stop="emit('delete', item.id)"
          >
            <el-icon><Delete /></el-icon>
          </el-button>
        </div>
      </div>
      <EmptyState v-else compact title="还没有会话" sub="问一个考研相关的问题，开始答疑吧">
        <el-button type="primary" plain size="small" @click="emit('new-chat')">新建对话</el-button>
      </EmptyState>
    </section>

    <section class="panel-card profile-panel">
      <header class="panel-header">
        <span class="panel-title"><el-icon><User /></el-icon>备考信息</span>
        <el-button size="small" text type="primary" @click="router.push('/front/profile')">
          管理
        </el-button>
      </header>
      <div v-loading="profileLoading" class="profile-body">
        <template v-if="profileInfo">
          <p class="profile-name"><b>{{ profileInfo.name }}</b></p>
          <ul class="profile-facts">
            <li v-if="profileInfo.preferences?.target_school">目标院校：{{ profileInfo.preferences.target_school }}</li>
            <li v-if="profileInfo.preferences?.target_major">目标专业：{{ profileInfo.preferences.target_major }}</li>
            <li v-if="profileInfo.preferences?.weak_subjects?.length">薄弱科目：{{ profileInfo.preferences.weak_subjects.join(' / ') }}</li>
            <li v-if="profileInfo.preferences?.daily_hours">每日学习：{{ profileInfo.preferences.daily_hours }} 小时</li>
          </ul>
          <template v-if="hasProfileFacts">
            <p class="profile-source">回答会结合以上信息；对话中说「记住…」可沉淀新的备考记忆。</p>
          </template>
          <template v-else>
            <p class="empty-copy">还没有填写备考信息，回答暂时不会结合你的备考背景。</p>
            <el-button class="fill-link" type="primary" plain size="small" @click="router.push('/front/profile')">
              去填写备考信息
              <el-icon><Right /></el-icon>
            </el-button>
          </template>
        </template>
        <template v-else-if="!profileLoading">
          <p class="empty-copy">告诉助手你的目标院校、专业与薄弱科目，回答会更贴合你的情况（例如：「记住我要考 408，线代是弱项」）。</p>
          <el-button class="fill-link" type="primary" plain size="small" @click="router.push('/front/profile')">
            去填写备考信息
            <el-icon><Right /></el-icon>
          </el-button>
        </template>
      </div>
    </section>
  </div>
</template>

<script setup>
import { computed } from 'vue'
import { useRouter } from 'vue-router'
import { ChatDotRound, Plus, Delete, User, Right } from '@element-plus/icons-vue'

const props = defineProps({
  historyItems: { type: Array, default: () => [] },
  currentSession: { type: String, default: '' },
  historyLoading: { type: Boolean, default: false },
  historyError: { type: Boolean, default: false },
  profileInfo: { type: Object, default: null },
  profileLoading: { type: Boolean, default: false }
})

const emit = defineEmits(['new-chat', 'select', 'delete'])
const router = useRouter()

const hasProfileFacts = computed(() => {
  const p = props.profileInfo?.preferences
  return Boolean(p && (p.target_school || p.target_major || (p.weak_subjects && p.weak_subjects.length) || p.daily_hours))
})

function formatSessionTime(value) {
  if (!value) return ''
  const date = new Date(value)
  if (Number.isNaN(date.getTime())) return ''
  const now = new Date()
  const diffDays = Math.floor((now - date) / 86400000)
  if (diffDays <= 0) return date.toLocaleTimeString('zh-CN', { hour: '2-digit', minute: '2-digit' })
  if (diffDays === 1) return '昨天'
  if (diffDays < 7) return `${diffDays} 天前`
  return date.toLocaleDateString('zh-CN')
}
</script>

<style scoped lang="scss">
.sidebar-inner { display: flex; flex-direction: column; gap: 18px; }
.panel-card { background: #fff; border: 1px solid var(--color-border); border-radius: var(--radius-lg); box-shadow: var(--shadow-card); overflow: hidden; }
.panel-header { min-height: 64px; padding: 10px 16px; border-bottom: 1px solid var(--color-border); display: flex; align-items: center; justify-content: space-between; gap: 10px; }
.panel-title { display: inline-flex; align-items: center; gap: 8px; color: var(--color-text-primary); font-weight: 650; }
.session-list { padding: 8px; max-height: 430px; overflow: auto; }
.session-item { width: 100%; min-height: 56px; padding: 9px 11px; display: flex; align-items: center; gap: 6px; border: 0; border-radius: var(--radius-sm); background: transparent; color: var(--color-text-regular); cursor: pointer; text-align: left; }
.session-item:hover, .session-item:focus-visible { background: var(--color-primary-50); }
.session-item.active { background: var(--color-primary-100); color: var(--color-primary-700); }
.session-main { flex: 1; min-width: 0; display: flex; flex-direction: column; gap: 3px; }
.delete-btn { opacity: 0; transition: opacity .15s; padding: 4px; margin-left: auto; }
.session-item:hover .delete-btn, .session-item.active .delete-btn { opacity: 1; }
.session-title { width: 100%; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; font-weight: 600; }
.session-time { font-size: 12px; color: var(--color-text-secondary); }
.profile-body { padding: 16px; }
.profile-name { margin: 0 0 8px; color: var(--color-text-primary); font-size: 15px; }
.profile-facts { margin: 0 0 10px; padding-left: 18px; display: grid; gap: 5px; color: var(--color-text-regular); font-size: 13px; line-height: 1.55; }
.side-alert { margin: 10px; width: auto; }
.empty-copy { color: var(--color-text-secondary); line-height: 1.6; margin: 14px 0 0; }
.fill-link { margin-top: 12px; }
.profile-source { margin: 12px 0 0; padding-top: 12px; border-top: 1px solid var(--color-border); color: var(--color-text-secondary); font-size: 12px; line-height: 1.55; }
</style>
