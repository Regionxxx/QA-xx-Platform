<template>
  <div>
    <div class="page-header">
      <div>
        <h2 class="page-title">工作台概览</h2>
        <p class="page-subtitle">实时掌握平台测试资产规模与近期自动化回归质量</p>
      </div>
      <el-button type="primary" @click="loadSummary" :loading="loading">刷新数据</el-button>
    </div>

    <el-row :gutter="16" style="margin-bottom: 20px">
      <el-col :span="6">
        <el-card shadow="never" class="stat-card">
          <div class="stat-label">项目总数</div>
          <div class="stat-value">{{ summary.project_count }}</div>
        </el-card>
      </el-col>
      <el-col :span="6">
        <el-card shadow="never" class="stat-card">
          <div class="stat-label">接口用例总数</div>
          <div class="stat-value">{{ summary.case_count }}</div>
        </el-card>
      </el-col>
      <el-col :span="6">
        <el-card shadow="never" class="stat-card">
          <div class="stat-label">测试套件数</div>
          <div class="stat-value">{{ summary.suite_count }}</div>
        </el-card>
      </el-col>
      <el-col :span="6">
        <el-card shadow="never" class="stat-card">
          <div class="stat-label">近期执行通过率</div>
          <div class="stat-value" :style="{ color: summary.recent_pass_rate >= 90 ? '#16a34a' : '#d97706' }">
            {{ summary.recent_pass_rate }}%
          </div>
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
        <el-table-column label="状态" width="110">
          <template #default="{ row }">
            <el-tag :type="row.status === 'passed' ? 'success' : 'danger'">
              {{ row.status === 'passed' ? '通过' : '失败' }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column label="通过 / 总数" width="130">
          <template #default="{ row }">{{ row.passed }} / {{ row.total }}</template>
        </el-table-column>
        <el-table-column label="耗时 (ms)" prop="duration_ms" width="120" />
        <el-table-column prop="created_at" label="执行时间" />
      </el-table>
    </el-card>
  </div>
</template>

<script setup lang="ts">
import { onMounted, reactive, ref } from 'vue'
import { useRouter } from 'vue-router'
import { api } from '@/api/client'

const router = useRouter()
const loading = ref(false)
const summary = reactive({
  project_count: 0,
  case_count: 0,
  suite_count: 0,
  report_count: 0,
  recent_pass_rate: 0,
  recent_reports: [] as any[],
})

async function loadSummary() {
  loading.value = true
  try {
    const res = await api.dashboardSummary()
    Object.assign(summary, res.data)
  } finally {
    loading.value = false
  }
}

onMounted(loadSummary)
</script>
