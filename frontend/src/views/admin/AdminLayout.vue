<!-- Admin Layout - 管理后台布局 -->
<template>
  <div class="admin-layout">
    <!-- Sidebar -->
    <aside class="admin-sidebar">
      <div class="admin-logo">
        <span class="logo-icon">🥗</span>
        <span>方太膳食后台</span>
      </div>
      <el-menu :default-active="activeRoute" router class="admin-menu">
        <el-menu-item index="/admin/dashboard">
          <el-icon><DataBoard /></el-icon><span>数据仪表盘</span>
        </el-menu-item>
        <el-menu-item index="/admin/user-manage">
          <el-icon><User /></el-icon><span>用户管理</span>
        </el-menu-item>
        <el-menu-item index="/admin/archive-manage">
          <el-icon><UserFilled /></el-icon><span>档案管理</span>
        </el-menu-item>
        <el-menu-item index="/admin/dish-manage">
          <el-icon><Recipe /></el-icon><span>菜谱知识库</span>
        </el-menu-item>
        <el-menu-item index="/admin/knowledge-hub">
          <el-icon><Service /></el-icon><span>膳食知识库</span>
        </el-menu-item>
        <el-menu-item index="/admin/diet-check">
          <el-icon><Checked /></el-icon><span>膳食抽检</span>
        </el-menu-item>
        <el-menu-item index="/admin/param-config">
          <el-icon><Setting /></el-icon><span>参数配置</span>
        </el-menu-item>
        <el-menu-item index="/admin/performance">
          <el-icon><Monitor /></el-icon><span>性能监控</span>
        </el-menu-item>
        <el-menu-item index="/admin/log-audit">
          <el-icon><Document /></el-icon><span>日志审计</span>
        </el-menu-item>
      </el-menu>
    </aside>

    <!-- Main Content -->
    <main class="admin-main">
      <div class="admin-header">
        <span class="admin-title">{{ currentTitle }}</span>
        <el-dropdown @command="handleAdminCommand">
          <span class="admin-user">
            <span class="avatar">{{ userStore.displayName?.charAt(0) || 'A' }}</span>
            <span>{{ userStore.displayName || '管理员' }}</span>
            <el-icon class="arrow"><ArrowDown /></el-icon>
          </span>
          <template #dropdown>
            <el-dropdown-menu>
              <el-dropdown-item command="logout">
                <el-icon><SwitchButton /></el-icon>退出登录
              </el-dropdown-item>
            </el-dropdown-menu>
          </template>
        </el-dropdown>
      </div>
      <router-view v-slot="{ Component }">
        <transition name="fade" mode="out-in">
          <component :is="Component" />
        </transition>
      </router-view>
    </main>
  </div>
</template>

<script setup>
import { computed } from 'vue'
import { useRouter, useRoute } from 'vue-router'
import { useUserStore } from '@/pinia/userStore'
import { ElMessage } from 'element-plus'
import { DataBoard, User, UserFilled, Recipe, Checked, Setting, Monitor, Document, ArrowDown, SwitchButton, Service } from '@element-plus/icons-vue'

const router = useRouter()
const route = useRoute()
const userStore = useUserStore()

const activeRoute = computed(() => route.path)
const currentTitle = computed(() => {
  const titles = {
    '/admin/dashboard': '数据仪表盘',
    '/admin/user-manage': '用户管理',
    '/admin/archive-manage': '档案全局管理',
    '/admin/dish-manage': '菜谱知识库',
    '/admin/knowledge-hub': '膳食知识库',
    '/admin/diet-check': '膳食合规抽检',
    '/admin/param-config': '系统参数配置',
    '/admin/performance': '性能监控',
    '/admin/log-audit': '日志审计',
  }
  return titles[route.path] || '管理后台'
})

function handleAdminCommand(cmd) {
  if (cmd === 'logout') {
    userStore.logout()
    ElMessage.success('已退出登录')
    router.push('/login')
  }
}
</script>

<style scoped lang="scss">
.admin-layout {
  display: flex;
  min-height: 100vh;
  background: var(--color-bg-gradient);
}

.admin-sidebar {
  width: 230px;
  background: #fff;
  border-right: 1px solid var(--color-border);
  position: fixed;
  left: 0;
  top: 0;
  bottom: 0;
  z-index: 100;
  display: flex;
  flex-direction: column;
  box-shadow: var(--shadow-sm);
}

.admin-logo {
  height: 64px;
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 10px;
  color: var(--color-text-primary);
  font-size: 16px;
  font-weight: 700;
  border-bottom: 1px solid var(--color-border);
  letter-spacing: 0.3px;

  .logo-icon {
    width: 32px;
    height: 32px;
    border-radius: 8px;
    background: linear-gradient(135deg, #3BB984 0%, #1FA971 100%);
    display: flex;
    align-items: center;
    justify-content: center;
    font-size: 16px;
    box-shadow: 0 4px 12px rgba(31, 169, 113, 0.25);
  }
}

.admin-menu {
  border-right: none !important;
  flex: 1;
  padding: 12px 8px;
  background: transparent !important;

  .el-menu-item {
    height: 42px;
    line-height: 42px;
    margin: 3px 0;
    border-radius: var(--radius-sm);
    color: var(--color-text-regular) !important;
    font-weight: 500;
    transition: all 0.2s ease;

    &:hover {
      background: var(--color-primary-50) !important;
      color: var(--color-primary-700) !important;
    }

    &.is-active {
      background: linear-gradient(135deg, #E4F4EC 0%, #D6EEE1 100%) !important;
      color: var(--color-primary-700) !important;
      font-weight: 600;

      .el-icon {
        color: var(--color-primary);
      }
    }

    .el-icon {
      margin-right: 10px;
      font-size: 17px;
    }
  }
}

.admin-main {
  flex: 1;
  margin-left: 230px;
  padding: 24px;
  min-width: 0;
}

.admin-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-bottom: 24px;
}

.admin-title {
  font-size: 22px;
  font-weight: 600;
  color: var(--color-text-primary);
}

.admin-user {
  display: inline-flex;
  align-items: center;
  gap: 8px;
  padding: 6px 14px 6px 6px;
  border-radius: var(--radius-pill);
  background: var(--color-primary-50);
  cursor: pointer;
  transition: all 0.2s ease;

  &:hover {
    background: var(--color-primary-100);
  }

  .avatar {
    width: 28px;
    height: 28px;
    border-radius: 50%;
    background: linear-gradient(135deg, #5EC49A, #1FA971);
    color: #fff;
    display: flex;
    align-items: center;
    justify-content: center;
    font-size: 13px;
    font-weight: 600;
  }

  .arrow {
    font-size: 12px;
    color: var(--color-text-muted);
  }
}

.fade-enter-active,
.fade-leave-active {
  transition: opacity 0.2s ease, transform 0.2s ease;
}
.fade-enter-from {
  opacity: 0;
  transform: translateY(6px);
}
.fade-leave-to {
  opacity: 0;
  transform: translateY(-4px);
}
</style>
