<template>
  <div>
    <div class="page-header">
      <div>
        <h2 class="page-title">环境配置</h2>
        <p class="page-subtitle">配置 Base URL、公共 Headers 与环境变量（支持 <code v-pre>{{var}}</code> 模板引用）</p>
      </div>
      <el-button v-if="store.canManageOps" type="primary" :disabled="!store.currentProjectId" @click="openDialog()">新建环境</el-button>
    </div>

    <el-empty v-if="!store.currentProjectId" description="请先在项目管理中创建并选择一个项目" />

    <el-card v-else shadow="never">
      <el-table :data="environments" stripe>
        <el-table-column prop="name" label="环境名称" width="140" />
        <el-table-column prop="base_url" label="Base URL" min-width="240" />
        <el-table-column label="环境变量">
          <template #default="{ row }">
            <code>{{ JSON.stringify(row.variables) }}</code>
          </template>
        </el-table-column>
        <el-table-column v-if="store.canManageOps" label="操作" width="160">
          <template #default="{ row }">
            <el-button link type="primary" @click="openDialog(row)">编辑</el-button>
            <el-button link type="danger" @click="handleDelete(row.id)">删除</el-button>
          </template>
        </el-table-column>
      </el-table>
    </el-card>

    <el-dialog v-model="dialogVisible" :title="editingId ? '编辑环境' : '新建环境'" width="560px">
      <el-form :model="form" label-position="top">
        <el-form-item label="环境名称">
          <el-input v-model="form.name" placeholder="例如：DEV / TEST / STAGING" />
        </el-form-item>
        <el-form-item label="Base URL">
          <el-input v-model="form.base_url" placeholder="例如：http://127.0.0.1:8000" />
        </el-form-item>
        <el-form-item label="公共 Headers (JSON)">
          <el-input v-model="form.headersText" type="textarea" :rows="3" />
        </el-form-item>
        <el-form-item label="环境变量 (JSON)">
          <el-input v-model="form.variablesText" type="textarea" :rows="4" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="dialogVisible = false">取消</el-button>
        <el-button type="primary" @click="handleSave">保存</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
import { reactive, ref, watch } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { api } from '@/api/client'
import { useAppStore } from '@/stores/app'

const store = useAppStore()
const environments = ref<any[]>([])
const dialogVisible = ref(false)
const editingId = ref<number | null>(null)

const form = reactive({
  name: '',
  base_url: 'http://127.0.0.1:8000',
  headersText: '{}',
  variablesText: '{}',
})

async function loadEnvs() {
  if (!store.currentProjectId) {
    environments.value = []
    return
  }
  const res = await api.listEnvironments(store.currentProjectId)
  environments.value = res.data || []
}

watch(() => store.currentProjectId, loadEnvs, { immediate: true })

function openDialog(row?: any) {
  editingId.value = row ? row.id : null
  form.name = row ? row.name : 'TEST'
  form.base_url = row ? row.base_url : 'http://127.0.0.1:8000'
  form.headersText = JSON.stringify(row ? row.headers : {}, null, 2)
  form.variablesText = JSON.stringify(row ? row.variables : {}, null, 2)
  dialogVisible.value = true
}

async function handleSave() {
  let headers: Record<string, any>
  let variables: Record<string, any>
  try {
    headers = JSON.parse(form.headersText || '{}')
    variables = JSON.parse(form.variablesText || '{}')
  } catch {
    ElMessage.error('Headers 或环境变量必须是合法的 JSON 格式')
    return
  }

  const payload = { name: form.name, base_url: form.base_url, headers, variables }
  if (editingId.value) {
    await api.updateEnvironment(editingId.value, payload)
    ElMessage.success('环境已更新')
  } else if (store.currentProjectId) {
    await api.createEnvironment(store.currentProjectId, payload)
    ElMessage.success('环境已创建')
  }
  dialogVisible.value = false
  await loadEnvs()
}

async function handleDelete(id: number) {
  await ElMessageBox.confirm('确定删除该环境配置吗？', '确认删除', { type: 'warning' })
  await api.deleteEnvironment(id)
  ElMessage.success('已删除')
  await loadEnvs()
}
</script>
