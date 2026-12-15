<template>
  <div>
    <div class="page-header">
      <div>
        <h2 class="page-title">工作台概览</h2>
        <p class="page-subtitle">实时掌握平台测试资产规模、活跃定时巡检与近期回归质量趋势</p>
      </div>
      <el-button type="primary" @click="loadSummary" :loading="loading">刷新数据</el-button>
    </div>

    <el-row :gutter="16" style="margin-bottom: 18px">
      <el-col :span="4">
        <el-card shadow="never" class="stat-card">
          <div class="stat-label">项目总数</div>
          <div class="stat-value">{{ summary.project_count }}</div>
        </el-card>
      </el-col>
      <el-col :span="5">
        <el-card shadow="never" class="stat-card">
          <div class="stat-label">接口用例总数</div>
          <div class="stat-value">{{ summary.case_count }}</div>
        </el-card>
      </el-col>
      <el-col :span="5">
        <el-card shadow="never" class="stat-card">
          <div class="stat-label">测试套件数</div>
          <div class="stat-value">{{ summary.suite_count }}</div>
        </el-card>
      </el-col>
      <el-col :span="5">
        <el-card shadow="never" class="stat-card">
          <div class="stat-label">活跃定时任务</div>
          <div class="stat-value" style="color: #4f46e5">{{ summary.active_schedule_count }}</div>
        </el-card>
      </el-col>
      <el-col :span="5">
        <el-card shadow="never" class="stat-card">
          <div class="stat-label">近期执行通过率</div>
          <div class="stat-value" :style="{ color: summary.recent_pass_rate >= 90 ? '#16a34a' : '#d97706' }">
            {{ summary.recent_pass_rate }}%
          </div>
        </el-card>
      </el-col>
    </el-row>

    <el-row :gutter="16" style="margin-bottom: 18px">
      <el-col :span="12">
        <el-card shadow="never">
          <template #header><span style="font-weight: 600">近期回归通过率趋势 (%)</span></template>
          <div ref="passRateChartRef" style="height: 250px; width: 100%" />
        </el-card>
      </el-col>
      <el-col :span="12">
        <el-card shadow="never">
          <template #header><span style="font-weight: 600">近期执行耗时趋势 (ms)</span></template>
          <div ref="durationChartRef" style="height: 250px; width: 100%" />
        </el-card>
      </el-col>
    </el-row>

    <el-card shadow="never">
      <template #header>
        <div style="display: flex; justify-content: space-between; align-items: center">
          <span style="font-weight: 600">最近执行记录</span>
          <el-button link type="primary" @click="router.push('/reports')">查看全部报告</el-button>
        </div>
      </template>

      <el-table :data="summary.recent_reports" stripe>
        <el-table-column prop="id" label="报告 ID" width="90" />
        <el-table-column label="触发方式" width="130">
          <template #default="{ row }">
            <el-tag size="small" effect="plain">{{ row.trigger_type || 'manual' }}</el-tag>
          </template>
        </el-table-column>
        <el-table-column label="状态" width="100">
          <template #default="{ row }">
            <el-tag :type="row.status === 'passed' ? 'success' : 'danger'">
              {{ row.status === 'passed' ? '通过' : '失败' }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column label="通过 / 总数" width="120">
          <template #default="{ row }">{{ row.passed }} / {{ row.total }}</template>
        </el-table-column>
        <el-table-column label="耗时 (ms)" prop="duration_ms" width="120" />
        <el-table-column prop="created_at" label="执行时间" />
      </el-table>
    </el-card>
  </div>
</template>

<script setup lang="ts">
import { nextTick, onBeforeUnmount, onMounted, reactive, ref } from 'vue'
import { useRouter } from 'vue-router'
import * as echarts from 'echarts'
import { api } from '@/api/client'

const router = useRouter()
const loading = ref(false)
const passRateChartRef = ref<HTMLElement | null>(null)
const durationChartRef = ref<HTMLElement | null>(null)
let passChart: echarts.ECharts | null = null
let durChart: echarts.ECharts | null = null

const summary = reactive({
  project_count: 0,
  case_count: 0,
  suite_count: 0,
  report_count: 0,
  active_schedule_count: 0,
  recent_pass_rate: 0,
  trend: [] as any[],
  recent_reports: [] as any[],
})

function renderCharts() {
  const labels = summary.trend.map((t) => t.label)
  const rates = summary.trend.map((t) => t.pass_rate)
  const durations = summary.trend.map((t) => ({
    value: t.duration_ms,
    itemStyle: { color: t.status === 'passed' ? '#10b981' : '#ef4444' },
  }))

  if (passRateChartRef.value) {
    passChart = passChart || echarts.init(passRateChartRef.value)
    passChart.setOption({
      tooltip: { trigger: 'axis' },
      grid: { left: 42, right: 20, top: 20, bottom: 28 },
      xAxis: { type: 'category', data: labels },
      yAxis: { type: 'value', min: 0, max: 100, axisLabel: { formatter: '{value}%' } },
      series: [
        {
          name: '通过率',
          type: 'line',
          smooth: true,
          data: rates,
          itemStyle: { color: '#4f46e5' },
          areaStyle: {
            color: new echarts.graphic.LinearGradient(0, 0, 0, 1, [
              { offset: 0, color: 'rgba(79,70,229,0.28)' },
              { offset: 1, color: 'rgba(79,70,229,0.02)' },
            ]),
          },
        },
      ],
    })
  }

  if (durationChartRef.value) {
    durChart = durChart || echarts.init(durationChartRef.value)
    durChart.setOption({
      tooltip: { trigger: 'axis' },
      grid: { left: 52, right: 20, top: 20, bottom: 28 },
      xAxis: { type: 'category', data: labels },
      yAxis: { type: 'value', axisLabel: { formatter: '{value}ms' } },
      series: [{ name: '总耗时', type: 'bar', barMaxWidth: 28, data: durations }],
    })
  }
}

function handleResize() {
  passChart?.resize()
  durChart?.resize()
}

async function loadSummary() {
  loading.value = true
  try {
    const res = await api.dashboardSummary()
    Object.assign(summary, res.data)
    await nextTick()
    renderCharts()
  } finally {
    loading.value = false
  }
}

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
