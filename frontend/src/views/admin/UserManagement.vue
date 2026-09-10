<template>
  <div>
    <el-card shadow="never">
      <template #header>
        <div class="flex-center gap-16" style="justify-content:space-between">
          <span>用户管理</span>
          <el-input v-model="searchKeyword" placeholder="搜索用户名/昵称" prefix-icon="Search" style="width:200px" @change="loadUsers" />
        </div>
      </template>
      <el-table :data="users" stripe>
        <el-table-column prop="username" label="用户名" width="140" />
        <el-table-column prop="display_name" label="昵称" width="120" />
        <el-table-column prop="role" label="角色" width="80">
          <template #default="{ row }">
            <el-tag :type="row.role === 'admin' ? 'danger' : 'success'" size="small">{{ row.role === 'admin' ? '管理员' : '用户' }}</el-tag>
          </template>
        </el-table-column>
        <el-table-column prop="frozen" label="状态" width="80">
          <template #default="{ row }">
            <el-tag :type="row.frozen ? 'danger' : 'success'" size="small">{{ row.frozen ? '已冻结' : '正常' }}</el-tag>
          </template>
        </el-table-column>
        <el-table-column prop="created_at" label="注册时间" width="160" />
        <el-table-column label="操作" width="220">
          <template #default="{ row }">
            <el-button size="small" @click="toggleFreeze(row)">{{ row.frozen ? '解冻' : '冻结' }}</el-button>
            <el-button size="small" @click="resetPwd(row)">重置密码</el-button>
            <el-button size="small" type="danger" @click="deleteUser(row)">删除</el-button>
          </template>
        </el-table-column>
      </el-table>
      <el-pagination v-if="total > pageSize" layout="prev, pager, next" :total="total"
                     :page-size="pageSize" v-model:current-page="page" @current-change="loadUsers" class="mt-16" />
    </el-card>

    <!-- Reset Password Dialog -->
    <el-dialog v-model="pwdDialogVisible" title="重置密码" width="360px">
      <el-form :model="pwdForm" label-width="80px">
        <el-form-item label="新密码"><el-input v-model="pwdForm.password" type="password" show-password /></el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="pwdDialogVisible = false">取消</el-button>
        <el-button type="primary" @click="confirmResetPwd">确认重置</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup>
import { ref, onMounted } from 'vue'
import { adminAPI } from '@/api/modules'
import { ElMessage, ElMessageBox } from 'element-plus'

const users = ref([])
const total = ref(0)
const page = ref(1)
const pageSize = ref(20)
const searchKeyword = ref('')
const pwdDialogVisible = ref(false)
const pwdForm = ref({ password: '', targetUid: '' })
const pwdFormRules = { password: [{ required: true, message: '请输入密码', trigger: 'blur' }] }

async function loadUsers() {
  const res = await adminAPI.listUsers({ keyword: searchKeyword.value, page: page.value, page_size: pageSize.value })
  users.value = res || []
  total.value = res?.length || 0
}

async function toggleFreeze(row) {
  await adminAPI.freezeUser(row.id, { frozen: !row.frozen })
  ElMessage.success(row.frozen ? '已解冻' : '已冻结')
  loadUsers()
}

function resetPwd(row) {
  pwdForm.value = { password: '', targetUid: row.id }
  pwdDialogVisible.value = true
}

async function confirmResetPwd() {
  if (!pwdForm.value.password) { ElMessage.warning('请输入新密码'); return }
  await adminAPI.resetPassword(pwdForm.value.targetUid, { password: pwdForm.value.password })
  ElMessage.success('密码已重置')
  pwdDialogVisible.value = false
}

async function deleteUser(row) {
  await ElMessageBox.confirm(`确定删除用户 ${row.username}？此操作不可恢复。`, '危险操作', { type: 'error' })
  await adminAPI.deleteUser(row.id)
  ElMessage.success('用户已删除')
  loadUsers()
}

onMounted(loadUsers)
</script>
