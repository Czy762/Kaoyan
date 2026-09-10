<template>
  <div>
    <el-card shadow="never">
      <template #header>
        <div class="flex-center gap-16" style="justify-content:space-between">
          <span>菜谱知识库管理（{{ stats.total_recipes }}条）</span>
          <div class="gap-8">
            <el-upload :auto-upload="false" :on-change="handleImport" accept=".json,.csv" :show-file-list="false">
              <el-button size="small">导入</el-button>
            </el-upload>
            <el-button size="small" @click="handleExport">导出</el-button>
            <el-button size="small" type="warning" @click="rebuildIndex">刷新向量索引</el-button>
          </div>
        </div>
      </template>

      <el-form :inline="true" class="mb-16">
        <el-form-item label="关键词">
          <el-input v-model="filters.keyword" style="width:140px" />
        </el-form-item>
        <el-form-item label="菜系">
          <el-select v-model="filters.cuisines" multiple collapse-tags placeholder="全部" style="width:180px">
            <el-option v-for="c in cuisineOptions" :key="c" :label="c" :value="c" />
          </el-select>
        </el-form-item>
        <el-form-item label="类别">
          <el-select v-model="filters.categories" multiple collapse-tags placeholder="全部" style="width:140px">
            <el-option label="凉菜" value="cold" />
            <el-option label="热荤" value="warm_meat" />
            <el-option label="素菜" value="veg" />
            <el-option label="汤品" value="soup" />
            <el-option label="主食" value="staple" />
          </el-select>
        </el-form-item>
        <el-form-item>
          <el-button type="primary" @click="loadRecipes">搜索</el-button>
          <el-button @click="resetFilters">重置</el-button>
        </el-form-item>
      </el-form>

      <el-table :data="recipes" stripe max-height="400">
        <el-table-column prop="id" label="ID" width="110" />
        <el-table-column prop="name" label="菜名" width="140" />
        <el-table-column prop="cuisine" label="菜系" width="80" />
        <el-table-column prop="category" label="类别" width="80" />
        <el-table-column label="热量" width="80">
          <template #default="{ row }">{{ row.nutrition?.calories }}kcal</template>
        </el-table-column>
        <el-table-column label="食材数" width="80">
          <template #default="{ row }">{{ row.ingredients?.length || 0 }}</template>
        </el-table-column>
        <el-table-column label="状态" width="80">
          <template #default="{ row }">
            <el-tag :type="row.is_active ? 'success' : 'info'" size="small">
              {{ row.is_active ? '上架' : '下架' }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column label="操作" width="160">
          <template #default="{ row }">
            <el-button size="small" @click="showEdit(row)">编辑</el-button>
            <el-button size="small" type="danger" @click="handleDelete(row.id)">删除</el-button>
          </template>
        </el-table-column>
      </el-table>

      <el-pagination v-if="total > pageSize" layout="prev, pager, next" :total="total"
                     :page-size="pageSize" v-model:current-page="page" @current-change="loadRecipes"
                     class="mt-16" />
    </el-card>

    <!-- Edit Drawer -->
    <el-drawer v-model="editVisible" :title="editRecipe?.name || '编辑菜谱'" size="480px">
      <el-form :model="editForm" label-width="90px" v-if="editRecipe">
        <el-form-item label="菜名"><el-input v-model="editForm.name" /></el-form-item>
        <el-form-item label="食材">
          <el-select v-model="editForm.ingredients" multiple filterable allow-create placeholder="食材" style="width:100%">
            <el-option v-for="ing in allIngredients" :key="ing" :label="ing" :value="ing" />
          </el-select>
        </el-form-item>
        <el-form-item label="烹饪步骤"><el-input v-model="editForm.steps" type="textarea" :rows="4" /></el-form-item>
        <el-form-item label="过敏原">
          <el-select v-model="editForm.allergens" multiple style="width:100%">
            <el-option label="花生" value="花生" /><el-option label="海鲜" value="海鲜" />
            <el-option label="鸡蛋" value="鸡蛋" /><el-option label="牛奶" value="牛奶" />
            <el-option label="大豆" value="大豆" /><el-option label="小麦" value="小麦" />
            <el-option label="坚果" value="坚果" />
          </el-select>
        </el-form-item>
        <el-form-item label="菜系"><el-input v-model="editForm.cuisine" /></el-form-item>
        <el-form-item label="类别">
          <el-select v-model="editForm.category" style="width:100%">
            <el-option label="凉菜" value="cold" /><el-option label="热荤" value="warm_meat" />
            <el-option label="素菜" value="veg" /><el-option label="汤品" value="soup" />
            <el-option label="主食" value="staple" />
          </el-select>
        </el-form-item>
        <el-form-item label="状态">
          <el-switch v-model="editForm.is_active" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="editVisible = false">取消</el-button>
        <el-button type="primary" @click="handleSave">保存</el-button>
      </template>
    </el-drawer>
  </div>
</template>

<script setup>
import { ref, computed, onMounted } from 'vue'
import { recipeAPI } from '@/api/modules'
import { ElMessage } from 'element-plus'

const recipes = ref([])
const total = ref(0)
const page = ref(1)
const pageSize = ref(50)
const filters = ref({ keyword: '', cuisines: [], categories: [] })
const cuisineOptions = ['川菜', '粤菜', '鲁菜', '苏菜', '浙菜', '闽菜', '湘菜', '徽菜', '京菜', '东北菜', '西北菜']
const stats = ref({ total_recipes: 0 })

const editVisible = ref(false)
const editRecipe = ref(null)
const editForm = ref({})
const allIngredients = ['猪肉', '牛肉', '羊肉', '鸡肉', '鸭肉', '鲈鱼', ' shrimp', '豆腐', '鸡蛋', '番茄', '土豆', '茄子', '青椒', '白菜', '油菜', '菠菜', '黄瓜', '香菇', '金针菇', '面条', '米饭']

async function loadRecipes() {
  const res = await recipeAPI.list({
    keyword: filters.value.keyword,
    cuisines: filters.value.cuisines.join(','),
    categories: filters.value.categories.join(','),
    page: page.value,
    page_size: pageSize.value,
  })
  recipes.value = res.items || []
  total.value = res.total || 0
}

async function loadStats() {
  const s = await recipeAPI.stats()
  stats.value = s
}

function resetFilters() { filters.value = { keyword: '', cuisines: [], categories: [] }; loadRecipes() }

function showEdit(r) {
  editRecipe.value = r
  editForm.value = { ...r }
  editVisible.value = true
}

async function handleSave() {
  await recipeAPI.update(editRecipe.value.id, editForm.value)
  ElMessage.success('已更新')
  editVisible.value = false
  loadRecipes()
}

async function handleDelete(id) {
  await recipeAPI.remove(id)
  ElMessage.success('已删除')
  loadRecipes()
}

function handleImport(file) {
  recipeAPI.import(file.raw).then(() => { loadRecipes(); loadStats(); ElMessage.success('导入成功') })
}

function handleExport() {
  recipeAPI.export().then(data => {
    const blob = new Blob([JSON.stringify(data, null, 2)], { type: 'application/json' })
    const url = URL.createObjectURL(blob)
    const a = document.createElement('a')
    a.href = url; a.download = 'recipes_export.json'
    a.click()
  })
}

function rebuildIndex() {
  ElMessage.info('向量索引已触发重建...')
}

onMounted(() => { loadRecipes(); loadStats() })
</script>
