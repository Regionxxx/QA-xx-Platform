<template>
  <div>
    <div class="page-header">
      <div>
        <h2 class="page-title">定时巡检与告警通知</h2>
        <p class="page-subtitle">配置 Cron 定时自动回归、失败重跑策略以及钉钉 / 企业微信 / 飞书 / 自定义 Webhook 告警</p>
      </div>
      <div v-if="store.canManageOps" style="display: flex; gap: 8px">
        <el-dropdown @command="applyScheduleTemplate">
          <el-button :disabled="!store.currentProjectId" type="success" plain>
            插入巡检模板
          </el-button>
          <template #dropdown>
            <el-dropdown-menu>
              <el-dropdown-item command="morning_smoke">1. 每日 09:00 政企云管晨检核心冒烟</el-dropdown-item>
              <el-dropdown-item command="billing_5m">2. 每 5 分钟核心计费防资损高频巡检 (失败重跑2次)</el-dropdown-item>
              <el-dropdown-item command="nightly_full">3. 每日 02:00 夜间全量回归 + 钉钉告警范例</el-dropdown-item>
            </el-dropdown-menu>
          </template>
        </el-dropdown>
        <el-button type="primary" :disabled="!store.currentProjectId" @click="openDialog()">新建定时任务</el-button>
      </div>
    </div>

    <section class="v3-reserve-card" aria-label="V3 编排定时巡检预留说明">
      <div class="v3-reserve-head">
        <div class="v3-reserve-heading">
          <span class="v3-reserve-pill">P1 预留</span>
          <h3 class="v3-reserve-title">V3 编排定时巡检</h3>
          <span class="v3-reserve-sub">当前列表仍为 V2 模块级巡检，可继续使用</span>
        </div>
        <span class="v3-reserve-state">reserved · 仅契约</span>
      </div>
      <p class="v3-reserve-desc">
        当前页面的定时任务是 <b>V2 模块级巡检</b>（按测试套件触发，仍可正常使用）；V3 编排的定时触发、失败重跑、Webhook 通知与回写开关尚未接入。下方为预留契约要点，不代表已具备 V3 调度能力。
      </p>
      <ul class="v3-reserve-list">
        <li><b>选择 V3 用例与 scope</b>：绑定环境，支持单用例内部编排范围（all / main）</li>
        <li><b>Cron 调度</b>：APScheduler 按 Cron 触发，调用现有 run 引擎并写入 V3Run（trigger_type=schedule、task_id）</li>
        <li><b>失败重跑与通知</b>：失败重跑策略 + Webhook 事件 <code>run_started / run_finished / run_failed</code></li>
        <li><b>回写开关</b>：<code>write_back=false</code> 不改用例主状态、不计入日报；<code>true</code> 按现有口径回写</li>
      </ul>
      <div class="v3-reserve-foot">
        <span>真实调度、V3 任务表 <code>v3_schedule_tasks</code> 与通知发送仍属后续迭代；本轮不提供可点击的 V3 定时任务入口。</span>
        <router-link class="v3-reserve-link" to="/toolbox#adapters">查看 scheduler / webhook 适配器契约 →</router-link>
      </div>
    </section>

    <el-empty v-if="!store.currentProjectId" description="请先选择项目" />

    <el-card v-else shadow="never">
      <el-table :data="schedules" stripe>
        <el-table-column prop="name" label="任务名称" min-width="170" />
        <el-table-column label="Cron 表达式" width="140">
          <template #default="{ row }"><code>{{ row.cron_expr }}</code></template>
        </el-table-column>
        <el-table-column label="关联套件 / 环境" min-width="190">
          <template #default="{ row }">
            {{ suiteName(row.suite_id) }} / {{ envName(row.env_id) }}
          </template>
        </el-table-column>
        <el-table-column label="失败重跑" width="95">
          <template #default="{ row }">{{ row.retry_count }} 次</template>
        </el-table-column>
        <el-table-column label="告警通道" width="110">
          <template #default="{ row }">
            <el-tag size="small" :type="row.webhook_type === 'none' ? 'info' : 'warning'">
              {{ webhookLabel(row.webhook_type) }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column label="最近状态" width="105">
          <template #default="{ row }">
            <el-tag v-if="row.last_status" size="small" :type="row.last_status === 'passed' ? 'success' : 'danger'">
              {{ row.last_status }}
            </el-tag>
            <span v-else style="color: #94a3b8; font-size: 12px">未执行</span>
          </template>
        </el-table-column>
        <el-table-column label="启停" width="80">
          <template #default="{ row }">
            <el-switch :model-value="row.is_enabled" :disabled="!store.canManageOps" @change="handleToggle(row)" />
          </template>
        </el-table-column>
        <el-table-column v-if="store.canManageOps" label="操作" width="210">
          <template #default="{ row }">
            <el-button link type="success" :loading="triggeringId === row.id" @click="handleTrigger(row)">
              立即运行
            </el-button>
            <el-button link type="primary" @click="openDialog(row)">编辑</el-button>
            <el-button link type="danger" @click="handleDelete(row.id)">删除</el-button>
          </template>
        </el-table-column>
      </el-table>
    </el-card>

    <el-dialog v-model="dialogVisible" :title="editingId ? '编辑定时任务' : '新建定时任务'" width="620px">
      <el-form :model="form" label-position="top">
        <el-form-item label="任务名称">
          <el-input v-model="form.name" placeholder="例如：核心交易每5分钟巡检" />
        </el-form-item>

        <el-row :gutter="12">
          <el-col :span="12">
            <el-form-item label="执行套件">
              <el-select v-model="form.suite_id" style="width: 100%" placeholder="选择测试套件">
                <el-option v-for="s in suites" :key="s.id" :label="s.name" :value="s.id" />
              </el-select>
            </el-form-item>
          </el-col>
          <el-col :span="12">
            <el-form-item label="目标环境">
              <el-select v-model="form.env_id" style="width: 100%" placeholder="选择目标环境">
                <el-option v-for="e in environments" :key="e.id" :label="`${e.name} (${e.base_url})`" :value="e.id" />
              </el-select>
            </el-form-item>
          </el-col>
        </el-row>

        <el-row :gutter="12">
          <el-col :span="16">
            <el-form-item label="5位 Cron 表达式（分 时 日 月 周）">
              <el-input v-model="form.cron_expr" placeholder="*/5 * * * *" />
              <div style="display: flex; gap: 6px; margin-top: 6px; flex-wrap: wrap">
                <el-button size="small" plain @click="form.cron_expr = '*/1 * * * *'">每分钟</el-button>
                <el-button size="small" plain @click="form.cron_expr = '*/5 * * * *'">每5分钟</el-button>
                <el-button size="small" plain @click="form.cron_expr = '0 * * * *'">每小时</el-button>
                <el-button size="small" plain @click="form.cron_expr = '0 9 * * *'">每天 09:00</el-button>
              </div>
            </el-form-item>
          </el-col>
          <el-col :span="8">
            <el-form-item label="失败自动重跑次数">
              <el-input-number v-model="form.retry_count" :min="0" :max="3" style="width: 100%" />
            </el-form-item>
          </el-col>
        </el-row>

        <el-divider content-position="left">Webhook 告警配置</el-divider>

        <el-row :gutter="12">
          <el-col :span="12">
            <el-form-item label="通知渠道">
              <el-select v-model="form.webhook_type" style="width: 100%">
                <el-option label="不发送通知" value="none" />
                <el-option label="钉钉机器人 (Markdown)" value="dingtalk" />
                <el-option label="企业微信机器人 (Markdown)" value="wecom" />
                <el-option label="飞书机器人 (Text)" value="feishu" />
                <el-option label="自定义 Webhook (JSON)" value="custom" />
              </el-select>
            </el-form-item>
          </el-col>
          <el-col :span="12">
            <el-form-item label="触发时机">
              <el-select v-model="form.notify_on" :disabled="form.webhook_type === 'none'" style="width: 100%">
                <el-option label="仅失败时告警" value="on_failure" />
                <el-option label="每次执行都通知" value="always" />
              </el-select>
            </el-form-item>
          </el-col>
        </el-row>

        <el-form-item v-if="form.webhook_type !== 'none'" label="Webhook URL">
          <div style="display: flex; gap: 8px; width: 100%">
            <el-input v-model="form.webhook_url" placeholder="https://oapi.dingtalk.com/robot/send?access_token=..." />
            <el-button :loading="testingWebhook" @click="handleTestWebhook">测试连通性</el-button>
          </div>
        </el-form-item>

        <el-checkbox v-model="form.is_enabled">创建/保存后立即启用定时调度</el-checkbox>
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
import { useRouter } from 'vue-router'
import { ElMessage, ElMessageBox } from 'element-plus'
import { api } from '@/api/client'
import { useAppStore } from '@/stores/app'

const router = useRouter()
const store = useAppStore()
const schedules = ref<any[]>([])
const suites = ref<any[]>([])
const environments = ref<any[]>([])

const dialogVisible = ref(false)
const editingId = ref<number | null>(null)
const triggeringId = ref<number | null>(null)
const testingWebhook = ref(false)

const form = reactive({
  name: '',
  suite_id: null as number | null,
  env_id: null as number | null,
  cron_expr: '*/5 * * * *',
  is_enabled: true,
  retry_count: 1,
  webhook_type: 'none',
  webhook_url: '',
  notify_on: 'on_failure',
})

function suiteName(id: number) {
  return suites.value.find((s) => s.id === id)?.name || `套件 #${id}`
}

function envName(id: number) {
  return environments.value.find((e) => e.id === id)?.name || `环境 #${id}`
}

function webhookLabel(t: string) {
  const map: Record<string, string> = {
    none: '未配置',
    dingtalk: '钉钉',
    wecom: '企微',
    feishu: '飞书',
    custom: '自定义',
  }
  return map[t] || t
}

async function loadData() {
  if (!store.currentProjectId) {
    schedules.value = []
    return
  }
  const [scRes, suRes, enRes] = await Promise.all([
    api.listSchedules(store.currentProjectId),
    api.listSuites(store.currentProjectId),
    api.listEnvironments(store.currentProjectId),
  ])
  schedules.value = scRes.data || []
  suites.value = suRes.data || []
  environments.value = enRes.data || []
}

watch(() => store.currentProjectId, loadData, { immediate: true })

function applyScheduleTemplate(key: string) {
  openDialog()
  if (key === 'morning_smoke') {
    form.name = '[CRON-OPS-01] 每日 09:00 政企云管核心链路晨检'
    form.cron_expr = '0 9 * * *'
    form.retry_count = 1
    form.webhook_type = 'wecom'
    form.webhook_url = 'https://qyapi.weixin.qq.com/cgi-bin/webhook/send?key=demo-morning-smoke'
    form.notify_on = 'always'
  } else if (key === 'billing_5m') {
    form.name = '[CRON-BILL-01] 每 5 分钟订单与配额防资损高频巡检'
    form.cron_expr = '*/5 * * * *'
    form.retry_count = 2
    form.webhook_type = 'feishu'
    form.webhook_url = 'https://open.feishu.cn/open-apis/bot/v2/hook/demo-billing-guard'
    form.notify_on = 'on_failure'
  } else {
    form.name = '[CRON-FULL-01] 每日凌晨 02:00 全模块回归与钉钉失败告警'
    form.cron_expr = '0 2 * * *'
    form.retry_count = 1
    form.webhook_type = 'dingtalk'
    form.webhook_url = 'https://oapi.dingtalk.com/robot/send?access_token=demo-nightly-token'
    form.notify_on = 'on_failure'
  }
  ElMessage.info('已自动填入巡检模板参数，确认套件与环境后点击「保存」即可生效')
}

function openDialog(row?: any) {
  editingId.value = row ? row.id : null
  form.name = row ? row.name : ''
  form.suite_id = row ? row.suite_id : suites.value[0]?.id || null
  form.env_id = row ? row.env_id : environments.value[0]?.id || null
  form.cron_expr = row ? row.cron_expr : '*/5 * * * *'
  form.is_enabled = row ? row.is_enabled : true
  form.retry_count = row ? row.retry_count : 1
  form.webhook_type = row ? row.webhook_type : 'none'
  form.webhook_url = row ? row.webhook_url : ''
  form.notify_on = row ? row.notify_on : 'on_failure'
  dialogVisible.value = true
}

async function handleSave() {
  if (!form.name.trim() || !form.suite_id || !form.env_id) {
    ElMessage.warning('请填写任务名称并选择测试套件和目标环境')
    return
  }
  const payload = { ...form }
  if (editingId.value) {
    await api.updateSchedule(editingId.value, payload)
    ElMessage.success('定时任务已更新')
  } else if (store.currentProjectId) {
    await api.createSchedule(store.currentProjectId, payload)
    ElMessage.success('定时任务已创建')
  }
  dialogVisible.value = false
  await loadData()
}

async function handleToggle(row: any) {
  await api.toggleSchedule(row.id)
  ElMessage.success(row.is_enabled ? '已暂停调度' : '已启用调度')
  await loadData()
}

async function handleTrigger(row: any) {
  triggeringId.value = row.id
  try {
    const res = await api.triggerSchedule(row.id)
    ElMessage.success(`巡检执行完成，已生成报告 #${res.data.report_id}`)
    await loadData()
    router.push('/reports')
  } finally {
    triggeringId.value = null
  }
}

async function handleDelete(id: number) {
  await ElMessageBox.confirm('确定删除该定时任务吗？', '确认删除', { type: 'warning' })
  await api.deleteSchedule(id)
  ElMessage.success('已删除')
  await loadData()
}

async function handleTestWebhook() {
  if (!form.webhook_url.trim()) {
    ElMessage.warning('请先填写 Webhook URL')
    return
  }
  testingWebhook.value = true
  try {
    await api.testWebhook({ webhook_type: form.webhook_type, webhook_url: form.webhook_url.trim() })
    ElMessage.success('Webhook 测试消息发送成功！')
  } finally {
    testingWebhook.value = false
  }
}
</script>


<style scoped>
.v3-reserve-card {
  position: relative;
  margin-bottom: 14px;
  padding: 13px 16px 12px;
  border: 1px solid var(--qa-border);
  border-left: 3px solid #6366f1;
  border-radius: 12px;
  background: var(--qa-surface);
  background-image: linear-gradient(135deg, rgba(99, 102, 241, 0.07), rgba(99, 102, 241, 0) 58%);
  box-shadow: var(--qa-shadow-sm);
}
.v3-reserve-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px 12px;
  flex-wrap: wrap;
  margin-bottom: 6px;
}
.v3-reserve-heading { display: flex; align-items: center; gap: 8px; flex-wrap: wrap; }
.v3-reserve-pill {
  display: inline-flex;
  align-items: center;
  padding: 1px 8px;
  border-radius: 999px;
  font-size: 10.5px;
  font-weight: 800;
  letter-spacing: 0.02em;
  color: #b45309;
  background: rgba(245, 158, 11, 0.12);
  border: 1px solid rgba(245, 158, 11, 0.3);
  white-space: nowrap;
}
.v3-reserve-title { margin: 0; font-size: 14px; font-weight: 700; line-height: 1.5; color: var(--qa-text); }
.v3-reserve-sub { font-size: 11.5px; color: var(--qa-muted); }
.v3-reserve-state {
  padding: 2px 8px;
  border: 1px dashed var(--qa-border);
  border-radius: 999px;
  font-family: 'JetBrains Mono', Consolas, Monaco, monospace;
  font-size: 10.5px;
  font-weight: 600;
  color: var(--qa-muted);
  background: var(--qa-surface-subtle);
  white-space: nowrap;
}
.v3-reserve-desc { margin: 0 0 8px; font-size: 12.5px; line-height: 1.72; color: var(--qa-muted); }
.v3-reserve-desc b { color: var(--qa-text); font-weight: 700; }
.v3-reserve-list {
  margin: 0 0 9px;
  padding: 0;
  list-style: none;
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 5px 18px;
  font-size: 12px;
  line-height: 1.65;
  color: var(--qa-muted);
}
.v3-reserve-list li { position: relative; padding-left: 12px; }
.v3-reserve-list li::before {
  content: '';
  position: absolute;
  left: 0;
  top: 8px;
  width: 4px;
  height: 4px;
  border-radius: 50%;
  background: #818cf8;
}
.v3-reserve-list b { color: var(--qa-text); font-weight: 600; }
.v3-reserve-card code {
  font-family: 'JetBrains Mono', Consolas, Monaco, monospace;
  font-size: 10.5px;
  color: var(--qa-text);
  background: var(--qa-surface-subtle);
  border: 1px solid var(--qa-border);
  border-radius: 4px;
  padding: 0 4px;
}
.v3-reserve-foot {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 6px 14px;
  flex-wrap: wrap;
  padding-top: 8px;
  border-top: 1px dashed var(--qa-border);
  font-size: 11.5px;
  line-height: 1.65;
  color: var(--qa-muted);
}
.v3-reserve-foot > span { flex: 1 1 360px; min-width: 0; }
.v3-reserve-link {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  color: var(--el-color-primary);
  font-size: 12px;
  font-weight: 600;
  text-decoration: none;
  white-space: nowrap;
}
.v3-reserve-link:hover { text-decoration: underline; }
html.dark .v3-reserve-card {
  border-color: #273449;
  border-left-color: #818cf8;
  background-image: linear-gradient(135deg, rgba(99, 102, 241, 0.16), rgba(17, 24, 39, 0) 58%);
}
html.dark .v3-reserve-pill { color: #fcd34d; background: rgba(180, 83, 9, 0.2); border-color: rgba(251, 191, 36, 0.32); }
html.dark .v3-reserve-state { color: #94a3b8; border-color: #334155; background: rgba(30, 41, 59, 0.5); }
html.dark .v3-reserve-link { color: #a5b4fc; }
@media (max-width: 900px) {
  .v3-reserve-list { grid-template-columns: 1fr; }
}
@media (max-width: 560px) {
  .v3-reserve-card { padding: 11px 12px 10px; }
  .v3-reserve-link { white-space: normal; }
}
</style>
