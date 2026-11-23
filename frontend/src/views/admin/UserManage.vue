<template>
  <div class="user-manage">
    <div class="page-header">
      <div class="page-title">用户管理</div>
      <div class="page-subtitle">管理系统用户账号及权限</div>
    </div>

    <div class="page-card">
      <div class="card-toolbar">
        <el-input
          v-model="searchKeyword"
          placeholder="搜索用户名或姓名"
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
      </div>

      <el-table
        v-loading="tableLoading"
        :data="users"
        stripe
        style="margin-top: 16px;"
        :header-cell-style="{ background: 'var(--color-surface-muted)', color: 'var(--color-text-regular)' }"
      >
        <el-table-column prop="username" label="用户名" min-width="120" />
        <el-table-column prop="display_name" label="姓名" min-width="100">
          <template #default="{ row }">
            {{ row.display_name || '-' }}
          </template>
        </el-table-column>
        <el-table-column prop="role" label="角色" width="110">
          <template #default="{ row }">
            <el-tag :type="row.role === 'admin' ? 'warning' : 'success'" effect="light">
              {{ row.role === 'admin' ? '管理员' : '普通用户' }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column prop="frozen" label="状态" width="100">
          <template #default="{ row }">
            <el-tag :type="row.frozen ? 'danger' : 'success'" effect="light">
              {{ row.frozen ? '已冻结' : '正常' }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column prop="created_at" label="创建时间" width="170">
          <template #default="{ row }">
            {{ formatDate(row.created_at) }}
          </template>
        </el-table-column>
        <el-table-column label="操作" width="260" fixed="right">
          <template #default="{ row }">
            <el-button
              v-if="row.frozen"
              size="small"
              type="primary"
              plain
              @click="toggleFreeze(row)"
            >
              解冻
            </el-button>
            <el-button
              v-else
              size="small"
              type="warning"
              plain
              @click="toggleFreeze(row)"
            >
              冻结
            </el-button>
            <el-button size="small" plain @click="resetPassword(row)">
              重置密码
            </el-button>
            <el-button size="small" type="danger" plain @click="deleteUser(row)">
              删除
            </el-button>
          </template>
        </el-table-column>

        <template #empty>
          <el-empty v-if="!tableLoading" description="暂无用户数据" />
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
          @change="fetchUsers"
          @size-change="fetchUsers"
        />
      </div>
    </div>

    <el-dialog v-model="showResetPwd" title="重置密码" width="420px">
      <el-form :model="resetForm" label-width="80px">
        <el-form-item label="新密码" required>
          <el-input v-model="resetForm.password" show-password placeholder="请输入新密码" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="showResetPwd = false">取消</el-button>
        <el-button type="primary" @click="confirmReset">确定</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup>
import { ref, onMounted } from 'vue'
import adminApi from '@/api/admin'
import { ElMessage, ElMessageBox } from 'element-plus'
import { Search } from '@element-plus/icons-vue'

const users = ref([])
const total = ref(0)
const currentPage = ref(1)
const pageSize = ref(20)
const searchKeyword = ref('')
const tableLoading = ref(false)
const showResetPwd = ref(false)
const resetForm = ref({ password: '', user_id: '' })

function formatDate(val) {
  if (!val) return '-'
  const d = new Date(val)
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')} ${String(d.getHours()).padStart(2, '0')}:${String(d.getMinutes()).padStart(2, '0')}`
}

async function fetchUsers() {
  tableLoading.value = true
  try {
    const params = {
      page: currentPage.value,
      page_size: pageSize.value
    }
    if (searchKeyword.value.trim()) {
      params.keyword = searchKeyword.value.trim()
    }
    const res = await adminApi.getUsers(params)
    users.value = res.items || []
    total.value = res.total || 0
  } catch (err) {
    console.error('获取用户列表失败:', err)
    users.value = []
    total.value = 0
  } finally {
    tableLoading.value = false
  }
}

function handleSearch() {
  currentPage.value = 1
  fetchUsers()
}

function resetSearch() {
  searchKeyword.value = ''
  currentPage.value = 1
  fetchUsers()
}

const toggleFreeze = async (user) => {
  try {
    await adminApi.freezeUser(user.id, { frozen: !user.frozen })
    ElMessage.success(user.frozen ? '已解冻' : '已冻结')
    fetchUsers()
  } catch (err) {
    console.error('操作失败:', err)
  }
}

const resetPassword = (user) => {
  resetForm.value = { password: '', user_id: user.id }
  showResetPwd.value = true
}

const confirmReset = async () => {
  if (!resetForm.value.password) {
    ElMessage.warning('请输入新密码')
    return
  }
  try {
    await adminApi.resetPassword(resetForm.value.user_id, { password: resetForm.value.password })
    ElMessage.success('密码已重置')
    showResetPwd.value = false
  } catch (err) {
    console.error('重置密码失败:', err)
  }
}

const deleteUser = async (user) => {
  try {
    await ElMessageBox.confirm(`确定要删除用户 "${user.username}" 吗？此操作不可恢复。`, '删除确认', {
      type: 'warning',
      confirmButtonText: '删除',
      cancelButtonText: '取消'
    })
    await adminApi.deleteUser(user.id)
    ElMessage.success('删除成功')
    if (users.value.length === 1 && currentPage.value > 1) {
      currentPage.value--
    }
    fetchUsers()
  } catch (err) {
    if (err !== 'cancel') {
      console.error('删除失败:', err)
    }
  }
}

onMounted(() => {
  fetchUsers()
})
</script>

<style scoped lang="scss">
.user-manage {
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
      width: 280px;
    }
  }

  .btn-icon {
    margin-right: 4px;
  }

  .pagination-wrap {
    margin-top: 20px;
    display: flex;
    justify-content: flex-end;
  }
}
</style>