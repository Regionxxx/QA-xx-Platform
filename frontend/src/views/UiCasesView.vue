<template>
  <div>
    <div class="page-header">
      <div>
        <h2 class="page-title">UI 自动化测试 (Playwright)</h2>
        <p class="page-subtitle">关键字驱动浏览器步骤编排，支持无头/有头模式运行、步骤截图与失败自动留痕</p>
      </div>
      <div v-if="store.canWriteAsset && activeTab!=='actions'" style="display: flex; gap: 8px">
        <el-dropdown @command="createUiTemplate">
          <el-button :disabled="!store.currentProjectId" type="success" plain>
            📚 插入实战 UI 范例模板
          </el-button>
          <template #dropdown>
            <el-dropdown-menu>
              <el-dropdown-item command="login_ok">1. 政企靶场登录与欢迎语全流程校验 (7步含截图)</el-dropdown-item>
              <el-dropdown-item command="login_empty">2. 空账号异常登录前端防呆提示校验</el-dropdown-item>
              <el-dropdown-item command="page_smoke">3. 页面标题、URL 与关键表单 DOM 存活巡检</el-dropdown-item>
            </el-dropdown-menu>
          </template>
        </el-dropdown>
        <el-button type="primary" :disabled="!store.currentProjectId" @click="openDialog()">新建 UI 用例</el-button>
      </div>
    </div>

    <el-empty v-if="!store.currentProjectId" description="请先选择项目" />

    <el-tabs v-else v-model="activeTab">
      <el-tab-pane label="业务动作" name="actions"><ActionStudio :key="store.currentProjectId" :pid="store.currentProjectId" :write="store.canWriteAsset"/></el-tab-pane>
      <el-tab-pane label="UI 用例列表" name="cases">
        <el-card shadow="never">
          <el-table :data="uiCases" stripe>
            <el-table-column prop="id" label="ID" width="70" />
            <el-table-column prop="name" label="用例名称" min-width="180" />
            <el-table-column prop="start_url" label="基准 URL" min-width="220" />
            <el-table-column label="步骤数" width="90">
              <template #default="{ row }">{{ row.steps?.length || 0 }} 步</template>
            </el-table-column>
            <el-table-column label="运行模式" width="100">
              <template #default="{ row }">
                <el-tag size="small" :type="row.headless ? 'info' : 'warning'">
                  {{ row.headless ? '无头模式' : '有头可视' }}
                </el-tag>
              </template>
            </el-table-column>
            <el-table-column v-if="store.canWriteAsset" label="操作" width="220">
              <template #default="{ row }">
                <el-button link type="success" :loading="runningId === row.id" @click="handleRun(row)">
                  运行
                </el-button>
                <el-button link type="primary" @click="openDialog(row)">编辑</el-button>
                <el-button link type="danger" @click="handleDelete(row.id)">删除</el-button>
              </template>
            </el-table-column>
          </el-table>
        </el-card>
      </el-tab-pane>

      <el-tab-pane :label="`UI 执行报告 (${uiReports.length})`" name="reports">
        <el-card shadow="never">
          <el-table :data="uiReports" stripe>
            <el-table-column prop="id" label="报告 ID" width="90" />
            <el-table-column prop="case_name" label="用例名称" min-width="180" />
            <el-table-column label="状态" width="100">
              <template #default="{ row }">
                <el-tag :type="row.status === 'passed' ? 'success' : 'danger'">
                  {{ row.status === 'passed' ? '通过' : '失败' }}
                </el-tag>
              </template>
            </el-table-column>
            <el-table-column label="步骤通过" width="120">
              <template #default="{ row }">{{ row.passed_steps }} / {{ row.total_steps }}</template>
            </el-table-column>
            <el-table-column prop="duration_ms" label="耗时 (ms)" width="120" />
            <el-table-column prop="created_at" label="执行时间" />
            <el-table-column label="操作" width="130">
              <template #default="{ row }">
                <el-button link type="primary" @click="openReportDrawer(row)">查看明细与截图</el-button>
              </template>
            </el-table-column>
          </el-table>
        </el-card>
      </el-tab-pane>
    </el-tabs>

    <!-- Create / Edit UI Case Dialog -->
    <el-dialog v-model="dialogVisible" :title="editingId ? '编辑 UI 用例' : '新建 UI 用例'" width="820px">
      <el-form :model="form" label-position="top">
        <el-row :gutter="12">
          <el-col :span="12">
            <el-form-item label="用例名称">
              <el-input v-model="form.name" placeholder="例如：靶场登录与欢迎语校验" />
            </el-form-item>
          </el-col>
          <el-col :span="12">
            <el-form-item label="基准 URL（可选，goto 相对路径时自动拼接）">
              <el-input v-model="form.start_url" placeholder="http://127.0.0.1:8000" />
            </el-form-item>
          </el-col>
        </el-row>

        <div style="display: flex; justify-content: space-between; align-items: center; margin-bottom: 10px">
          <span style="font-size: 13px; font-weight: 600">可视化步骤编排（按顺序执行）</span>
          <div style="display: flex; align-items: center; gap: 12px">
            <el-switch v-model="form.headless" active-text="无头模式" inactive-text="弹出浏览器" />
            <el-button size="small" type="primary" plain @click="addStep">+ 添加步骤</el-button>
          </div>
        </div>

        <div v-for="(step, idx) in form.steps" :key="idx" class="step-row">
          <span class="step-idx">{{ idx + 1 }}</span>
          <el-select v-model="step.action" style="width: 140px">
            <el-option label="打开页面 goto" value="goto" />
            <el-option label="输入文本 fill" value="fill" />
            <el-option label="点击元素 click" value="click" />
            <el-option label="等待可见 wait_for" value="wait_for" />
            <el-option label="固定等待 wait_ms" value="wait_ms" />
            <el-option label="断言文本 assert_text" value="assert_text" />
            <el-option label="断言标题 assert_title" value="assert_title" />
            <el-option label="断言URL assert_url" value="assert_url" />
            <el-option label="手动截图 screenshot" value="screenshot" />
          </el-select>
          <el-input
            v-model="step.selector"
            placeholder="CSS / XPath 选择器 (如 #username)"
            style="width: 210px"
          />
          <el-input v-model="step.value" placeholder="值 / URL / 期望文本" style="flex: 1" />
          <el-button link type="danger" @click="form.steps.splice(idx, 1)">删除</el-button>
        </div>
      </el-form>
      <template #footer>
        <el-button @click="dialogVisible = false">取消</el-button>
        <el-button type="primary" @click="handleSave">保存</el-button>
      </template>
    </el-dialog>

    <!-- UI Report Detail Drawer -->
    <el-drawer v-model="reportDrawerVisible" title="UI 执行明细与截图" size="58%">
      <div v-if="currentReport" style="display: flex; flex-direction: column; gap: 14px">
        <el-descriptions :column="4" border>
          <el-descriptions-item label="状态">
            <el-tag :type="currentReport.status === 'passed' ? 'success' : 'danger'">
              {{ currentReport.status }}
            </el-tag>
          </el-descriptions-item>
          <el-descriptions-item label="通过步骤">
            {{ currentReport.passed_steps }} / {{ currentReport.total_steps }}
          </el-descriptions-item>
          <el-descriptions-item label="耗时">{{ currentReport.duration_ms }} ms</el-descriptions-item>
          <el-descriptions-item label="报告 ID">#{{ currentReport.id }}</el-descriptions-item>
        </el-descriptions>

        <el-alert
          v-if="currentReport.error_message"
          :title="currentReport.error_message"
          type="error"
          show-icon
          :closable="false"
        />

        <div v-if="currentReport.failure_screenshot_url">
          <h4 style="margin: 0 0 8px">失败现场自动截图</h4>
          <img :src="authImgUrl(currentReport.failure_screenshot_url)" class="ui-screenshot" alt="Failure screenshot" />
        </div>

        <h4 style="margin: 4px 0">步骤执行明细</h4>
        <el-table :data="currentReport.steps_detail" size="small" border>
          <el-table-column prop="step_index" label="#" width="46" />
          <el-table-column prop="action" label="动作" width="115" />
          <el-table-column prop="selector" label="选择器" min-width="130" />
          <el-table-column prop="value" label="参数/期望" min-width="140" />
          <el-table-column prop="duration_ms" label="耗时ms" width="85" />
          <el-table-column label="结果" width="80">
            <template #default="{ row }">
              <el-tag size="small" :type="row.status === 'passed' ? 'success' : 'danger'">
                {{ row.status === 'passed' ? '通过' : '失败' }}
              </el-tag>
            </template>
          </el-table-column>
        </el-table>

        <div v-for="s in currentReport.steps_detail.filter((x: any) => x.screenshot)" :key="s.step_index">
          <h4 style="margin: 8px 0">步骤 #{{ s.step_index }} 截图</h4>
          <img :src="authImgUrl(`/api/v1/ui-screenshots/${s.screenshot}`)" class="ui-screenshot" alt="Step screenshot" />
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

interface UiStep {
  action: string
  selector: string
  value: string
  description?: string
}

const store = useAppStore()
import ActionStudio from '@/components/v3/ActionStudio.vue'
const activeTab = ref('actions')
const uiCases = ref<any[]>([])
const uiReports = ref<any[]>([])

const dialogVisible = ref(false)
const editingId = ref<number | null>(null)
const runningId = ref<number | null>(null)
const reportDrawerVisible = ref(false)
const currentReport = ref<any>(null)

const form = reactive({
  name: '',
  start_url: 'http://127.0.0.1:8000',
  headless: true,
  steps: [] as UiStep[],
})

async function loadData() {
  if (!store.currentProjectId) {
    uiCases.value = []
    uiReports.value = []
    return
  }
  const [cRes, rRes] = await Promise.all([
    api.listUiCases(store.currentProjectId),
    api.listUiReports(store.currentProjectId),
  ])
  uiCases.value = cRes.data || []
  uiReports.value = rRes.data || []
}

watch(() => store.currentProjectId, loadData, { immediate: true })

function addStep() {
  form.steps.push({ action: 'click', selector: '', value: '' })
}

function openDialog(row?: any) {
  editingId.value = row ? row.id : null
  form.name = row ? row.name : ''
  form.start_url = row ? row.start_url : 'http://127.0.0.1:8000'
  form.headless = row ? row.headless : true
  form.steps = row
    ? (row.steps || []).map((s: any) => ({
        action: s.action || 'goto',
        selector: s.selector || '',
        value: s.value || '',
      }))
    : [{ action: 'goto', selector: '', value: '/api/v1/demo/ui-page' }]
  dialogVisible.value = true
}

async function handleSave() {
  if (!form.name.trim()) {
    ElMessage.warning('请填写 UI 用例名称')
    return
  }
  const payload = {
    name: form.name,
    start_url: form.start_url,
    headless: form.headless,
    steps: form.steps,
  }
  if (editingId.value) {
    await api.updateUiCase(editingId.value, payload)
    ElMessage.success('UI 用例已更新')
  } else if (store.currentProjectId) {
    await api.createUiCase(store.currentProjectId, payload)
    ElMessage.success('UI 用例已创建')
  }
  dialogVisible.value = false
  await loadData()
}

async function createUiTemplate(tplKey: string) {
  if (!store.currentProjectId) return
  const templates: Record<string, { name: string; steps: UiStep[] }> = {
    login_ok: {
      name: '[UI-IAM-001] 政企靶场正常登录与欢迎语留痕校验',
      steps: [
        { action: 'goto', selector: '', value: '/api/v1/demo/ui-page' },
        { action: 'assert_title', selector: '', value: 'UI 演示靶场' },
        { action: 'fill', selector: '#username', value: 'gov_tenant_admin' },
        { action: 'fill', selector: '#password', value: 'Pass@2026' },
        { action: 'click', selector: '#login-btn', value: '' },
        { action: 'assert_text', selector: '#result-msg', value: '登录成功：欢迎 gov_tenant_admin' },
        { action: 'screenshot', selector: '', value: '' },
      ],
    },
    login_empty: {
      name: '[UI-IAM-002] 空用户名提交触发前端防呆告警校验',
      steps: [
        { action: 'goto', selector: '', value: '/api/v1/demo/ui-page' },
        { action: 'fill', selector: '#username', value: '' },
        { action: 'click', selector: '#login-btn', value: '' },
        { action: 'assert_text', selector: '#result-msg', value: '请输入用户名' },
        { action: 'screenshot', selector: '', value: '' },
      ],
    },
    page_smoke: {
      name: '[UI-OPS-001] 核心登录门户 DOM 元素与 URL 存活冒烟',
      steps: [
        { action: 'goto', selector: '', value: '/api/v1/demo/ui-page' },
        { action: 'assert_url', selector: '', value: '/api/v1/demo/ui-page' },
        { action: 'wait_for', selector: '#login-btn', value: '' },
        { action: 'assert_title', selector: '', value: 'QA-xx-Platform' },
      ],
    },
  }
  const chosen = templates[tplKey] || templates.login_ok
  await api.createUiCase(store.currentProjectId, {
    name: chosen.name,
    start_url: 'http://127.0.0.1:8000',
    headless: true,
    steps: chosen.steps,
  })
  ElMessage.success(`已插入实战范例「${chosen.name}」，点击「运行」即可体验 Playwright 自动化！`)
  await loadData()
}

async function handleRun(row: any) {
  runningId.value = row.id
  try {
    const res = await api.runUiCase(row.id)
    currentReport.value = res.data
    ElMessage[res.data.status === 'passed' ? 'success' : 'error'](
      `UI 执行${res.data.status === 'passed' ? '通过' : '失败'} (${res.data.passed_steps}/${res.data.total_steps})`,
    )
    await loadData()
    reportDrawerVisible.value = true
  } finally {
    runningId.value = null
  }
}

async function handleDelete(id: number) {
  await ElMessageBox.confirm('确定删除该 UI 用例吗？', '确认删除', { type: 'warning' })
  await api.deleteUiCase(id)
  ElMessage.success('已删除')
  await loadData()
}

function openReportDrawer(row: any) {
  currentReport.value = row
  reportDrawerVisible.value = true
}

function authImgUrl(url: string) {
  if (!url) return ''
  const sep = url.includes('?') ? '&' : '?'
  return `${url}${sep}token=${encodeURIComponent(store.token)}`
}
</script>

<style scoped>
.step-row {
  display: flex;
  gap: 8px;
  align-items: center;
  margin-bottom: 8px;
}
.step-idx {
  width: 24px;
  height: 24px;
  border-radius: 50%;
  background: #e2e8f0;
  color: #334155;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  font-size: 12px;
  font-weight: 600;
}
.ui-screenshot {
  width: 100%;
  border: 1px solid #cbd5e1;
  border-radius: 8px;
  box-shadow: 0 2px 8px rgba(15, 23, 42, 0.08);
}
</style>
