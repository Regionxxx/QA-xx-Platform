<template>
  <el-dialog
    :model-value="modelValue"
    :title="dialogTitle"
    width="min(920px, 95vw)"
    top="4vh"
    append-to-body
    :close-on-click-modal="false"
    :close-on-press-escape="!submitting"
    :show-close="!submitting"
    class="v3-failure-report-dialog"
    @update:model-value="onDialogVisibility"
  >
    <!-- 成功状态 -->
    <div v-if="createdBug" class="fr-success">
      <div class="fr-success-icon">
        <el-icon :size="30"><CircleCheck /></el-icon>
      </div>
      <h3 class="fr-success-title">缺陷已创建并通知开发</h3>
      <p class="fr-success-desc">已写入 V2 失败研判与缺陷管理中心，并保留 V3 执行日志、现场证据快照与运行上下文；其他旧缺陷与待研判记录不会被覆盖。</p>
      <div class="fr-success-card">
        <div class="fr-success-code v3-mono">{{ createdBug.bugCode }}</div>
        <div class="fr-success-name">{{ createdBug.title }}</div>
        <div class="fr-success-meta">
          <span>严重级：{{ createdBug.severity }}</span>
          <span>分类：{{ createdCategoryLabel }}</span>
          <span>模块：{{ v2.getModulePath(createdBug.moduleId) }}</span>
          <span>责任开发：{{ createdBug.assigneeDev }}</span>
          <span>通知：{{ createdBug.notifyChannel }}</span>
        </div>
      </div>
      <div class="fr-success-actions">
        <el-button type="primary" @click="goToDefect"><el-icon><View /></el-icon>查看缺陷</el-button>
        <el-button @click="closeDialog">继续查看工作台</el-button>
      </div>
    </div>

    <!-- 上报表单 -->
    <div v-else class="fr-body">
      <div class="fr-top">
        <div class="fr-top-main">
          <div class="fr-top-title">{{ failure?.title || 'V3 运行失败转缺陷上报' }}</div>
          <div class="fr-top-sub">分类为规则辅助研判，可在下方人工改判；提交后写入 V2 缺陷中心并通知映射模块开发，不会自动创建其他缺陷。</div>
        </div>
        <span class="fr-cat-chip" :class="'fr-cat-' + normalizedCategory">{{ categoryMeta.label }}</span>
      </div>
      <div v-if="failureReason" class="fr-reason">
        <el-icon><Warning /></el-icon>
        <span><b>失败依据：</b>{{ failureReason }}</span>
      </div>

      <div class="fr-grid">
        <div class="fr-field fr-span-2">
          <label class="fr-label" for="fr-title">缺陷标题 <span class="fr-required">*</span></label>
          <el-input
            id="fr-title"
            v-model="form.title"
            maxlength="120"
            show-word-limit
            placeholder="简明描述失败现象（必填）"
            :disabled="submitting"
            @input="formErrors.title = ''"
          />
          <div v-if="formErrors.title" class="fr-error">{{ formErrors.title }}</div>
        </div>
        <div class="fr-field">
          <label class="fr-label">严重级 <span class="fr-required">*</span></label>
          <el-select v-model="form.severity" :disabled="submitting" style="width: 100%" @change="formErrors.severity = ''">
            <el-option v-for="s in severityOptions" :key="s" :label="s" :value="s" />
          </el-select>
          <div v-if="formErrors.severity" class="fr-error">{{ formErrors.severity }}</div>
        </div>
        <div class="fr-field">
          <label class="fr-label">失败分类 <span class="fr-required">*</span></label>
          <el-select v-model="form.category" :disabled="submitting" style="width: 100%" @change="onCategoryChange">
            <el-option v-for="c in categoryOptions" :key="c.key" :label="c.label" :value="c.key" />
          </el-select>
          <div v-if="formErrors.category" class="fr-error">{{ formErrors.category }}</div>
        </div>
        <div class="fr-field fr-span-2">
          <label class="fr-label">缺陷模块（V3 根模块自动映射至 V2 缺陷模块，只读）</label>
          <div class="fr-module-box">
            <span class="fr-module-name">{{ moduleTarget.name }}</span>
            <span class="fr-module-code v3-mono">{{ moduleTarget.code }} / {{ moduleTarget.bugCodePrefix }}XXXX</span>
            <span class="fr-module-owner">责任开发：{{ moduleTarget.devOwner }}</span>
            <span class="fr-module-note">{{ moduleExists ? '复用已有 V2 模块' : '首次上报自动创建并复用 V2 模块' }} · {{ moduleTarget.modulePath }}</span>
          </div>
          <div class="fr-hint">缺陷编号前缀来自映射模块（非 GEN），不会覆盖旧缺陷或待研判队列；模块不存在时提交会自动创建。</div>
        </div>
        <div class="fr-field fr-span-2">
          <label class="fr-label" for="fr-desc">描述 / 复现步骤 <span class="fr-required">*</span></label>
          <el-input
            id="fr-desc"
            v-model="form.description"
            type="textarea"
            :rows="9"
            resize="vertical"
            class="fr-desc"
            placeholder="描述失败现象与复现步骤"
            :disabled="submitting"
            @input="formErrors.description = ''"
          />
          <div v-if="formErrors.description" class="fr-error">{{ formErrors.description }}</div>
          <div class="fr-hint">已预填 traceId、操作人、环境、失败节点、请求、断言与日志摘要，可按实际情况修改。</div>
        </div>
        <div class="fr-field fr-span-2">
          <label class="fr-label">备注</label>
          <el-input
            v-model="form.remark"
            type="textarea"
            :rows="2"
            maxlength="500"
            show-word-limit
            :disabled="submitting"
            placeholder="可选：补充影响范围、复现概率、已知规避方式等"
          />
        </div>
      </div>

      <div class="fr-section-title">证据摘要</div>
      <div class="fr-evidence-grid">
        <div class="fr-evidence-item">
          <span class="fr-evidence-label">请求</span>
          <span class="fr-evidence-val v3-mono" :title="requestSummary">{{ requestSummary }}</span>
        </div>
        <div class="fr-evidence-item">
          <span class="fr-evidence-label">响应</span>
          <span class="fr-evidence-val">
            <span class="fr-http" :class="{ bad: httpStatusBad }">HTTP {{ responseStatusText }}</span>
            <span v-if="responseBodySummary" class="fr-evidence-sub">{{ responseBodySummary }}</span>
          </span>
        </div>
        <div class="fr-evidence-item">
          <span class="fr-evidence-label">断言</span>
          <span class="fr-evidence-val">{{ assertionSummaryText }}</span>
        </div>
        <div class="fr-evidence-item">
          <span class="fr-evidence-label">SQL</span>
          <span class="fr-evidence-val">{{ sqlSummaryText }}</span>
        </div>
        <div class="fr-evidence-item">
          <span class="fr-evidence-label">日志</span>
          <span class="fr-evidence-val">{{ logSummaryText }}</span>
        </div>
        <div class="fr-evidence-item">
          <span class="fr-evidence-label">Trace</span>
          <span class="fr-evidence-val v3-mono">{{ core.traceId || '—' }}</span>
        </div>
      </div>

      <div class="fr-snapshot">
        <div class="fr-snapshot-head">
          <span class="fr-section-title">运行现场证据快照</span>
          <span class="fr-hint">自动生成 SVG · 已脱敏 · 将随 evidence.screenshots 保存</span>
        </div>
        <div class="fr-snapshot-frame">
          <el-image
            :src="snapshotDataUrl"
            fit="contain"
            :preview-src-list="[snapshotDataUrl]"
            preview-teleported
            class="fr-snapshot-img"
            alt="运行现场证据快照"
          >
            <template #error>
              <div class="fr-snapshot-fallback">快照生成失败，请查看上方证据摘要与下方描述。</div>
            </template>
          </el-image>
        </div>
        <div class="fr-hint">点击快照可放大预览；快照仅包含脱敏后的请求/响应/断言/日志摘要，不含明文 Token、密码或 Cookie，长文本已截断。</div>
      </div>
    </div>

    <template v-if="!createdBug" #footer>
      <div class="fr-footer">
        <span class="fr-footer-hint">{{ submitting ? '正在写入缺陷并通知映射模块开发…' : '提交后将写入 V2 缺陷中心并通知映射模块开发' }}</span>
        <span class="fr-footer-actions">
          <el-button :disabled="submitting" @click="closeDialog">取消</el-button>
          <el-button type="primary" :loading="submitting" :disabled="submitting" @click="submitReport">
            <el-icon v-if="!submitting"><Promotion /></el-icon>
            {{ submitting ? '提交中…' : '提交缺陷并通知开发' }}
          </el-button>
        </span>
      </div>
    </template>
  </el-dialog>
</template>

<script setup lang="ts">
import { computed, reactive, ref, watch } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import { CircleCheck, Promotion, View, Warning } from '@element-plus/icons-vue'
import { useV2WorkspaceStore, type DefectItem, type EvidenceSnapshot } from '@/stores/v2Workspace'
import { useV3WorkspaceStore } from '@/stores/v3Workspace'
import { useAppStore } from '@/stores/app'
import {
  buildV3EvidenceBundle,
  buildV3ReproduceStepsFromCore,
  defaultSeverityForFailure,
  ensureV3V2Module,
  extractRunMeta,
  FAILURE_CATEGORY_META,
  FAILURE_CATEGORY_ORDER,
  failureCategoryMeta,
  MAX_EVIDENCE_LOGS,
  normalizeFailureCategory,
  resolveV3ModuleTarget,
  safeJson,
  suggestDefectTitle,
  type V3FailureCategory,
  type V3FailureItem,
} from '@/utils/v3Evidence'

interface ReportV3Module {
  id: string
  name?: string
  parent_id?: string | null
}

interface ReportUserInfo {
  id?: number | string | null
  username?: string
  name?: string
  role?: string
}

const props = withDefaults(
  defineProps<{
    modelValue: boolean
    run?: any
    failure?: V3FailureItem | null
    caseData?: any
    defaultCategory?: string | null
    v3Modules?: ReportV3Module[] | null
    userInfo?: ReportUserInfo | null
    projectId?: number | null
    projectName?: string | null
  }>(),
  {
    run: null,
    failure: null,
    caseData: null,
    defaultCategory: null,
    v3Modules: null,
    userInfo: null,
    projectId: null,
    projectName: null,
  },
)

const emit = defineEmits<{
  (e: 'update:modelValue', value: boolean): void
  (e: 'created', bug: DefectItem): void
}>()

const router = useRouter()
const v2 = useV2WorkspaceStore()
const v3 = useV3WorkspaceStore()
const app = useAppStore()

const severityOptions: DefectItem['severity'][] = ['致命', '严重', '一般', '提示']
const categoryOptions = FAILURE_CATEGORY_ORDER.map((key) => ({ key, label: FAILURE_CATEGORY_META[key].label }))

const resolvedCase = computed<any>(() => props.caseData || v3.activeCase || null)
const resolvedRun = computed<any>(() => props.run || v3.realLatestRun || null)
const resolvedModules = computed<ReportV3Module[]>(() => {
  if (props.v3Modules && props.v3Modules.length) return props.v3Modules
  return (v3.modules || []) as ReportV3Module[]
})
const resolvedProjectId = computed<number | null>(() => {
  if (props.projectId !== null && props.projectId !== undefined) return props.projectId
  if (v3.projectId) return v3.projectId
  if (app.currentProjectId) return app.currentProjectId
  const stored = Number(localStorage.getItem('qa_current_project_id') || 0)
  return stored || null
})
const resolvedProjectName = computed<string>(() => {
  if (props.projectName) return props.projectName
  const found = (app.projects || []).find((p: any) => Number(p.id) === Number(resolvedProjectId.value))
  return found?.name || ''
})
const resolvedUserInfo = computed<ReportUserInfo | null>(() => {
  if (props.userInfo && (props.userInfo.username || props.userInfo.name || props.userInfo.id !== undefined)) {
    return props.userInfo
  }
  if (app.user) {
    return { id: app.user.id, username: app.user.username, name: app.user.username, role: app.user.role }
  }
  const meta = extractRunMeta(resolvedRun.value)
  if (meta.actor_name || meta.actor_id !== undefined) {
    return { id: meta.actor_id ?? null, username: meta.actor_name || '', name: meta.actor_name || '' }
  }
  return null
})

const moduleTarget = computed(() =>
  resolveV3ModuleTarget({
    caseModuleId: resolvedCase.value?.module_id || resolvedRun.value?.module_id || '',
    v3Modules: resolvedModules.value,
  }),
)
const moduleExists = computed(() => (v2.modules || []).some((m: any) => m.id === moduleTarget.value.moduleId))

const form = reactive({
  title: '',
  severity: '严重' as DefectItem['severity'],
  category: 'unknown' as string,
  description: '',
  remark: '',
})
const formErrors = reactive({ title: '', severity: '', category: '', description: '' })
const submitting = ref(false)
const createdBug = ref<DefectItem | null>(null)
const createdCategory = ref<string>('unknown')

const effectiveDefaultCategory = computed<V3FailureCategory>(() =>
  normalizeFailureCategory(props.defaultCategory || props.failure?.category || ''),
)
const normalizedCategory = computed<V3FailureCategory>(() => normalizeFailureCategory(form.category))
const categoryMeta = computed(() => failureCategoryMeta(form.category))
const createdCategoryLabel = computed(() => failureCategoryMeta(createdCategory.value).label)
const failureReason = computed(() => evidenceBundle.value.core.failureReason)
const dialogTitle = computed(() => (createdBug.value ? '缺陷上报成功' : 'V3 失败转缺陷上报'))

const evidenceBundle = computed(() =>
  buildV3EvidenceBundle({
    run: resolvedRun.value,
    failure: props.failure || null,
    caseData: resolvedCase.value,
    v3Modules: resolvedModules.value,
    userInfo: resolvedUserInfo.value,
    projectName: resolvedProjectName.value,
    category: form.category,
  }),
)
const core = computed(() => evidenceBundle.value.core)
const snapshotDataUrl = computed(() => evidenceBundle.value.snapshotDataUrl)
const requestSummary = computed(() => {
  const method = core.value.requestMethod || '—'
  const url = core.value.requestUrl || ''
  return url ? `${method} ${url}` : method
})
const httpStatusBad = computed(() => {
  const code = core.value.responseStatus
  return !code || code >= 400
})
const responseStatusText = computed(() => (core.value.responseStatus ? String(core.value.responseStatus) : '无响应'))
const responseBodySummary = computed(() => {
  const body = core.value.responseBody
  if (body === null || body === undefined || body === '') return ''
  const text = (typeof body === 'string' ? body : safeJson(body, '')).replace(/\s+/g, ' ').trim()
  if (!text) return ''
  return text.length > 96 ? text.slice(0, 95) + '…' : text
})
const assertionSummaryText = computed(() => {
  const list = core.value.assertions
  if (!list.length) return '未记录断言明细'
  return core.value.assertionsFailed
    ? `${core.value.assertionsFailed} 条未通过 / 共 ${list.length} 条`
    : `全部通过（${list.length} 条）`
})
const sqlSummaryText = computed(() => {
  const n = core.value.sqlEvidence.length
  return n ? `${n} 条 SQL 执行证据（含落库/断言结论）` : '无 SQL 落库校验'
})
const logSummaryText = computed(() => {
  const total = core.value.logs.length
  if (!total) return core.value.meta.capture_logs === false ? '本次未开启日志提取（0 条）' : '未采集到执行日志（0 条）'
  const stored = Math.min(total, MAX_EVIDENCE_LOGS)
  return total > stored ? `共 ${total} 条（缺陷证据保留前 ${stored} 条）` : `${total} 条执行日志随缺陷保存`
})

watch(
  () => props.modelValue,
  (visible) => {
    if (visible) initForm()
  },
  { immediate: true },
)

function resetFormErrors() {
  formErrors.title = ''
  formErrors.severity = ''
  formErrors.category = ''
  formErrors.description = ''
}

function initForm() {
  const category = effectiveDefaultCategory.value
  form.category = category
  form.severity = defaultSeverityForFailure(category)
  form.title = suggestDefectTitle({
    caseData: resolvedCase.value,
    failure: props.failure || null,
    run: resolvedRun.value,
  })
  form.remark = ''
  createdBug.value = null
  createdCategory.value = category
  submitting.value = false
  resetFormErrors()
  // 表单分类先赋值，再基于同一分类生成快照与预填描述
  form.description = buildV3ReproduceStepsFromCore(evidenceBundle.value.core)
}

function onCategoryChange() {
  formErrors.category = ''
}

function validateForm(): boolean {
  resetFormErrors()
  let ok = true
  const title = form.title.trim()
  if (!title) {
    formErrors.title = '请填写缺陷标题'
    ok = false
  } else if (title.length > 120) {
    formErrors.title = '缺陷标题不能超过 120 个字符'
    ok = false
  }
  if (!form.severity || !severityOptions.includes(form.severity)) {
    formErrors.severity = '请选择严重级'
    ok = false
  }
  if (!form.category || !(FAILURE_CATEGORY_ORDER as string[]).includes(form.category)) {
    formErrors.category = '请选择失败分类'
    ok = false
  }
  const description = form.description.trim()
  if (!description) {
    formErrors.description = '请填写描述 / 复现步骤'
    ok = false
  } else if (description.length > 8000) {
    formErrors.description = '描述过长（最多 8000 个字符）'
    ok = false
  }
  return ok
}

function onDialogVisibility(value: boolean) {
  if (!value && submitting.value) return
  emit('update:modelValue', value)
}

function closeDialog() {
  if (submitting.value) return
  emit('update:modelValue', false)
}

function goToDefect() {
  const bug = createdBug.value
  if (!bug) return
  emit('update:modelValue', false)
  router.push({ path: '/defects', query: { focusBugId: bug.id } })
}

async function submitReport() {
  if (submitting.value || createdBug.value) return
  if (!validateForm()) {
    ElMessage.warning('请先完善必填项：缺陷标题、严重级、失败分类与描述 / 复现步骤')
    return
  }
  submitting.value = true
  const run = resolvedRun.value
  const caseObj = resolvedCase.value
  const failure = props.failure || null
  const target = moduleTarget.value
  const pid = resolvedProjectId.value
  const category = form.category
  let bug: DefectItem | null = null
  try {
    // 1) 写前同步 V2 workspace，避免覆盖旧缺陷 / 待研判队列
    if (!pid) throw new Error('请先选择项目')
    await v2.syncFromBackend(pid, true)
    // 2) 确保映射的 V2 缺陷模块存在（编号前缀非 GEN）
    const { module: v2Module } = ensureV3V2Module(v2.modules, target)
    // 3) 生成脱敏证据快照 + SVG data URL + V3->V2 EvidenceSnapshot
    const bundle = buildV3EvidenceBundle({
      run,
      failure,
      caseData: caseObj,
      v3Modules: resolvedModules.value,
      userInfo: resolvedUserInfo.value,
      projectName: resolvedProjectName.value,
      category,
    })
    const remark = form.remark.trim()
    const description = form.description.trim()
    const evidence: EvidenceSnapshot = {
      ...bundle.evidence,
      reportRemark: remark || undefined,
    }
    // 4) 复用 V2 createDefectFromEvidence -> 追加不覆盖旧缺陷
    bug = v2.createDefectFromEvidence({
      moduleId: v2Module.id,
      caseId: caseObj?.id || run?.case_id || null,
      apiId: null,
      title: form.title.trim(),
      severity: form.severity,
      triggerMode: '经理研判提单',
      evidence,
      syncNotify: true,
    })
    if (!bug) throw new Error('缺陷创建失败，请检查模块与证据')
    // 5) 将弹窗中人工编辑的复现步骤/备注写入刚创建的缺陷（不改 store action 行为）
    if (description) {
      bug.reproduceSteps = remark ? `${description}\n\n【上报备注】\n${remark}` : description
    } else if (remark) {
      bug.reproduceSteps = `${bug.reproduceSteps}\n\n【上报备注】\n${remark}`
    }
    // 6) 立即保存并等待后端确认
    await v2.persist(pid, true)
    createdCategory.value = category
    createdBug.value = bug
    emit('created', bug)
    ElMessage.success(`已创建缺陷 ${bug.bugCode}，并通知 ${bug.assigneeDev}`)
  } catch (e: any) {
    if (bug) {
      // 缺陷已写入内存/本地，避免重试造成重复建单：按成功状态展示
      createdCategory.value = category
      createdBug.value = bug
      emit('created', bug)
      try {
        v2.persist(pid)
      } catch {
        // 忽略二次持久化错误
      }
      ElMessage.warning(`缺陷 ${bug.bugCode} 已创建，但同步持久化遇到问题：${e?.message || '请稍后在缺陷中心确认'}`)
    } else {
      ElMessage.error(e?.response?.data?.detail || e?.message || '缺陷上报失败，请稍后重试')
    }
  } finally {
    submitting.value = false
  }
}
</script>

<style scoped>
.fr-body {
  display: flex;
  flex-direction: column;
  gap: 10px;
  max-height: 70vh;
  overflow-y: auto;
  padding-right: 4px;
}
.fr-top {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 10px;
  flex-wrap: wrap;
  padding: 9px 11px;
  border-radius: 10px;
  background: var(--qa-surface-subtle);
  border: 1px solid var(--qa-border);
}
.fr-top-main { min-width: 0; flex: 1; }
.fr-top-title { font-size: 13px; font-weight: 700; color: var(--qa-text); line-height: 1.5; word-break: break-word; }
.fr-top-sub { font-size: 11px; color: var(--qa-muted); line-height: 1.55; margin-top: 2px; }
.fr-cat-chip {
  display: inline-flex;
  align-items: center;
  padding: 2px 10px;
  border-radius: 999px;
  font-size: 11.5px;
  font-weight: 700;
  border: 1px solid transparent;
  white-space: nowrap;
  flex-shrink: 0;
}
.fr-cat-functional_bug { color: #b91c1c; background: #fee2e2; border-color: #fecaca; }
.fr-cat-data_error { color: #b45309; background: #fef3c7; border-color: #fde68a; }
.fr-cat-configuration_error { color: #6d28d9; background: #ede9fe; border-color: #ddd6fe; }
.fr-cat-environment_error { color: #0369a1; background: #e0f2fe; border-color: #bae6fd; }
.fr-cat-expected_failure_mismatch { color: #c2410c; background: #ffedd5; border-color: #fed7aa; }
.fr-cat-unknown { color: #475569; background: #e2e8f0; border-color: #cbd5e1; }
html.dark .fr-cat-functional_bug { color: #fca5a5; background: rgba(220, 38, 38, 0.18); border-color: rgba(248, 113, 113, 0.35); }
html.dark .fr-cat-data_error { color: #fcd34d; background: rgba(180, 83, 9, 0.22); border-color: rgba(251, 191, 36, 0.35); }
html.dark .fr-cat-configuration_error { color: #c4b5fd; background: rgba(109, 40, 217, 0.22); border-color: rgba(167, 139, 250, 0.35); }
html.dark .fr-cat-environment_error { color: #7dd3fc; background: rgba(3, 105, 161, 0.22); border-color: rgba(56, 189, 248, 0.35); }
html.dark .fr-cat-expected_failure_mismatch { color: #fdba74; background: rgba(194, 65, 12, 0.22); border-color: rgba(251, 146, 60, 0.35); }
html.dark .fr-cat-unknown { color: #cbd5e1; background: rgba(71, 85, 105, 0.36); border-color: rgba(148, 163, 184, 0.35); }
.fr-reason {
  display: flex;
  align-items: flex-start;
  gap: 6px;
  font-size: 12px;
  line-height: 1.6;
  color: #92400e;
  background: #fffbeb;
  border: 1px solid #fde68a;
  border-radius: 8px;
  padding: 7px 9px;
  word-break: break-word;
}
.fr-reason .el-icon { margin-top: 3px; flex-shrink: 0; }
html.dark .fr-reason { color: #fcd34d; background: rgba(180, 83, 9, 0.16); border-color: rgba(251, 191, 36, 0.3); }
.fr-grid { display: grid; grid-template-columns: 1fr 1fr; gap: 10px 12px; }
.fr-span-2 { grid-column: span 2; }
.fr-field { display: flex; flex-direction: column; gap: 4px; min-width: 0; }
.fr-label { font-size: 11.5px; font-weight: 650; color: var(--qa-text); line-height: 1.45; }
.fr-required { color: #dc2626; margin-left: 2px; }
html.dark .fr-required { color: #fca5a5; }
.fr-error { font-size: 11px; color: #dc2626; line-height: 1.4; }
html.dark .fr-error { color: #fca5a5; }
.fr-hint { font-size: 10.5px; color: var(--qa-muted); line-height: 1.5; }
.fr-module-box {
  display: flex;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
  border: 1px solid var(--qa-border);
  background: var(--qa-surface-subtle);
  border-radius: 8px;
  padding: 7px 9px;
  font-size: 11.5px;
  min-height: 32px;
}
.fr-module-name { font-weight: 700; color: var(--qa-text); }
.fr-module-code { font-size: 10.5px; color: #4338ca; background: #eef2ff; border-radius: 4px; padding: 1px 5px; }
html.dark .fr-module-code { color: #c7d2fe; background: rgba(79, 70, 229, 0.28); }
.fr-module-owner { color: var(--qa-text); }
.fr-module-note { color: var(--qa-muted); font-size: 10.5px; }
.fr-desc :deep(textarea) { font-family: 'JetBrains Mono', Consolas, Monaco, monospace; font-size: 11.5px; line-height: 1.65; }
.fr-section-title { font-size: 11px; font-weight: 700; letter-spacing: 0.06em; text-transform: uppercase; color: var(--qa-muted); }
.fr-evidence-grid { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 6px; }
.fr-evidence-item {
  display: flex;
  align-items: flex-start;
  gap: 6px;
  border: 1px solid var(--qa-border);
  border-radius: 7px;
  background: var(--qa-surface-subtle);
  padding: 5px 7px;
  font-size: 11px;
  min-width: 0;
}
.fr-evidence-label {
  flex-shrink: 0;
  font-weight: 700;
  color: var(--qa-muted);
  font-size: 10px;
  background: var(--qa-surface);
  border: 1px solid var(--qa-border);
  border-radius: 4px;
  padding: 0 4px;
  line-height: 16px;
}
.fr-evidence-val { color: var(--qa-text); word-break: break-all; line-height: 1.5; min-width: 0; }
.fr-evidence-sub { color: var(--qa-muted); margin-left: 6px; word-break: break-word; }
.fr-http { font-family: 'JetBrains Mono', Consolas, monospace; font-weight: 600; }
.fr-http.bad { color: #b91c1c; }
html.dark .fr-http.bad { color: #fca5a5; }
.fr-snapshot { display: flex; flex-direction: column; gap: 5px; }
.fr-snapshot-head { display: flex; align-items: center; justify-content: space-between; gap: 8px; flex-wrap: wrap; }
.fr-snapshot-frame {
  border: 1px solid var(--qa-border);
  border-radius: 10px;
  background: #f8fafc;
  padding: 8px;
  overflow: auto;
  max-height: 420px;
}
html.dark .fr-snapshot-frame { background: #0b1120; }
.fr-snapshot-img { width: 100%; max-width: 100%; display: block; cursor: zoom-in; }
.fr-snapshot-fallback { padding: 24px; text-align: center; color: var(--qa-muted); font-size: 12px; }
.fr-footer { display: flex; align-items: center; justify-content: space-between; gap: 10px; flex-wrap: wrap; }
.fr-footer-hint { font-size: 11px; color: var(--qa-muted); }
.fr-footer-actions { display: inline-flex; gap: 8px; align-items: center; }
.fr-footer-actions .el-button + .el-button { margin-left: 0; }
.fr-success { display: flex; flex-direction: column; align-items: center; text-align: center; gap: 8px; padding: 16px 8px 8px; }
.fr-success-icon {
  width: 56px;
  height: 56px;
  border-radius: 50%;
  display: flex;
  align-items: center;
  justify-content: center;
  color: #16a34a;
  background: #f0fdf4;
  border: 1px solid #bbf7d0;
}
html.dark .fr-success-icon { color: #86efac; background: rgba(22, 163, 74, 0.16); border-color: rgba(74, 222, 128, 0.3); }
.fr-success-title { margin: 4px 0 0; font-size: 17px; color: var(--qa-text); }
.fr-success-desc { margin: 0; font-size: 12px; color: var(--qa-muted); line-height: 1.6; max-width: 560px; }
.fr-success-card {
  width: 100%;
  max-width: 640px;
  border: 1px solid var(--qa-border);
  border-radius: 10px;
  background: var(--qa-surface-subtle);
  padding: 12px 14px;
  display: flex;
  flex-direction: column;
  gap: 5px;
  text-align: left;
  margin-top: 4px;
}
.fr-success-code { font-size: 17px; font-weight: 700; color: #4338ca; }
html.dark .fr-success-code { color: #c7d2fe; }
.fr-success-name { font-size: 13px; font-weight: 600; color: var(--qa-text); word-break: break-word; }
.fr-success-meta { display: flex; flex-wrap: wrap; gap: 4px 12px; font-size: 11px; color: var(--qa-muted); line-height: 1.55; }
.fr-success-actions { display: flex; gap: 8px; flex-wrap: wrap; justify-content: center; margin-top: 8px; }
.fr-success-actions .el-button + .el-button { margin-left: 0; }
@media (max-width: 720px) {
  .fr-grid { grid-template-columns: 1fr; }
  .fr-span-2 { grid-column: auto; }
  .fr-evidence-grid { grid-template-columns: 1fr; }
  .fr-body { max-height: 66vh; }
}
</style>
