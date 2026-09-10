<template>
  <div class="front-layout">
    <a class="skip-link" href="#front-main">跳到主要内容</a>
    <!-- 顶部导航 -->
    <header class="header">
      <router-link class="logo" to="/front/home" aria-label="方太膳食智能首页">
        <span class="logo-icon" aria-hidden="true"><el-icon><Food /></el-icon></span>
        <span class="logo-text">
          <span class="brand-name">方太膳食智能</span>
          <span class="brand-sub">健康膳食规划系统</span>
        </span>
      </router-link>
      <div class="header-right">
        <el-dropdown class="mobile-more" trigger="click" @command="handleCommand">
          <button class="icon-btn" type="button" aria-label="打开更多导航">
            <el-icon><MoreFilled /></el-icon>
          </button>
          <template #dropdown>
            <el-dropdown-menu>
              <el-dropdown-item command="/front/banquet"><el-icon><Dish /></el-icon>多人宴席规划</el-dropdown-item>
              <el-dropdown-item command="/front/dish-list"><el-icon><Menu /></el-icon>菜谱大全</el-dropdown-item>
              <el-dropdown-item command="/front/history"><el-icon><Clock /></el-icon>历史方案</el-dropdown-item>
              <el-dropdown-item command="/front/knowledge"><el-icon><Service /></el-icon>营养指南</el-dropdown-item>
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
          <el-menu-item index="/front/archive">
            <el-icon><User /></el-icon>
            <span>我的健康档案</span>
          </el-menu-item>
          <el-menu-item index="/front/single-diet">
            <el-icon><Food /></el-icon>
            <span>单人餐规划</span>
          </el-menu-item>
          <el-menu-item index="/front/period-plan">
            <el-icon><Calendar /></el-icon>
            <span>周期计划</span>
          </el-menu-item>
          <el-menu-item index="/front/banquet">
            <el-icon><Dish /></el-icon>
            <span>多人宴席规划</span>
          </el-menu-item>
          <el-menu-item index="/front/chat">
            <el-icon><ChatDotRound /></el-icon>
            <span>AI 对话大厅</span>
          </el-menu-item>
          <el-menu-item index="/front/dish-list">
            <el-icon><Menu /></el-icon>
            <span>菜谱大全</span>
          </el-menu-item>
          <el-menu-item index="/front/history">
            <el-icon><Clock /></el-icon>
            <span>历史方案</span>
          </el-menu-item>
          <el-menu-item index="/front/knowledge">
            <el-icon><Service /></el-icon>
            <span>营养指南</span>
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
  Food,
  Dish,
  ChatDotRound,
  Menu,
  Clock,
  Calendar,
  SwitchButton,
  ArrowDown,
  MoreFilled,
  Service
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
