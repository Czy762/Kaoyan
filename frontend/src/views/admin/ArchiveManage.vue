<template>
  <div class="archive-manage">
    <div class="page-header">
      <div class="page-title">档案全局管理</div>
      <div class="page-subtitle">管理所有用户的健康档案信息</div>
    </div>

    <div class="page-card">
      <div class="card-toolbar">
        <el-input
          v-model="searchKeyword"
          placeholder="搜索姓名或用户"
          clearable
          class="search-input"
          @keyup.enter="handleSearch"
        >
          <template #prefix>
            <el-icon><Search /></el-icon>
          </template>
        </el-input>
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
          <el-button type="primary" plain @click="exportProfiles">
            <el-icon class="btn-icon"><Download /></el-icon>
            导出
          </el-button>
        </div>
      </div>

      <el-table
        v-loading="tableLoading"
        :data="profiles"
        stripe
        style="margin-top: 16px;"
        :header-cell-style="{ background: '#F4FAF6', color: 'var(--color-text-regular)' }"
      >
        <el-table-column prop="name" label="姓名" min-width="90" />
        <el-table-column prop="owner_id" label="用户ID" width="100" />
        <el-table-column prop="age" label="年龄" width="70" />
        <el-table-column prop="sex" label="性别" width="70">
          <template #default="{ row }">
            {{ row.sex === 'M' ? '男' : row.sex === 'F' ? '女' : '-' }}
          </template>
        </el-table-column>
        <el-table-column prop="bmi" label="BMI" width="100">
          <template #default="{ row }">
            <span :class="['bmi-val', getBmiClass(row.bmi)]">{{ row.bmi ?? '-' }}</span>
            <span v-if="row.bmi" class="bmi-cat">{{ getBmiCategory(row.bmi) }}</span>
          </template>
        </el-table-column>
        <el-table-column prop="chronic" label="慢性病" min-width="160">
          <template #default="{ row }">
            <div v-if="row.chronic?.length" class="tag-group">
              <el-tag
                v-for="item in row.chronic"
                :key="item"
                size="small"
                type="warning"
                effect="light"
              >
                {{ item }}
              </el-tag>
            </div>
            <span v-else class="empty-hint">无</span>
          </template>
        </el-table-column>
        <el-table-column prop="allergens" label="过敏原" min-width="160">
          <template #default="{ row }">
            <div v-if="row.allergens?.length" class="tag-group">
              <el-tag
                v-for="item in row.allergens"
                :key="item"
                size="small"
                type="danger"
                effect="light"
              >
                {{ item }}
              </el-tag>
            </div>
            <span v-else class="empty-hint">无</span>
          </template>
        </el-table-column>
        <el-table-column label="操作" width="120" fixed="right">
          <template #default="{ row }">
            <el-button size="small" type="danger" plain @click="deleteProfile(row)">
              删除
            </el-button>
          </template>
        </el-table-column>

        <template #empty>
          <el-empty v-if="!tableLoading" description="暂无档案数据" />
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
          @change="fetchProfiles"
          @size-change="fetchProfiles"
        />
      </div>
    </div>

    <el-dialog v-model="showImport" title="导入档案" width="500px">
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
        <el-button type="primary" @click="importProfiles">导入</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup>
import { ref, onMounted } from 'vue'
import { UploadFilled, Download, Search } from '@element-plus/icons-vue'
import adminApi from '@/api/admin'
import { ElMessage, ElMessageBox } from 'element-plus'
import { getBMICategory } from '@/utils/bmi'

const profiles = ref([])
const total = ref(0)
const currentPage = ref(1)
const pageSize = ref(20)
const searchKeyword = ref('')
const tableLoading = ref(false)
const showImport = ref(false)
const uploadFile = ref(null)

function getBmiClass(bmi) {
  if (!bmi) return ''
  if (bmi < 18.5) return 'bmi-low'
  if (bmi < 24) return 'bmi-normal'
  if (bmi < 28) return 'bmi-high'
  return 'bmi-obese'
}

function getBmiCategory(bmi) {
  return getBMICategory(bmi)
}

async function fetchProfiles() {
  tableLoading.value = true
  try {
    const params = {
      page: currentPage.value,
      page_size: pageSize.value
    }
    if (searchKeyword.value.trim()) {
      params.keyword = searchKeyword.value.trim()
    }
    const res = await adminApi.getProfiles(params)
    profiles.value = res.items || []
    total.value = res.total || 0
  } catch (err) {
    console.error('获取档案列表失败:', err)
    profiles.value = []
    total.value = 0
  } finally {
    tableLoading.value = false
  }
}

function handleSearch() {
  currentPage.value = 1
  fetchProfiles()
}

function resetSearch() {
  searchKeyword.value = ''
  currentPage.value = 1
  fetchProfiles()
}

const deleteProfile = async (row) => {
  try {
    await ElMessageBox.confirm(`确定要删除用户 "${row.name}" 的档案吗？此操作不可恢复。`, '删除确认', {
      type: 'warning',
      confirmButtonText: '删除',
      cancelButtonText: '取消'
    })
    await adminApi.deleteProfile(row.id)
    ElMessage.success('删除成功')
    if (profiles.value.length === 1 && currentPage.value > 1) {
      currentPage.value--
    }
    fetchProfiles()
  } catch (err) {
    if (err !== 'cancel') {
      console.error('删除失败:', err)
    }
  }
}

const handleFileChange = (file) => {
  uploadFile.value = file.raw
}

const importProfiles = async () => {
  if (!uploadFile.value) {
    ElMessage.warning('请选择文件')
    return
  }
  try {
    const text = await uploadFile.value.text()
    const parsed = JSON.parse(text)
    const list = Array.isArray(parsed) ? parsed : parsed.profiles
    if (!Array.isArray(list)) {
      throw new Error('格式错误')
    }
    await adminApi.importProfiles({ profiles: list })
    ElMessage.success('导入成功')
    showImport.value = false
    uploadFile.value = null
    fetchProfiles()
  } catch (err) {
    console.error('导入失败:', err)
    ElMessage.error('导入失败，请检查文件格式')
  }
}

const exportProfiles = async () => {
  try {
    const res = await adminApi.getProfiles({ page: 1, page_size: 9999 })
    const data = res.items || []
    const blob = new Blob([JSON.stringify(data, null, 2)], { type: 'application/json' })
    const url = URL.createObjectURL(blob)
    const a = document.createElement('a')
    a.href = url
    a.download = `profiles_export_${Date.now()}.json`
    a.click()
    URL.revokeObjectURL(url)
    ElMessage.success('导出成功')
  } catch (err) {
    console.error('导出失败:', err)
    ElMessage.error('导出失败')
  }
}

onMounted(() => {
  fetchProfiles()
})
</script>

<style scoped lang="scss">
.archive-manage {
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
      width: 260px;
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

  .tag-group {
    display: flex;
    flex-wrap: wrap;
    gap: 4px;
  }

  .empty-hint {
    color: var(--color-text-muted);
    font-size: 12px;
  }

  .bmi-val {
    font-weight: 600;
    margin-right: 6px;
  }

  .bmi-cat {
    font-size: 12px;
    color: var(--color-text-secondary);
  }

  .bmi-low {
    color: var(--color-info);
  }

  .bmi-normal {
    color: var(--color-primary);
  }

  .bmi-high {
    color: var(--color-warning);
  }

  .bmi-obese {
    color: var(--color-danger);
  }

  .pagination-wrap {
    margin-top: 20px;
    display: flex;
    justify-content: flex-end;
  }
}
</style>