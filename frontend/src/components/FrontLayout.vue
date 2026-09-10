<template>
  <div class="front-layout">
    <a class="skip-link" href="#front-main">跳到主要内容</a>
    <!-- 顶部导航 -->
    <header class="header">
      <router-link class="logo" to="/front/home" aria-label="考研智学助手首页">
        <span class="logo-icon" aria-hidden="true"><el-icon><Reading /></el-icon></span>
        <span class="logo-text">
          <span class="brand-name">考研智学助手</span>
          <span class="brand-sub">基于 RAG 的考研学习助手</span>
        </span>
      </router-link>
      <div class="header-right">
        <el-dropdown class="mobile-more" trigger="click" @command="handleCommand">
          <button class="icon-btn" type="button" aria-label="打开更多导航">
            <el-icon><MoreFilled /></el-icon>
          </button>
          <template #dropdown>
            <el-dropdown-menu>
              <el-dropdown-item command="/front/exercise"><el-icon><EditPen /></el-icon>真题刷题</el-dropdown-item>
              <el-dropdown-item command="/front/wrong-book"><el-icon><Notebook /></el-icon>错题本</el-dropdown-item>
              <el-dropdown-item command="/front/knowledge"><el-icon><Files /></el-icon>考研知识库</el-dropdown-item>
              <el-dropdown-item command="center" divided><el-icon><User /></el-icon>个人中心</el-dropdown-item>
            </el-dropdown-menu>
          </template>
        </el-dropdown>
        <el-dropdown trigger="click" @command="handleCommand">
          <button class="user-info" type="button" aria-label="打开账户菜单">
            <span class="avatar">{{ userStore.displayName?.charAt(0) || 'U' }}</span>
            <span class="username">{{ userStore.displayName }}</span>
            <el-icon class="account-arrow el-icon--right">
              <ArrowDown />
            </el-icon>
          </button>
          <template #dropdown>
            <el-dropdown-menu>
              <el-dropdown-item command="center">
                <el-icon><User /></el-icon>
                个人中心
              </el-dropdown-item>
              <el-dropdown-item command="logout" divided>
                <el-icon><SwitchButton /></el-icon>
                退出登录
              </el-dropdown-item>
            </el-dropdown-menu>
          </template>
        </el-dropdown>
      </div>
    </header>

    <div class="container">
      <!-- 左侧侧边栏 -->
      <aside class="sidebar" aria-label="主要导航">
        <el-menu
          :default-active="$route.path"
          router
          class="sidebar-menu"
          background-color="transparent"
        >
          <el-menu-item index="/front/home">
            <el-icon><HomeFilled /></el-icon>
            <span>首页</span>
          </el-menu-item>
          <el-menu-item index="/front/chat">
            <el-icon><ChatDotRound /></el-icon>
            <span>AI 问答大厅</span>
          </el-menu-item>
          <el-menu-item index="/front/knowledge">
            <el-icon><Files /></el-icon>
            <span>考研知识库</span>
          </el-menu-item>
          <el-menu-item index="/front/study-plan">
            <el-icon><Calendar /></el-icon>
            <span>学习计划</span>
          </el-menu-item>
          <el-menu-item index="/front/exercise">
            <el-icon><EditPen /></el-icon>
            <span>真题刷题</span>
          </el-menu-item>
          <el-menu-item index="/front/wrong-book">
            <el-icon><Notebook /></el-icon>
            <span>错题本</span>
          </el-menu-item>
        </el-menu>
      </aside>

      <!-- 主内容区 -->
      <main id="front-main" class="main" tabindex="-1">
        <BreadCrumb />
        <router-view v-slot="{ Component }">
          <transition name="fade" mode="out-in">
            <component :is="Component" />
          </transition>
        </router-view>
      </main>
    </div>
  </div>
</template>

<script setup>
import { useUserStore } from '@/pinia/userStore'
import { useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import BreadCrumb from './BreadCrumb.vue'
import {
  HomeFilled,
  User,
  Reading,
  ChatDotRound,
  Files,
  EditPen,
  Notebook,
  Calendar,
  SwitchButton,
  ArrowDown,
  MoreFilled
} from '@element-plus/icons-vue'

const userStore = useUserStore()
const router = useRouter()

const handleCommand = async (command) => {
  if (command === 'logout') {
    try {
      await userStore.logout()
      ElMessage.success('已退出登录')
      router.push('/login')
    } catch (err) {
      console.error('退出登录失败:', err)
      userStore.logout()
      router.push('/login')
    }
  } else if (command === 'center') {
    router.push('/front/profile')
  } else if (typeof command === 'string' && command.startsWith('/')) {
    router.push(command)
  }
}
</script>

<style scoped lang="scss">
@import '@/styles/front.scss';

.fade-enter-active,
.fade-leave-active {
  transition: opacity 0.25s ease, transform 0.25s ease;
}
.fade-enter-from {
  opacity: 0;
  transform: translateY(8px);
}
.fade-leave-to {
  opacity: 0;
  transform: translateY(-4px);
}
</style>
