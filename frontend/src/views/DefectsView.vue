<template>
  <div>
    <div class="page-header">
      <div>
        <h2 class="page-title">失败研判与缺陷管理中心 (Bug Triage)</h2>
        <p class="page-subtitle">
          留存不可篡改的失败现场证据包，支持「测试经理研判转 Bug」或「核心防线直通提单」，按模块自动路由对应开发并联动一键复测
        </p>
      </div>
      <div style="display: flex; gap: 8px">
        <ManualBug v-if="appStore.canWriteAsset" :key="appStore.currentProjectId||0" @created="(bug:any)=>{activeTab='bugs';v2.selectedModuleId='ALL';openBugDrawer(bug)}"/>
        <el-button plain size="small" @click="handleResetProto">重置 v2.0 演示样本</el-button>
      </div>
    </div>

    <el-row :gutter="16" class="module-split-row">
      <!-- Left Shared Module Tree -->
      <el-col :xs="24" :sm="24" :lg="6" class="bug-modules module-split-tree">
        <ModuleTreePanel mode="defects" />
      </el-col>

      <!-- Right Triage & Bug Tracking Workspace -->
      <el-col :xs="24" :sm="24" :lg="18">
        <el-card shadow="never" class="module-split-card">
          <el-tabs v-model="activeTab">
            <!-- Tab 1: Failure Triage Queue -->
            <el-tab-pane name="triage">
              <template #label>
                <span>失败待研判池</span>
                <el-badge
                  v-if="pendingTriageList.length > 0"
                  :value="pendingTriageList.length"
                  type="danger"
                  style="margin-left: 6px"
                />
              </template>

              <el-alert
                title="研判流程：自动化或数据驱动执行失败后自动冻结请求/响应现场证据。测试经理或测试工程师在此排除环境抖动误报，确认为真缺陷后一键按模块指派对应开发并触发通知连接器。"
                type="info"
                show-icon
                :closable="false"
                style="margin-bottom: 12px"
              />

              <el-table :data="pendingTriageList" stripe>
                <el-table-column prop="source" label="来源" width="92">
                  <template #default="{ row }">
                    <el-tag size="small" effect="plain">{{ row.source }}</el-tag>
                  </template>
                </el-table-column>
                <el-table-column label="失败所属模块 &amp; 对应开发" min-width="155">
                  <template #default="{ row }">
                    <div style="font-weight: 600; font-size: 13px">{{ v2.getModulePath(row.moduleId) }}</div>
                    <div style="font-size: 12px; color: #f59e0b">
                      责任开发：{{ v2.getModuleById(row.moduleId)?.devOwner }}
                    </div>
                  </template>
                </el-table-column>
                <el-table-column label="关联用例 / 失败断言摘要" min-width="190">
                  <template #default="{ row }">
                    <div>
                      <el-tag size="small" type="info" style="margin-right: 6px">{{ row.evidence.caseCode }}</el-tag>
                      <span style="font-size: 12.5px">{{ row.datasetLabel }}</span>
                    </div>
                    <div style="font-size: 12px; color: #ef4444; margin-top: 3px">{{ row.summary }}</div>
                  </template>
                </el-table-column>
                <el-table-column label="捕获时间" width="122">
                  <template #default="{ row }">
                    <span style="font-size: 12px">{{ row.evidence.capturedAt }}</span>
                  </template>
                </el-table-column>
                <el-table-column label="研判操作" fixed="right" width="196">
                  <template #default="{ row }">
                    <el-button link type="primary" @click="previewEvidence(row.evidence)">查看证据包</el-button>
                    <el-button
                      v-if="appStore.canWriteAsset"
                      link
                      type="danger"
                      @click="openPromoteBugModal(row)"
                    >
                      确认转Bug
                    </el-button>
                    <el-button
                      v-if="appStore.canWriteAsset"
                      link
                      type="info"
                      @click="ignoreTriage(row)"
                    >
                      误报忽略
                    </el-button>
                  </template>
                </el-table-column>
              </el-table>
            </el-tab-pane>

            <!-- Tab 2: Defect Lifecycle & Dev Routing -->
            <el-tab-pane name="bugs">
              <template #label>
                <span>缺陷跟踪台 (Bug 列表)</span>
                <el-badge
                  v-if="v2.openDefectCount > 0"
                  :value="v2.openDefectCount"
                  type="warning"
                  style="margin-left: 6px"
                />
              </template>

              <div style="display: flex; gap: 10px; margin-bottom: 12px; flex-wrap: wrap">
                <el-select v-model="filterBugStatus" clearable placeholder="全部缺陷状态" style="width: 160px">
                  <el-option label="待开发确认" value="pending_dev" />
                  <el-option label="已确认修复中" value="confirmed" />
                  <el-option label="已修复待复测" value="fixed_pending_retest" />
                  <el-option label="非Bug打回" value="rejected" />
                  <el-option label="已关闭" value="closed" />
                  <el-option label="复测失败重开" value="reopened" />
                </el-select>
                <el-select v-model="bugSortBy" style="width: 175px">
                  <el-option label="按模块编号 A→Z 排序" value="code_asc" />
                  <el-option label="🔥 按严重程度排序" value="severity_desc" />
                  <el-option label="🕒 按最近更新排序" value="time_desc" />
                </el-select>
                <el-input v-model="bugKw" placeholder="搜索缺陷编号 / 标题 / 责任开发..." clearable style="width: 240px" />
              </div>

              <el-table :data="filteredBugs" stripe @row-click="openBugDrawer" style="cursor: pointer">
                <el-table-column prop="bugCode" label="缺陷索书编号" width="152" sortable>
                  <template #default="{ row }">
                    <code style="white-space: nowrap; font-weight: 600">{{ row.bugCode }}</code>
                  </template>
                </el-table-column>
                <el-table-column label="严重度" width="82">
                  <template #default="{ row }">
                    <el-tag size="small" :type="severityTag(row.severity)" effect="dark">{{ row.severity }}</el-tag>
                  </template>
                </el-table-column>
                <el-table-column prop="title" label="缺陷标题（点击查看证据与流转）" min-width="220" />
                <el-table-column label="所属模块" min-width="145">
                  <template #default="{ row }">
                    <span style="font-size: 12px; color: var(--qa-muted)">{{ v2.getModulePath(row.moduleId) }}</span>
                  </template>
                </el-table-column>
                <el-table-column prop="assigneeDev" label="模块责任开发" width="145" />
                <el-table-column label="流转状态" width="130">
                  <template #default="{ row }">
                    <el-tag size="small" :type="bugStatusMeta(row.status).type">
                      {{ bugStatusMeta(row.status).label }}
                    </el-tag>
                  </template>
                </el-table-column>
                <el-table-column label="操作" fixed="right" width="150">
                  <template #default="{ row }">
                    <el-button link type="primary" @click.stop="openBugDrawer(row)">详情 &amp; 判定</el-button>
                    <el-button
                      v-if="appStore.canWriteAsset && row.apiId"
                      link
                      type="success"
                      :loading="retestingBugId === row.id"
                      @click.stop="handleAutomatedRetest(row)"
                    >
                      一键复测
                    </el-button>
                  </template>
                </el-table-column>
              </el-table>
            </el-tab-pane>
          </el-tabs>
        </el-card>
      </el-col>
    </el-row>

    <!-- Promote Triage Failure to Defect Modal -->
    <el-dialog v-model="promoteVisible" title="🐞 确认为缺陷并推送对应模块开发" width="600px">
      <el-form :model="promoteForm" label-position="top">
        <el-alert
          :title="`已按所属模块「${promoteModulePath}」自动匹配责任开发：${promoteForm.assigneeDev}`"
          type="warning"
          show-icon
          :closable="false"
          style="margin-bottom: 12px"
        />
        <el-row :gutter="12">
          <el-col :span="16">
            <el-form-item label="缺陷标题">
              <el-input v-model="promoteForm.title" />
            </el-form-item>
          </el-col>
          <el-col :span="8">
            <el-form-item label="严重程度">
              <el-select v-model="promoteForm.severity" style="width: 100%">
                <el-option v-for="s in ['致命', '严重', '一般', '提示']" :key="s" :label="s" :value="s" />
              </el-select>
            </el-form-item>
          </el-col>
        </el-row>
        <el-form-item label="指派开发负责人（自动带出模块绑定开发，支持临时改派）">
          <el-input v-model="promoteForm.assigneeDev" />
        </el-form-item>
        <el-checkbox v-model="promoteForm.syncNotify">
          立即通过预留开发侧连接器推送告警卡片（携带冻结请求/响应证据快照链接）
        </el-checkbox>
      </el-form>
      <template #footer>
        <el-button @click="promoteVisible = false">取消</el-button>
        <el-button type="danger" @click="confirmCreateBug">提交缺陷并通知开发</el-button>
      </template>
    </el-dialog>

    <!-- Frozen Evidence Preview Modal -->
    <el-dialog v-model="evidenceModalVisible" title="📸 不可篡改失败现场证据包" width="680px">
      <div v-if="activeEvidence" style="display: flex; flex-direction: column; gap: 10px">
        <el-descriptions :column="2" size="small" border>
          <el-descriptions-item label="捕获时间">{{ activeEvidence.capturedAt }}</el-descriptions-item>
          <el-descriptions-item label="运行环境">{{ activeEvidence.envName }}</el-descriptions-item>
          <el-descriptions-item label="所属模块">{{ activeEvidence.modulePath }}</el-descriptions-item>
          <el-descriptions-item label="关联用例">{{ activeEvidence.caseCode }}</el-descriptions-item>
          <el-descriptions-item label="请求地址" :span="2">
            <code>{{ activeEvidence.requestMethod }} {{ activeEvidence.requestUrl }}</code>
          </el-descriptions-item>
        </el-descriptions>
        <el-alert :title="activeEvidence.assertionDiff" type="error" show-icon :closable="false" />
        <div>
          <strong>请求入参快照（敏感 Header 已自动脱敏）</strong>
          <pre class="code-block">{{ JSON.stringify({ headers: activeEvidence.requestHeaders, body: activeEvidence.requestBody }, null, 2) }}</pre>
        </div>
        <div>
          <strong>实际响应快照 (HTTP {{ activeEvidence.responseStatus }})</strong>
          <pre class="code-block">{{ JSON.stringify(activeEvidence.responseBody, null, 2) }}</pre>
        </div>
        <div v-if="activeEvidence.sqlEvidence && activeEvidence.sqlEvidence.length">
          <strong>🗄️ 数据库落库与前后变化 (Pre/Post SQL Delta) 现场快照</strong>
          <pre class="code-block">{{ JSON.stringify(activeEvidence.sqlEvidence, null, 2) }}</pre>
        </div>
      </div>
    </el-dialog>

    <!-- Full Defect Detail, Dev Callback Simulation & One-Click Retest Drawer -->
    <el-drawer
      v-model="bugDrawerVisible"
      :title="activeBug ? `${activeBug.bugCode} · 缺陷流转与证据档案` : '缺陷详情'"
      size="60%"
    >
      <div v-if="activeBug" style="display: flex; flex-direction: column; gap: 14px">
        <details v-if="activeBug.evidence?.ui && appStore.currentProjectId" open>
          <summary>UI 现场 · {{activeBug.evidence.ui.name}} #{{activeBug.evidence.ui.revision}}</summary>
          <ActionResult :result="activeBug.evidence.ui" :pid="appStore.currentProjectId"/>
        </details>
        <RunEvidence v-if="activeBug.evidence?.runMeta?.run_id" :key="activeBug.id" :evidence="activeBug.evidence"/>
        <div class="bug-head-bar">
          <div style="display: flex; gap: 8px; align-items: center; flex-wrap: wrap">
            <el-tag :type="severityTag(activeBug.severity)" effect="dark">{{ activeBug.severity }}</el-tag>
            <el-tag :type="bugStatusMeta(activeBug.status).type">{{ bugStatusMeta(activeBug.status).label }}</el-tag>
            <el-tag type="info" effect="plain">{{ activeBug.triggerMode }}</el-tag>
            <el-tag v-if="activeBug.notifySynced" type="success" effect="plain">
              ✅ 已推送：{{ activeBug.notifyChannel }}
            </el-tag>
          </div>
          <el-button
            v-if="appStore.canWriteAsset && activeBug.apiId"
            type="success"
            size="small"
            :loading="retestingBugId === activeBug.id"
            v-show="!activeBug.evidence.manual" @click="handleAutomatedRetest(activeBug)"
          >
            🔄 一键自动化复测验证
          </el-button>
        </div>

        <el-descriptions :column="2" size="small" border>
          <el-descriptions-item label="缺陷标题" :span="2">
            <strong>{{ activeBug.title }}</strong>
          </el-descriptions-item>
          <el-descriptions-item label="所属模块">{{ v2.getModulePath(activeBug.moduleId) }}</el-descriptions-item>
          <el-descriptions-item label="模块责任开发">
            <strong>{{ activeBug.assigneeDev }}</strong> ({{ activeBug.assigneeContact }})
          </el-descriptions-item>
          <el-descriptions-item label="复现步骤" :span="2">
            <pre style="margin: 0; white-space: pre-wrap; font-family: inherit">{{ activeBug.reproduceSteps }}</pre>
          </el-descriptions-item>
        </el-descriptions>

        <el-card v-if="activeBug.impacts?.length" shadow="never">
          <strong>新增影响范围 · {{activeBug.impacts.length}} 处</strong>
          <p v-for="i in activeBug.impacts" :key="i.session+'-'+i.index"><router-link :to="{path:'/test-cases/'+i.cid,query:{session:i.session}}">{{i.cid}} · {{i.version}} · 第 {{i.index}} 步 {{i.row}} · {{i.session.slice(0,8)}}</router-link>　{{i.actor}}</p>
        </el-card>
        <!-- Dev-Side Triage / Status Action Panel -->
        <el-card shadow="never" body-style="padding: 12px">
          <div style="font-size: 13px; font-weight: 600; margin-bottom: 8px">
            开发侧判定 / 状态流转控制台（模拟开发回执或测试经理代录）
          </div>
          <el-input
            v-model="devReplyText"
            placeholder="填写判定原因或修复说明（例如：已在 Schema 层补充负数拦截，提请测试复测）"
            size="small"
            style="margin-bottom: 8px"
          />
          <div style="display: flex; gap: 8px; flex-wrap: wrap">
            <el-button size="small" type="primary" plain @click="applyDevAction('confirmed')">
              开发确认属实 (修复中)
            </el-button>
            <el-button size="small" type="warning" plain @click="applyDevAction('fixed_pending_retest')">
              开发标记已修复 (提请复测)
            </el-button>
            <el-button size="small" type="info" plain @click="applyDevAction('rejected')">
              判定非Bug (打回)
            </el-button>
            <el-button size="small" type="success" plain @click="applyDevAction('closed')">
              人工验证关闭
            </el-button>
          </div>
        </el-card>

        <el-tabs v-model="bugDetailTab">
          <el-tab-pane v-if="activeBug.evidence.manual" label="手工测试证据" name="evidence">
            <p>环境 {{activeBug.evidence.envName}} · 版本 {{activeBug.evidence.manual.version}} · {{activeBug.evidence.manual.priority}} · {{activeBug.evidence.manual.frequency}}</p>
            <p>预置条件 · {{activeBug.evidence.manual.setup}}</p>
            <el-button v-for="f in activeBug.evidence.manual.attachments" link type="primary" @click="downloadManual(f)">{{f.name}}</el-button>
            <p>预期 · {{activeBug.expectedBehavior}}</p><p>实际 · {{activeBug.actualBehavior}}</p>
            <router-link v-if="activeBug.evidence.v3CaseId" :to="{path:'/test-cases/'+activeBug.evidence.v3CaseId,query:{session:activeBug.evidence.manual.session}}">查看原始批次 · 步骤 {{activeBug.evidence.manual.index}} {{activeBug.evidence.manual.row}}</router-link>
          </el-tab-pane>
          <el-tab-pane v-else label="冻结现场证据快照 (HTTP + SQL落库)" name="evidence">
            <el-alert :title="activeBug.evidence.assertionDiff" type="error" show-icon :closable="false" style="margin-bottom: 8px" />
            <div v-if="activeBug.evidence.sqlEvidence && activeBug.evidence.sqlEvidence.length" style="margin-bottom: 10px">
              <div style="font-size: 12.5px; font-weight: 600; margin-bottom: 4px; color: #ef4444">
                🗄️ 数据库落库与前后数据变化异常证据 ({{ activeBug.evidence.sqlEvidence.length }} 条)
              </div>
              <pre class="code-block">{{ JSON.stringify(activeBug.evidence.sqlEvidence, null, 2) }}</pre>
            </div>
            <div style="font-size: 12.5px; font-weight: 600; margin-bottom: 4px">🌐 HTTP 请求与响应完整证据</div>
            <pre class="code-block">{{ JSON.stringify(activeBug.evidence, null, 2) }}</pre>
          </el-tab-pane>

          <el-tab-pane label="预留联通开发侧平台接口 Payload" name="connector">
            <div style="font-size: 12px; color: var(--qa-muted); margin-bottom: 6px">
              以下为平台向外部研发系统（Jira / 禅道 / GitHub Issues / 企微飞书机器人）推送的标准 Webhook JSON 契约：
            </div>
            <pre class="code-block">{{ JSON.stringify(outboundConnectorPayload, null, 2) }}</pre>
          </el-tab-pane>

          <el-tab-pane :label="`处理审计时间线 (${activeBug.timeline.length})`" name="timeline">
            <el-timeline style="margin-top: 8px">
              <el-timeline-item
                v-for="(item, idx) in activeBug.timeline"
                :key="idx"
                :timestamp="item.time"
                placement="top"
              >
                <strong>{{ item.actor }}</strong>：{{ item.action }}
              </el-timeline-item>
            </el-timeline>
          </el-tab-pane>
        </el-tabs>
      </div>
    </el-drawer>
  </div>
</template>

<script setup lang="ts">
import ActionResult from '@/components/v3/ActionResult.vue'
import {http} from '@/api/client'
async function downloadManual(f:any){
 const r=await http.get('/projects/'+appStore.currentProjectId+'/v34/files/'+f.id,{responseType:'blob'})
 const a=document.createElement('a');a.href=URL.createObjectURL(r as any);a.download=f.name;a.click();setTimeout(()=>URL.revokeObjectURL(a.href),5000)
}
import ManualBug from '@/components/v3/ManualBug.vue'
import { computed, onMounted, reactive, ref, watch } from 'vue'
import { useRoute } from 'vue-router'
import { ElMessage } from 'element-plus'
import ModuleTreePanel from '@/components/ModuleTreePanel.vue'
import { useAppStore } from '@/stores/app'
import {
  useV2WorkspaceStore,
  type DefectItem,
  type EvidenceSnapshot,
  type TriageFailureItem,
} from '@/stores/v2Workspace'

const route = useRoute()
const appStore = useAppStore()
const v2 = useV2WorkspaceStore()

const activeTab = ref('triage')
const filterBugStatus = ref('')
const bugSortBy = ref<'code_asc' | 'severity_desc' | 'time_desc'>('code_asc')
const bugKw = ref('')

const evidenceModalVisible = ref(false)
import RunEvidence from '@/components/v3/RunEvidence.vue'
const activeEvidence = ref<EvidenceSnapshot | null>(null)

const promoteVisible = ref(false)
const promoteTarget = ref<TriageFailureItem | null>(null)
const promoteForm = reactive({
  title: '',
  severity: '严重' as DefectItem['severity'],
  assigneeDev: '',
  syncNotify: true,
})

const bugDrawerVisible = ref(false)
const bugDetailTab = ref('evidence')
const activeBug = ref<DefectItem | null>(null)
const devReplyText = ref('')
const retestingBugId = ref<string | null>(null)

const allowedModuleIds = computed(() => new Set(v2.getDescendantModuleIds(v2.selectedModuleId)))

const pendingTriageList = computed(() =>
  v2.triageQueue.filter(
    (t: TriageFailureItem) => t.status === 'pending' && allowedModuleIds.value.has(t.moduleId),
  ),
)

const filteredBugs = computed(() => {
  const q = bugKw.value.trim().toLowerCase()
  const sevWeight: Record<string, number> = { 致命: 0, 严重: 1, 一般: 2, 提示: 3 }
  const list = v2.defects.filter((b: DefectItem) => {
    if (v2.selectedModuleId!=='ALL'&&!allowedModuleIds.value.has(b.moduleId)) return false
    if (filterBugStatus.value && b.status !== filterBugStatus.value) return false
    if (
      q &&
      !b.bugCode.toLowerCase().includes(q) &&
      !b.title.toLowerCase().includes(q) &&
      !b.assigneeDev.toLowerCase().includes(q)
    ) {
      return false
    }
    return true
  })
  return list.slice().sort((a: DefectItem, b: DefectItem) => {
    if (bugSortBy.value === 'severity_desc') {
      const diff = (sevWeight[a.severity] ?? 9) - (sevWeight[b.severity] ?? 9)
      if (diff !== 0) return diff
    } else if (bugSortBy.value === 'time_desc') {
      return (b.updatedAt || '').localeCompare(a.updatedAt || '')
    }
    return a.bugCode.localeCompare(b.bugCode)
  })
})

function checkFocusBugQuery() {
  const focusBugId = route.query.focusBugId as string | undefined
  if (focusBugId) {
    const found = v2.defects.find((b: DefectItem) => b.id === focusBugId)
    if (found) {
      activeTab.value = 'bugs'
      openBugDrawer(found)
    }
  }
}

onMounted(checkFocusBugQuery)
watch(() => route.query.focusBugId, checkFocusBugQuery)

const promoteModulePath = computed(() =>
  promoteTarget.value ? v2.getModulePath(promoteTarget.value.moduleId) : '',
)

const outboundConnectorPayload = computed(() => {
  if (!activeBug.value) return {}
  return {
    event: 'qa_defect_dispatched',
    bug_code: activeBug.value.bugCode,
    severity: activeBug.value.severity,
    module_path: v2.getModulePath(activeBug.value.moduleId),
    assignee_dev: activeBug.value.assigneeDev,
    assignee_contact: activeBug.value.assigneeContact,
    callback_api: '/api/v1/defects/dev-callback',
    title: activeBug.value.title,
    frozen_evidence: activeBug.value.evidence,
  }
})

function severityTag(s: string) {
  if (s === '致命') return 'danger'
  if (s === '严重') return 'warning'
  if (s === '一般') return 'primary'
  return 'info'
}

function bugStatusMeta(st: DefectItem['status']): { label: string; type: 'danger' | 'warning' | 'success' | 'info' | 'primary' } {
  const map: Record<DefectItem['status'], { label: string; type: 'danger' | 'warning' | 'success' | 'info' | 'primary' }> = {
    pending_dev: { label: '待开发确认', type: 'danger' },
    confirmed: { label: '开发修复中', type: 'warning' },
    rejected: { label: '非Bug打回', type: 'info' },
    fixed_pending_retest: { label: '已修复待复测', type: 'primary' },
    closed: { label: '复测通过已关闭', type: 'success' },
    reopened: { label: '复测失败重开', type: 'danger' },
  }
  return map[st] || { label: st, type: 'info' }
}

function previewEvidence(ev: EvidenceSnapshot) {
  activeEvidence.value = ev
  evidenceModalVisible.value = true
}

function openPromoteBugModal(row: TriageFailureItem) {
  promoteTarget.value = row
  const mod = v2.getModuleById(row.moduleId)
  promoteForm.title = `【${mod?.name || '接口异常'}】${row.summary}`
  promoteForm.severity = '严重'
  promoteForm.assigneeDev = mod?.devOwner || '待分配模块开发'
  promoteForm.syncNotify = true
  promoteVisible.value = true
}

function confirmCreateBug() {
  if (!promoteTarget.value) return
  const bug = v2.createDefectFromEvidence({
    moduleId: promoteTarget.value.moduleId,
    caseId: promoteTarget.value.caseId,
    apiId: promoteTarget.value.apiId,
    title: promoteForm.title.trim() || promoteTarget.value.summary,
    severity: promoteForm.severity,
    triggerMode: '经理研判提单',
    evidence: promoteTarget.value.evidence,
    triageId: promoteTarget.value.id,
    syncNotify: promoteForm.syncNotify,
  })
  bug.assigneeDev = promoteForm.assigneeDev
  v2.persist()
  promoteVisible.value = false
  activeTab.value = 'bugs'
  ElMessage.success(`已生成缺陷 ${bug.bugCode}，并自动通知模块开发 ${bug.assigneeDev}！`)
}

function ignoreTriage(row: TriageFailureItem) {
  row.status = 'ignored'
  v2.persist()
  ElMessage.info('已标记为环境/脚本误报并移出待研判池')
}

function openBugDrawer(row: DefectItem) {
  activeBug.value = row
  devReplyText.value = ''
  bugDetailTab.value = 'evidence'
  bugDrawerVisible.value = true
}

function applyDevAction(newStatus: DefectItem['status']) {
  if (!activeBug.value) return
  const actor = newStatus === 'closed' ? '测试经理' : activeBug.value.assigneeDev
  v2.updateDefectStatus(activeBug.value.id, newStatus, actor, devReplyText.value)
  devReplyText.value = ''
  ElMessage.success('缺陷状态已更新并记入审计时间线')
}

async function handleAutomatedRetest(bug: DefectItem) {
  if (!bug.apiId) return
  retestingBugId.value = bug.id
  try {
    const res = await v2.executeGroupedApi(bug.apiId, { source: '单条执行' })
    if (res && res.failed === 0) {
      v2.updateDefectStatus(bug.id, 'closed', '自动化复测引擎', `关联接口 ${res.passed}/${res.total} 组数据全部通过，自动关闭缺陷`)
      ElMessage.success(`🎉 自动化复测通过！缺陷 ${bug.bugCode} 已自动关闭！`)
    } else {
      v2.updateDefectStatus(bug.id, 'reopened', '自动化复测引擎', `复测仍存在断言失败：${res?.firstError || '未修复'}`)
      ElMessage.error(`复测仍未通过，缺陷 ${bug.bugCode} 已重新激活 (Reopened) 并通知 ${bug.assigneeDev}！`)
    }
  } finally {
    retestingBugId.value = null
  }
}

function handleResetProto() {
  v2.resetDemoData()
  ElMessage.success('已恢复 v2.0 初始演示数据（含待审 AI 草稿、失败待研判记录与待复测缺陷）')
}
</script>

<style scoped>
.page-header{flex-wrap:wrap;gap:12px}
@media(max-width:1199px){.bug-modules{max-height:258px;overflow:auto;margin-bottom:16px}}
.bug-head-bar {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
  padding: 10px 12px;
  border-radius: 10px;
  background: var(--qa-surface-subtle);
  border: 1px solid var(--qa-border);
}
</style>
