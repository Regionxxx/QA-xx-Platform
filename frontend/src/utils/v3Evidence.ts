import type { EvidenceSnapshot, EvidenceScreenshot, SqlCheckExecutionLog } from '@/stores/v2Workspace'
import { formatDateTime, formatMs } from './v3'

/* ============================================================================
 * V3.1 可观测性 / 失败闭环公共纯函数
 * - 执行日志读取、筛选、导出
 * - 失败分类元数据
 * - V3 根模块 -> V2 缺陷模块映射
 * - 运行现场证据快照 SVG（已脱敏）
 * - V3 failure/node/run -> V2 EvidenceSnapshot
 * 本文件不依赖任何 Pinia store / DOM / 路由，方便复用与单测。
 * ========================================================================== */

/* ------------------------------- 1. 类型 --------------------------------- */

export type V3FailureCategory =
  | 'functional_bug'
  | 'data_error'
  | 'configuration_error'
  | 'environment_error'
  | 'expected_failure_mismatch'
  | 'unknown'

export interface V3LogEntry {
  ts?: string
  offset_ms?: number
  level?: string
  phase?: string
  node_id?: string | null
  alias?: string | null
  attempt?: number | null
  message?: string
  detail?: any
  [key: string]: any
}

export interface V3FailureItem {
  row_index?: number | null
  row_label?: string | null
  node_id?: string | null
  alias?: string | null
  op_name?: string | null
  category?: string | null
  category_label?: string | null
  title?: string | null
  reason?: string | null
  confidence?: number | string | null
  http_status?: number | string | null
  error?: string | null
  suggestions?: string[] | null
  log_excerpts?: any[] | null
  can_retry?: boolean | null
  [key: string]: any
}

export interface V3FailureAnalysis {
  overall?: string | null
  failures: V3FailureItem[]
  counts?: Record<string, number>
  [key: string]: any
}

export interface V3RunMeta {
  trace_id?: string
  actor_id?: number | string | null
  actor_name?: string
  trigger?: string
  env_name?: string
  base_url?: string
  mode?: string
  started_at?: string
  finished_at?: string
  capture_logs?: boolean
  [key: string]: any
}

export interface V3RunProgress {
  rowsTotal: number
  rowsPassed: number
  rowsFailed: number
  nodesPassed: number
  nodesFailed: number
  nodesSkipped: number
  nodesTotal: number
}

export interface V3EvidenceUserInfo {
  id?: number | string | null
  username?: string
  name?: string
  role?: string
}

/* --------------------------- 2. 执行日志读取/筛选 -------------------------- */

/** 读取 run 的执行日志；兼容顶层 / summary 两种落点以及旧 run 的空值。 */
export function extractExecutionLogs(run: any): V3LogEntry[] {
  if (!run || typeof run !== 'object') return []
  const top = run.execution_logs
  if (Array.isArray(top) && top.length) return top as V3LogEntry[]
  const nested = run.summary?.execution_logs
  if (Array.isArray(nested) && nested.length) return nested as V3LogEntry[]
  return Array.isArray(top) ? (top as V3LogEntry[]) : []
}

/** 读取失败分析；兼容顶层 / summary；无数据返回 null。 */
export function extractFailureAnalysis(run: any): V3FailureAnalysis | null {
  if (!run || typeof run !== 'object') return null
  const raw = run.failure_analysis ?? run.summary?.failure_analysis ?? null
  if (!raw || typeof raw !== 'object') return null
  const failures: V3FailureItem[] = Array.isArray(raw.failures)
    ? raw.failures.filter((f: any) => f && typeof f === 'object')
    : []
  const counts: Record<string, number> = {}
  if (raw.counts && typeof raw.counts === 'object') {
    for (const [k, v] of Object.entries(raw.counts)) {
      const n = Number(v)
      if (Number.isFinite(n) && n > 0) counts[k] = n
    }
  }
  if (!Object.keys(counts).length) {
    for (const f of failures) {
      const key = normalizeFailureCategory(f.category)
      counts[key] = (counts[key] || 0) + 1
    }
  }
  return { ...raw, overall: raw.overall ?? null, failures, counts }
}

/** 读取 run_meta / 用户 / 环境等运行上下文；字段缺失时回退到 run 顶层。 */
export function extractRunMeta(run: any): V3RunMeta {
  if (!run || typeof run !== 'object') return {}
  const raw =
    run.run_meta && typeof run.run_meta === 'object'
      ? run.run_meta
      : run.summary?.run_meta && typeof run.summary.run_meta === 'object'
        ? run.summary.run_meta
        : {}
  return {
    ...raw,
    trace_id: raw.trace_id || raw.traceId || run.trace_id || run.traceId || '',
    actor_id: raw.actor_id ?? run.actor_id ?? null,
    actor_name: raw.actor_name || run.actor_name || '',
    trigger: raw.trigger || run.trigger_type || run.trigger || '',
    env_name: raw.env_name || run.env_name || '',
    base_url: raw.base_url || '',
    mode: raw.mode || run.mode || '',
    started_at: raw.started_at || run.started_at || '',
    finished_at: raw.finished_at || run.finished_at || '',
    capture_logs: typeof raw.capture_logs === 'boolean' ? raw.capture_logs : undefined,
  }
}

/** 行/节点进度（优先 summary，缺失时从 results 兜底计算）。 */
export function extractRunProgress(run: any): V3RunProgress {
  const results: any[] = Array.isArray(run?.results) ? run.results : []
  let nodesPassed = 0
  let nodesFailed = 0
  let nodesSkipped = 0
  let nodesTotal = 0
  for (const row of results) {
    for (const nr of row?.node_results || []) {
      nodesTotal += 1
      if (nr?.status === 'passed') nodesPassed += 1
      else if (nr?.status === 'failed') nodesFailed += 1
      else if (nr?.status === 'skipped') nodesSkipped += 1
    }
  }
  const summary = run?.summary || {}
  const rowsTotal =
    Number((run?.total_rows ?? summary.total_rows)) ||
    results.length
  const rowsPassed =
    Number((run?.passed_rows ?? summary.passed_rows)) ||
    results.filter((r: any) => r?.status === 'passed').length
  const rowsFailed =
    Number((run?.failed_rows ?? summary.failed_rows)) ||
    results.filter((r: any) => r?.status === 'failed').length
  return {
    rowsTotal,
    rowsPassed,
    rowsFailed,
    nodesPassed: Number(summary.passed_nodes ?? nodesPassed) || nodesPassed,
    nodesFailed: Number(summary.failed_nodes ?? nodesFailed) || nodesFailed,
    nodesSkipped: Number(summary.skipped_nodes ?? nodesSkipped) || nodesSkipped,
    nodesTotal,
  }
}

export function normalizeLogLevel(level?: string | null): 'error' | 'warn' | 'info' | 'debug' {
  const raw = String(level ?? '').trim().toLowerCase()
  if (['error', 'err', 'fatal', 'critical', 'severe'].includes(raw)) return 'error'
  if (['warn', 'warning'].includes(raw)) return 'warn'
  if (['debug', 'trace', 'verbose'].includes(raw)) return 'debug'
  return 'info'
}

export interface LogLevelMeta {
  key: 'error' | 'warn' | 'info' | 'debug'
  label: string
  raw: string
}

export function logLevelMeta(level?: string | null): LogLevelMeta {
  const key = normalizeLogLevel(level)
  const labels: Record<string, string> = { error: '错误', warn: '警告', info: '信息', debug: '调试' }
  return { key, label: labels[key], raw: String(level ?? '') }
}

const LOG_PHASE_LABELS: Record<string, string> = {
  run_start: '开始运行',
  run_started: '开始运行',
  run_end: '运行结束',
  run_finished: '运行结束',
  run_complete: '运行完成',
  completed: '运行完成',
  done: '完成',
  row_start: '行开始',
  row_started: '行开始',
  row_end: '行结束',
  row_finished: '行结束',
  node_start: '节点开始',
  node_started: '节点开始',
  node_end: '节点结束',
  node_finished: '节点结束',
  node_skipped: '节点跳过',
  delay: '节点延时',
  attempt_start: '尝试开始',
  attempt_started: '尝试开始',
  attempt_end: '尝试结束',
  attempt_finished: '尝试结束',
  http_request: '请求发出',
  request: '请求发出',
  http_response: '响应返回',
  response: '响应返回',
  extract: '变量提取',
  extractor: '变量提取',
  assertion: '断言',
  assert: '断言',
  sql: 'SQL 校验',
  retry: '重试',
  error: '错误',
}

/** 阶段英文名转中文（未知阶段原样展示，便于追溯）。 */
export function formatLogPhase(phase?: string | null): string {
  const raw = String(phase ?? '').trim()
  if (!raw) return ''
  return LOG_PHASE_LABELS[raw] || LOG_PHASE_LABELS[raw.toLowerCase()] || raw
}

/** 日志时间标签：优先 offset_ms，其次 ts 时钟，最后序号。 */
export function formatLogOffset(entry?: V3LogEntry | null, index = 0): string {
  if (!entry) return `#${index + 1}`
  if (entry.offset_ms !== undefined && entry.offset_ms !== null && Number.isFinite(Number(entry.offset_ms))) {
    const v = Math.max(0, Number(entry.offset_ms))
    return v >= 1000 ? `+${(v / 1000).toFixed(2)} s` : `+${Math.round(v)} ms`
  }
  if (entry.ts) {
    const d = new Date(entry.ts)
    if (!Number.isNaN(d.getTime())) {
      const pad = (n: number, w = 2) => String(n).padStart(w, '0')
      return `${pad(d.getHours())}:${pad(d.getMinutes())}:${pad(d.getSeconds())}.${pad(d.getMilliseconds(), 3)}`
    }
    return String(entry.ts)
  }
  return `#${index + 1}`
}

/** 日志详情格式化：对象转缩进 JSON，字符串原样。 */
export function formatLogDetail(detail: any): string {
  if (detail === undefined || detail === null) return ''
  if (typeof detail === 'string') return detail
  try {
    return JSON.stringify(detail, null, 2)
  } catch {
    return String(detail)
  }
}

function detailToSearchText(detail: any): string {
  if (detail === undefined || detail === null) return ''
  if (typeof detail === 'string') return detail
  try {
    return JSON.stringify(detail)
  } catch {
    return String(detail)
  }
}

export interface LogFilter {
  level?: string
  alias?: string
  keyword?: string
}

/** 纯函数日志筛选：级别（全部/信息/警告/错误）/节点 alias/关键字（消息、详情、阶段）。 */
export function filterExecutionLogs<T extends V3LogEntry>(logs: T[], filter: LogFilter = {}): T[] {
  const level = String(filter.level || 'all').toLowerCase()
  const alias = String(filter.alias || 'all')
  const kw = String(filter.keyword || '').trim().toLowerCase()
  return (logs || []).filter((entry) => {
    const norm = normalizeLogLevel(entry?.level)
    if (level === 'info') {
      if (norm !== 'info' && norm !== 'debug') return false
    } else if (level !== 'all' && level !== '') {
      if (norm !== level) return false
    }
    if (alias !== 'all' && alias !== '') {
      const entryAlias = String(entry?.alias || entry?.node_id || '')
      if (entryAlias !== alias) return false
    }
    if (kw) {
      const haystack = [
        entry?.message,
        entry?.phase,
        entry?.alias,
        entry?.node_id,
        detailToSearchText(entry?.detail),
      ]
        .filter((v) => v !== undefined && v !== null)
        .join('\n')
        .toLowerCase()
      if (!haystack.includes(kw)) return false
    }
    return true
  })
}

export interface LogLevelCounts {
  all: number
  info: number
  warn: number
  error: number
  debug: number
}

/** 级别计数；info 桶包含 info + debug（与「信息」筛选口径一致）。 */
export function countLogsByLevel(logs: V3LogEntry[]): LogLevelCounts {
  const counts: LogLevelCounts = { all: 0, info: 0, warn: 0, error: 0, debug: 0 }
  for (const entry of logs || []) {
    const key = normalizeLogLevel(entry?.level)
    counts.all += 1
    if (key === 'error') counts.error += 1
    else if (key === 'warn') counts.warn += 1
    else if (key === 'debug') {
      counts.debug += 1
      counts.info += 1
    } else counts.info += 1
  }
  return counts
}

/** node_id -> alias 索引（从 run.results 汇总）。 */
export function buildNodeAliasIndex(run: any): Record<string, string> {
  const index: Record<string, string> = {}
  for (const row of run?.results || []) {
    for (const nr of row?.node_results || []) {
      if (nr?.node_id && nr?.alias) index[String(nr.node_id)] = String(nr.alias)
    }
  }
  return index
}

/** 汇总日志中出现的节点 alias（含仅 node_id 的日志与 run 节点），保持出现顺序。 */
export function collectLogAliases(run: any, logs: V3LogEntry[]): string[] {
  const index = buildNodeAliasIndex(run)
  const out: string[] = []
  const seen = new Set<string>()
  const add = (alias?: string | null) => {
    const a = String(alias || '').trim()
    if (!a || seen.has(a)) return
    seen.add(a)
    out.push(a)
  }
  for (const entry of logs || []) {
    add(entry?.alias || (entry?.node_id ? index[String(entry.node_id)] : ''))
  }
  for (const row of run?.results || []) {
    for (const nr of row?.node_results || []) add(nr?.alias)
  }
  return out
}

export interface LogExportInput {
  run?: any
  logs?: V3LogEntry[]
  meta?: V3RunMeta
  caseData?: any
}

/** 导出为可复制的纯文本 .log；再次做敏感信息兜底脱敏。 */
export function buildLogExportText(input: LogExportInput = {}): string {
  const run = input.run || null
  const logs = Array.isArray(input.logs) ? input.logs : extractExecutionLogs(run)
  const meta = input.meta || extractRunMeta(run)
  const caseData = input.caseData || null
  const caseCode = resolveV3CaseCode(caseData, run)
  const caseTitle = caseData?.title || run?.case_title || ''
  const modeRaw = meta.mode || run?.mode || ''
  const modeLabel = modeRaw === 'single' ? '单数据运行' : modeRaw === 'batch' ? '批量数据驱动' : modeRaw || '—'
  const resultLabel = run?.status === 'passed' ? '通过' : run?.status === 'failed' ? '失败' : run?.status || '—'
  const progress = extractRunProgress(run)
  const lines: string[] = []
  lines.push('# ============================================================')
  lines.push('# V3 执行日志导出（QA-xx-Platform · V3 自动化测试工作台）')
  lines.push(`# 用例: ${caseCode}${caseTitle ? ' · ' + caseTitle : ''}`)
  lines.push(`# Run ID: ${run?.id ?? '—'} · 模式: ${modeLabel} · 结果: ${resultLabel}`)
  lines.push(`# 行进度: ${progress.rowsPassed}/${progress.rowsTotal} 通过 · 节点: 通过 ${progress.nodesPassed} / 失败 ${progress.nodesFailed} / 跳过 ${progress.nodesSkipped}`)
  lines.push(`# Trace ID: ${meta.trace_id || '—'}`)
  lines.push(`# 操作人: ${meta.actor_name || '—'}${meta.actor_id !== null && meta.actor_id !== undefined ? ' (ID ' + meta.actor_id + ')' : ''}`)
  lines.push(`# 环境: ${meta.env_name || run?.env_name || '—'}${meta.base_url ? ' · ' + meta.base_url : ''}`)
  lines.push(`# 开始时间: ${formatDateTime(meta.started_at || run?.started_at)} · 结束时间: ${formatDateTime(meta.finished_at || run?.finished_at)}`)
  lines.push(`# 耗时: ${formatMs(run?.duration_ms)} · 触发: ${meta.trigger || '—'}`)
  lines.push(`# 日志采集: ${meta.capture_logs === false ? '已关闭 (capture_logs=false)' : meta.capture_logs === true ? '已开启 (capture_logs=true)' : '未记录（旧 run）'}`)
  lines.push(`# 日志条数: ${logs.length}`)
  lines.push('# ============================================================')
  if (!logs.length) {
    lines.push('# （本次运行没有可导出的执行日志）')
  }
  logs.forEach((entry, idx) => {
    const offset = formatLogOffset(entry, idx)
    const level = String(entry?.level || 'INFO').toUpperCase()
    const parts: string[] = [`[${offset}]`, `[${level}]`]
    if (entry?.attempt !== undefined && entry?.attempt !== null) parts.push(`[attempt ${entry.attempt}]`)
    if (entry?.alias || entry?.node_id) parts.push(`[${entry.alias || entry.node_id}]`)
    if (entry?.phase) parts.push(`[${entry.phase}]`)
    const msg = maskSensitiveText(entry?.message ?? '')
    lines.push(parts.join(' ') + (msg ? ' ' + msg : ''))
    if (entry?.detail !== undefined && entry?.detail !== null && entry?.detail !== '') {
      const detailText = maskSensitiveText(formatLogDetail(entry.detail))
      for (const dl of detailText.split('\n')) lines.push('    ' + dl)
    }
  })
  lines.push('')
  lines.push('# 导出结束：日志为运行期脱敏摘要，不包含明文 Token / 密码 / Cookie。')
  return lines.join('\n')
}

export function buildLogFileName(caseData?: any, run?: any): string {
  const raw = String(caseData?.id || caseData?.case_code || run?.case_id || 'case')
  const safe = raw.replace(/[^A-Za-z0-9_-]+/g, '-').replace(/^-+|-+$/g, '') || 'case'
  return `v3-execution-${safe}-run-${run?.id ?? 'latest'}.log`
}

/* --------------------------- 3. 失败分类元数据 --------------------------- */

export interface FailureCategoryMeta {
  key: V3FailureCategory
  label: string
  shortLabel: string
  description: string
}

export const FAILURE_CATEGORY_META: Record<V3FailureCategory, FailureCategoryMeta> = {
  functional_bug: {
    key: 'functional_bug',
    label: '疑似功能缺陷',
    shortLabel: '功能缺陷',
    description: '接口返回成功但断言/落库校验失败，建议转缺陷并通知开发，附运行证据。',
  },
  data_error: {
    key: 'data_error',
    label: '疑似数据错误',
    shortLabel: '数据错误',
    description: '请求因数据原因被拒绝（重复手机号、参数缺失、非法状态等），建议先修正数据后重跑。',
  },
  configuration_error: {
    key: 'configuration_error',
    label: '疑似配置/参数错误',
    shortLabel: '配置错误',
    description: '变量无法解析、提取器缺值、请求配置/鉴权/路径疑似有误，建议检查节点参数与映射。',
  },
  environment_error: {
    key: 'environment_error',
    label: '疑似环境/服务异常',
    shortLabel: '环境异常',
    description: '连接失败、超时、DNS 或服务端 5xx，建议检查环境、网络与服务后再重试。',
  },
  expected_failure_mismatch: {
    key: 'expected_failure_mismatch',
    label: '预期失败未命中',
    shortLabel: '预期失败未命中',
    description: '预期失败的节点实际返回 2xx 且断言失败，建议核对预期失败断言与业务规则。',
  },
  unknown: {
    key: 'unknown',
    label: '待人工研判',
    shortLabel: '待人工研判',
    description: '规则无法自动归类，建议结合原始错误、响应与执行日志人工判断。',
  },
}

export const FAILURE_CATEGORY_ORDER: V3FailureCategory[] = [
  'functional_bug',
  'data_error',
  'configuration_error',
  'environment_error',
  'expected_failure_mismatch',
  'unknown',
]

export function normalizeFailureCategory(raw?: string | null): V3FailureCategory {
  const text = String(raw ?? '').trim()
  if ((FAILURE_CATEGORY_ORDER as string[]).includes(text)) return text as V3FailureCategory
  const low = text.toLowerCase()
  if (low === 'functional' || low === 'functional_issue' || low === 'bug') return 'functional_bug'
  if (low === 'data' || low === 'data_issue') return 'data_error'
  if (low === 'config' || low === 'configuration' || low === 'param_error') return 'configuration_error'
  if (low === 'environment' || low === 'env' || low === 'infra') return 'environment_error'
  if (low === 'expected_failure' || low === 'expected_mismatch') return 'expected_failure_mismatch'
  return 'unknown'
}

/** 分类展示元数据；未知分类保留 category_label 兜底展示（默认「待人工研判」）。 */
export function failureCategoryMeta(raw?: string | null, fallbackLabel?: string | null): FailureCategoryMeta {
  const key = normalizeFailureCategory(raw)
  const meta = FAILURE_CATEGORY_META[key]
  if (key === 'unknown' && fallbackLabel && String(fallbackLabel).trim()) {
    return { ...meta, label: String(fallbackLabel).trim(), shortLabel: String(fallbackLabel).trim() }
  }
  return meta
}

/** 置信度展示：0-1 转百分比；已是百分比/文本则原样。 */
export function formatConfidence(value?: number | string | null): string {
  if (value === undefined || value === null || value === '') return ''
  const n = Number(value)
  if (!Number.isNaN(n)) {
    if (n > 0 && n <= 1) return `${Math.round(n * 100)}%`
    return `${Math.round(n)}%`
  }
  return String(value)
}

export function defaultSeverityForFailure(category?: string | null): '致命' | '严重' | '一般' | '提示' {
  const key = normalizeFailureCategory(category)
  if (key === 'functional_bug') return '严重'
  if (key === 'expected_failure_mismatch') return '一般'
  return '一般'
}

/* --------------------------- 4. 模块映射与证据 --------------------------- */

export interface V3ModuleMapping {
  rootId: string
  moduleId: string
  code: string
  name: string
  devOwner: string
  devContact: string
  devWebhook: string
  rootName: string
}

export interface V3ModuleTarget extends V3ModuleMapping {
  rootName: string
  modulePath: string
  bugCodePrefix: string
  isMapped: boolean
}

/**
 * V3 根模块 -> V2 缺陷模块映射。
 * 使用 v3-<rootId> 作为 V2 模块 id，避免与旧 V2 模块冲突；编号前缀保证非 GEN。
 */
export const V3_MODULE_MAP: Record<string, V3ModuleMapping> = {
  'm-member': {
    rootId: 'm-member',
    moduleId: 'v3-m-member',
    code: 'MEM',
    name: 'MEM · 会员业务开发组',
    devOwner: '陈工 (会员业务开发组)',
    devContact: 'chen.member@corp.local',
    devWebhook: 'https://open.feishu.cn/open-apis/bot/v2/hook/v3-member-dev-hook',
    rootName: '会员中心',
  },
  'm-billing': {
    rootId: 'm-billing',
    moduleId: 'v3-m-billing',
    code: 'BILL',
    name: 'BILL · 订阅计费开发组',
    devOwner: '王工 (订阅计费开发组)',
    devContact: 'wang.billing@corp.local',
    devWebhook: 'https://open.feishu.cn/open-apis/bot/v2/hook/v3-billing-dev-hook',
    rootName: '订阅计费',
  },
  'm-promo': {
    rootId: 'm-promo',
    moduleId: 'v3-m-promo',
    code: 'MKT',
    name: 'MKT · 营销优惠开发组',
    devOwner: '赵工 (营销优惠开发组)',
    devContact: 'zhao.promo@corp.local',
    devWebhook: 'https://open.feishu.cn/open-apis/bot/v2/hook/v3-promo-dev-hook',
    rootName: '营销优惠',
  },
  'm-order': {
    rootId: 'm-order',
    moduleId: 'v3-m-order',
    code: 'OPS',
    name: 'OPS · 订单支付开发组',
    devOwner: '孙工 (订单支付开发组)',
    devContact: 'sun.order@corp.local',
    devWebhook: 'https://qyapi.weixin.qq.com/cgi-bin/webhook/send?key=v3-order-dev-hook',
    rootName: '订单支付',
  },
  'm-growth': {
    rootId: 'm-growth',
    moduleId: 'v3-m-growth',
    code: 'OPS',
    name: 'OPS · 用户增长开发组',
    devOwner: '周工 (用户增长开发组)',
    devContact: 'zhou.growth@corp.local',
    devWebhook: 'https://qyapi.weixin.qq.com/cgi-bin/webhook/send?key=v3-growth-dev-hook',
    rootName: '用户增长',
  },
}

const V3_DEFAULT_MODULE_MAPPING: V3ModuleMapping = {
  rootId: '',
  moduleId: 'v3-general',
  code: 'V3',
  name: 'V3 · 自动化测试开发组',
  devOwner: 'V3 自动化测试开发组',
  devContact: 'v3-dev@corp.local',
  devWebhook: '',
  rootName: '自动化测试',
}

/** 约束 V2 模块编号：非空、非 GEN、最多 5 位，防止 nextBugCode 落到 BUG-GEN-*。 */
export function sanitizeV2ModuleCode(raw?: string | null, fallback = 'V3'): string {
  const cleaned = String(raw ?? '')
    .toUpperCase()
    .replace(/[^A-Z0-9]/g, '')
    .slice(0, 5)
  const fb = String(fallback || 'V3').toUpperCase().replace(/[^A-Z0-9]/g, '').slice(0, 5) || 'V3'
  if (!cleaned || cleaned === 'GEN') return fb === 'GEN' ? 'V3' : fb
  return cleaned
}

export interface ResolveV3ModuleInput {
  caseModuleId?: string | null
  moduleId?: string | null
  v3Modules?: Array<{ id: string; name?: string; parent_id?: string | null; parentId?: string | null }> | null
}

/** 将 V3 用例模块（可能为子模块）归一到根模块，并给出 V2 缺陷模块方案。 */
export function resolveV3ModuleTarget(input: ResolveV3ModuleInput = {}): V3ModuleTarget {
  const modules = Array.isArray(input.v3Modules) ? input.v3Modules : []
  const byId = new Map<string, any>()
  for (const m of modules) if (m?.id) byId.set(String(m.id), m)

  const initial = String(input.caseModuleId || input.moduleId || '').trim()
  const chainNames: string[] = []
  let rootId = initial
  let cur = initial
  const visited = new Set<string>()
  let guard = 0
  while (cur && guard < 20) {
    guard += 1
    if (visited.has(cur)) break
    visited.add(cur)
    const mod = byId.get(cur)
    if (!mod) break
    rootId = cur
    if (mod.name) chainNames.push(String(mod.name))
    const parent = String(mod.parent_id ?? mod.parentId ?? '').trim()
    if (!parent) break
    cur = parent
  }

  const knownKey = Object.keys(V3_MODULE_MAP).find(
    (k) => rootId === k || (rootId && rootId.startsWith(k + '-')),
  )
  let base: V3ModuleMapping
  let isMapped = false
  if (knownKey) {
    base = V3_MODULE_MAP[knownKey]
    isMapped = true
  } else if (rootId) {
    const rootName = chainNames.length ? chainNames[chainNames.length - 1] : rootId
    const code = sanitizeV2ModuleCode(rootId.replace(/^v3-/, '').replace(/^m-/, ''), 'V3')
    base = {
      rootId,
      moduleId: rootId.startsWith('v3-') ? rootId : 'v3-' + rootId,
      code,
      name: `${code} · ${rootName}`,
      devOwner: 'V3 自动化测试开发组',
      devContact: 'v3-dev@corp.local',
      devWebhook: '',
      rootName,
    }
  } else {
    base = { ...V3_DEFAULT_MODULE_MAPPING }
  }

  let modulePath = ''
  if (chainNames.length) modulePath = chainNames.slice().reverse().join(' / ')
  else modulePath = base.rootName || base.name
  if (!modulePath) modulePath = base.name

  const code = sanitizeV2ModuleCode(base.code, 'V3')
  return {
    ...base,
    code,
    rootName: base.rootName || base.name,
    modulePath,
    bugCodePrefix: `BUG-${code}-`,
    isMapped,
  }
}

export interface V2ModuleLike {
  id: string
  parentId?: string | null
  code?: string
  name?: string
  devOwner?: string
  devContact?: string
  devWebhook?: string
}

/**
 * 确保 V2 模块存在（优先复用同 id 的既有模块，不覆盖已有模块配置）。
 * 直接向传入数组追加新模块；仅在既有模块编号为空/GEN 时补齐编号，保证 nextBugCode 不会生成 BUG-GEN。
 */
export function ensureV3V2Module<T extends V2ModuleLike>(
  modules: T[],
  target: V3ModuleTarget,
): { module: T; created: boolean } {
  const existing = modules.find((m) => m && m.id === target.moduleId)
  if (existing) {
    if (!existing.code || String(existing.code).toUpperCase() === 'GEN') existing.code = target.code
    return { module: existing, created: false }
  }
  const created = {
    id: target.moduleId,
    parentId: null,
    code: target.code,
    name: target.name,
    devOwner: target.devOwner,
    devContact: target.devContact,
    devWebhook: target.devWebhook,
  } as unknown as T
  modules.push(created)
  return { module: created, created: true }
}

export function isV3EvidenceSnapshot(evidence: any): boolean {
  if (!evidence || typeof evidence !== 'object') return false
  return (
    evidence.source === 'v3' ||
    (evidence.v3RunId !== undefined && evidence.v3RunId !== null) ||
    Boolean(evidence.v3CaseId) ||
    Boolean(evidence.v3NodeAlias) ||
    Boolean(evidence.failureCategory) ||
    Array.isArray(evidence.logs) ||
    Array.isArray(evidence.screenshots)
  )
}

/* ------------------------- 5. 脱敏与格式化辅助 -------------------------- */

const SECRET_KEY_RE =
  /(authorization|proxy[-_]?authorization|access[-_]?token|refresh[-_]?token|id[-_]?token|token|password|passwd|pwd|cookie|set[-_]?cookie|secret|api[-_]?key|apikey|private[-_]?key|session[-_]?id|credential)/i

export function isSensitiveKey(key?: string | null): boolean {
  return SECRET_KEY_RE.test(String(key ?? ''))
}

/** 对自由文本做敏感信息兜底脱敏（Bearer/Basic token、JSON/键值形式的 token/password/cookie 等）。 */
export function maskSensitiveText(input: any): string {
  let s = String(input ?? '')
  s = s.replace(/\b(Bearer|Basic)\s+[A-Za-z0-9._~+/=-]{4,}/gi, (_m, scheme: string) => `${scheme} ******`)
  s = s.replace(
    /("(?:[^"]*(?:authorization|access[_-]?token|refresh[_-]?token|token|password|passwd|pwd|cookie|secret|api[_-]?key|private[_-]?key)[^"]*)"\s*:\s*")([^"]*)(")/gi,
    (_m, head: string, _val: string, tail: string) => `${head}******${tail}`,
  )
  s = s.replace(
    /\b(authorization|proxy-authorization|access[_-]?token|refresh[_-]?token|token|password|passwd|pwd|cookie|set-cookie|secret|api[_-]?key|apikey|private[_-]?key)\b(\s*[:=]\s*)([^\s,;&"'{}]+)/gi,
    (_m, key: string, sep: string) => `${key}${sep}******`,
  )
  return s
}

/** 递归脱敏对象中的敏感键，返回深拷贝（不改变入参）。 */
export function maskSensitiveValue(value: any, depth = 0): any {
  if (depth > 12) return '[嵌套过深已截断]'
  if (value === undefined || value === null) return value
  if (typeof value === 'string') return maskSensitiveText(value)
  if (typeof value === 'number' || typeof value === 'boolean') return value
  if (Array.isArray(value)) return value.map((item) => maskSensitiveValue(item, depth + 1))
  if (typeof value === 'object') {
    const out: Record<string, any> = {}
    for (const [k, v] of Object.entries(value)) {
      out[k] = isSensitiveKey(k) ? '******' : maskSensitiveValue(v, depth + 1)
    }
    return out
  }
  return String(value)
}

/** 单行安全文本：去换行、截断（用于 SVG / 摘要）。 */
export function compactText(value: any, maxLength = 240): string {
  const s = maskSensitiveText(value ?? '')
    .replace(/\s+/g, ' ')
    .trim()
  if (!s) return ''
  if (s.length <= maxLength) return s
  return s.slice(0, Math.max(1, maxLength - 1)) + '…'
}

export function safeJson(value: any, fallback = ''): string {
  try {
    return JSON.stringify(value)
  } catch {
    return fallback
  }
}

function shortValue(value: any, maxLength = 90): string {
  if (value === undefined) return 'undefined'
  if (value === null) return 'null'
  let text: string
  if (typeof value === 'string') text = JSON.stringify(value)
  else if (typeof value === 'object') text = safeJson(maskSensitiveValue(value), String(value))
  else text = String(value)
  text = maskSensitiveText(text)
  if (text.length > maxLength) text = text.slice(0, Math.max(1, maxLength - 1)) + '…'
  return text
}

export function assertionTypeLabel(type?: string | null): string {
  const t = String(type ?? '').toLowerCase()
  const map: Record<string, string> = {
    status_code: '状态码断言',
    jsonpath: 'JSONPath 断言',
    body_contains: '响应文本断言',
    response_time: '响应耗时断言',
    sql: 'SQL 落库断言',
  }
  return map[t] || (t ? `${t} 断言` : '断言')
}

/* ------------------------ 6. V3 运行上下文 -> 证据 ----------------------- */

export interface BuildV3EvidenceInput {
  run?: any
  failure?: V3FailureItem | null
  caseData?: any | null
  v3Modules?: Array<{ id: string; name?: string; parent_id?: string | null }> | null
  userInfo?: V3EvidenceUserInfo | null
  projectName?: string | null
  /** 人工改判后的失败分类（覆盖 failure.category；默认取 failure.category 或 overall）。 */
  category?: string | null
  extraLogs?: V3LogEntry[]
  screenshots?: EvidenceScreenshot[]
  now?: string | null
}

export interface V3EvidenceAssertion {
  passed: boolean
  type: string
  label: string
  expr: string
  operator: string
  expected: any
  actual: any
  message: string
  text: string
}

export interface V3EvidenceCore {
  run: any
  failure: V3FailureItem | null
  caseData: any
  row: any | null
  node: any | null
  meta: V3RunMeta
  logs: V3LogEntry[]
  keyLogs: V3LogEntry[]
  category: V3FailureCategory
  categoryLabel: string
  categoryDescription: string
  caseCode: string
  caseTitle: string
  nodeAlias: string
  opName: string
  traceId: string
  capturedAt: string
  generatedAt: string
  operator: string
  envName: string
  baseUrl: string
  projectName: string
  requestMethod: string
  requestUrl: string
  requestHeaders: Record<string, any>
  requestBody: any
  responseStatus: number
  responseBody: any
  assertionDiff: string
  failureReason: string
  assertions: V3EvidenceAssertion[]
  assertionsFailed: number
  sqlEvidence: SqlCheckExecutionLog[]
  moduleTarget: V3ModuleTarget
  modulePath: string
  rowLabel: string
  rowIndex: number
  confidenceLabel: string
  durationMs: number | null
  durationText: string
  runModeLabel: string
  startedAt: string
  finishedAt: string
  progress: V3RunProgress
  userInfo: V3EvidenceUserInfo
}

export interface FailureContextRowNode {
  row: any | null
  node: any | null
  rowIndex: number
}

/** 根据 failure 定位所属数据行与节点结果；failure 缺失时回退到首个失败节点。 */
export function findFailureContext(run: any, failure?: V3FailureItem | null): FailureContextRowNode {
  const results: any[] = Array.isArray(run?.results) ? run.results : []
  let row: any = null
  if (failure && failure.row_index !== undefined && failure.row_index !== null) {
    const idx = Number(failure.row_index)
    if (Number.isFinite(idx)) {
      row =
        results.find((r: any) => Number(r?.row_index) === idx) ||
        results[Math.max(0, Math.min(results.length - 1, idx - 1))] ||
        null
    }
  }
  if (!row && failure) {
    row =
      results.find((r: any) =>
        (r?.node_results || []).some(
          (n: any) =>
            (failure.node_id && n?.node_id === failure.node_id) ||
            (failure.alias && n?.alias === failure.alias) ||
            (failure.op_name && n?.op_name === failure.op_name),
        ),
      ) || null
  }
  if (!row) row = results.find((r: any) => r?.status === 'failed') || results[0] || null
  let node: any = null
  if (row) {
    const nodeResults: any[] = row.node_results || []
    if (failure) {
      node =
        nodeResults.find(
          (n: any) =>
            (failure.node_id && n?.node_id === failure.node_id) ||
            (failure.alias && n?.alias === failure.alias) ||
            (failure.op_name && n?.op_name === failure.op_name),
        ) || null
    }
    if (!node) node = nodeResults.find((n: any) => n?.status === 'failed') || null
  }
  const rowIndex = row ? results.indexOf(row) : -1
  return { row, node, rowIndex }
}

export function resolveV3CaseCode(caseData?: any, run?: any): string {
  const c = caseData || {}
  return String(c.case_code || c.code || c.id || run?.case_id || '—')
}

function normalizeUserInfo(input: V3EvidenceUserInfo | null | undefined, meta: V3RunMeta): V3EvidenceUserInfo {
  if (input && (input.name || input.username || input.id !== undefined)) {
    return {
      id: input.id ?? null,
      username: input.username || input.name || '',
      name: input.name || input.username || '',
      role: input.role || '',
    }
  }
  if (meta.actor_name || meta.actor_id !== undefined) {
    return {
      id: meta.actor_id ?? null,
      username: meta.actor_name || '',
      name: meta.actor_name || '',
      role: '',
    }
  }
  return {}
}

function mapV3Assertions(node: any): V3EvidenceAssertion[] {
  const list: any[] = Array.isArray(node?.assertions) ? node.assertions : []
  return list.map((a: any) => {
    const passed = Boolean(a?.passed)
    const type = String(a?.type || '')
    const baseLabel = assertionTypeLabel(type)
    const label = a?.label ? `${baseLabel} · ${String(a.label)}` : baseLabel
    const expr = String(a?.expr ?? '')
    const operator = String(a?.operator ?? '')
    const expected = maskSensitiveValue(a?.expected)
    const actual = maskSensitiveValue(a?.actual)
    const message = maskSensitiveText(a?.message ?? '')
    let text = `${label}${expr ? ' ' + expr : ''}`
    if (message) {
      text += `：${message}`
    } else {
      text += `：期望 ${shortValue(expected)}，实际 ${shortValue(actual)}`
    }
    if (passed) text = `${label}${expr ? ' ' + expr : ''}：通过`
    return { passed, type, label, expr, operator, expected, actual, message, text }
  })
}

function mapV3SqlEvidence(node: any): SqlCheckExecutionLog[] {
  const sqls: any[] = Array.isArray(node?.sql_evidence) ? node.sql_evidence : []
  if (!sqls.length) return []
  const assertions: any[] = Array.isArray(node?.assertions) ? node.assertions : []
  const sqlAssertions = assertions.filter((a: any) => String(a?.type || '').toLowerCase() === 'sql')
  return sqls.map((s: any, idx: number) => {
    const rows: any[] = Array.isArray(s?.rows) ? s.rows : []
    const columns: string[] = Array.isArray(s?.columns) ? s.columns : []
    const row0 = rows[0] || null
    let actualVal: any = null
    if (row0 && typeof row0 === 'object') {
      const key = columns.find((c) => Object.prototype.hasOwnProperty.call(row0, c)) || Object.keys(row0)[0]
      actualVal = key ? row0[key] : null
    }
    const assertion =
      sqlAssertions.find((a: any) => a?.label && s?.label && a.label === s.label) || sqlAssertions[idx] || null
    const passed = s?.error ? false : s?.passed !== false && (s?.passed === true || !s?.error)
    const ruleDesc = String(s?.label || assertion?.label || `SQL 落库校验 #${idx + 1}`)
    let diffSummary: string
    if (s?.error) diffSummary = `执行失败：${maskSensitiveText(s.error)}`
    else if (assertion && !assertion.passed) {
      diffSummary = `断言未通过：${maskSensitiveText(assertion.message || `期望 ${shortValue(assertion.expected)}，实际 ${shortValue(actualVal)}`)}`
    } else if (s?.passed === false) diffSummary = `断言未通过：实际 ${shortValue(actualVal)}`
    else diffSummary = `查询通过：返回 ${Number(s?.row_count ?? rows.length)} 行`

    return {
      ruleDesc,
      dbAlias: 'V3 测试库 (只读 SQL)',
      renderedSql: maskSensitiveText(s?.rendered_sql ?? s?.sql ?? assertion?.sql ?? ''),
      beforeRow: null,
      afterRow: row0,
      actualVal,
      expectedVal: assertion?.expected ?? null,
      passed,
      diffSummary,
    }
  })
}

/** 组装 V3 证据核心上下文（脱敏后的请求/响应/断言/SQL/日志等）。 */
export function resolveV3EvidenceCore(input: BuildV3EvidenceInput = {}): V3EvidenceCore {
  const run = input.run || null
  const failure = input.failure || null
  const caseData = input.caseData || null
  const meta = extractRunMeta(run)
  const { row, node, rowIndex } = findFailureContext(run, failure)
  const logs = (Array.isArray(input.extraLogs) ? input.extraLogs : extractExecutionLogs(run))
    .filter(e=>!row?.row_index || !e.row_index || e.row_index===row.row_index)
  const userInfo = normalizeUserInfo(input.userInfo, meta)
  const operator = userInfo.name || userInfo.username || meta.actor_name || '—'

  const categoryRaw = input.category || failure?.category || extractFailureAnalysis(run)?.overall || 'unknown'
  const category = normalizeFailureCategory(categoryRaw)
  const categoryInfo = failureCategoryMeta(categoryRaw, failure?.category_label)

  const moduleTarget = resolveV3ModuleTarget({
    caseModuleId: caseData?.module_id || run?.module_id || '',
    v3Modules: input.v3Modules || null,
  })

  const req = node?.request && typeof node.request === 'object' ? node.request : {}
  const resp = node?.response && typeof node.response === 'object' ? node.response : {}
  const assertions = mapV3Assertions(node)
  const failedAssertions = assertions.filter((a) => !a.passed)
  const sqlEvidence = mapV3SqlEvidence(node)

  const requestMethod = String(req.method || '').toUpperCase() || '—'
  const requestUrl = maskSensitiveText(req.url || '')
  const requestHeaders =
    req.headers && typeof req.headers === 'object' && !Array.isArray(req.headers)
      ? (maskSensitiveValue(req.headers) as Record<string, any>)
      : {}
  const requestBody = maskSensitiveValue(req.body ?? null)
  let responseStatus = Number(resp.status_code ?? failure?.http_status ?? 0)
  if (!Number.isFinite(responseStatus)) responseStatus = 0
  let responseBody: any = null
  if (resp.json !== undefined && resp.json !== null) responseBody = maskSensitiveValue(resp.json)
  else if (resp.text) responseBody = maskSensitiveText(resp.text)

  const failedAssertionSummary = failedAssertions.map((a) => a.text).join('；')
  let failureReason = maskSensitiveText(failure?.reason || failure?.error || '').trim()
  if (!failureReason) {
    if (failedAssertions.length) failureReason = `断言失败：${maskSensitiveText(failedAssertions.map((a) => a.message || a.text).join('；'))}`
    else if (node?.error) failureReason = maskSensitiveText(node.error)
    else if (node?.reason) failureReason = maskSensitiveText(node.reason)
    else failureReason = '未提供失败原因（旧记录或执行前失败）'
  }
  const assertionParts: string[] = []
  if (failure?.reason) assertionParts.push(maskSensitiveText(failure.reason))
  if (failedAssertionSummary && !assertionParts.some((p) => p.includes(failedAssertionSummary))) {
    assertionParts.push(`${failedAssertions.length} 条断言未通过：${maskSensitiveText(failedAssertions.map((a) => a.message || a.text).join('；'))}`)
  }
  if (!assertionParts.length && failure?.error) assertionParts.push(maskSensitiveText(failure.error))
  if (!assertionParts.length && node?.error) assertionParts.push(maskSensitiveText(node.error))
  const assertionDiff = assertionParts.join('；') || failureReason

  const caseCode = resolveV3CaseCode(caseData, run)
  const caseTitle = String(caseData?.title || run?.case_title || '—')
  const nodeAlias = String(failure?.alias || node?.alias || '')
  const opName = String(failure?.op_name || node?.op_name || '')
  const traceId = String(meta.trace_id || '')
  const startedAt = String(meta.started_at || run?.started_at || '')
  const finishedAt = String(meta.finished_at || run?.finished_at || '')
  const capturedSource = input.now || finishedAt || startedAt || ''
  const capturedAt = formatDateTime(capturedSource || new Date().toISOString())
  const generatedAt = formatDateTime(new Date().toISOString())
  const durationMs =
    run?.duration_ms !== undefined && run?.duration_ms !== null && Number.isFinite(Number(run.duration_ms))
      ? Number(run.duration_ms)
      : null
  const rawMode = String(meta.mode || run?.mode || '')
  const runModeLabel = rawMode === 'single' ? '单数据运行' : rawMode === 'batch' ? '批量数据驱动' : rawMode || '—'
  const rowLabel = row
    ? `第 ${row.row_index ?? (rowIndex + 1)} 行${row.row_label ? ' · ' + row.row_label : ''}`
    : failure?.row_index !== undefined && failure?.row_index !== null
      ? `第 ${failure.row_index} 行${failure.row_label ? ' · ' + failure.row_label : ''}`
      : '—'

  return {
    run,
    failure,
    caseData,
    row,
    node,
    meta,
    logs,
    keyLogs: pickKeyLogLines(logs, failure, 10),
    category,
    categoryLabel: categoryInfo.label,
    categoryDescription: categoryInfo.description,
    caseCode,
    caseTitle,
    nodeAlias,
    opName,
    traceId,
    capturedAt,
    generatedAt,
    operator,
    envName: String(meta.env_name || run?.env_name || '—'),
    baseUrl: String(meta.base_url || ''),
    projectName: String(input.projectName || '').trim() || 'QA-xx-Platform · V3 自动化测试工作台',
    requestMethod,
    requestUrl,
    requestHeaders,
    requestBody,
    responseStatus,
    responseBody,
    assertionDiff,
    failureReason,
    assertions,
    assertionsFailed: failedAssertions.length,
    sqlEvidence,
    moduleTarget,
    modulePath: moduleTarget.modulePath,
    rowLabel,
    rowIndex,
    confidenceLabel: formatConfidence(failure?.confidence),
    durationMs,
    durationText: formatMs(durationMs),
    runModeLabel,
    startedAt,
    finishedAt,
    progress: extractRunProgress(run),
    userInfo,
  }
}

/** 标题预填：【V3 失败】case-010 · queryOrder 断言失败 */
export function suggestDefectTitle(input: { caseData?: any; failure?: V3FailureItem | null; run?: any } = {}): string {
  const caseCode = resolveV3CaseCode(input.caseData, input.run)
  const failure = input.failure || null
  let tail = String(failure?.title || '').trim()
  if (!tail) {
    const reason = String(failure?.reason || failure?.error || '')
    const cat = normalizeFailureCategory(failure?.category)
    if (reason.includes('断言')) tail = '断言失败'
    else if (reason.includes('提取')) tail = '变量提取失败'
    else if (reason.includes('超时') || reason.includes('连接')) tail = '环境异常'
    else if (cat === 'data_error') tail = '数据校验失败'
    else if (cat === 'configuration_error') tail = '配置或参数错误'
    else if (cat === 'environment_error') tail = '环境或服务异常'
    else if (cat === 'expected_failure_mismatch') tail = '预期失败未命中'
    else tail = '执行失败'
  }
  const alias = String(failure?.alias || failure?.op_name || '').trim()
  if (alias && !tail.includes(alias)) tail = `${alias} ${tail}`
  let title = tail.startsWith('【V3 失败】') ? tail : `【V3 失败】${caseCode} · ${tail}`
  title = title.replace(/\s+/g, ' ').trim()
  if (title.length > 120) title = title.slice(0, 119) + '…'
  return title
}

function assertionTextSummary(a: V3EvidenceAssertion): string {
  const prefix = a.passed ? '[通过]' : '[未通过]'
  return `${prefix} ${a.text}`
}

/** 生成弹窗预填的「描述 / 复现步骤」。始终基于脱敏后的 core。 */
export function buildV3ReproduceStepsFromCore(core: V3EvidenceCore): string {
  const lines: string[] = []
  lines.push('【V3 执行失败上报】')
  lines.push(`1. 用例：${core.caseCode} · ${core.caseTitle}`)
  lines.push(
    `2. 运行标识：Run #${core.run?.id ?? '—'} · Trace ID ${core.traceId || '—'} · 模式 ${core.runModeLabel} · 结果 ${core.run?.status === 'passed' ? '通过' : core.run?.status === 'failed' ? '失败' : core.run?.status || '—'}`,
  )
  lines.push(
    `3. 运行环境：${core.baseUrl ? `${core.envName}（${core.baseUrl}）` : core.envName} · 操作人 ${core.operator} · 时间 ${core.capturedAt} · 耗时 ${core.durationText}`,
  )
  lines.push(`4. 失败节点：${core.nodeAlias || '—'}${core.opName ? `（${core.opName}）` : ''} · ${core.rowLabel} · 分类 ${core.categoryLabel}${core.confidenceLabel ? ' · 置信度 ' + core.confidenceLabel : ''}`)
  const reqLine = `5. 请求：${core.requestMethod} ${core.requestUrl || '—'}`
  lines.push(reqLine)
  if (core.requestBody !== null && core.requestBody !== undefined && core.requestBody !== '') {
    const bodyText = typeof core.requestBody === 'string' ? core.requestBody : safeJson(core.requestBody, '')
    if (bodyText) lines.push(`   请求摘要：${bodyText.length > 300 ? bodyText.slice(0, 299) + '…' : bodyText}`)
  }
  const respText = `6. 响应：HTTP ${core.responseStatus || '无'} · 耗时 ${formatMs(core.node?.response?.duration_ms ?? core.node?.duration_ms)} · 失败依据：${core.failureReason}`
  lines.push(respText)
  if (core.assertions.length) {
    lines.push(`7. 断言（${core.assertionsFailed} 条未通过 / 共 ${core.assertions.length} 条）：`)
    core.assertions.forEach((a, i) => lines.push(`   ${i + 1}. ${assertionTextSummary(a)}`))
  } else {
    lines.push('7. 断言：未记录断言明细（请结合响应与日志定位）')
  }
  if (core.sqlEvidence.length) {
    lines.push(`8. SQL 落库证据（${core.sqlEvidence.length} 条）：`)
    core.sqlEvidence.slice(0, 3).forEach((s, i) => lines.push(`   ${i + 1}. [${s.passed ? '通过' : '未通过'}] ${s.ruleDesc}：${s.diffSummary}`))
  }
  if (core.keyLogs.length) {
    lines.push(`${core.sqlEvidence.length ? 9 : 8}. 关键日志（${core.keyLogs.length} 条摘录 / 共 ${core.logs.length} 条）：`)
    core.keyLogs.slice(0, 6).forEach((entry, idx) => {
      const offset = formatLogOffset(entry, idx)
      const level = logLevelMeta(entry.level).label
      const alias = entry.alias || entry.node_id || ''
      const phase = entry.phase ? formatLogPhase(entry.phase) : ''
      const msg = compactText(entry.message ?? '', 220)
      lines.push(`   - [${offset}] [${level}]${alias ? ' [' + alias + ']' : ''}${phase ? ' [' + phase + ']' : ''} ${msg}`)
    })
  } else {
    lines.push(`${core.sqlEvidence.length ? 9 : 8}. 日志：${core.meta.capture_logs === false ? '本次未开启执行日志提取（capture_logs=false）' : '本次未采集到执行日志'}`)
  }
  lines.push(`${core.sqlEvidence.length ? 10 : 9}. 随单证据：运行现场证据快照 SVG（已脱敏）+ ${Math.min(core.logs.length, MAX_EVIDENCE_LOGS)} 条执行日志（共 ${core.logs.length} 条）已写入缺陷 evidence。`)
  return lines.join('\n')
}

/** 生成弹窗预填描述（不依赖 core 的简单入口）。 */
export function buildV3ReproduceSteps(input: BuildV3EvidenceInput = {}): string {
  return buildV3ReproduceStepsFromCore(resolveV3EvidenceCore(input))
}

/* ------------------------- 7. 日志摘录 / 关键行 ------------------------- */

export interface LogExcerptView {
  text: string
  raw: any
}

/** 归一化 failure.log_excerpts：字符串或 LogEntry 对象 -> 可展示文本。 */
export function normalizeLogExcerpts(failure?: V3FailureItem | null): LogExcerptView[] {
  const list: any[] = Array.isArray(failure?.log_excerpts) ? failure.log_excerpts! : []
  const out: LogExcerptView[] = []
  list.forEach((ex: any) => {
    if (ex === undefined || ex === null || ex === '') return
    if (typeof ex === 'string') {
      out.push({ text: maskSensitiveText(ex), raw: ex })
      return
    }
    if (typeof ex === 'object') {
      const level = String(ex.level || '').toUpperCase()
      const offset =
        ex.offset_ms !== undefined && ex.offset_ms !== null && Number.isFinite(Number(ex.offset_ms))
          ? `+${Math.round(Number(ex.offset_ms))} ms`
          : ex.ts || ''
      const alias = ex.alias || ex.node_id || ''
      const phase = ex.phase || ''
      const msg = ex.message ?? ex.msg ?? (ex.detail !== undefined ? formatLogDetail(ex.detail) : formatLogDetail(ex))
      const parts: string[] = []
      if (offset) parts.push(`[${offset}]`)
      if (level) parts.push(`[${level}]`)
      if (alias) parts.push(`[${alias}]`)
      if (phase) parts.push(`[${phase}]`)
      out.push({ text: maskSensitiveText(parts.join(' ') + (parts.length ? ' ' : '') + String(msg ?? '')), raw: ex })
      return
    }
    out.push({ text: maskSensitiveText(String(ex)), raw: ex })
  })
  return out
}

/** 选取关键日志行（错误 -> 警告 -> 末尾；优先合并 failure.log_excerpts）。 */
export function pickKeyLogLines(logs: V3LogEntry[], failure?: V3FailureItem | null, max = 10): V3LogEntry[] {
  const list = Array.isArray(logs) ? logs : []
  if (!list.length) return []
  const limit = Math.max(1, max)
  const picked: V3LogEntry[] = []
  const seen = new Set<string>()
  const keyOf = (e: V3LogEntry) => `${e?.alias || e?.node_id || ''}|${e?.message || ''}`
  const add = (e: V3LogEntry | null | undefined) => {
    if (!e || picked.length >= limit) return
    const key = keyOf(e)
    if (seen.has(key)) return
    seen.add(key)
    picked.push(e)
  }
  const excerpts: any[] = Array.isArray(failure?.log_excerpts) ? failure.log_excerpts! : []
  excerpts.forEach((ex: any) => {
    if (ex && typeof ex === 'object' && (ex.message || ex.msg)) add(ex as V3LogEntry)
  })
  list.filter((e) => normalizeLogLevel(e?.level) === 'error').forEach(add)
  list.filter((e) => normalizeLogLevel(e?.level) === 'warn').forEach(add)
  list.slice(-4).forEach(add)
  if (!picked.length) list.slice(0, limit).forEach(add)
  const anyOffset = picked.some((e) => e?.offset_ms !== undefined && e?.offset_ms !== null)
  if (anyOffset) {
    picked.sort((a, b) => {
      const ao = Number(a?.offset_ms)
      const bo = Number(b?.offset_ms)
      return (Number.isFinite(ao) ? ao : Number.MAX_SAFE_INTEGER) - (Number.isFinite(bo) ? bo : Number.MAX_SAFE_INTEGER)
    })
  }
  return picked.slice(0, limit)
}

/* --------------------------- 8. 证据快照 SVG ---------------------------- */

export interface V3EvidenceSvgAssertion {
  passed: boolean
  text: string
}

export interface V3EvidenceSvgLogLine {
  offset: string
  level: 'error' | 'warn' | 'info' | 'debug'
  levelLabel: string
  alias: string
  phase: string
  message: string
}

export interface V3EvidenceSvgModel {
  projectName: string
  caseCode: string
  caseTitle: string
  nodeAlias: string
  opName: string
  rowLabel: string
  traceId: string
  capturedAt: string
  operator: string
  envName: string
  requestMethod: string
  requestUrl: string
  responseStatus: number
  failureCategory: V3FailureCategory
  failureCategoryLabel: string
  failureReason: string
  confidenceLabel: string
  assertions: V3EvidenceSvgAssertion[]
  assertionsTotal: number
  assertionsFailed: number
  logLines: V3EvidenceSvgLogLine[]
  totalLogs: number
  captureLogs: boolean | null
  generatedAt: string
  durationText: string
  runStatusLabel: string
}

export function buildEvidenceSvgModel(core: V3EvidenceCore): V3EvidenceSvgModel {
  const assertions: V3EvidenceSvgAssertion[] = core.assertions
    .slice()
    .sort((a, b) => Number(a.passed) - Number(b.passed))
    .slice(0, 5)
    .map((a) => ({ passed: a.passed, text: a.text }))
  const logLines: V3EvidenceSvgLogLine[] = core.keyLogs.slice(0, 10).map((entry) => {
    const meta = logLevelMeta(entry.level)
    return {
      offset: formatLogOffset(entry),
      level: meta.key,
      levelLabel: meta.label,
      alias: String(entry.alias || entry.node_id || ''),
      phase: entry.phase ? formatLogPhase(entry.phase) : '',
      message: compactText(entry.message ?? '', 420),
    }
  })
  return {
    projectName: core.projectName,
    caseCode: core.caseCode,
    caseTitle: core.caseTitle,
    nodeAlias: core.nodeAlias,
    opName: core.opName,
    rowLabel: core.rowLabel,
    traceId: core.traceId,
    capturedAt: core.capturedAt,
    operator: core.operator,
    envName: core.baseUrl ? `${core.envName}（${core.baseUrl}）` : core.envName,
    requestMethod: core.requestMethod,
    requestUrl: core.requestUrl,
    responseStatus: core.responseStatus,
    failureCategory: core.category,
    failureCategoryLabel: core.categoryLabel,
    failureReason: core.failureReason,
    confidenceLabel: core.confidenceLabel,
    assertions,
    assertionsTotal: core.assertions.length,
    assertionsFailed: core.assertionsFailed,
    logLines,
    totalLogs: core.logs.length,
    captureLogs: core.meta.capture_logs === undefined ? null : core.meta.capture_logs,
    generatedAt: core.generatedAt,
    durationText: core.durationText,
    runStatusLabel: (core.run?.run_meta?.mock_scenes?.length?'Mock · ':'') + (core.run?.status === 'passed' ? '运行通过' : core.run?.status === 'failed' ? '运行失败' : String(core.run?.status || '—')),
  }
}

const SVG_W = 1120
const SVG_PAD = 36
const SVG_CONTENT_W = SVG_W - SVG_PAD * 2
const SVG_FONT = "'Microsoft YaHei', 'PingFang SC', 'Noto Sans SC', 'Segoe UI', Arial, sans-serif"
const SVG_MONO = "'JetBrains Mono', Consolas, 'Courier New', monospace"

const SVG_CATEGORY_COLORS: Record<V3FailureCategory, { fg: string; bg: string; border: string }> = {
  functional_bug: { fg: '#b91c1c', bg: '#fee2e2', border: '#fca5a5' },
  data_error: { fg: '#b45309', bg: '#fef3c7', border: '#fcd34d' },
  configuration_error: { fg: '#6d28d9', bg: '#ede9fe', border: '#c4b5fd' },
  environment_error: { fg: '#0369a1', bg: '#e0f2fe', border: '#7dd3fc' },
  expected_failure_mismatch: { fg: '#c2410c', bg: '#ffedd5', border: '#fdba74' },
  unknown: { fg: '#475569', bg: '#e2e8f0', border: '#cbd5e1' },
}

function escapeXml(value: any): string {
  return String(value ?? '')
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;')
    .replace(/'/g, '&apos;')
}

function isWideChar(code: number): boolean {
  return (
    (code >= 0x1100 && code <= 0x115f) ||
    (code >= 0x2e80 && code <= 0xa4cf) ||
    (code >= 0xac00 && code <= 0xd7a3) ||
    (code >= 0xf900 && code <= 0xfaff) ||
    (code >= 0xfe30 && code <= 0xfe4f) ||
    (code >= 0xff00 && code <= 0xff60) ||
    (code >= 0xffe0 && code <= 0xffe6) ||
    (code >= 0x20000 && code <= 0x3fffd)
  )
}

function charWidth(ch: string, fontSize: number, mono: boolean): number {
  const code = ch.codePointAt(0) || 0
  if (isWideChar(code)) return fontSize
  return fontSize * (mono ? 0.6 : 0.56)
}

function approxTextWidth(text: string, fontSize: number, mono = false): number {
  let w = 0
  for (const ch of String(text ?? '')) w += charWidth(ch, fontSize, mono)
  return w
}

/** 单行截断（按像素估算）。 */
function truncateByWidth(text: any, maxWidth: number, fontSize: number, mono = false): string {
  const s = String(text ?? '')
    .replace(/\s+/g, ' ')
    .trim()
  if (!s) return ''
  if (approxTextWidth(s, fontSize, mono) <= maxWidth) return s
  let out = ''
  let w = 0
  const budget = Math.max(0, maxWidth - fontSize)
  for (const ch of s) {
    const cw = charWidth(ch, fontSize, mono)
    if (w + cw > budget) break
    out += ch
    w += cw
  }
  return out + '…'
}

/** 多行折行（按像素估算，超出 maxLines 时末行加省略号）。 */
function wrapByWidth(text: any, maxWidth: number, fontSize: number, maxLines: number, mono = false): string[] {
  const s = String(text ?? '').replace(/\r\n/g, '\n')
  const out: string[] = []
  let truncated = false
  const paras = s.split('\n')
  for (const para of paras) {
    if (out.length >= maxLines) {
      truncated = true
      break
    }
    if (!para) {
      out.push('')
      continue
    }
    let cur = ''
    let curW = 0
    for (const ch of para) {
      const cw = charWidth(ch, fontSize, mono)
      if (curW + cw > maxWidth && cur) {
        out.push(cur)
        cur = ''
        curW = 0
        if (out.length >= maxLines) {
          truncated = true
          break
        }
      }
      cur += ch
      curW += cw
    }
    if (truncated) break
    if (cur) out.push(cur)
  }
  if (out.length > maxLines) {
    out.length = maxLines
    truncated = true
  }
  if (truncated) {
    let last = out[maxLines - 1] || ''
    while (last && approxTextWidth(last + '…', fontSize, mono) > maxWidth) last = last.slice(0, -1)
    out[maxLines - 1] = last + '…'
  }
  return out
}

/** 生成「运行现场证据快照」SVG 字符串（无 emoji、无外部资源、已脱敏）。 */
export function buildEvidenceSvgFromModel(model: V3EvidenceSvgModel): string {
  const parts: string[] = []
  const W = SVG_W
  const X = SVG_PAD
  const contentW = SVG_CONTENT_W
  const catColors = SVG_CATEGORY_COLORS[model.failureCategory] || SVG_CATEGORY_COLORS.unknown
  let y = 0
  const add = (markup: string) => parts.push(markup)

  /* ---------- header ---------- */
  const headerH = 108
  add(`<path d="M18 0 H${W - 18} A18 18 0 0 1 ${W} 18 V${headerH} H0 V18 A18 18 0 0 1 18 0 Z" fill="url(#evg-header)"/>`)
  add(`<rect x="${X}" y="30" width="4" height="48" rx="2" fill="#818cf8"/>`)
  add(`<text x="${X + 16}" y="52" font-family="${SVG_FONT}" font-size="25" font-weight="700" fill="#ffffff">运行现场证据快照</text>`)
  add(`<text x="${X + 16}" y="75" font-family="${SVG_FONT}" font-size="10.5" fill="#94a3b8" letter-spacing="1.4">V3.1 EVIDENCE SNAPSHOT · 自动生成 · 已脱敏</text>`)
  const chipText = model.failureCategoryLabel || '待人工研判'
  const chipFont = 12.5
  const chipW = Math.min(330, approxTextWidth(chipText, chipFont) + 30)
  const chipX = W - X - chipW
  add(`<rect x="${chipX}" y="27" width="${chipW}" height="28" rx="14" fill="${catColors.bg}" stroke="${catColors.border}"/>`)
  add(`<text x="${chipX + chipW / 2}" y="45.5" text-anchor="middle" font-family="${SVG_FONT}" font-size="${chipFont}" font-weight="700" fill="${catColors.fg}">${escapeXml(chipText)}</text>`)
  const statusText = `${model.runStatusLabel}${model.confidenceLabel ? ' · 置信度 ' + model.confidenceLabel : ''}`
  add(`<text x="${W - X}" y="76" text-anchor="end" font-family="${SVG_FONT}" font-size="11" fill="#cbd5e1">${escapeXml(statusText)}</text>`)

  y = headerH + 24

  /* ---------- meta rows ---------- */
  const drawMetaRow = (items: Array<{ label: string; value: string; frac: number }>) => {
    const gap = 22
    const total = items.reduce((s, it) => s + it.frac, 0) || 1
    const usable = contentW - gap * (items.length - 1)
    let cx = X
    for (const it of items) {
      const iw = (usable * it.frac) / total
      add(`<text x="${cx}" y="${y + 10}" font-family="${SVG_FONT}" font-size="9.5" font-weight="700" fill="#64748b" letter-spacing="0.8">${escapeXml(it.label)}</text>`)
      add(`<text x="${cx}" y="${y + 29}" font-family="${SVG_FONT}" font-size="12.5" font-weight="500" fill="#0f172a">${escapeXml(truncateByWidth(it.value, iw, 12.5))}</text>`)
      cx += iw + gap
    }
    y += 44
  }
  const nodeText = model.nodeAlias
    ? `${model.nodeAlias}${model.opName && model.opName !== model.nodeAlias ? ' · ' + model.opName : ''}`
    : '—'
  drawMetaRow([
    { label: '项目', value: model.projectName, frac: 0.28 },
    { label: '用例', value: `${model.caseCode} · ${model.caseTitle}`, frac: 0.44 },
    { label: '节点', value: nodeText, frac: 0.28 },
  ])
  drawMetaRow([
    { label: 'TRACE ID', value: model.traceId || '—', frac: 0.36 },
    { label: '捕获时间', value: model.capturedAt, frac: 0.31 },
    { label: '操作人', value: model.operator, frac: 0.17 },
    { label: '耗时', value: model.durationText, frac: 0.16 },
  ])
  drawMetaRow([
    { label: '运行环境', value: model.envName, frac: 0.44 },
    { label: 'HTTP 状态', value: model.responseStatus ? `HTTP ${model.responseStatus}` : '无响应状态', frac: 0.18 },
    { label: '失败行', value: model.rowLabel, frac: 0.20 },
    { label: '执行日志', value: model.captureLogs === false ? '本次未开启提取' : `${model.totalLogs} 条`, frac: 0.18 },
  ])
  y += 4
  add(`<line x1="${X}" y1="${y}" x2="${W - X}" y2="${y}" stroke="#e2e8f0" stroke-width="1"/>`)
  y += 20

  /* ---------- failure reason ---------- */
  const sectionTitle = (text: string, rightText = '') => {
    add(`<text x="${X}" y="${y + 11}" font-family="${SVG_FONT}" font-size="11" font-weight="700" fill="#475569" letter-spacing="1.2">${escapeXml(text)}</text>`)
    if (rightText) {
      add(`<text x="${W - X}" y="${y + 11}" text-anchor="end" font-family="${SVG_FONT}" font-size="10.5" fill="#64748b">${escapeXml(rightText)}</text>`)
    }
    y += 22
  }
  sectionTitle('失败研判', model.confidenceLabel ? `置信度 ${model.confidenceLabel}` : '')
  const reasonLines = wrapByWidth(model.failureReason || '未提供失败原因', contentW - 30, 12.5, 4)
  const reasonBoxH = reasonLines.length * 19 + 20
  add(`<rect x="${X}" y="${y}" width="${contentW}" height="${reasonBoxH}" rx="10" fill="${catColors.bg}" stroke="${catColors.border}"/>`)
  add(`<rect x="${X}" y="${y}" width="4" height="${reasonBoxH}" rx="2" fill="${catColors.fg}"/>`)
  reasonLines.forEach((line, i) => {
    add(`<text x="${X + 16}" y="${y + 25 + i * 19}" font-family="${SVG_FONT}" font-size="12.5" fill="${catColors.fg}" font-weight="500">${escapeXml(line)}</text>`)
  })
  y += reasonBoxH + 20

  /* ---------- assertions ---------- */
  const assertionRight =
    model.assertionsTotal > 0
      ? `${model.assertionsFailed} 条未通过 / 共 ${model.assertionsTotal} 条${model.assertionsTotal > model.assertions.length ? '（展示前 ' + model.assertions.length + ' 条）' : ''}`
      : '无断言记录'
  sectionTitle('断言摘要', assertionRight)
  if (!model.assertions.length) {
    add(`<text x="${X}" y="${y + 12}" font-family="${SVG_FONT}" font-size="12" fill="#64748b">本次失败未记录断言明细，请结合响应、失败原因与关键日志定位。</text>`)
    y += 28
  } else {
    for (const a of model.assertions) {
      const fill = a.passed ? '#f0fdf4' : '#fef2f2'
      const stroke = a.passed ? '#bbf7d0' : '#fecaca'
      const fg = a.passed ? '#15803d' : '#b91c1c'
      const badgeText = a.passed ? '通过' : '未通过'
      const badgeW = 44
      const lines = wrapByWidth(a.text, contentW - badgeW - 14, 12, 2)
      const blockH = Math.max(24, lines.length * 17 + 8)
      add(`<rect x="${X}" y="${y}" width="${contentW}" height="${blockH}" rx="8" fill="${fill}" stroke="${stroke}"/>`)
      add(`<rect x="${X + 10}" y="${y + 5}" width="${badgeW}" height="16" rx="8" fill="${fg}"/>`)
      add(`<text x="${X + 10 + badgeW / 2}" y="${y + 16.5}" text-anchor="middle" font-family="${SVG_FONT}" font-size="9.5" font-weight="700" fill="#ffffff">${badgeText}</text>`)
      lines.forEach((line, li) => {
        add(`<text x="${X + 10 + badgeW + 8}" y="${y + 17 + li * 17}" font-family="${SVG_FONT}" font-size="12" fill="#0f172a">${escapeXml(line)}</text>`)
      })
      y += blockH + 6
    }
    y += 8
  }

  /* ---------- key logs ---------- */
  const logRight = `关键日志 ${model.logLines.length} 条 / 共 ${model.totalLogs} 条`
  sectionTitle('关键执行日志', logRight)
  if (!model.logLines.length) {
    const emptyText =
      model.captureLogs === false
        ? '本次未开启执行日志提取（capture_logs=false），未采集过程日志。'
        : '本次运行未采集到可展示的执行日志（旧记录或采集为空）。'
    add(`<rect x="${X}" y="${y}" width="${contentW}" height="40" rx="9" fill="#f8fafc" stroke="#e2e8f0"/>`)
    add(`<text x="${X + 14}" y="${y + 25}" font-family="${SVG_FONT}" font-size="11.5" fill="#64748b">${escapeXml(emptyText)}</text>`)
    y += 50
  } else {
    const logFont = 10.5
    const logW = contentW - 28
    const rendered: Array<{ text: string; level: V3EvidenceSvgLogLine['level'] }> = []
    for (const entry of model.logLines) {
      const prefixParts: string[] = [`[${entry.offset}]`, `[${entry.levelLabel}]`]
      if (entry.alias) prefixParts.push(`[${entry.alias}]`)
      if (entry.phase) prefixParts.push(`[${entry.phase}]`)
      const full = `${prefixParts.join(' ')} ${entry.message || ''}`
      const wrapped = wrapByWidth(full, logW, logFont, 2, true)
      for (const line of wrapped) rendered.push({ text: line, level: entry.level })
      if (rendered.length >= 24) break
    }
    const clipped = rendered.slice(0, 24)
    const boxH = clipped.length * 16 + 22
    add(`<rect x="${X}" y="${y}" width="${contentW}" height="${boxH}" rx="9" fill="#f8fafc" stroke="#e2e8f0"/>`)
    const levelColor: Record<string, string> = { error: '#b91c1c', warn: '#b45309', info: '#334155', debug: '#64748b' }
    clipped.forEach((line, i) => {
      add(`<text x="${X + 14}" y="${y + 20 + i * 16}" font-family="${SVG_MONO}" font-size="${logFont}" fill="${levelColor[line.level] || '#334155'}" xml:space="preserve">${escapeXml(line.text)}</text>`)
    })
    y += boxH + 6
    if (model.totalLogs > model.logLines.length || rendered.length > clipped.length) {
      add(`<text x="${X}" y="${y + 12}" font-family="${SVG_FONT}" font-size="10" fill="#64748b">… 其余日志请查看工作台「执行日志」或缺陷证据 JSON（共 ${model.totalLogs} 条）。</text>`)
      y += 20
    }
    y += 8
  }

  /* ---------- footer ---------- */
  y += 6
  add(`<line x1="${X}" y1="${y}" x2="${W - X}" y2="${y}" stroke="#e2e8f0" stroke-width="1"/>`)
  add(`<text x="${X}" y="${y + 21}" font-family="${SVG_FONT}" font-size="10" fill="#94a3b8">QA-xx-Platform · V3 自动化测试工作台 · 自动生成证据快照，仅含脱敏摘要</text>`)
  add(`<text x="${W - X}" y="${y + 21}" text-anchor="end" font-family="${SVG_FONT}" font-size="10" fill="#94a3b8">生成时间 ${escapeXml(model.generatedAt)} · 长文本已截断</text>`)
  y += 34

  const H = Math.max(420, Math.ceil(y))
  const head = `<svg xmlns="http://www.w3.org/2000/svg" width="${W}" height="${H}" viewBox="0 0 ${W} ${H}" role="img" aria-label="运行现场证据快照">`
  const defs = '<defs><linearGradient id="evg-header" x1="0" y1="0" x2="1" y2="1"><stop offset="0%" stop-color="#0f172a"/><stop offset="100%" stop-color="#1e293b"/></linearGradient></defs>'
  const backdrop = `<rect x="0.5" y="0.5" width="${W - 1}" height="${H - 1}" rx="18" fill="#ffffff" stroke="#dbe4f0"/>`
  return [head, defs, backdrop, ...parts, '</svg>'].join('\n')
}

export function buildEvidenceSvg(input: BuildV3EvidenceInput = {}): string {
  return buildEvidenceSvgFromModel(buildEvidenceSvgModel(resolveV3EvidenceCore(input)))
}

/** SVG 字符串 -> data URL（UTF-8 百分号编码，支持中文）。 */
export function svgToDataUrl(svg: string): string {
  return 'data:image/svg+xml;charset=utf-8,' + encodeURIComponent(String(svg ?? ''))
}

/* ---------------------- 9. V3 -> V2 EvidenceSnapshot -------------------- */

export const MAX_EVIDENCE_LOGS = 500

export function buildV3EvidenceFromCore(core: V3EvidenceCore, screenshots: EvidenceScreenshot[] = []): EvidenceSnapshot {
  const rawFailure: V3FailureItem | null = core.failure || null
  const storedLogs = core.logs.slice(0, MAX_EVIDENCE_LOGS)
  const evidence: EvidenceSnapshot = {
    capturedAt: core.capturedAt,
    envName:
      core.baseUrl && core.envName && core.envName !== '—'
        ? `${core.envName} (${core.baseUrl})`
        : core.envName,
    modulePath: core.modulePath,
    caseCode: core.caseCode,
    caseTitle: core.caseTitle,
    apiName: core.opName || core.caseTitle,
    requestMethod: core.requestMethod,
    requestUrl: core.requestUrl,
    requestHeaders: core.requestHeaders,
    requestBody: core.requestBody,
    responseStatus: core.responseStatus,
    responseBody: core.responseBody,
    assertionDiff: core.assertionDiff,
    sqlEvidence: core.sqlEvidence,
    source: 'v3',
    ui: core.node?.ui,
    v3RunId: core.run?.id ?? null,
    v3CaseId: String(core.caseData?.id || core.run?.case_id || ''),
    v3NodeId: String(core.failure?.node_id || core.node?.node_id || ''),
    v3NodeAlias: core.nodeAlias || '',
    v3NodeOpName: core.opName || '',
    failureCategory: core.category,
    failureCategoryLabel: core.categoryLabel,
    failureReason: core.failureReason,
    v3Failure: rawFailure ? (maskSensitiveValue(rawFailure) as Record<string, any>) : undefined,
    v3Assertions: core.assertions.map((a) => ({
      passed: a.passed,
      type: a.type,
      label: a.label,
      expr: a.expr,
      operator: a.operator,
      expected: a.expected,
      actual: a.actual,
      message: a.message,
    })),
    logs: storedLogs,
    logsTotal: core.logs.length,
    screenshots,
    runMeta: {
      row_index: core.row?.row_index ?? core.failure?.row_index,
      attempt: core.node?.attempt_count,
      mock_scenes: core.run?.run_meta?.mock_scenes || [],
      trace_id: core.traceId,
      actor_id: core.meta.actor_id ?? null,
      actor_name: core.operator,
      trigger: core.meta.trigger || '',
      env_name: core.envName,
      base_url: core.baseUrl,
      mode: core.meta.mode || core.run?.mode || '',
      started_at: core.startedAt,
      finished_at: core.finishedAt,
      capture_logs: core.meta.capture_logs ?? null,
      run_id: core.run?.id ?? null,
      run_status: core.run?.status || '',
      duration_ms: core.durationMs,
    },
    userInfo: core.userInfo,
  }
  return evidence
}

export interface V3EvidenceBundle {
  core: V3EvidenceCore
  model: V3EvidenceSvgModel
  svg: string
  snapshotDataUrl: string
  screenshot: EvidenceScreenshot
  evidence: EvidenceSnapshot
}

/** 一次性生成：上下文 + SVG + data URL + 截图证据 + V2 EvidenceSnapshot。 */
export function buildV3EvidenceBundle(input: BuildV3EvidenceInput = {}): V3EvidenceBundle {
  const core = resolveV3EvidenceCore(input)
  const model = buildEvidenceSvgModel(core)
  const svg = buildEvidenceSvgFromModel(model)
  const snapshotDataUrl = svgToDataUrl(svg)
  const screenshot: EvidenceScreenshot = {
    label: '运行现场证据快照',
    mime: 'image/svg+xml',
    dataUrl: snapshotDataUrl,
  }
  const screenshots: EvidenceScreenshot[] = [screenshot, ...(input.screenshots || [])]
  const evidence = buildV3EvidenceFromCore(core, screenshots)
  return { core, model, svg, snapshotDataUrl, screenshot, evidence }
}

export function buildV3Evidence(input: BuildV3EvidenceInput = {}): EvidenceSnapshot {
  return buildV3EvidenceBundle(input).evidence
}

/** 缺陷详情证据 JSON 展示：保留完整证据，仅把超长 SVG data URL 替换为可读占位（V2 证据原样返回）。 */
export function formatEvidenceJsonForDisplay(evidence: any): string {
  try {
    if (!evidence || typeof evidence !== 'object') return JSON.stringify(evidence ?? null, null, 2)
    if (!isV3EvidenceSnapshot(evidence)) return JSON.stringify(evidence, null, 2)
    const clone: Record<string, any> = { ...evidence }
    if (Array.isArray(clone.screenshots)) {
      clone.screenshots = clone.screenshots.map((shot: any) => ({
        label: shot?.label || '运行现场证据快照',
        mime: shot?.mime || 'image/svg+xml',
        dataUrl: `[data URL 已省略，约 ${Math.max(1, Math.round(String(shot?.dataUrl || '').length / 1024))} KB；见上方「现场证据快照」]`,
      }))
    }
    return JSON.stringify(clone, null, 2)
  } catch {
    return String(evidence)
  }
}
