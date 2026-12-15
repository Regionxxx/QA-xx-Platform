<template>
  <div>
    <div class="page-header">
      <div>
        <h2 class="page-title">测试套件编排</h2>
        <p class="page-subtitle">按顺序串联多个接口用例，触发 Pytest 引擎执行完整业务场景并生成报告</p>
      </div>
      <el-button v-if="store.canWriteAsset" type="primary" :disabled="!store.currentProjectId" @click="openDialog()">新建套件</el-button>
    </div>

    <el-empty v-if="!store.currentProjectId" description="请先选择项目" />

    <el-card v-else shadow="never">
      <el-table :data="suites" stripe>
        <el-table-column prop="id" label="ID" width="70" />
        <el-table-column prop="name" label="套件名称" min-width="180" />
        <el-table-column prop="description" label="描述" min-width="200" />
        <el-table-column label="包含用例数" width="120">
          <template #default="{ row }">{{ row.case_ids.length }} 条</template>
        </el-table-column>
        <el-table-column v-if="store.canWriteAsset" label="操作" width="230">
          <template #default="{ row }">
            <el-button link type="success" @click="openRunDialog(row)">一键运行</el-button>
            <el-button link type="primary" @click="openDialog(row)">编辑</el-button>
            <el-button link type="danger" @click="handleDelete(row.id)">删除</el-button>
          </template>
        </el-table-column>
      </el-table>
    </el-card>

    <el-dialog v-model="dialogVisible" :title="editingId ? '编辑测试套件' : '新建测试套件'" width="560px">
      <el-form :model="form" label-position="top">
        <el-form-item label="套件名称">
          <el-input v-model="form.name" placeholder="例如：订单全链路冒烟回归" />
        </el-form-item>
        <el-form-item label="描述">
          <el-input v-model="form.description" />
        </el-form-item>
        <el-form-item label="选择执行用例（按选择顺序执行）">
          <el-select v-model="form.case_ids" multiple filterable style="width: 100%" placeholder="选择接口用例">
            <el-option v-for="c in cases" :key="c.id" :label="`[${c.method}] ${c.name}`" :value="c.id" />
          </el-select>
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="dialogVisible = false">取消</el-button>
        <el-button type="primary" @click="handleSave">保存</el-button>
      </template>
    </el-dialog>

    <el-dialog v-model="runDialogVisible" title="运行测试套件" width="420px">
      <el-form label-position="top">
        <el-form-item label="选择目标环境">
          <el-select v-model="selectedEnvId" style="width: 100%" placeholder="请选择执行环境">
            <el-option v-for="e in environments" :key="e.id" :label="`${e.name} (${e.base_url})`" :value="e.id" />
          </el-select>
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="runDialogVisible = false">取消</el-button>
        <el-button type="primary" :loading="running" @click="handleRunSuite">立即执行</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
import { reactive, ref, watch } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage, ElMessageBox } from 'element-plus'
import { api } from '@/api/client'
import { useAppStore } from '@/stores/app'

const router = useRouter()
const store = useAppStore()
const suites = ref<any[]>([])
const cases = ref<any[]>([])
const environments = ref<any[]>([])

const dialogVisible = ref(false)
const editingId = ref<number | null>(null)
const form = reactive({ name: '', description: '', case_ids: [] as number[] })

const runDialogVisible = ref(false)
const running = ref(false)
const runSuiteId = ref<number | null>(null)
const selectedEnvId = ref<number | null>(null)

async function loadData() {
  if (!store.currentProjectId) return
  const [sRes, cRes, eRes] = await Promise.all([
    api.listSuites(store.currentProjectId),
    api.listCases(store.currentProjectId),
    api.listEnvironments(store.currentProjectId),
  ])
  suites.value = sRes.data || []
  cases.value = cRes.data || []
  environments.value = eRes.data || []
  const envStillValid = environments.value.some((e) => e.id === selectedEnvId.value)
  selectedEnvId.value = envStillValid ? selectedEnvId.value : environments.value[0]?.id ?? null
}

watch(() => store.currentProjectId, loadData, { immediate: true })

function openDialog(row?: any) {
  editingId.value = row ? row.id : null
  form.name = row ? row.name : ''
  form.description = row ? row.description : ''
  form.case_ids = row ? [...row.case_ids] : []
  dialogVisible.value = true
}

async function handleSave() {
  if (!form.name.trim()) {
    ElMessage.warning('请输入套件名称')
    return
  }
  if (editingId.value) {
    await api.updateSuite(editingId.value, { ...form })
    ElMessage.success('套件已更新')
  } else if (store.currentProjectId) {
    await api.createSuite(store.currentProjectId, { ...form })
    ElMessage.success('套件已创建')
  }
  dialogVisible.value = false
  await loadData()
}

async function handleDelete(id: number) {
  await ElMessageBox.confirm('确定删除该测试套件吗？', '确认删除', { type: 'warning' })
  await api.deleteSuite(id)
  ElMessage.success('已删除')
  await loadData()
}

function openRunDialog(row: any) {
  runSuiteId.value = row.id
  runDialogVisible.value = true
}

async function handleRunSuite() {
  if (!store.currentProjectId || !runSuiteId.value || !selectedEnvId.value) {
    ElMessage.warning('请先选择目标环境')
    return
  }
  running.value = true
  try {
    const res = await api.runExecution({
      project_id: store.currentProjectId,
      env_id: selectedEnvId.value,
      suite_id: runSuiteId.value,
    })
    ElMessage.success(`执行完成：通过 ${res.data.passed}/${res.data.total}`)
    runDialogVisible.value = false
    router.push('/reports')
  } finally {
    running.value = false
  }
}
</script>
