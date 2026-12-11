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
        <el-button
          :type="pendingResets ? 'warning' : 'default'"
          plain
          @click="openResets"
        >
          <el-icon class="btn-icon"><Key /></el-icon>
          忘记密码申请
          <el-tag v-if="pendingResets" type="danger" size="small" effect="dark" class="reset-badge">
            {{ pendingResets }}
          </el-tag>
        </el-button>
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

    <!-- 忘记密码申请：核对身份后发放一次性重置码 -->
    <el-dialog v-model="showResets" title="忘记密码申请" width="820px" class="reset-dialog">
      <el-alert
        type="info"
        :closable="false"
        show-icon
        class="reset-alert"
        title="用户提交申请后不会自动改密。请先核对身份（姓名 / 学号 / 联系方式），再发放重置码；码有效期 30 分钟、只能使用一次。"
      />
      <el-table v-loading="resetLoading" :data="resets" size="small" class="reset-table">
        <el-table-column prop="username" label="账号" width="120" />
        <el-table-column prop="contact" label="联系方式" width="140" show-overflow-tooltip>
          <template #default="{ row }">{{ row.contact || '—' }}</template>
        </el-table-column>
        <el-table-column prop="note" label="说明" min-width="180" show-overflow-tooltip>
          <template #default="{ row }">{{ row.note || '—' }}</template>
        </el-table-column>
        <el-table-column label="提交时间" width="150">
          <template #default="{ row }">{{ formatDate(row.created_at) }}</template>
        </el-table-column>
        <el-table-column label="状态" width="96">
          <template #default="{ row }">
            <el-tag :type="resetStatusType(row.status)" size="small">{{ resetStatusText(row.status) }}</el-tag>
          </template>
        </el-table-column>
        <el-table-column label="操作" width="150" fixed="right">
          <template #default="{ row }">
            <template v-if="row.status === 'pending' || row.status === 'issued'">
              <el-button link type="primary" @click="handleIssue(row)">
                {{ row.status === 'issued' ? '重新发码' : '生成重置码' }}
              </el-button>
              <el-button link type="danger" @click="handleReject(row)">驳回</el-button>
            </template>
            <span v-else class="reset-muted">—</span>
          </template>
        </el-table-column>
      </el-table>
      <template #footer>
        <el-button @click="showResets = false">关闭</el-button>
        <el-button @click="fetchResets">刷新</el-button>
      </template>
    </el-dialog>

    <!-- 一次性重置码展示：明文只出现这一次 -->
    <el-dialog v-model="showCode" title="一次性重置码" width="430px" class="reset-dialog">
      <p class="code-tip">
        请把下面这串码交给 <b>{{ issued.username }}</b>。关闭后无法再次查看，有效期
        {{ issued.ttl_minutes }} 分钟，只能使用一次。
      </p>
      <div class="code-box">{{ issued.code }}</div>
      <p class="code-sub">
        用户操作路径：登录页 →「忘记密码？」→ 第②步「用码重置」，填账号与这串码设置新密码。
      </p>
      <template #footer>
        <el-button @click="showCode = false">关闭</el-button>
        <el-button type="primary" @click="copyCode">复制重置码</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup>
import { ref, onMounted } from 'vue'
import adminApi from '@/api/admin'
import { ElMessage, ElMessageBox } from 'element-plus'
import { Search, Key } from '@element-plus/icons-vue'

const users = ref([])
const total = ref(0)
const currentPage = ref(1)
const pageSize = ref(20)
const searchKeyword = ref('')
const tableLoading = ref(false)
const showResetPwd = ref(false)
const resetForm = ref({ password: '', user_id: '' })

// 忘记密码申请
const showResets = ref(false)
const resets = ref([])
const resetLoading = ref(false)
const pendingResets = ref(0)
const showCode = ref(false)
const issued = ref({ code: '', username: '', ttl_minutes: 30 })

const RESET_STATUS_TEXT = {
  pending: '待处理',
  issued: '已发码',
  used: '已完成',
  rejected: '已关闭'
}
const resetStatusText = (s) => RESET_STATUS_TEXT[s] || s
const resetStatusType = (s) => ({
  pending: 'warning', issued: 'primary', used: 'success', rejected: 'info'
}[s] || 'info')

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

// ---------- 忘记密码申请 ----------
async function fetchResetCount() {
  try {
    const res = await adminApi.getPasswordResets({ status: 'pending', limit: 1 })
    pendingResets.value = res.pending || 0
  } catch (err) {
    // 没权限或接口不可用时静默，不打扰主流程
  }
}

async function fetchResets() {
  resetLoading.value = true
  try {
    const res = await adminApi.getPasswordResets({ limit: 100 })
    resets.value = res.items || []
    pendingResets.value = res.pending || 0
  } catch (err) {
    console.error('获取重置申请失败:', err)
    resets.value = []
  } finally {
    resetLoading.value = false
  }
}

function openResets() {
  showResets.value = true
  fetchResets()
}

async function handleIssue(row) {
  try {
    const res = await adminApi.issuePasswordResetCode(row.id)
    issued.value = { code: res.code, username: res.username, ttl_minutes: res.ttl_minutes || 30 }
    showCode.value = true
    fetchResets()
  } catch (err) {
    ElMessage.error(err.response?.data?.detail || '生成重置码失败')
  }
}

async function handleReject(row) {
  try {
    await ElMessageBox.confirm(`确定驳回 "${row.username}" 的重置申请吗？`, '驳回申请', {
      type: 'warning', confirmButtonText: '驳回', cancelButtonText: '取消'
    })
  } catch {
    return
  }
  try {
    await adminApi.rejectPasswordReset(row.id)
    ElMessage.success('已驳回')
    fetchResets()
  } catch (err) {
    ElMessage.error(err.response?.data?.detail || '操作失败')
  }
}

async function copyCode() {
  const text = issued.value.code || ''
  try {
    if (navigator.clipboard?.writeText) {
      await navigator.clipboard.writeText(text)
    } else {
      const el = document.createElement('textarea')
      el.value = text
      document.body.appendChild(el)
      el.select()
      document.execCommand('copy')
      document.body.removeChild(el)
    }
    ElMessage.success('已复制')
  } catch {
    ElMessage.warning('复制失败，请手动记录')
  }
}

onMounted(() => {
  fetchUsers()
  fetchResetCount()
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

  .reset-badge {
    margin-left: 6px;
  }

  .pagination-wrap {
    margin-top: 20px;
    display: flex;
    justify-content: flex-end;
  }
}

// ---------- 忘记密码申请 ----------
.reset-dialog {
  .reset-alert {
    margin-bottom: 14px;
    border-radius: 10px;

    :deep(.el-alert__title) {
      font-size: 13px;
      line-height: 1.6;
    }
  }

  .reset-muted {
    color: var(--color-text-tertiary, #c0c4cc);
  }

  .code-tip {
    margin: 0 0 12px;
    font-size: 13px;
    line-height: 1.7;
    color: var(--color-text-secondary);
  }

  .code-box {
    padding: 16px;
    border-radius: 12px;
    background: var(--color-primary-bg, #f3f7f3);
    border: 1px dashed var(--color-primary);
    text-align: center;
    font-size: 26px;
    font-weight: 700;
    letter-spacing: 6px;
    font-family: ui-monospace, SFMono-Regular, Menlo, monospace;
    color: var(--color-primary);
    user-select: all;
  }

  .code-sub {
    margin: 12px 0 0;
    font-size: 12px;
    line-height: 1.7;
    color: var(--color-text-tertiary, #909399);
  }
}
</style>