<template>
  <div>
    <div class="page-header">
      <div>
        <div style="display: flex; align-items: center; gap: 10px">
          <h2 class="page-title">工作台概览</h2>
          <el-tag size="small" :type="scopeMode === 'project' ? 'primary' : 'info'" effect="plain">
            {{ scopeMode === 'project' ? `当前项目：${currentProjectName}` : '全部项目汇总' }}
          </el-tag>
        </div>
        <p class="page-subtitle">实时掌握测试资产规模、活跃定时巡检与近期回归质量趋势</p>
      </div>
      <div style="display: flex; gap: 8px; align-items: center; flex-wrap: wrap">
        <el-radio-group v-model="scopeMode" size="default">
          <el-radio-button value="project" :disabled="!store.currentProjectId">当前项目</el-radio-button>
          <el-radio-button value="all">全部项目</el-radio-button>
        </el-radio-group>
        <template v-if="store.canWriteAsset">
          <el-button type="success" plain :loading="seeding" @click="handleSeedDemo">一键导入演示工程</el-button>
          <el-button plain @click="router.push('/api-cases')">接口用例</el-button>
          <el-button plain @click="router.push('/ui-cases')">UI 自动化</el-button>
          <el-button plain @click="router.push('/perf')">性能压测</el-button>
        </template>
        <el-tag v-else type="info" effect="plain">只读浏览模式</el-tag>
        <el-button type="primary" @click="loadSummary" :loading="loading">刷新</el-button>
      </div>
    </div>

    <el-alert
      v-if="summary.project_count === 0 && store.canWriteAsset"
      title="首次启动空库提示：点击右上角「一键导入演示工程」，5 秒自动生成完整的接口串联、数据驱动、Playwright UI 与性能压测示例及首份测试报告！"
      type="info"
      show-icon
      :closable="false"
      style="margin-bottom: 16px"
    />

    <TestDesk v-if="store.currentProjectId && scopeMode==='project'" :key="store.currentProjectId"/>
    <div class="kpi-grid">
      <el-card shadow="never" class="stat-card">
        <div class="stat-top">
          <span class="stat-label">{{ scopeMode === 'project' ? 'UI / 压测资产' : '项目总数' }}</span>
          <span class="kpi-dot" style="background: #6366f1" />
        </div>
        <div class="stat-value">
          {{ scopeMode === 'project' ? `${summary.ui_case_count} / ${summary.perf_task_count}` : summary.project_count }}
        </div>
      </el-card>
      <el-card shadow="never" class="stat-card">
        <div class="stat-top">
          <span class="stat-label">接口用例总数</span>
          <span class="kpi-dot" style="background: #0ea5e9" />
        </div>
        <div class="stat-value">{{ summary.case_count }}</div>
      </el-card>
      <el-card shadow="never" class="stat-card">
        <div class="stat-top">
          <span class="stat-label">测试套件数</span>
          <span class="kpi-dot" style="background: #8b5cf6" />
        </div>
        <div class="stat-value">{{ summary.suite_count }}</div>
      </el-card>
      <el-card shadow="never" class="stat-card">
        <div class="stat-top">
          <span class="stat-label">活跃定时任务</span>
          <span class="kpi-dot" style="background: #f59e0b" />
        </div>
        <div class="stat-value" style="color: var(--qa-accent)">{{ summary.active_schedule_count }}</div>
      </el-card>
      <el-card shadow="never" class="stat-card">
        <div class="stat-top">
          <span class="stat-label">近期通过率 (近14次)</span>
          <span class="kpi-dot" :style="{ background: summary.recent_pass_rate >= 90 ? '#10b981' : '#f59e0b' }" />
        </div>
        <div class="stat-value" :style="{ color: summary.recent_reports.length === 0 ? 'var(--qa-muted)' : summary.recent_pass_rate >= 90 ? '#10b981' : '#f59e0b' }">
          {{ summary.recent_reports.length === 0 ? '暂无' : `${summary.recent_pass_rate}%` }}
        </div>
      </el-card>
    </div>

    <el-row :gutter="16" style="margin-bottom: 18px">
      <el-col :xs="24" :lg="12" style="margin-bottom: 12px">
        <el-card shadow="never">
          <template #header>
            <div class="chart-head">
              <span>近期回归通过率趋势 (%)</span>
              <el-tag size="small" type="info" effect="plain">最近 14 次</el-tag>
            </div>
          </template>
          <div ref="passRateChartRef" style="height: 260px; width: 100%" />
        </el-card>
      </el-col>
      <el-col :xs="24" :lg="12" style="margin-bottom: 12px">
        <el-card shadow="never">
          <template #header>
            <div class="chart-head">
              <span>近期执行耗时趋势 (ms)</span>
              <el-tag size="small" type="success" effect="plain">绿=通过 · 红=失败</el-tag>
            </div>
          </template>
          <div ref="durationChartRef" style="height: 260px; width: 100%" />
        </el-card>
      </el-col>
    </el-row>

    <el-card shadow="never">
      <template #header>
        <div class="chart-head">
          <span>最近执行记录</span>
          <el-button link type="primary" @click="router.push('/reports')">查看全部报告 →</el-button>
        </div>
      </template>

      <el-table :data="summary.recent_reports" stripe>
        <el-table-column prop="id" label="报告 ID" width="90" />
        <el-table-column label="触发方式" width="130">
          <template #default="{ row }">
            <el-tag size="small" effect="plain">{{ formatTrigger(row.trigger_type) }}</el-tag>
          </template>
        </el-table-column>
        <el-table-column label="状态" width="100">
          <template #default="{ row }">
            <el-tag :type="formatStatus(row.status).type">
              {{ formatStatus(row.status).label }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column label="通过 / 总数" width="120">
          <template #default="{ row }">{{ row.passed }} / {{ row.total }}</template>
        </el-table-column>
        <el-table-column label="耗时 (ms)" prop="duration_ms" width="120" />
        <el-table-column label="执行时间">
          <template #default="{ row }">{{ formatTime(row.created_at) }}</template>
        </el-table-column>
      </el-table>
    </el-card>
  </div>
</template>

<script setup lang="ts">
import TestDesk from '@/components/v3/TestDesk.vue'
import { computed, nextTick, onBeforeUnmount, onMounted, reactive, ref, watch } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import * as echarts from 'echarts'
import { api } from '@/api/client'
import { useAppStore } from '@/stores/app'
import { formatStatus, formatTime, formatTrigger } from '@/utils/format'

const router = useRouter()
const store = useAppStore()
const loading = ref(false)
const seeding = ref(false)
const scopeMode = ref<'project' | 'all'>(store.currentProjectId ? 'project' : 'all')
const passRateChartRef = ref<HTMLElement | null>(null)
const durationChartRef = ref<HTMLElement | null>(null)
let passChart: echarts.ECharts | null = null
let durChart: echarts.ECharts | null = null

const currentProjectName = computed(() => {
  const p = store.projects.find((item) => item.id === store.currentProjectId)
  return p ? p.name : '未选择'
})

const summary = reactive({
  project_count: 0,
  case_count: 0,
  ui_case_count: 0,
  perf_task_count: 0,
  suite_count: 0,
  report_count: 0,
  active_schedule_count: 0,
  recent_pass_rate: 0,
  trend: [] as any[],
  recent_reports: [] as any[],
})

function renderCharts() {
  const isDark = store.isDark
  const axisTextColor = isDark ? '#94a3b8' : '#64748b'
  const splitLineColor = isDark ? 'rgba(148,163,184,0.12)' : 'rgba(148,163,184,0.22)'

  const labels = summary.trend.map((t) => t.label)
  const rates = summary.trend.map((t) => t.pass_rate)
  const durations = summary.trend.map((t) => ({
    value: t.duration_ms,
    itemStyle: {
      color: t.status === 'passed' ? '#10b981' : '#ef4444',
      borderRadius: [6, 6, 0, 0],
    },
  }))

  if (passRateChartRef.value) {
    passChart = passChart || echarts.init(passRateChartRef.value)
    passChart.setOption({
      backgroundColor: 'transparent',
      tooltip: { trigger: 'axis' },
      grid: { left: 46, right: 20, top: 18, bottom: 28 },
      xAxis: {
        type: 'category',
        data: labels,
        axisLabel: { color: axisTextColor },
        axisLine: { lineStyle: { color: splitLineColor } },
      },
      yAxis: {
        type: 'value',
        min: 0,
        max: 100,
        axisLabel: { formatter: '{value}%', color: axisTextColor },
        splitLine: { lineStyle: { color: splitLineColor } },
      },
      series: [
        {
          name: '通过率',
          type: 'line',
          smooth: true,
          symbolSize: 7,
          data: rates,
          lineStyle: { width: 2.5, color: '#6366f1' },
          itemStyle: { color: '#6366f1' },
          areaStyle: {
            color: new echarts.graphic.LinearGradient(0, 0, 0, 1, [
              { offset: 0, color: 'rgba(99,102,241,0.32)' },
              { offset: 1, color: 'rgba(99,102,241,0.02)' },
            ]),
          },
        },
      ],
    })
  }

  if (durationChartRef.value) {
    durChart = durChart || echarts.init(durationChartRef.value)
    durChart.setOption({
      backgroundColor: 'transparent',
      tooltip: { trigger: 'axis' },
      grid: { left: 56, right: 20, top: 18, bottom: 28 },
      xAxis: {
        type: 'category',
        data: labels,
        axisLabel: { color: axisTextColor },
        axisLine: { lineStyle: { color: splitLineColor } },
      },
      yAxis: {
        type: 'value',
        axisLabel: { formatter: '{value}ms', color: axisTextColor },
        splitLine: { lineStyle: { color: splitLineColor } },
      },
      series: [{ name: '总耗时', type: 'bar', barMaxWidth: 26, data: durations }],
    })
  }
}

function handleResize() {
  passChart?.resize()
  durChart?.resize()
}

async function handleSeedDemo() {
  seeding.value = true
  try {
    const res = await api.seedDemoWorkspace()
    await store.fetchProjects()
    store.setCurrentProject(res.data.project_id)
    scopeMode.value = 'project'
    await loadSummary()
    ElMessage.success(`演示工程「${res.data.project_name}」已初始化并完成首次回归！`)
  } finally {
    seeding.value = false
  }
}

async function loadSummary() {
  loading.value = true
  try {
    const pid = scopeMode.value === 'project' ? store.currentProjectId : null
    const res = await api.dashboardSummary(pid)
    Object.assign(summary, res.data)
    await nextTick()
    renderCharts()
  } finally {
    loading.value = false
  }
}

watch(
  () => [store.currentProjectId, scopeMode.value],
  ([newPid]) => {
    if (!newPid && scopeMode.value === 'project') {
      scopeMode.value = 'all'
    }
    loadSummary()
  },
)

watch(
  () => store.isDark,
  () => {
    nextTick().then(renderCharts)
  },
)

onMounted(() => {
  loadSummary()
  window.addEventListener('resize', handleResize)
})

onBeforeUnmount(() => {
  window.removeEventListener('resize', handleResize)
  passChart?.dispose()
  durChart?.dispose()
})
</script>

<style scoped>
.kpi-grid {
  display: grid;
  grid-template-columns: repeat(5, minmax(0, 1fr));
  gap: 16px;
  margin-bottom: 18px;
}
@media (max-width: 1100px) {
  .kpi-grid {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
}
.stat-top {
  display: flex;
  align-items: center;
  justify-content: space-between;
}
.kpi-dot {
  width: 8px;
  height: 8px;
  border-radius: 50%;
}
.chart-head {
  display: flex;
  justify-content: space-between;
  align-items: center;
  font-weight: 600;
  font-size: 14px;
}
</style>
