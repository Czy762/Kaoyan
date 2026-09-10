<template>
  <div class="breadcrumb">
    <el-breadcrumb separator="/">
      <el-breadcrumb-item v-for="item in breadcrumbs" :key="item.path">
        {{ item.title }}
      </el-breadcrumb-item>
    </el-breadcrumb>
  </div>
</template>

<script setup>
import { computed } from 'vue'
import { useRoute } from 'vue-router'

const route = useRoute()

const breadcrumbs = computed(() => {
  return route.matched
    .filter(item => item.meta && item.meta.title)
    .map(item => ({
      path: item.path,
      title: item.meta.title
    }))
})
</script>

<style scoped lang="scss">
.breadcrumb {
  margin-bottom: 20px;
  padding: 10px 0;
  font-size: 13px;

  :deep(.el-breadcrumb) {
    line-height: 1.8;
  }

  :deep(.el-breadcrumb__inner) {
    color: var(--color-text-secondary);
    font-weight: 400;
    transition: color 0.2s ease;

    &.is-link {
      color: var(--color-text-secondary);
      cursor: pointer;

      &:hover {
        color: var(--color-primary);
      }
    }
  }

  :deep(.el-breadcrumb__item:last-child .el-breadcrumb__inner) {
    color: var(--color-primary);
    font-weight: 600;
  }

  :deep(.el-breadcrumb__separator) {
    color: var(--color-text-muted);
    margin: 0 6px;
  }
}
</style>