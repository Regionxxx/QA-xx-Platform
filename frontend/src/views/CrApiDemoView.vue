<template>
  <div class="crapi-page">
    <section class="hero-card">
      <div>
        <div class="eyebrow">REAL TESTBED · V4.2</div>
        <h1>crAPI 真实靶场验收</h1>
        <p>从接口资产到执行证据，沿着同一条真实链路查看测试过程。这里显示的是 QA 平台保存的配置和实际运行结果。</p>
      </div>
      <div class="hero-actions">
        <el-tag :type="health.type" effect="dark">{{ health.label }}</el-tag>
        <el-button :loading="loading" @click="loadData">刷新验收数据</el-button>
        <el-button type="primary" @click="router.push('/orchestration')">打开编排画布</el-button>
      </div>
    </section>

    <section class="target-strip">
      <div class="target-item"><span>测试项目</span><strong>{{ projectName }}</strong></div>
      <div class="target-item"><span>执行环境</span><strong>{{ crapiEnv?.name || '未配置' }}</strong></div>
      <div class="target-item target-wide"><span>真实网关</span><code>{{ baseUrl || '未配置' }}</code></div>
      <div class="target-item"><span>最后 trace</span><code>{{ latestTrace || '尚未执行' }}</code></div>
    </section>

    <section class="flow-grid">
      <article v-for="(step, index) in steps" :key="step.key" class="flow-card" :class="`state-${step.state}`">
        <div class="flow-head">
          <div class="step-number">{{ index + 1 }}</div>
          <div>
            <div class="flow-kicker">{{ step.kicker }}</div>
            <h2>{{ step.title }}</h2>
          </div>
          <el-tag size="small" :type="tagType(step.state)">{{ stateLabel(step.state) }}</el-tag>
        </div>
        <p class="flow-desc">{{ step.description }}</p>
        <div class="metric-row">
          <div v-for="metric in step.metrics" :key="metric.label" class="metric">
            <strong>{{ metric.value }}</strong><span>{{ metric.label }}</span>
          </div>
        </div>
        <div class="flow-actions">
          <el-button v-if="step.key === 'case'" size="small" plain @click="router.push('/test-cases')">查看用例设计</el-button>
          <el-button v-if="step.key === 'orchestration'" size="small" type="primary" :loading="runningCase === happyCase?.id" :disabled="!happyCase" @click="runCase(happyCase?.id)">运行真实链路</el-button>
          <el-button v-if="step.key === 'logs'" size="small" plain :loading="runningCase === logCase?.id" :disabled="!logCase" @click="runCase(logCase?.id)">运行日志关联</el-button>
          <el-button v-if="step.key === 'schedule'" size="small" plain @click="router.push('/schedules')">查看定时巡检</el-button>
          <el-button v-if="step.key === 'perf'" size="small" plain @click="router.push('/perf')">查看性能任务</el-button>
          <el-button v-if="step.key === 'evidence'" size="small" plain @click="router.push('/reports')">打开测试报告</el-button>
        </div>
      </article>
    </section>

    <section class="evidence-grid">
      <el-card class="panel-card" shadow="never">
        <template #header><div class="panel-title"><span>真实运行记录</span><el-tag size="small" type="success">{{ runs.length }} 条</el-tag></div></template>
        <el-empty v-if="!runs.length" description="尚未找到真实 crAPI 运行记录" />
        <div v-for="run in runs" :key="run.id" class="run-row" :class="{ selected: selectedRun?.id === run.id }" @click="selectRun(run)">
          <div class="run-main"><strong>#{{ run.id }} · {{ run.case_title || run.case_id }}</strong><span>{{ formatTime(run.started_at) }}</span></div>
          <div class="run-meta"><el-tag size="small" :type="run.status === 'passed' ? 'success' : 'danger'">{{ run.status }}</el-tag><span>{{ run.total_rows || 0 }} 行</span><span>{{ run.pass_rate ?? 0 }}%</span><code>{{ run.run_meta?.trace_id || '无 trace' }}</code></div>
        </div>
      </el-card>

      <el-card class="panel-card" shadow="never">
        <template #header><div class="panel-title"><span>执行证据</span><span v-if="selectedRun" class="muted">运行 #{{ selectedRun.id }}</span></div></template>
        <el-empty v-if="!selectedRun" description="选择一条真实运行记录查看证据" />
        <template v-else>
          <div class="evidence-summary">
            <div><span>节点结果</span><strong>{{ passedNodes }}/{{ totalNodes }}</strong></div>
            <div><span>日志事件</span><strong>{{ logCount }}</strong></div>
            <div><span>快照哈希</span><code>{{ snapshotHash || '未生成' }}</code></div>
          </div>
          <div class="evidence-actions">
            <el-button size="small" type="primary" @click="downloadRun('json')">导出脱敏 JSON</el-button>
            <el-button size="small" @click="downloadRun('junit')">导出 JUnit XML</el-button>
            <el-button size="small" plain @click="router.push(`/test-cases/${selectedRun.case_id}`)">查看用例</el-button>
          </div>
          <div class="node-list">
            <div v-for="node in nodeResults" :key="node.node_id || node.id" class="node-row"><span class="node-dot" :class="node.status"></span><span>{{ node.alias || node.node_id || node.id }}</span><el-tag size="small" :type="node.status === 'passed' ? 'success' : 'danger'">{{ node.status }}</el-tag></div>
          </div>
        </template>
      </el-card>
    </section>

    <section class="truth-note">
      <strong>验收边界</strong>
      <span>HTTP、编排、容器日志与 Run Snapshot 已接入真实 crAPI。定时任务和性能任务显示真实配置与报告，尚未执行的项目会保留“已配置”状态。UI 自动化和移动端模拟器没有在此页面伪造通过结果。</span>
    </section>
  </div>
</template>

<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue'
import { ElMessage } from 'element-plus'
import { useRouter } from 'vue-router'
import { api } from '@/api/client'
import { useAppStore } from '@/stores/app'

const router = useRouter()
const store = useAppStore()
const loading = ref(false)
const runningCase = ref<string | null>(null)
const payload = ref<any>(null)
const environments = ref<any[]>([])
const schedules = ref<any[]>([])
const perfTasks = ref<any[]>([])
const perfReports = ref<any[]>([])
const runs = ref<any[]>([])
const selectedRun = ref<any>(null)
const selectedDetail = ref<any>(null)

const projectName = computed(() => store.projects.find((p) => p.id === store.currentProjectId)?.name || `项目 #${store.currentProjectId || '-'}`)
const cases = computed<any[]>(() => payload.value?.cases || [])
const interfaces = computed<any[]>(() => payload.value?.interfaces || [])
const happyCase = computed(() => cases.value.find((c) => c.id === 'case-crapi-happy-path') || cases.value.find((c) => /crapi.*happy|注册.*商品/i.test(`${c.id} ${c.title}`)))
const logCase = computed(() => cases.value.find((c) => c.id === 'case-crapi-log-correlation') || cases.value.find((c) => /log.*correlation|日志关联/i.test(`${c.id} ${c.title}`)))
const crapiEnv = computed(() => environments.value.find((e) => e.name === 'CRAPI_LOCAL') || environments.value.find((e) => /crapi/i.test(e.name || '')))
const baseUrl = computed(() => crapiEnv.value?.base_url || crapiEnv.value?.baseUrl || '')
const latestTrace = computed(() => selectedRun.value?.run_meta?.trace_id || runs.value[0]?.run_meta?.trace_id || '')
const health = computed(() => ({ label: crapiEnv.value ? '靶场环境已配置' : '未发现 CRAPI_LOCAL', type: crapiEnv.value ? 'success' : 'warning' as any }))
const selectedRunSource = computed(() => selectedDetail.value?.run || selectedRun.value || {})
const nodeResults = computed<any[]>(() => {
  const source = selectedRunSource.value
  const results = source.results || source.row_results || []
  if (Array.isArray(results) && results.length && Array.isArray(results[0]?.node_results)) return results[0].node_results
  return Array.isArray(results) ? results : []
})
const totalNodes = computed(() => nodeResults.value.length || selectedRunSource.value.run_meta?.node_count || 0)
const passedNodes = computed(() => nodeResults.value.filter((n) => n.status === 'passed' || n.passed === true).length)
const logCount = computed(() => selectedRunSource.value.execution_logs?.length || selectedRunSource.value.logs?.length || selectedRunSource.value.run_meta?.log_count || 0)
const snapshotHash = computed(() => selectedRunSource.value.run_meta?.snapshot_sha256 || selectedRunSource.value.snapshot_sha256 || '')

const steps = computed(() => [
  { key: 'asset', kicker: '01 · CONTRACT', title: 'OpenAPI 资产', state: interfaces.value.length ? 'done' : 'pending', description: 'crAPI 官方 OpenAPI 已导入接口库，接口可被单独调试或拖入编排。', metrics: [{ value: interfaces.value.length || 0, label: '接口资产' }, { value: crapiEnv.value ? '1' : '0', label: '真实环境' }] },
  { key: 'case', kicker: '02 · CASE DESIGN', title: '用例设计', state: happyCase.value && logCase.value ? 'done' : 'pending', description: '真实注册、登录、Token 传递、商品查询，以及成对日志采集用例已保存到 V3 用例库。', metrics: [{ value: cases.value.length || 0, label: 'V3 用例' }, { value: `${happyCase.value ? 1 : 0}/${logCase.value ? 1 : 0}`, label: 'crAPI 用例' }] },
  { key: 'orchestration', kicker: '03 · ORCHESTRATION', title: '自动化编排', state: runs.value.some((r) => r.status === 'passed') ? 'done' : happyCase.value ? 'ready' : 'pending', description: '编排运行会保存节点结果、提取变量、断言、trace 和不可变运行快照。', metrics: [{ value: `${latestRunPassed.value ? '通过' : '待运行'}`, label: '最近结论' }, { value: latestTrace.value ? '已生成' : '待生成', label: 'Trace ID' }] },
  { key: 'logs', kicker: '04 · TRACE & LOG', title: '日志关联', state: logCase.value ? 'done' : 'pending', description: '开始与结束采集节点成对存在，容器日志按 trace 回查，结束时判定采集结果并清理会话。', metrics: [{ value: selectedRun.value ? logCount.value : '—', label: '日志事件' }, { value: latestTrace.value ? '命中' : '待运行', label: 'Trace 回查' }] },
  { key: 'schedule', kicker: '05 · SCHEDULE', title: '定时回归', state: schedules.value.length ? 'configured' : 'pending', description: '真实项目中的套件、环境、Cron 和告警配置会在这里显式展示，不把预留调度当成执行结果。', metrics: [{ value: schedules.value.length, label: '任务配置' }, { value: schedules.value.filter((s) => s.is_enabled).length, label: '已启用' }] },
  { key: 'perf', kicker: '06 · PERFORMANCE', title: '性能场景', state: perfTasks.value.length ? 'configured' : 'pending', description: '性能任务指向本地网关，可单独运行并生成 RPS、平均耗时、P95/P99 报告。', metrics: [{ value: perfTasks.value.length, label: '压测任务' }, { value: perfReports.value.length, label: '性能报告' }] },
  { key: 'evidence', kicker: '07 · EVIDENCE', title: '报告与证据', state: selectedRun.value ? 'done' : 'ready', description: '历史运行只读保存，支持脱敏 JSON 和 JUnit XML 导出，可追溯到同一条 trace。', metrics: [{ value: selectedRun.value ? '可导出' : '待选择', label: 'Run Snapshot' }, { value: snapshotHash.value ? 'SHA-256' : '—', label: '完整性' }] },
])
const latestRunPassed = computed(() => runs.value[0]?.status === 'passed')

function stateLabel(state: string) { return ({ done: '已验收', configured: '已配置', ready: '可执行', pending: '待配置' } as Record<string, string>)[state] || state }
function tagType(state: string) { return state === 'done' ? 'success' : state === 'configured' ? 'info' : state === 'ready' ? 'warning' : 'info' }
function formatTime(value: string) { return value ? new Date(value).toLocaleString('zh-CN', { hour12: false }) : '—' }

async function loadRuns() {
  const targets = [happyCase.value, logCase.value].filter(Boolean)
  const result: any[] = []
  for (const item of targets) {
    const res = await api.listV3CaseRuns(store.currentProjectId!, item.id, 5)
    result.push(...(res.data?.runs || []).map((r: any) => ({ ...r, case_id: item.id, case_title: item.title })))
  }
  runs.value = result.sort((a, b) => String(b.started_at || '').localeCompare(String(a.started_at || ''))).slice(0, 8)
  if (!selectedRun.value && runs.value.length) await selectRun(runs.value[0])
}

async function loadData() {
  if (!store.currentProjectId) return
  loading.value = true
  try {
    const [workspace, env, schedule, perf, report] = await Promise.all([
      api.getV3Workspace(store.currentProjectId),
      api.listEnvironments(store.currentProjectId),
      api.listSchedules(store.currentProjectId),
      api.listPerfTasks(store.currentProjectId),
      api.listPerfReports(store.currentProjectId),
    ])
    payload.value = workspace.data?.payload || {}
    environments.value = env.data || []
    schedules.value = schedule.data || []
    perfTasks.value = perf.data || []
    perfReports.value = report.data || []
    await loadRuns()
  } catch (error: any) {
    ElMessage.error(error?.message || '真实靶场验收数据加载失败')
  } finally { loading.value = false }
}

async function selectRun(run: any) {
  selectedRun.value = run
  if (!store.currentProjectId || !run?.id) return
  const res = await api.getV3Run(store.currentProjectId, run.id)
  selectedDetail.value = res.data
}

async function runCase(caseId?: string) {
  if (!caseId || !store.currentProjectId || !crapiEnv.value) {
    ElMessage.warning('请先配置 CRAPI_LOCAL 环境')
    return
  }
  runningCase.value = caseId
  try {
    const res = await api.runV3Case(store.currentProjectId, caseId, { env_id: crapiEnv.value.id, mode: 'single', capture_logs: true, write_back: false, first_row_trial: false })
    ElMessage.success(`真实运行完成，Run #${res.data?.run?.id || '-'} 已写入证据`) 
    await loadData()
  } finally { runningCase.value = null }
}

async function downloadRun(format: 'json' | 'junit') {
  if (!store.currentProjectId || !selectedRun.value?.id) return
  const blob = await api.exportV3Run(store.currentProjectId, selectedRun.value.id, format)
  const url = URL.createObjectURL(blob as unknown as Blob)
  const a = document.createElement('a')
  a.href = url
  a.download = `qa-crapi-run-${selectedRun.value.id}.${format === 'json' ? 'json' : 'xml'}`
  a.click()
  URL.revokeObjectURL(url)
}

watch(() => store.currentProjectId, loadData, { immediate: true })
onMounted(loadData)
</script>

<style scoped>
.crapi-page { max-width: 1500px; margin: 0 auto; padding: 26px 30px 54px; color: #172554; }
.hero-card { display: flex; justify-content: space-between; gap: 24px; padding: 30px 34px; border: 1px solid #dbe4f4; border-radius: 20px; background: linear-gradient(135deg, #ffffff 0%, #eef4ff 58%, #eefcf9 100%); box-shadow: 0 14px 34px rgba(37, 66, 125, .08); }
.eyebrow, .flow-kicker { color: #4f46e5; font-size: 11px; font-weight: 800; letter-spacing: .12em; }
h1 { margin: 8px 0 8px; font-size: 30px; color: #0f172a; } .hero-card p { margin: 0; color: #64748b; max-width: 760px; line-height: 1.7; }
.hero-actions { display: flex; align-items: flex-start; gap: 10px; flex-wrap: wrap; justify-content: flex-end; }
.target-strip { display: grid; grid-template-columns: 1fr 1fr 1.4fr 1.2fr; gap: 1px; margin: 18px 0; overflow: hidden; border: 1px solid #dbe4f4; border-radius: 14px; background: #dbe4f4; }
.target-item { min-height: 74px; padding: 15px 18px; background: #fff; } .target-item span { display: block; color: #94a3b8; font-size: 12px; margin-bottom: 7px; } .target-item strong { color: #1e293b; } code { font-family: ui-monospace, SFMono-Regular, Menlo, monospace; font-size: 12px; color: #334155; word-break: break-all; }
.flow-grid { display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: 14px; } .flow-card { min-height: 238px; padding: 18px; border: 1px solid #dbe4f4; border-top: 3px solid #cbd5e1; border-radius: 16px; background: #fff; box-shadow: 0 8px 20px rgba(37, 66, 125, .05); } .flow-card.state-done { border-top-color: #10b981; } .flow-card.state-configured { border-top-color: #3b82f6; } .flow-card.state-ready { border-top-color: #f59e0b; }
.flow-head { display: flex; align-items: flex-start; gap: 10px; } .step-number { width: 28px; height: 28px; display: grid; place-items: center; border-radius: 9px; color: #fff; background: #4f46e5; font-weight: 800; } .flow-head h2 { margin: 3px 0 0; font-size: 17px; color: #0f172a; } .flow-head .el-tag { margin-left: auto; }
.flow-desc { min-height: 57px; margin: 15px 0 12px; color: #64748b; font-size: 13px; line-height: 1.65; } .metric-row { display: flex; gap: 18px; border-top: 1px solid #edf2f7; padding-top: 12px; } .metric strong, .metric span { display: block; } .metric strong { color: #111827; font-size: 18px; } .metric span { color: #94a3b8; font-size: 11px; margin-top: 2px; } .flow-actions { display: flex; justify-content: flex-end; margin-top: 14px; }
.evidence-grid { display: grid; grid-template-columns: 1fr 1fr; gap: 16px; margin-top: 16px; } .panel-card { border-radius: 16px; border-color: #dbe4f4; } .panel-title { display: flex; align-items: center; justify-content: space-between; font-weight: 700; color: #0f172a; } .muted { color: #94a3b8; font-size: 12px; font-weight: 400; }
.run-row { padding: 12px 10px; border-bottom: 1px solid #eef2f7; cursor: pointer; border-radius: 8px; } .run-row:hover, .run-row.selected { background: #eef2ff; } .run-main, .run-meta { display: flex; align-items: center; gap: 10px; } .run-main { justify-content: space-between; } .run-main strong { color: #1e293b; font-size: 13px; } .run-main span, .run-meta { color: #94a3b8; font-size: 11px; } .run-meta { margin-top: 8px; } .run-meta code { margin-left: auto; color: #4f46e5; }
.evidence-summary { display: grid; grid-template-columns: repeat(3, 1fr); gap: 10px; } .evidence-summary div { padding: 12px; border-radius: 10px; background: #f8fafc; } .evidence-summary span, .evidence-summary strong { display: block; } .evidence-summary span { color: #94a3b8; font-size: 11px; } .evidence-summary strong { margin-top: 5px; color: #0f172a; } .evidence-actions { display: flex; gap: 8px; margin: 15px 0; flex-wrap: wrap; } .node-row { display: flex; align-items: center; gap: 9px; padding: 8px 0; border-bottom: 1px solid #eef2f7; font-size: 13px; } .node-row .el-tag { margin-left: auto; } .node-dot { width: 7px; height: 7px; border-radius: 50%; background: #94a3b8; } .node-dot.passed { background: #10b981; } .node-dot.failed { background: #ef4444; }
.truth-note { display: flex; gap: 12px; align-items: flex-start; margin-top: 16px; padding: 14px 17px; border: 1px solid #fde68a; border-radius: 12px; background: #fffbeb; color: #854d0e; font-size: 13px; line-height: 1.65; } .truth-note strong { white-space: nowrap; }
@media (max-width: 1200px) { .flow-grid { grid-template-columns: repeat(3, minmax(0, 1fr)); } .target-strip { grid-template-columns: repeat(2, 1fr); } }
@media (max-width: 800px) { .crapi-page { padding: 18px 14px 40px; } .hero-card, .evidence-grid { grid-template-columns: 1fr; display: grid; } .hero-actions { justify-content: flex-start; } .flow-grid { grid-template-columns: 1fr; } .target-strip { grid-template-columns: 1fr; } }
</style>
