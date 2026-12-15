<template>
  <div>
    <div class="page-header">
      <div>
        <h2 class="page-title">测试报告中心</h2>
        <p class="page-subtitle">查看历史执行汇总、单步请求响应快照、变量提取与断言结果</p>
      </div>
      <el-button type="primary" :disabled="!store.currentProjectId" @click="loadReports">刷新</el-button>
    </div>

    <el-empty v-if="!store.currentProjectId" description="请先选择项目" />

    <el-card v-else shadow="never">
      <el-table :data="reports" stripe>
        <el-table-column prop="id" label="报告 ID" width="90" />
        <el-table-column label="状态" width="100">
          <template #default="{ row }">
            <el-tag :type="row.status === 'passed' ? 'success' : 'danger'">
              {{ row.status === 'passed' ? '通过' : '失败' }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column label="通过率" width="110">
          <template #default="{ row }">{{ row.pass_rate }}%</template>
        </el-table-column>
        <el-table-column label="通过 / 失败 / 总数" width="160">
          <template #default="{ row }">{{ row.passed }} / {{ row.failed }} / {{ row.total }}</template>
        </el-table-column>
        <el-table-column prop="duration_ms" label="总耗时 (ms)" width="130" />
        <el-table-column label="执行时间">
          <template #default="{ row }">{{ formatTime(row.created_at) }}</template>
        </el-table-column>
        <el-table-column label="操作" width="120">
          <template #default="{ row }">
            <el-button link type="primary" @click="viewDetail(row.id)">查看明细</el-button>
          </template>
        </el-table-column>
      </el-table>
    </el-card>

    <el-drawer v-model="drawerVisible" title="测试报告明细" size="60%">
      <div v-if="currentReport">
        <el-descriptions :column="4" border style="margin-bottom: 16px">
          <el-descriptions-item label="状态">
            <el-tag :type="formatStatus(currentReport.status).type">
              {{ formatStatus(currentReport.status).label }}
            </el-tag>
          </el-descriptions-item>
          <el-descriptions-item label="通过率">{{ currentReport.pass_rate }}%</el-descriptions-item>
          <el-descriptions-item label="用例数">{{ currentReport.passed }} / {{ currentReport.total }}</el-descriptions-item>
          <el-descriptions-item label="耗时">{{ currentReport.duration_ms }} ms</el-descriptions-item>
        </el-descriptions>

        <el-collapse>
          <el-collapse-item v-for="step in currentReport.details" :key="step.id" :name="step.id">
            <template #title>
              <div style="display: flex; align-items: center; gap: 10px">
                <el-tag size="small" :type="step.status === 'passed' ? 'success' : 'danger'">
                  {{ step.status === 'passed' ? 'PASS' : 'FAIL' }}
                </el-tag>
                <strong>{{ step.case_name }}</strong>
                <span style="color: #64748b; font-size: 12px">
                  {{ step.request_method }} {{ step.request_url }} · HTTP {{ step.response_status }} · {{ step.duration_ms }}ms
                </span>
              </div>
            </template>

            <div style="display: flex; flex-direction: column; gap: 10px">
              <div v-if="step.error_message" style="color: #dc2626">错误信息：{{ step.error_message }}</div>
              <div>
                <strong>请求快照</strong>
                <pre class="code-block">{{ JSON.stringify(step.request_snapshot, null, 2) }}</pre>
              </div>
              <div>
                <strong>响应快照</strong>
                <pre class="code-block">{{ JSON.stringify(step.response_snapshot, null, 2) }}</pre>
              </div>
              <div v-if="Object.keys(step.extracted_vars || {}).length > 0">
                <strong>提取变量</strong>
                <pre class="code-block">{{ JSON.stringify(step.extracted_vars, null, 2) }}</pre>
              </div>
              <div>
                <strong>断言结果</strong>
                <el-table :data="step.assertion_results" size="small" border>
                  <el-table-column prop="type" label="类型" width="110" />
                  <el-table-column prop="expr" label="表达式" />
                  <el-table-column prop="expected" label="期望" />
                  <el-table-column prop="actual" label="实际" />
                  <el-table-column label="结论" width="80">
                    <template #default="{ row }">
                      <el-tag size="small" :type="row.passed ? 'success' : 'danger'">
                        {{ row.passed ? '通过' : '失败' }}
                      </el-tag>
                    </template>
                  </el-table-column>
                </el-table>
              </div>
            </div>
          </el-collapse-item>
        </el-collapse>
      </div>
    </el-drawer>
  </div>
</template>

<script setup lang="ts">
import { ref, watch } from 'vue'
import { api } from '@/api/client'
import { useAppStore } from '@/stores/app'
import { formatStatus, formatTime } from '@/utils/format'

const store = useAppStore()
const reports = ref<any[]>([])
const drawerVisible = ref(false)
const currentReport = ref<any>(null)

async function loadReports() {
  if (!store.currentProjectId) {
    reports.value = []
    return
  }
  const res = await api.listReports(store.currentProjectId)
  reports.value = res.data || []
}

watch(() => store.currentProjectId, loadReports, { immediate: true })

async function viewDetail(reportId: number) {
  const res = await api.getReport(reportId)
  currentReport.value = res.data
  drawerVisible.value = true
}
</script>
