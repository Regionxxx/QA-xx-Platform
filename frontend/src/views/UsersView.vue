<template>
  <div>
    <div class="page-header">
      <div>
        <h2 class="page-title">用户与权限管理 (RBAC)</h2>
        <p class="page-subtitle">前后端双重校验的 4 角色权限体系，保障多人协作与生产环境安全</p>
      </div>
      <el-button type="primary" @click="loadUsers" :loading="loading">刷新列表</el-button>
    </div>

    <el-row :gutter="12" style="margin-bottom: 16px">
      <el-col :span="6">
        <el-card shadow="never">
          <div style="font-weight: 600; margin-bottom: 4px">测试经理 (admin)</div>
          <div style="font-size: 12px; color: var(--qa-muted)">全局权限 + 用户角色分配 + 删除项目</div>
        </el-card>
      </el-col>
      <el-col :span="6">
        <el-card shadow="never">
          <div style="font-weight: 600; margin-bottom: 4px">测试开发 (sdet)</div>
          <div style="font-size: 12px; color: var(--qa-muted)">项目/环境/定时巡检/质量门禁 + 全资产读写</div>
        </el-card>
      </el-col>
      <el-col :span="6">
        <el-card shadow="never">
          <div style="font-weight: 600; margin-bottom: 4px">测试工程师 (tester)</div>
          <div style="font-size: 12px; color: var(--qa-muted)">接口/UI/压测/套件编排与执行 + 查看报告</div>
        </el-card>
      </el-col>
      <el-col :span="6">
        <el-card shadow="never">
          <div style="font-weight: 600; margin-bottom: 4px">研发/产品 (viewer)</div>
          <div style="font-size: 12px; color: var(--qa-muted)">只读查看看板、用例与报告（写操作返回 403）</div>
        </el-card>
      </el-col>
    </el-row>

    <el-card shadow="never">
      <el-table :data="users" stripe>
        <el-table-column prop="id" label="ID" width="75" />
        <el-table-column prop="username" label="用户名" min-width="150" />
        <el-table-column label="团队角色" width="220">
          <template #default="{ row }">
            <el-select
              :model-value="row.role"
              :disabled="row.id === store.user?.id"
              size="small"
              style="width: 175px"
              @change="(val: string) => handleRoleChange(row, val)"
            >
              <el-option label="测试经理 (admin)" value="admin" />
              <el-option label="测试开发 (sdet)" value="sdet" />
              <el-option label="测试工程师 (tester)" value="tester" />
              <el-option label="研发/产品只读 (viewer)" value="viewer" />
            </el-select>
          </template>
        </el-table-column>
        <el-table-column label="账号状态" width="120">
          <template #default="{ row }">
            <el-switch
              :model-value="row.is_active"
              :disabled="row.id === store.user?.id"
              @change="(val: any) => handleActiveChange(row, Boolean(val))"
            />
          </template>
        </el-table-column>
        <el-table-column prop="created_at" label="注册时间" />
      </el-table>
    </el-card>
  </div>
</template>

<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { ElMessage } from 'element-plus'
import { api } from '@/api/client'
import { useAppStore } from '@/stores/app'

const store = useAppStore()
const loading = ref(false)
const users = ref<any[]>([])

async function loadUsers() {
  loading.value = true
  try {
    const res = await api.listUsers()
    users.value = res.data || []
  } finally {
    loading.value = false
  }
}

async function handleRoleChange(row: any, newRole: string) {
  await api.updateUserRole(row.id, { role: newRole })
  ElMessage.success(`已将 ${row.username} 的角色更新为 ${newRole}`)
  await loadUsers()
}

async function handleActiveChange(row: any, active: boolean) {
  await api.updateUserRole(row.id, { is_active: active })
  ElMessage.success(active ? `已启用 ${row.username}` : `已禁用 ${row.username}`)
  await loadUsers()
}

onMounted(loadUsers)
</script>
