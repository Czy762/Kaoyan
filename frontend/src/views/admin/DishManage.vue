<template>
  <div class="dish-manage">
    <div class="page-header">
      <div class="page-title">菜谱知识库管理</div>
      <div class="page-subtitle">管理系统菜谱数据，支持导入导出</div>
    </div>

    <div class="page-card">
      <div class="card-toolbar">
        <el-input
          v-model="searchForm.keyword"
          placeholder="搜索菜谱名称或食材"
          clearable
          class="search-input"
          @keyup.enter="handleSearch"
        >
          <template #prefix>
            <el-icon><Search /></el-icon>
          </template>
        </el-input>
        <el-select
          v-model="searchForm.cuisines"
          multiple
          collapse-tags
          collapse-tags-tooltip
          placeholder="菜系"
          class="filter-select"
        >
          <el-option label="川菜" value="川菜" />
          <el-option label="粤菜" value="粤菜" />
          <el-option label="鲁菜" value="鲁菜" />
          <el-option label="苏菜" value="苏菜" />
          <el-option label="浙菜" value="浙菜" />
          <el-option label="闽菜" value="闽菜" />
          <el-option label="湘菜" value="湘菜" />
          <el-option label="徽菜" value="徽菜" />
          <el-option label="京菜" value="京菜" />
          <el-option label="家常" value="家常" />
        </el-select>
        <el-select
          v-model="searchForm.categories"
          multiple
          collapse-tags
          collapse-tags-tooltip
          placeholder="分类"
          class="filter-select"
        >
          <el-option label="凉菜" value="cold" />
          <el-option label="热菜" value="warm_meat" />
          <el-option label="素菜" value="veg" />
          <el-option label="汤类" value="soup" />
          <el-option label="主食" value="staple" />
        </el-select>
        <el-button type="primary" @click="handleSearch">
          <el-icon class="btn-icon"><Search /></el-icon>
          搜索
        </el-button>
        <el-button @click="resetSearch">重置</el-button>
        <div class="toolbar-actions">
          <el-button @click="showImport = true">
            <el-icon class="btn-icon"><UploadFilled /></el-icon>
            导入
          </el-button>
          <el-button type="primary" @click="openAddDialog">
            <el-icon class="btn-icon"><Plus /></el-icon>
            新增菜谱
          </el-button>
        </div>
      </div>

      <el-table
        v-loading="tableLoading"
        :data="dishes"
        stripe
        style="margin-top: 16px;"
        :header-cell-style="{ background: '#F4FAF6', color: 'var(--color-text-regular)' }"
      >
        <el-table-column prop="name" label="名称" min-width="120" show-overflow-tooltip />
        <el-table-column prop="cuisine" label="菜系" width="90">
          <template #default="{ row }">
            <el-tag v-if="row.cuisine" size="small" effect="plain">{{ row.cuisine }}</el-tag>
            <span v-else class="empty-hint">-</span>
          </template>
        </el-table-column>
        <el-table-column prop="category" label="分类" width="90">
          <template #default="{ row }">
            <el-tag v-if="row.category" size="small" type="success" effect="plain">
              {{ categoryLabel(row.category) }}
            </el-tag>
            <span v-else class="empty-hint">-</span>
          </template>
        </el-table-column>
        <el-table-column prop="ingredients" label="食材" min-width="180" show-overflow-tooltip>
          <template #default="{ row }">
            {{ formatIngredients(row.ingredients) }}
          </template>
        </el-table-column>
        <el-table-column label="状态" width="90">
          <template #default="{ row }">
            <el-tag :type="row.is_active ? 'success' : 'info'" effect="light">
              {{ row.is_active ? '启用' : '禁用' }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column label="操作" width="260" fixed="right">
          <template #default="{ row }">
            <el-button size="small" plain @click="editDish(row)">
              编辑
            </el-button>
            <el-button
              size="small"
              :type="row.is_active ? 'warning' : 'success'"
              plain
              @click="toggleActive(row)"
            >
              {{ row.is_active ? '禁用' : '启用' }}
            </el-button>
            <el-button size="small" type="danger" plain @click="deleteDish(row)">
              删除
            </el-button>
          </template>
        </el-table-column>

        <template #empty>
          <el-empty v-if="!tableLoading" description="暂无菜谱数据" />
        </template>
      </el-table>

      <div class="pagination-wrap">
        <el-pagination
          v-model:current-page="currentPage"
          v-model:page-size="pageSize"
          :total="total"
          :page-sizes="[10, 20, 50]"
          layout="total, sizes, prev, pager, next, jumper"
          background
          @change="fetchDishes"
          @size-change="fetchDishes"
        />
      </div>
    </div>

    <el-dialog v-model="showAdd" :title="isEditing ? '编辑菜谱' : '新增菜谱'" width="620px">
      <el-form :model="editForm" label-width="90px">
        <el-form-item label="名称" required>
          <el-input v-model="editForm.name" placeholder="请输入菜谱名称" />
        </el-form-item>
        <el-form-item label="菜系">
          <el-select v-model="editForm.cuisine" placeholder="选择菜系" clearable style="width: 100%;">
            <el-option v-for="c in cuisineOptions" :key="c" :label="c" :value="c" />
          </el-select>
        </el-form-item>
        <el-form-item label="分类">
          <el-select v-model="editForm.category" placeholder="选择分类" clearable style="width: 100%;">
            <el-option v-for="cat in categoryOptions" :key="cat.value" :label="cat.label" :value="cat.value" />
          </el-select>
        </el-form-item>
        <el-form-item label="食材">
          <el-select
            v-model="editForm.ingredients"
            multiple
            filterable
            allow-create
            default-first-option
            placeholder="输入或选择食材"
            style="width: 100%;"
          >
            <el-option v-for="ing in ingredientOptions" :key="ing" :label="ing" :value="ing" />
          </el-select>
        </el-form-item>
        <el-form-item label="做法">
          <el-input v-model="editForm.steps" type="textarea" :rows="4" placeholder="请输入烹饪步骤" />
        </el-form-item>
        <el-form-item label="过敏原">
          <el-select
            v-model="editForm.allergens"
            multiple
            placeholder="选择过敏原"
            style="width: 100%;"
          >
            <el-option v-for="a in allergenOptions" :key="a" :label="a" :value="a" />
          </el-select>
        </el-form-item>
        <el-form-item label="状态">
          <el-switch
            v-model="editForm.is_active"
            active-text="启用"
            inactive-text="禁用"
          />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="showAdd = false">取消</el-button>
        <el-button type="primary" @click="saveDish">保存</el-button>
      </template>
    </el-dialog>

    <el-dialog v-model="showImport" title="导入菜谱" width="500px">
      <el-upload
        ref="uploadRef"
        :auto-upload="false"
        :on-change="handleFileChange"
        accept=".json"
        drag
      >
        <el-icon class="el-icon--upload" :size="40"><UploadFilled /></el-icon>
        <div class="el-upload__text">将文件拖到此处，或<em>点击上传</em></div>
        <template #tip>
          <div class="el-upload__tip">仅支持 JSON 格式文件</div>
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
import { ref, computed, onMounted } from 'vue'
import dishApi from '@/api/dish'
import { ElMessage, ElMessageBox } from 'element-plus'
import { UploadFilled, Plus, Search } from '@element-plus/icons-vue'

const dishes = ref([])
const total = ref(0)
const currentPage = ref(1)
const pageSize = ref(20)
const searchForm = ref({
  keyword: '',
  cuisines: [],
  categories: []
})
const tableLoading = ref(false)
const showAdd = ref(false)
const showImport = ref(false)
const uploadFile = ref(null)
const editForm = ref(createEmptyForm())

const isEditing = computed(() => !!editForm.value.id)

function createEmptyForm() {
  return {
    id: null,
    name: '',
    ingredients: [],
    steps: '',
    cuisine: '',
    category: '',
    allergens: [],
    is_active: true
  }
}

const cuisineOptions = ['川菜', '粤菜', '鲁菜', '苏菜', '浙菜', '闽菜', '湘菜', '徽菜', '京菜', '家常']
const categoryOptions = [
  { value: 'cold', label: '凉菜' },
  { value: 'warm_meat', label: '热菜' },
  { value: 'veg', label: '素菜' },
  { value: 'soup', label: '汤类' },
  { value: 'staple', label: '主食' }
]
const ingredientOptions = ['猪肉', '牛肉', '鸡肉', '鸭肉', '鱼肉', '虾仁', '蔬菜', '豆腐', '鸡蛋', '牛奶', '花生', '海鲜', '蘑菇', '木耳', '胡萝卜', '土豆', '番茄', '青椒', '洋葱', '姜', '蒜', '葱']
const allergenOptions = ['海鲜', '花生', '鸡蛋', '牛奶', '坚果', '芝麻', '小麦', '大豆']

function categoryLabel(val) {
  const found = categoryOptions.find(c => c.value === val)
  return found ? found.label : val
}

function formatIngredients(list) {
  if (!list?.length) return '-'
  const joined = list.slice(0, 4).join('、')
  return list.length > 4 ? `${joined} 等` : joined
}

async function fetchDishes() {
  tableLoading.value = true
  try {
    const params = {
      page: currentPage.value,
      page_size: pageSize.value
    }
    if (searchForm.value.keyword.trim()) {
      params.keyword = searchForm.value.keyword.trim()
    }
    if (searchForm.value.cuisines.length) {
      params.cuisines = searchForm.value.cuisines.join(',')
    }
    if (searchForm.value.categories.length) {
      params.categories = searchForm.value.categories.join(',')
    }
    const res = await dishApi.getList(params)
    dishes.value = res.items || []
    total.value = res.total || 0
  } catch (err) {
    console.error('获取菜谱列表失败:', err)
    dishes.value = []
    total.value = 0
  } finally {
    tableLoading.value = false
  }
}

function handleSearch() {
  currentPage.value = 1
  fetchDishes()
}

function resetSearch() {
  searchForm.value = { keyword: '', cuisines: [], categories: [] }
  currentPage.value = 1
  fetchDishes()
}

function openAddDialog() {
  editForm.value = createEmptyForm()
  showAdd.value = true
}

function editDish(dish) {
  editForm.value = {
    id: dish.id,
    name: dish.name || '',
    ingredients: dish.ingredients ? [...dish.ingredients] : [],
    steps: dish.steps || '',
    cuisine: dish.cuisine || '',
    category: dish.category || '',
    allergens: dish.allergens ? [...dish.allergens] : [],
    is_active: dish.is_active ?? true
  }
  showAdd.value = true
}

const toggleActive = async (dish) => {
  try {
    await dishApi.toggleActive(dish.id)
    dish.is_active = !dish.is_active
    ElMessage.success(dish.is_active ? '已启用' : '已禁用')
  } catch (err) {
    console.error('操作失败:', err)
  }
}

const deleteDish = async (dish) => {
  try {
    await ElMessageBox.confirm(`确定要删除菜谱 "${dish.name}" 吗？此操作不可恢复。`, '删除确认', {
      type: 'warning',
      confirmButtonText: '删除',
      cancelButtonText: '取消'
    })
    await dishApi.delete(dish.id)
    ElMessage.success('删除成功')
    if (dishes.value.length === 1 && currentPage.value > 1) {
      currentPage.value--
    }
    fetchDishes()
  } catch (err) {
    if (err !== 'cancel') {
      console.error('删除失败:', err)
    }
  }
}

const saveDish = async () => {
  if (!editForm.value.name?.trim()) {
    ElMessage.warning('请输入菜谱名称')
    return
  }
  try {
    const payload = { ...editForm.value }
    if (payload.id) {
      await dishApi.update(payload.id, payload)
    } else {
      await dishApi.create(payload)
    }
    ElMessage.success('保存成功')
    showAdd.value = false
    fetchDishes()
  } catch (err) {
    console.error('保存失败:', err)
  }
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
    uploadFile.value = null
    fetchDishes()
  } catch (err) {
    console.error('导入失败:', err)
  }
}

onMounted(() => {
  fetchDishes()
})
</script>

<style scoped lang="scss">
.dish-manage {
  .page-header {
    margin-bottom: 24px;

    .page-title {
      font-size: 22px;
      font-weight: 600;
      color: var(--color-text-primary);
    }

    .page-subtitle {
      margin-top: 4px;
      font-size: 13px;
      color: var(--color-text-secondary);
    }
  }

  .page-card {
    background: var(--color-card);
    border: 1px solid var(--color-border);
    border-radius: var(--radius-md);
    box-shadow: var(--shadow-card);
    padding: 20px 22px;
  }

  .card-toolbar {
    display: flex;
    align-items: center;
    gap: 12px;
    flex-wrap: wrap;

    .search-input {
      width: 240px;
    }

    .filter-select {
      width: 160px;
    }

    .toolbar-actions {
      margin-left: auto;
      display: flex;
      gap: 8px;
    }
  }

  .btn-icon {
    margin-right: 4px;
  }

  .empty-hint {
    color: var(--color-text-muted);
    font-size: 12px;
  }

  .pagination-wrap {
    margin-top: 20px;
    display: flex;
    justify-content: flex-end;
  }
}
</style>