<template>
  <div class="dish-list">
    <div class="page-header">
      <div class="header-text">
        <h2>菜谱大全</h2>
        <p>浏览、搜索并管理您的膳食菜谱</p>
      </div>
      <el-button type="primary" class="import-btn" @click="showImport = true">
        <el-icon style="margin-right: 6px;"><Upload /></el-icon>
        导入菜谱
      </el-button>
    </div>

    <div class="search-card">
      <div class="search-bar">
        <el-input
          v-model="searchForm.keyword"
          placeholder="搜索菜名或食材，如：鸡胸肉、番茄..."
          size="large"
          clearable
          class="search-input"
          @keyup.enter="search"
        >
          <template #prefix>
            <el-icon><Search /></el-icon>
          </template>
        </el-input>
        <el-button type="primary" size="large" @click="search">搜索</el-button>
        <el-button size="large" @click="resetSearch">重置</el-button>
      </div>

      <div class="filter-section">
        <div class="filter-row">
          <span class="filter-label">分类</span>
          <div class="filter-tabs">
            <div
              v-for="cat in categoryTabs"
              :key="cat.value"
              :class="['tab-item', { active: activeCategory === cat.value }]"
              @click="toggleCategory(cat.value)"
            >
              <span class="tab-emoji">{{ cat.emoji }}</span>
              <span class="tab-label">{{ cat.label }}</span>
            </div>
          </div>
        </div>

        <div class="filter-row">
          <span class="filter-label">菜系</span>
          <div class="filter-chips">
            <span
              v-for="cui in cuisineList"
              :key="cui"
              :class="['filter-chip', { active: searchForm.cuisines.includes(cui) }]"
              @click="toggleCuisine(cui)"
            >{{ cui }}</span>
          </div>
        </div>
      </div>

      <div class="active-filters" v-if="activeFilters.length">
        <span class="active-label">当前筛选：</span>
        <el-tag
          v-for="f in activeFilters"
          :key="f"
          closable
          class="filter-tag"
          @close="removeActiveFilter(f)"
        >{{ f }}</el-tag>
        <span class="clear-all" @click="resetSearch">清空全部</span>
      </div>
    </div>

    <div class="dish-grid">
      <el-row :gutter="20">
        <el-col v-for="dish in dishes" :key="dish.recipe_id" :xs="24" :sm="12" :md="8" :lg="6" class="dish-col">
          <DishCard :dish="dish" @view="viewDetail" @add="addToMenu" />
        </el-col>
      </el-row>

      <div v-if="!dishes.length" class="empty-state">
        <el-empty description="暂无符合条件的菜谱" />
      </div>
    </div>

    <div class="pagination-wrapper">
      <el-pagination
        v-model:current-page="currentPage"
        :page-size="pageSize"
        :total="total"
        layout="total, prev, pager, next"
        background
        @change="fetchDishes"
      />
    </div>

    <el-dialog v-model="showImport" title="导入菜谱" width="500px">
      <el-upload
        ref="uploadRef"
        :auto-upload="false"
        :on-change="handleFileChange"
        accept=".json"
      >
        <el-button type="primary">选择文件</el-button>
        <template #tip>
          <div class="el-upload__tip">只能上传json文件</div>
        </template>
      </el-upload>
      <template #footer>
        <el-button @click="showImport = false">取消</el-button>
        <el-button type="primary" @click="importDishes">导入</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup>
import { ref, computed, onMounted, watch } from 'vue'
import { useRouter } from 'vue-router'
import { Upload, Search } from '@element-plus/icons-vue'
import dishApi from '@/api/dish'
import DishCard from '@/components/DishCard.vue'
import { ElMessage } from 'element-plus'

const router = useRouter()
const dishes = ref([])
const total = ref(0)
const currentPage = ref(1)
const pageSize = ref(12)
const searchForm = ref({
  keyword: '',
  cuisines: [],
  categories: []
})
const showImport = ref(false)
const uploadRef = ref(null)
const uploadFile = ref(null)

const categoryTabs = [
  { value: '', label: '全部', emoji: '🍽️' },
  { value: 'cold', label: '凉菜', emoji: '🥗' },
  { value: 'warm_meat', label: '热菜', emoji: '🍖' },
  { value: 'veg', label: '素菜', emoji: '🥬' },
  { value: 'soup', label: '汤类', emoji: '🍲' },
  { value: 'staple', label: '主食', emoji: '🍚' },
  { value: 'drink', label: '饮品', emoji: '🥤' },
  { value: 'fruit', label: '水果', emoji: '🍎' }
]

const cuisineList = ['川菜', '粤菜', '鲁菜', '苏菜', '浙菜', '闽菜', '湘菜', '徽菜']

const activeCategory = computed({
  get: () => searchForm.value.categories[0] || '',
  set: (val) => {
    searchForm.value.categories = val ? [val] : []
  }
})

const activeFilters = computed(() => {
  const filters = []
  if (searchForm.value.keyword) filters.push(`关键词: ${searchForm.value.keyword}`)
  searchForm.value.cuisines.forEach(c => filters.push(c))
  searchForm.value.categories.forEach(c => {
    const tab = categoryTabs.find(t => t.value === c)
    if (tab) filters.push(tab.label)
  })
  return filters
})

onMounted(() => {
  fetchDishes()
})

watch(
  () => [searchForm.value.categories.slice(), searchForm.value.cuisines.slice()],
  () => {
    currentPage.value = 1
    fetchDishes()
  },
  { deep: false }
)

const fetchDishes = async () => {
  try {
    const params = {
      page: currentPage.value,
      page_size: pageSize.value,
      keyword: searchForm.value.keyword || '',
      categories: searchForm.value.categories.join(','),
      cuisines: searchForm.value.cuisines.join(',')
    }
    const res = await dishApi.getList(params)
    dishes.value = res.items
    total.value = res.total
  } catch (err) {
    console.error('获取菜谱列表失败:', err)
  }
}

const search = () => {
  currentPage.value = 1
  fetchDishes()
}

const resetSearch = () => {
  searchForm.value = {
    keyword: '',
    cuisines: [],
    categories: []
  }
  currentPage.value = 1
  fetchDishes()
}

const toggleCategory = (value) => {
  if (!value) {
    searchForm.value.categories = []
  } else {
    searchForm.value.categories = [value]
  }
}

const toggleCuisine = (cui) => {
  const idx = searchForm.value.cuisines.indexOf(cui)
  if (idx >= 0) {
    searchForm.value.cuisines.splice(idx, 1)
  } else {
    searchForm.value.cuisines.push(cui)
  }
}

const removeActiveFilter = (filter) => {
  if (filter.startsWith('关键词:')) {
    searchForm.value.keyword = ''
  } else {
    const tab = categoryTabs.find(t => t.label === filter)
    if (tab) {
      searchForm.value.categories = searchForm.value.categories.filter(c => c !== tab.value)
    } else {
      searchForm.value.cuisines = searchForm.value.cuisines.filter(c => c !== filter)
    }
  }
}

const viewDetail = (id) => {
  router.push({ name: 'recipe-detail', params: { recipe_id: id } })
}

const addToMenu = (dish) => {
  ElMessage.success(`已添加 ${dish.name} 到菜单`)
}

const handleFileChange = (file) => {
  uploadFile.value = file.raw
}

const importDishes = async () => {
  if (!uploadFile.value) {
    ElMessage.warning('请选择文件')
    return
  }

  try {
    await dishApi.import(uploadFile.value)
    ElMessage.success('导入成功')
    showImport.value = false
    fetchDishes()
  } catch (err) {
    console.error('导入失败:', err)
  }
}
</script>

<style scoped lang="scss">
.dish-list {
  .page-header {
    display: flex;
    justify-content: space-between;
    align-items: center;
    margin-bottom: 24px;

    .header-text {
      h2 {
        font-size: 24px;
        font-weight: 600;
        color: var(--color-text-primary);
        margin: 0 0 4px;
      }

      p {
        font-size: 14px;
        color: var(--color-text-secondary);
        margin: 0;
      }
    }

    .import-btn {
      border-radius: var(--radius-pill) !important;
      padding: 10px 22px !important;
      font-weight: 500 !important;
    }
  }

  .search-card {
    background: #fff;
    border-radius: var(--radius-lg);
    border: 1px solid var(--color-border);
    box-shadow: var(--shadow-card);
    padding: 24px;
    margin-bottom: 24px;

    .search-bar {
      display: flex;
      gap: 12px;
      margin-bottom: 20px;

      .search-input {
        flex: 1;
        max-width: 520px;

        :deep(.el-input__wrapper) {
          border-radius: var(--radius-pill);
          padding: 4px 16px;
          box-shadow: 0 0 0 1px var(--color-border) inset;
          transition: box-shadow 0.2s ease;

          &:hover {
            box-shadow: 0 0 0 1px var(--color-primary-300) inset;
          }

          &.is-focus {
            box-shadow: 0 0 0 2px var(--color-primary) inset;
          }
        }
      }
    }

    .filter-section {
      display: flex;
      flex-direction: column;
      gap: 16px;
    }

    .filter-row {
      display: flex;
      align-items: flex-start;
      gap: 12px;

      .filter-label {
        flex-shrink: 0;
        width: 48px;
        font-size: 13px;
        color: var(--color-text-muted);
        line-height: 32px;
        padding-top: 4px;
      }
    }

    .filter-tabs {
      display: flex;
      flex-wrap: wrap;
      gap: 8px;
    }

    .tab-item {
      display: inline-flex;
      align-items: center;
      gap: 5px;
      padding: 8px 16px;
      font-size: 14px;
      color: var(--color-text-secondary);
      background: #fff;
      border: 1px solid var(--color-border);
      border-radius: var(--radius-pill);
      cursor: pointer;
      transition: all 0.2s ease;
      user-select: none;

      .tab-emoji {
        font-size: 15px;
        line-height: 1;
      }

      &:hover {
        border-color: var(--color-primary-300);
        color: var(--color-primary);
        background: var(--color-primary-50);
      }

      &.active {
        background: var(--color-primary);
        border-color: var(--color-primary);
        color: #fff;
        box-shadow: 0 4px 12px rgba(31, 169, 113, 0.25);
      }
    }

    .filter-chips {
      display: flex;
      flex-wrap: wrap;
      gap: 8px;
    }

    .filter-chip {
      display: inline-block;
      padding: 5px 14px;
      font-size: 13px;
      color: var(--color-text-secondary);
      background: #fff;
      border: 1px solid var(--color-border);
      border-radius: var(--radius-pill);
      cursor: pointer;
      transition: all 0.15s ease;
      user-select: none;

      &:hover {
        border-color: var(--color-primary-300);
        color: var(--color-primary);
      }

      &.active {
        background: var(--color-primary-50);
        border-color: var(--color-primary-200);
        color: var(--color-primary);
        font-weight: 500;
      }
    }

    .active-filters {
      display: flex;
      align-items: center;
      flex-wrap: wrap;
      gap: 8px;
      margin-top: 20px;
      padding-top: 16px;
      border-top: 1px dashed var(--color-border);

      .active-label {
        font-size: 13px;
        color: var(--color-text-muted);
      }

      .filter-tag {
        font-size: 12px !important;
        padding: 0 10px !important;
        height: 24px !important;
        line-height: 24px !important;
      }

      .clear-all {
        font-size: 13px;
        color: var(--color-primary);
        cursor: pointer;
        margin-left: auto;

        &:hover {
          text-decoration: underline;
        }
      }
    }
  }

  .dish-grid {
    min-height: 200px;

    :deep(.el-row) {
      display: flex;
      flex-wrap: wrap;
    }

    :deep(.el-col) {
      display: flex;
      margin-bottom: 20px;
    }

    .dish-col > :deep(*:first-child) {
      width: 100%;
      display: flex;
    }

    .empty-state {
      padding: 60px 0;
    }
  }

  .pagination-wrapper {
    display: flex;
    justify-content: center;
    margin-top: 32px;
  }
}
</style>
