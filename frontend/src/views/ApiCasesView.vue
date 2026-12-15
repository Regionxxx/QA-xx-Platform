<template>
  <div>
    <div class="page-header">
      <div>
        <h2 class="page-title">接口自动化与在线调试</h2>
        <p class="page-subtitle">维护接口用例、JSONPath 变量提取与多维断言，支持一键在线调试</p>
      </div>
      <div style="display: flex; gap: 8px">
        <el-input v-model="keyword" placeholder="搜索用例名" clearable style="width: 200px" @change="loadData" />
        <el-button type="primary" :disabled="!store.currentProjectId" @click="openDialog()">新建用例</el-button>
      </div>
    </div>

    <el-empty v-if="!store.currentProjectId" description="请先选择项目" />

    <el-card v-else shadow="never">
      <el-table :data="cases" stripe>
        <el-table-column prop="id" label="ID" width="70" />
        <el-table-column prop="name" label="用例名称" min-width="180" />
        <el-table-column label="方法" width="95">
          <template #default="{ row }">
            <el-tag :type="methodTagType(row.method)">{{ row.method }}</el-tag>
          </template>
        </el-table-column>
        <el-table-column prop="path" label="请求路径" min-width="220" />
        <el-table-column label="操作" width="220">
          <template #default="{ row }">
            <el-button link type="success" @click="openDebug(row)">在线调试</el-button>
            <el-button link type="primary" @click="openDialog(row)">编辑</el-button>
            <el-button link type="danger" @click="handleDelete(row.id)">删除</el-button>
          </template>
        </el-table-column>
      </el-table>
    </el-card>

    <!-- Create / Edit Case Dialog -->
    <el-dialog v-model="dialogVisible" :title="editingId ? '编辑接口用例' : '新建接口用例'" width="680px">
      <el-form :model="form" label-position="top">
        <el-row :gutter="12">
          <el-col :span="16">
            <el-form-item label="用例名称">
              <el-input v-model="form.name" placeholder="例如：业务登录获取 Token" />
            </el-form-item>
          </el-col>
          <el-col :span="8">
            <el-form-item label="HTTP 方法">
              <el-select v-model="form.method" style="width: 100%">
                <el-option v-for="m in ['GET', 'POST', 'PUT', 'DELETE', 'PATCH']" :key="m" :label="m" :value="m" />
              </el-select>
            </el-form-item>
          </el-col>
        </el-row>
        <el-form-item label="请求路径（支持 {{var}} 模板）">
          <el-input v-model="form.path" placeholder="/api/v1/demo/login" />
        </el-form-item>
        <el-row :gutter="12">
          <el-col :span="12">
            <el-form-item label="Headers (JSON)">
              <el-input v-model="form.headersText" type="textarea" :rows="3" />
            </el-form-item>
          </el-col>
          <el-col :span="12">
            <el-form-item label="Query Params (JSON)">
              <el-input v-model="form.paramsText" type="textarea" :rows="3" />
            </el-form-item>
          </el-col>
        </el-row>
        <el-form-item label="JSON Body">
          <el-input v-model="form.bodyText" type="textarea" :rows="3" placeholder="留空表示无请求体" />
        </el-form-item>
        <el-row :gutter="12">
          <el-col :span="12">
            <el-form-item label="变量提取规则 Extractors (JSON Array)">
              <el-input v-model="form.extractorsText" type="textarea" :rows="4" />
            </el-form-item>
          </el-col>
          <el-col :span="12">
            <el-form-item label="断言规则 Assertions (JSON Array)">
              <el-input v-model="form.assertionsText" type="textarea" :rows="4" />
            </el-form-item>
          </el-col>
        </el-row>
      </el-form>
      <template #footer>
        <el-button @click="dialogVisible = false">取消</el-button>
        <el-button type="primary" @click="handleSave">保存</el-button>
      </template>
    </el-dialog>

    <!-- Live Debug Drawer -->
    <el-drawer v-model="debugVisible" title="接口在线调试" size="50%">
      <div v-if="debugTarget" style="display: flex; flex-direction: column; gap: 14px">
        <div style="display: flex; gap: 8px; align-items: center">
          <el-select v-model="debugEnvId" placeholder="选择执行环境" style="width: 240px">
            <el-option v-for="e in environments" :key="e.id" :label="`${e.name} (${e.base_url})`" :value="e.id" />
          </el-select>
          <el-button type="primary" :loading="debugLoading" @click="runDebug">发送请求</el-button>
        </div>

        <div v-if="debugResult">
          <div style="display: flex; gap: 12px; align-items: center; margin-bottom: 12px">
            <el-tag :type="debugResult.status === 'passed' ? 'success' : 'danger'">
              {{ debugResult.status === 'passed' ? '断言通过' : '断言失败' }}
            </el-tag>
            <span>HTTP {{ debugResult.response_status }}</span>
            <span>耗时 {{ debugResult.duration_ms }} ms</span>
          </div>

          <el-alert
            v-if="debugResult.error_message"
            :title="debugResult.error_message"
            type="error"
            show-icon
            :closable="false"
            style="margin-bottom: 12px"
          />

          <h4>响应快照</h4>
          <pre class="code-block">{{ JSON.stringify(debugResult.response_snapshot, null, 2) }}</pre>

          <h4 style="margin-top: 14px">提取变量</h4>
          <pre class="code-block">{{ JSON.stringify(debugResult.extracted_vars, null, 2) }}</pre>

          <h4 style="margin-top: 14px">断言结果</h4>
          <el-table :data="debugResult.assertion_results" size="small" border>
            <el-table-column prop="type" label="类型" width="110" />
            <el-table-column prop="expr" label="表达式" />
            <el-table-column prop="expected" label="期望" />
            <el-table-column prop="actual" label="实际" />
            <el-table-column label="结果" width="80">
              <template #default="{ row }">
                <el-tag size="small" :type="row.passed ? 'success' : 'danger'">
                  {{ row.passed ? '通过' : '失败' }}
                </el-tag>
              </template>
            </el-table-column>
          </el-table>
        </div>
      </div>
    </el-drawer>
  </div>
</template>

<script setup lang="ts">
import { reactive, ref, watch } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { api } from '@/api/client'
import { useAppStore } from '@/stores/app'

const store = useAppStore()
const keyword = ref('')
const cases = ref<any[]>([])
const environments = ref<any[]>([])

const dialogVisible = ref(false)
const editingId = ref<number | null>(null)
const form = reactive({
  name: '',
  method: 'GET',
  path: '',
  headersText: '{}',
  paramsText: '{}',
  bodyText: '',
  extractorsText: '[]',
  assertionsText: JSON.stringify([{ type: 'status_code', operator: 'eq', expected: 200 }], null, 2),
})

const debugVisible = ref(false)
const debugLoading = ref(false)
const debugTarget = ref<any>(null)
const debugEnvId = ref<number | null>(null)
const debugResult = ref<any>(null)

function methodTagType(m: string) {
  if (m === 'GET') return 'success'
  if (m === 'POST') return 'primary'
  if (m === 'DELETE') return 'danger'
  return 'warning'
}

async function loadData() {
  if (!store.currentProjectId) {
    cases.value = []
    environments.value = []
    return
  }
  const [cRes, eRes] = await Promise.all([
    api.listCases(store.currentProjectId, keyword.value || undefined),
    api.listEnvironments(store.currentProjectId),
  ])
  cases.value = cRes.data || []
  environments.value = eRes.data || []
  if (environments.value.length > 0 && !debugEnvId.value) {
    debugEnvId.value = environments.value[0].id
  }
}

watch(() => store.currentProjectId, loadData, { immediate: true })

function openDialog(row?: any) {
  editingId.value = row ? row.id : null
  form.name = row ? row.name : ''
  form.method = row ? row.method : 'POST'
  form.path = row ? row.path : '/api/v1/demo/login'
  form.headersText = JSON.stringify(row ? row.headers : {}, null, 2)
  form.paramsText = JSON.stringify(row ? row.params : {}, null, 2)
  form.bodyText = row && row.body !== null ? JSON.stringify(row.body, null, 2) : ''
  form.extractorsText = JSON.stringify(row ? row.extractors : [], null, 2)
  form.assertionsText = JSON.stringify(
    row ? row.assertions : [{ type: 'status_code', operator: 'eq', expected: 200 }],
    null,
    2,
  )
  dialogVisible.value = true
}

async function handleSave() {
  let headers: any
  let params: any
  let body: any = null
  let extractors: any
  let assertions: any
  try {
    headers = JSON.parse(form.headersText || '{}')
    params = JSON.parse(form.paramsText || '{}')
    body = form.bodyText.trim() ? JSON.parse(form.bodyText) : null
    extractors = JSON.parse(form.extractorsText || '[]')
    assertions = JSON.parse(form.assertionsText || '[]')
  } catch {
    ElMessage.error('JSON 字段格式有误，请检查后重试')
    return
  }

  const payload = {
    name: form.name,
    method: form.method,
    path: form.path,
    headers,
    params,
    body,
    extractors,
    assertions,
  }
  if (editingId.value) {
    await api.updateCase(editingId.value, payload)
    ElMessage.success('用例已更新')
  } else if (store.currentProjectId) {
    await api.createCase(store.currentProjectId, payload)
    ElMessage.success('用例已创建')
  }
  dialogVisible.value = false
  await loadData()
}

async function handleDelete(id: number) {
  await ElMessageBox.confirm('确定删除该接口用例吗？', '确认删除', { type: 'warning' })
  await api.deleteCase(id)
  ElMessage.success('已删除')
  await loadData()
}

function openDebug(row: any) {
  debugTarget.value = row
  debugResult.value = null
  debugVisible.value = true
}

async function runDebug() {
  if (!debugTarget.value) return
  debugLoading.value = true
  try {
    const res = await api.debugCase({
      env_id: debugEnvId.value,
      method: debugTarget.value.method,
      path: debugTarget.value.path,
      headers: debugTarget.value.headers,
      params: debugTarget.value.params,
      body: debugTarget.value.body,
      extractors: debugTarget.value.extractors,
      assertions: debugTarget.value.assertions,
    })
    debugResult.value = res.data
  } finally {
    debugLoading.value = false
  }
}
</script>
