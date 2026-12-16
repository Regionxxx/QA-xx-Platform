<template>
  <div>
    <div class="page-header">
      <div>
        <h2 class="page-title">性能压测中心</h2>
        <p class="page-subtitle">内置高并发异步压测引擎（RPS / P95 / P99 / 错误率实时分析），并支持一键导出标准 Locust 脚本</p>
      </div>
      <div v-if="store.canWriteAsset" style="display: flex; gap: 8px">
        <el-dropdown @command="createPerfTemplate">
          <el-button :disabled="!store.currentProjectId" type="success" plain>
            📚 插入实战压测范例
          </el-button>
          <template #dropdown>
            <el-dropdown-menu>
              <el-dropdown-item command="health_baseline">1. [PERF-OPS-001] 网关 /health 高并发基线 (20并发 / 5s)</el-dropdown-item>
              <el-dropdown-item command="iam_login">2. [PERF-IAM-001] 统一登录签发 JWT 吞吐压测 (12并发 / 5s)</el-dropdown-item>
              <el-dropdown-item command="bill_order">3. [PERF-BILL-001] 计费下单写库并发压测 (8并发 / 5s)</el-dropdown-item>
            </el-dropdown-menu>
          </template>
        </el-dropdown>
        <el-button type="primary" :disabled="!store.currentProjectId" @click="dialogVisible = true">新建压测任务</el-button>
      </div>
    </div>

    <el-empty v-if="!store.currentProjectId" description="请先选择项目" />

    <el-tabs v-else v-model="activeTab">
      <el-tab-pane label="压测任务" name="tasks">
        <el-card shadow="never">
          <el-table :data="tasks" stripe>
            <el-table-column prop="name" label="任务名称" min-width="180" />
            <el-table-column prop="method" label="方法" width="85" />
            <el-table-column prop="target_url" label="目标 URL" min-width="240" />
            <el-table-column label="压测梯度" width="160">
              <template #default="{ row }">{{ row.users }} 并发 / {{ row.duration_seconds }}s</template>
            </el-table-column>
            <el-table-column label="操作" width="260">
              <template #default="{ row }">
                <el-button v-if="store.canWriteAsset" link type="success" :loading="runningId === row.id" @click="handleRun(row)">
                  开始压测
                </el-button>
                <el-button link type="primary" @click="handleExportLocust(row)">导出 Locust</el-button>
                <el-button v-if="store.canWriteAsset" link type="danger" @click="handleDelete(row.id)">删除</el-button>
              </template>
            </el-table-column>
          </el-table>
        </el-card>
      </el-tab-pane>

      <el-tab-pane :label="`压测报告 (${reports.length})`" name="reports">
        <el-card shadow="never">
          <el-table :data="reports" stripe>
            <el-table-column prop="id" label="ID" width="70" />
            <el-table-column prop="task_name" label="任务名称" min-width="160" />
            <el-table-column label="结论" width="90">
              <template #default="{ row }">
                <el-tag :type="row.status === 'passed' ? 'success' : 'danger'">{{ row.status }}</el-tag>
              </template>
            </el-table-column>
            <el-table-column prop="rps" label="RPS (req/s)" width="115" />
            <el-table-column prop="avg_rt_ms" label="平均RT(ms)" width="115" />
            <el-table-column prop="p95_rt_ms" label="P95(ms)" width="100" />
            <el-table-column label="错误率" width="95">
              <template #default="{ row }">{{ row.error_rate }}%</template>
            </el-table-column>
            <el-table-column label="操作" width="110">
              <template #default="{ row }">
                <el-button link type="primary" @click="openReport(row)">查看图表</el-button>
              </template>
            </el-table-column>
          </el-table>
        </el-card>
      </el-tab-pane>
    </el-tabs>

    <!-- Create Perf Task Dialog -->
    <el-dialog v-model="dialogVisible" title="新建性能压测任务" width="560px">
      <el-form :model="form" label-position="top">
        <el-form-item label="任务名称">
          <el-input v-model="form.name" placeholder="例如：登录接口 20 并发压测" />
        </el-form-item>
        <el-row :gutter="12">
          <el-col :span="7">
            <el-form-item label="方法">
              <el-select v-model="form.method" style="width: 100%">
                <el-option v-for="m in ['GET', 'POST', 'PUT', 'DELETE']" :key="m" :label="m" :value="m" />
              </el-select>
            </el-form-item>
          </el-col>
          <el-col :span="17">
            <el-form-item label="目标完整 URL">
              <el-input v-model="form.target_url" placeholder="http://127.0.0.1:8000/health" />
            </el-form-item>
          </el-col>
        </el-row>
        <el-row :gutter="12">
          <el-col :span="8">
            <el-form-item label="并发用户数 (1-200)">
              <el-input-number v-model="form.users" :min="1" :max="200" style="width: 100%" />
            </el-form-item>
          </el-col>
          <el-col :span="8">
            <el-form-item label="持续时长 (秒)">
              <el-input-number v-model="form.duration_seconds" :min="1" :max="60" style="width: 100%" />
            </el-form-item>
          </el-col>
          <el-col :span="8">
            <el-form-item label="每秒孵化率">
              <el-input-number v-model="form.spawn_rate" :min="1" :max="100" style="width: 100%" />
            </el-form-item>
          </el-col>
        </el-row>
        <el-form-item label="JSON Body（可选）">
          <el-input v-model="form.bodyText" type="textarea" :rows="3" placeholder="留空表示无请求体" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="dialogVisible = false">取消</el-button>
        <el-button type="primary" @click="handleCreate">保存</el-button>
      </template>
    </el-dialog>

    <!-- Locust Script Export Dialog -->
    <el-dialog v-model="locustVisible" :title="`导出标准 Locust 脚本 (${locustFilename})`" width="640px">
      <pre class="code-block">{{ locustContent }}</pre>
      <template #footer>
        <el-button type="primary" @click="locustVisible = false">关闭</el-button>
      </template>
    </el-dialog>

    <!-- Perf Report Chart Drawer -->
    <el-drawer v-model="reportDrawerVisible" title="压测核心指标与趋势图" size="58%" @opened="renderChart">
      <div v-if="currentReport">
        <el-descriptions :column="4" border style="margin-bottom: 16px">
          <el-descriptions-item label="吞吐量 RPS"><strong>{{ currentReport.rps }} /s</strong></el-descriptions-item>
          <el-descriptions-item label="平均耗时">{{ currentReport.avg_rt_ms }} ms</el-descriptions-item>
          <el-descriptions-item label="P95 / P99">{{ currentReport.p95_rt_ms }} / {{ currentReport.p99_rt_ms }} ms</el-descriptions-item>
          <el-descriptions-item label="总请求 / 错误率">{{ currentReport.total_requests }} / {{ currentReport.error_rate }}%</el-descriptions-item>
        </el-descriptions>

        <el-card shadow="never">
          <template #header><span style="font-weight: 600">每秒 RPS 与平均响应时间曲线</span></template>
          <div ref="perfChartRef" style="height: 300px; width: 100%" />
        </el-card>
      </div>
    </el-drawer>
  </div>
</template>

<script setup lang="ts">
import { nextTick, reactive, ref, watch } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import * as echarts from 'echarts'
import { api } from '@/api/client'
import { useAppStore } from '@/stores/app'

const store = useAppStore()
const activeTab = ref('tasks')
const tasks = ref<any[]>([])
const reports = ref<any[]>([])

const dialogVisible = ref(false)
const runningId = ref<number | null>(null)
const locustVisible = ref(false)
const locustFilename = ref('')
const locustContent = ref('')

const reportDrawerVisible = ref(false)
const currentReport = ref<any>(null)
const perfChartRef = ref<HTMLElement | null>(null)
let chartInst: echarts.ECharts | null = null

const form = reactive({
  name: '',
  method: 'GET',
  target_url: 'http://127.0.0.1:8000/health',
  users: 10,
  duration_seconds: 5,
  spawn_rate: 5,
  bodyText: '',
})

async function loadData() {
  if (!store.currentProjectId) {
    tasks.value = []
    reports.value = []
    return
  }
  const [tRes, rRes] = await Promise.all([
    api.listPerfTasks(store.currentProjectId),
    api.listPerfReports(store.currentProjectId),
  ])
  tasks.value = tRes.data || []
  reports.value = rRes.data || []
}

watch(() => store.currentProjectId, loadData, { immediate: true })

async function handleCreate() {
  if (!store.currentProjectId || !form.name.trim()) {
    ElMessage.warning('请填写压测任务名称')
    return
  }
  let body: any = null
  if (form.bodyText.trim()) {
    try {
      body = JSON.parse(form.bodyText)
    } catch {
      ElMessage.error('Body 必须是合法 JSON')
      return
    }
  }
  await api.createPerfTask(store.currentProjectId, {
    name: form.name,
    method: form.method,
    target_url: form.target_url,
    users: form.users,
    duration_seconds: form.duration_seconds,
    spawn_rate: form.spawn_rate,
    body,
  })
  ElMessage.success('压测任务已创建')
  dialogVisible.value = false
  await loadData()
}

async function createPerfTemplate(key: string) {
  if (!store.currentProjectId) return
  const map: Record<string, any> = {
    health_baseline: {
      name: '[PERF-OPS-001] 核心网关健康探针 20并发/5秒 SLA 基线压测',
      method: 'GET',
      target_url: 'http://127.0.0.1:8000/health',
      users: 20,
      duration_seconds: 5,
      spawn_rate: 10,
    },
    iam_login: {
      name: '[PERF-IAM-001] 租户统一登录接口 12并发/5秒 吞吐压测',
      method: 'POST',
      target_url: 'http://127.0.0.1:8000/api/v1/demo/login',
      users: 12,
      duration_seconds: 5,
      spawn_rate: 6,
      body: { username: 'gov_perf_user', password: '123456' },
    },
    bill_order: {
      name: '[PERF-BILL-001] 云资源订单创建写库 8并发/5秒 压测',
      method: 'POST',
      target_url: 'http://127.0.0.1:8000/api/v1/demo/orders',
      users: 8,
      duration_seconds: 5,
      spawn_rate: 4,
      headers: { Authorization: 'Bearer demo-sut-token-2026' },
      body: { product: 'ecs-perf-4c8g', quantity: 1 },
    },
  }
  const payload = map[key] || map.health_baseline
  await api.createPerfTask(store.currentProjectId, payload)
  ElMessage.success(`已插入压测范例「${payload.name}」，点「开始压测」即可生成 RPS 与 P95/P99 图表！`)
  await loadData()
}

async function handleRun(row: any) {
  runningId.value = row.id
  try {
    const res = await api.runPerfTask(row.id)
    currentReport.value = res.data
    ElMessage.success(`压测完成：RPS ${res.data.rps}/s，平均耗时 ${res.data.avg_rt_ms}ms`)
    await loadData()
    reportDrawerVisible.value = true
  } finally {
    runningId.value = null
  }
}

async function handleExportLocust(row: any) {
  const res = await api.exportLocustfile(row.id)
  locustFilename.value = res.data.filename
  locustContent.value = res.data.content
  locustVisible.value = true
}

async function handleDelete(id: number) {
  await ElMessageBox.confirm('确定删除该压测任务吗？', '确认删除', { type: 'warning' })
  await api.deletePerfTask(id)
  ElMessage.success('已删除')
  await loadData()
}

function openReport(row: any) {
  currentReport.value = row
  reportDrawerVisible.value = true
}

async function renderChart() {
  await nextTick()
  if (!perfChartRef.value || !currentReport.value) return
  const tl = currentReport.value.timeline || []
  chartInst?.dispose()
  chartInst = echarts.init(perfChartRef.value)
  chartInst.setOption({
    tooltip: { trigger: 'axis' },
    legend: { data: ['RPS (req/s)', '平均耗时 (ms)'] },
    xAxis: { type: 'category', data: tl.map((x: any) => `${x.second}s`) },
    yAxis: [
      { type: 'value', name: 'RPS' },
      { type: 'value', name: 'RT (ms)' },
    ],
    series: [
      { name: 'RPS (req/s)', type: 'bar', data: tl.map((x: any) => x.rps), itemStyle: { color: '#4f46e5' } },
      { name: '平均耗时 (ms)', type: 'line', yAxisIndex: 1, smooth: true, data: tl.map((x: any) => x.avg_rt_ms), itemStyle: { color: '#f59e0b' } },
    ],
  })
}
</script>
