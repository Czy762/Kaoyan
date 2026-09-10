<template>
  <div class="admin-layout">
    <aside class="sidebar">
      <div class="admin-logo">
        <span class="logo-icon">🥗</span>
        <span>方太膳食后台管理</span>
      </div>
      <el-menu 
        :default-active="$route.path" 
        router 
        background-color="#1d2129" 
        text-color="#c0c6cf" 
        active-text-color="#409eff"
        class="admin-menu"
      >
        <el-menu-item index="/admin/dashboard">
          <el-icon><DataAnalysis /></el-icon>
          <span>数据仪表盘</span>
        </el-menu-item>
        <el-menu-item index="/admin/user-manage">
          <el-icon><User /></el-icon>
          <span>用户管理</span>
        </el-menu-item>
        <el-menu-item index="/admin/archive-manage">
          <el-icon><Folder /></el-icon>
          <span>档案管理</span>
        </el-menu-item>
        <el-menu-item index="/admin/dish-manage">
          <el-icon><Document /></el-icon>
          <span>菜谱知识库</span>
        </el-menu-item>
        <el-menu-item index="/admin/knowledge-hub">
          <el-icon><Collection /></el-icon>
          <span>膳食知识库</span>
        </el-menu-item>
        <el-menu-item index="/admin/diet-check">
          <el-icon><Check /></el-icon>
          <span>膳食抽检</span>
        </el-menu-item>
        <el-menu-item index="/admin/param-config">
          <el-icon><Setting /></el-icon>
          <span>参数配置</span>
        </el-menu-item>
        <el-menu-item index="/admin/performance">
          <el-icon><Monitor /></el-icon>
          <span>性能监控</span>
        </el-menu-item>
        <el-menu-item index="/admin/log-audit">
          <el-icon><Notebook /></el-icon>
          <span>日志审计</span>
        </el-menu-item>
      </el-menu>
    </aside>

    <div class="admin-main">
      <header class="admin-header">
        <div class="header-left">
          <span class="welcome-text">欢迎管理员：</span>
          <span class="admin-name">{{ userStore.displayName }}</span>
        </div>
        <div class="header-right">
          <el-button text @click="logout">
            <el-icon><SwitchButton /></el-icon>
            退出
          </el-button>
        </div>
      </header>

      <div class="content">
        <BreadCrumb />
        <router-view />
      </div>
    </div>
  </div>
</template>

<script setup>
import { useUserStore } from '@/pinia/userStore'
import { useRouter } from 'vue-router'
import BreadCrumb from './BreadCrumb.vue'
import {
  DataAnalysis,
  User,
  Folder,
  Document,
  Check,
  Setting,
  Monitor,
  Notebook,
  SwitchButton,
  Collection
} from '@element-plus/icons-vue'

const userStore = useUserStore()
const router = useRouter()

const logout = () => {
  userStore.logout()
  router.push('/login')
}
</script>

<style scoped lang="scss">
@import '@/styles/admin.scss';
</style>
