import type { V3Case, V3Edge, V3Interface, V3Module, V3Node, V3Row } from '@/stores/v3Workspace'

export const V3_NODE_W = 184
export const V3_NODE_H = 100
export const V3_NODE_GAP_X = 26
export const V3_NODE_GAP_Y = 28

export interface EffectiveConfig {
  method: string
  path: string
  headers: Record<string, any>
  query: Record<string, any>
  body: any
  body_type: string
  assertions: any[]
  extractors: any[]
}

const VAR_RE = /\{\{\s*([^{}]+?)\s*\}\}/g
const DATA_RE = /\{\{\s*data\.([A-Za-z0-9_\-]+)\s*\}\}/g
const NODE_RE = /\{\{\s*nodes\.([A-Za-z0-9_\-]+)\.([A-Za-z0-9_\-]+)\s*\}\}/g
const DYN_DIGITS_RE = /\{\{\s*\$random_digits\(\s*(\d{1,4})\s*\)\s*\}\}/g

export function effectiveNodeConfig(node: V3Node, iface?: V3Interface | null): EffectiveConfig {
  const o: any = node.nodeType ? {body:node.config?.bindings} : node.overrides || {}
  const base: any = iface || {}
  const pairs = new Map<string,[string,any]>()
  for (const layer of [base.headers,o.headers]) for(const pair of Object.entries(layer || {})) pairs.set(pair[0].toLowerCase(),pair)
  for (const key of o.remove_headers || []) pairs.delete(key.toLowerCase())
  const headers = Object.fromEntries(pairs.values())
  const query = { ...(base.query || {}), ...(o.query || {}) }
  for (const key of o.remove_query || []) delete query[key]
  const path = Object.prototype.hasOwnProperty.call(o, 'path') ? o.path : base.path || ''
  const body = Object.prototype.hasOwnProperty.call(o, 'body') ? o.body : base.body
  const assertions = Object.prototype.hasOwnProperty.call(o, 'assertions') ? o.assertions : base.assertions || []
  const extractors = Object.prototype.hasOwnProperty.call(o, 'extractors') ? o.extractors : base.extractors || []
  return {
    method: String(o.method || base.method || 'GET').toUpperCase(),
    path: String(path || ''),
    headers,
    query,
    body,
    body_type: String(base.body_type || 'json').toLowerCase(),
    assertions: Array.isArray(assertions) ? assertions : [],
    extractors: Array.isArray(extractors) ? extractors : [],
  }
}

export function collectDataFieldsFromConfig(cfg: EffectiveConfig): string[] {
  const fields = new Set<string>()
  const scan = (value: any) => {
    if (typeof value === 'string') {
      let m: RegExpExecArray | null
      DATA_RE.lastIndex = 0
      while ((m = DATA_RE.exec(value))) fields.add(m[1])
    } else if (Array.isArray(value)) {
      value.forEach(scan)
    } else if (value && typeof value === 'object') {
      Object.values(value).forEach(scan)
    }
  }
  ;[cfg.path, cfg.headers, cfg.query, cfg.body, cfg.assertions, cfg.extractors].forEach(scan)
  return Array.from(fields).sort()
}

export function collectCaseDataFields(caseObj: V3Case | null | undefined, interfacesById: Record<string, V3Interface>): string[] {
  if (!caseObj) return []
  const fields = new Set<string>()
  for (const node of caseObj.orchestration?.nodes || []) {
    if (node.disabled) continue
    const iface = interfacesById[node.interface_id]
    for(const rule of node.config?.lookup?.rules||[]){
      if(rule.via==='row'&&rule.key)fields.add(rule.key.split('.')[0])
    }
    collectDataFieldsFromConfig(effectiveNodeConfig(node, iface)).forEach((f) => fields.add(f))
  }
  return Array.from(fields).sort()
}

export function collectNodeRefs(value: any): string[] {
  const refs: string[] = []
  const scan = (v: any) => {
    if (typeof v === 'string') {
      let m: RegExpExecArray | null
      NODE_RE.lastIndex = 0
      while ((m = NODE_RE.exec(v))) refs.push(m[1])
    } else if (Array.isArray(v)) {
      v.forEach(scan)
    } else if (v && typeof v === 'object') {
      Object.values(v).forEach(scan)
    }
  }
  scan(value)
  return refs
}

export function renderDynamicPreview(value: string): string {
  return String(value ?? '').replace(DYN_DIGITS_RE, (_m, n) => {
    const len = Math.max(1, Math.min(Number(n) || 8, 32))
    let s = ''
    for (let i = 0; i < len; i++) s += Math.floor(Math.random() * 10)
    return s
  })
}

export function extractPlaceholders(value: any, prefix = ''): string[] {
  const out: string[] = []
  const scan = (v: any) => {
    if (typeof v === 'string') {
      const re = new RegExp(VAR_RE.source, 'g')
      let m: RegExpExecArray | null
      while ((m = re.exec(v))) out.push(prefix + m[1].trim())
    } else if (Array.isArray(v)) v.forEach(scan)
    else if (v && typeof v === 'object') Object.values(v).forEach(scan)
  }
  scan(value)
  return Array.from(new Set(out))
}

export interface NodeStatusMeta {
  key: string
  label: string
  className: string
  dot: string
}

export const NODE_STATUS_META: Record<string, NodeStatusMeta> = {
  idle: { key: 'idle', label: '待运行', className: 'st-idle', dot: '#94a3b8' },
  running: { key: 'running', label: '运行中', className: 'st-running', dot: '#3b82f6' },
  retrying: { key: 'retrying', label: '重试中', className: 'st-retrying', dot: '#6366f1' },
  passed: { key: 'passed', label: '通过', className: 'st-passed', dot: '#16a34a' },
  failed: { key: 'failed', label: '失败', className: 'st-failed', dot: '#dc2626' },
  skipped: { key: 'skipped', label: '跳过', className: 'st-skipped', dot: '#94a3b8' },
  disabled: { key: 'disabled', label: '已禁用', className: 'st-disabled', dot: '#64748b' },
}

export function nodeRunStatus(run: any, rowIndex: number, nodeId: string): string {
  if (!run) return 'idle'
  const rows = run.results || []
  const row = rows[Math.min(Math.max(rowIndex, 0), Math.max(rows.length - 1, 0))]
  if (!row) return 'idle'
  const nr = (row.node_results || []).find((n: any) => n.node_id === nodeId)
  if (!nr) return 'idle'
  if (nr.status === 'passed') return 'passed'
  if (nr.status === 'failed') return 'failed'
  if (nr.status === 'skipped') return 'skipped'
  return 'idle'
}

export function nodeResultFromRun(run: any, rowIndex: number, nodeId: string): any | null {
  if (!run) return null
  const rows = run.results || []
  const row = rows[Math.min(Math.max(rowIndex, 0), Math.max(rows.length - 1, 0))]
  if (!row) return null
  return (row.node_results || []).find((n: any) => n.node_id === nodeId) || null
}

export function expectsFailure(node: V3Node, iface?: V3Interface | null): boolean {
  if (node.expected_failure) return true
  const cfg = effectiveNodeConfig(node, iface)
  return (cfg.assertions || []).some(
    (a: any) => String(a?.type || '').toLowerCase() === 'status_code' && Number(a?.expected) >= 400,
  )
}

export function interfaceDebugWarnings(caseObj: V3Case | null | undefined, ifaces: Record<string, V3Interface>): string[] {
  if (!caseObj) return []
  const seen = new Set<string>()
  const warnings: string[] = []
  for (const n of (caseObj.orchestration?.nodes || []).filter((x) => !x.disabled)) {
    const iface = ifaces[n.interface_id]
    if (!iface) continue
    const st = iface.debug_status || 'undebugged'
    const key = iface.id
    if (st !== 'debugged' && !seen.has(key)) {
      seen.add(key)
      warnings.push(st === 'needs_debug' ? `${iface.op_name}（需重新调试）` : `${iface.op_name}（未调试）`)
    }
  }
  return warnings
}

export interface RowValidation {
  invalidRowIds: string[]
  missingByRow: Record<string, string[]>
  fields: string[]
}

export function validateRows(caseObj: V3Case | null | undefined, ifaces: Record<string, V3Interface>): RowValidation {
  const fields = collectCaseDataFields(caseObj, ifaces)
  const invalidRowIds: string[] = []
  const missingByRow: Record<string, string[]> = {}
  if (!caseObj) return { invalidRowIds, missingByRow, fields }
  const optional=new Set<string>()
  const required=new Set<string>()
  for(const node of caseObj.orchestration?.nodes||[]){
    if(node.disabled)continue
    collectDataFieldsFromConfig(effectiveNodeConfig(node,ifaces[node.interface_id])).forEach(f=>required.add(f))
    for(const rule of node.config?.lookup?.rules||[])if(rule.via==='row'&&rule.key)(rule.optional?optional:required).add(rule.key.split('.')[0])
  }
  const ds = caseObj.dataset || {}
  if ((ds.mode || 'static') === 'dynamic') return { invalidRowIds, missingByRow, fields }
  for (const row of ds.rows || []) {
    if (!row.enabled) continue
    const values = row.values || {}
    const missing = fields.filter(f=>!optional.has(f)||required.has(f)).filter((f) => values[f] === undefined || values[f] === null || String(values[f]).trim() === '')
    if (missing.length) {
      invalidRowIds.push(row.id)
      missingByRow[row.id] = missing
    }
  }
  return { invalidRowIds, missingByRow, fields }
}

export function isDagEdgeValid(nodes: V3Node[], edges: V3Edge[], source: string, target: string): { ok: boolean; reason?: string } {
  if (!source || !target) return { ok: false, reason: '缺少连线端点' }
  if (source === target) return { ok: false, reason: '不允许节点自环' }
  if (edges.some((e) => e.source === source && e.target === target)) return { ok: false, reason: '这条连线已存在' }
  // Adding source -> target creates a cycle if target can already reach source
  const adj: Record<string, string[]> = {}
  for (const e of edges) {
    if (!adj[e.source]) adj[e.source] = []
    adj[e.source].push(e.target)
  }
  const stack = [target]
  const seen = new Set<string>()
  while (stack.length) {
    const cur = stack.pop() as string
    if (cur === source) return { ok: false, reason: '该连线会形成环，请调整依赖关系' }
    if (seen.has(cur)) continue
    seen.add(cur)
    ;(adj[cur] || []).forEach((nxt) => stack.push(nxt))
  }
  return { ok: true }
}

export function statusLabel(status: string): string {
  const map: Record<string, string> = {
    not_started: '未开始',
    orchestrating: '编排中',
    auto_passed: '自动化通过',
    manual_passed: '人工通过',
    blocked: '人工阻塞',
    failed: '失败',
  }
  return map[status] || status || '未开始'
}

export function statusClass(status: string, needsRetest = false): string {
  if (needsRetest) return 'is-needs-retest'
  const map: Record<string, string> = {
    not_started: 'is-not-started',
    orchestrating: 'is-orchestrating',
    auto_passed: 'is-auto-passed',
    manual_passed: 'is-manual-passed',
    blocked: 'is-blocked',
    failed: 'is-failed',
  }
  return map[status] || 'is-not-started'
}

export function caseStatusText(c: V3Case): string {
  if (c.needs_retest) return '需复测'
  return statusLabel(c.status)
}

export function formatDateTime(value?: string | null): string {
  if (!value) return '—'
  const d = new Date(value)
  if (Number.isNaN(d.getTime())) return value
  const pad = (n: number) => String(n).padStart(2, '0')
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())} ${pad(d.getHours())}:${pad(d.getMinutes())}:${pad(d.getSeconds())}`
}

export function formatShortDateTime(value?: string | null): string {
  if (!value) return '—'
  const d = new Date(value)
  if (Number.isNaN(d.getTime())) return value
  const pad = (n: number) => String(n).padStart(2, '0')
  return `${pad(d.getMonth() + 1)}-${pad(d.getDate())} ${pad(d.getHours())}:${pad(d.getMinutes())}`
}

export function formatMs(ms?: number | null): string {
  if (ms === undefined || ms === null) return '—'
  if (ms < 1000) return `${Math.round(ms)} ms`
  return `${(ms / 1000).toFixed(2)} s`
}

export function buildModuleTree(modules: V3Module[]): Array<V3Module & { children: V3Module[] }> {
  const roots = modules.filter((m) => !m.parent_id).sort((a, b) => (a.sort || 0) - (b.sort || 0))
  return roots.map((r) => ({
    ...r,
    children: modules.filter((m) => m.parent_id === r.id).sort((a, b) => (a.sort || 0) - (b.sort || 0)),
  }))
}

export function moduleLabel(modules: V3Module[], moduleId?: string | null): string {
  const m = modules.find((x) => x.id === moduleId)
  if (!m) return '未分组'
  const parent = m.parent_id ? modules.find((x) => x.id === m.parent_id) : null
  return parent ? `${parent.name} / ${m.name}` : m.name
}

export function cloneDeep<T>(value: T): T {
  return JSON.parse(JSON.stringify(value))
}

export function prettyJson(value: any): string {
  try {
    return JSON.stringify(value ?? null, null, 2)
  } catch {
    return String(value)
  }
}

export function safeParseJson(text: string): { ok: boolean; value?: any; error?: string } {
  try {
    return { ok: true, value: JSON.parse(text) }
  } catch (e: any) {
    return { ok: false, error: e?.message || 'JSON 解析失败' }
  }
}

export function typeIcon(method: string): string {
  return String(method || 'GET').toUpperCase()
}

export function moduleColor(moduleId?: string | null): string {
  const palette = ['#6366f1', '#0ea5e9', '#14b8a6', '#f59e0b', '#ec4899', '#8b5cf6', '#22c55e', '#ef4444']
  if (!moduleId) return palette[0]
  let sum = 0
  for (let i = 0; i < moduleId.length; i++) sum = (sum + moduleId.charCodeAt(i) * (i + 7)) % 9973
  return palette[sum % palette.length]
}
