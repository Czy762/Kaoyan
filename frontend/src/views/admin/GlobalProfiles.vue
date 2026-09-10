<template>
  <div>
    <el-card shadow="never">
      <template #header>
        <div class="flex-center gap-16" style="justify-content:space-between">
          <span>全局档案管理</span>
          <div class="gap-8">
            <el-upload :auto-upload="false" :on-change="handleImport" accept=".json" :show-file-list="false">
              <el-button size="small">批量导入</el-button>
            </el-upload>
            <el-button size="small" @click="handleExport">导出JSON</el-button>
          </div>
        </div>
      </template>

      <el-form :inline="true" class="mb-16">
        <el-form-item label="检索">
          <el-input v-model="searchKeyword" placeholder="姓名/ID" style="width:160px" />
        </el-form-item>
        <el-form-item label="慢病">
          <el-select v-model="searchChronic" multiple collapse-tags placeholder="全部" style="width:160px">
            <el-option label="高血压" value="高血压" />
            <el-option label="糖尿病" value="糖尿病" />
            <el-option label="痛风" value="痛风" />
            <el-option label="高血脂" value="高血脂" />
          </el-select>
        </el-form-item>
        <el-form-item>
          <el-button type="primary" @click="loadProfiles">搜索</el-button>
        </el-form-item>
      </el-form>

      <el-table :data="profiles" stripe>
        <el-table-column prop="name" label="姓名" width="100" />
        <el-table-column prop="owner_id" label="关联用户" width="120" />
        <el-table-column prop="age" label="年龄" width="60" />
        <el-table-column prop="bmi" label="BMI" width="70">
          <template #default="{ row }">
            <el-tag :type="row.bmi < 18.5 ? 'info' : row.bmi < 24 ? 'success' : row.bmi < 28 ? 'warning' : 'danger'" size="small">
              {{ row.bmi }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column label="慢病" width="160">
          <template #default="{ row }">
            <el-tag v-for="c in row.chronic" :key="c" size="small" type="danger" class="mr-4">{{ c }}</el-tag>
          </template>
        </el-table-column>
        <el-table-column label="过敏原" width="160">
          <template #default="{ row }">
            <el-tag v-for="a in row.allergens" :key="a" size="small" type="warning" class="mr-4">{{ a }}</el-tag>
          </template>
        </el-table-column>
        <el-table-column prop="updated_at" label="更新时间" width="160" />
        <el-table-column label="操作" width="80">
          <template #default="{ row }">
            <el-button size="small" type="danger" @click="handleDelete(row.id)">删除</el-button>
          </template>
        </el-table-column>
      </el-table>
    </el-card>

    <!-- Import dialog -->
    <el-dialog v-model="importVisible" title="批量导入档案" width="500px">
      <el-input v-model="importText" type="textarea" :rows="10" placeholder="粘贴JSON格式档案列表..." />
      <template #footer>
        <el-button @click="importVisible = false">取消</el-button>
        <el-button type="primary" @click="confirmImport">导入</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup>
import { ref, onMounted } from 'vue'
import { adminAPI } from '@/api/modules'
import { ElMessage } from 'element-plus'

const profiles = ref([])
const searchKeyword = ref('')
const searchChronic = ref([])
const importVisible = ref(false)
const importText = ref('')

async function loadProfiles() {
  const params = { keyword: searchKeyword.value }
  if (searchChronic.value.length) params.chronic = searchChronic.value[0]
  const res = await adminAPI.listProfiles(params)
  profiles.value = res || []
}

function handleImport(file) {
  const reader = new FileReader()
  reader.onload = (e) => {
    importText.value = e.target.result
    importVisible.value = true
  }
  reader.readAsText(file.raw)
}

async function confirmImport() {
  try {
    const data = JSON.parse(importText.value)
    await adminAPI.importProfiles({ profiles: Array.isArray(data) ? data : [data] })
    ElMessage.success('导入成功')
    importVisible.value = false
    loadProfiles()
  } catch {
    ElMessage.error('JSON格式错误')
  }
}

function handleExport() {
  const blob = new Blob([JSON.stringify(profiles.value, null, 2)], { type: 'application/json' })
  const url = URL.createObjectURL(blob)
  const a = document.createElement('a')
  a.href = url; a.download = 'profiles_export.json'
  a.click()
  URL.revokeObjectURL(url)
}

async function handleDelete(id) {
  await adminAPI.deleteProfile(id)
  ElMessage.success('已删除')
  loadProfiles()
}

onMounted(loadProfiles)
</script>

<style scoped>
.mr-4 { margin-right: 4px; }
</style>
