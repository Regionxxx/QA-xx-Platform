import { defineStore } from 'pinia'
import { api } from '@/api/client'
import {
  cloneDeep,
  collectCaseDataFields,
  collectNodeRefs,
  isDagEdgeValid,
  validateRows,
  interfaceDebugWarnings,
} from '@/utils/v3'

export interface V3Module {
  owner?:string
  id: string
  name: string
  parent_id?: string | null
  sort?: number
}

export interface V3Interface {
  id: string
  op_name: string
  module_id?: string | null
  summary: string
  doc: string
  method: string
  path: string
  headers: Record<string, any>
  query: Record<string, any>
  transfer?: Record<string, any>
  body_type?: string
  body: any
  assertions: any[]
  extractors: any[]
  debug_status: string
  last_debug?: any
  created_at?: string
  updated_at?: string
  [key: string]: any
}

type Flow=V3Case['orchestration']
export function pairedIds(flow:Flow,selected:string[],whole=false){
 const ids=new Set(selected)
 for(const n of flow.nodes){
  if(!n.pairId||!ids.has(n.id))continue
  const key=n.pairId
  flow.nodes.filter(k=>k.pairId===key).forEach(k=>ids.add(k.id))
  if(whole){
   const seen=new Set([key])
   for(const id of seen){
    if(flow.nodes.find(k=>k.id===id)?.part==='logClose')continue
    for(const e of flow.edges)if(e.source===id)seen.add(e.target)
   }
   seen.forEach(k=>ids.add(k))
  }
 }
 return [...ids]
}
export function validPairs(flow:Flow){
 const nodes=new Map(flow.nodes.filter(n=>!n.part||n.config?.lookup||/^log[A-Z]/.test(n.part)).map(n=>[n.id,n]))
 if(!flow.nodes.some(n=>n.part==='logOpen'||n.part==='logClose'))return true
 const incoming=new Map([...nodes.keys()].map(id=>[id,0]))
 const children=new Map([...nodes.keys()].map(id=>[id,[] as string[]]))
 for(const e of flow.edges)if(nodes.has(e.source)&&nodes.has(e.target)){
  children.get(e.source)!.push(e.target)
  incoming.set(e.target,incoming.get(e.target)!+1)
 }
 const ready=[...nodes.keys()].filter(id=>!incoming.get(id))
 const region=new Map<string,string>(),closed=new Set<string>()
 for(const id of ready){
  const n=nodes.get(id)!
  let key=region.get(id)||''
  if(n.part==='logOpen'){
   if(key||n.pairId!==id)return false
   key=id
  }else if(n.part==='logClose'){
   if(!key||n.pairId!==key||closed.has(key))return false
   closed.add(key)
   key=''
  }
  if(key&&!children.get(id)!.length)return false
  for(const next of children.get(id)!){
   if(region.has(next)&&region.get(next)!==key)return false
   region.set(next,key)
   incoming.set(next,incoming.get(next)!-1)
   if(!incoming.get(next))ready.push(next)
  }
 }
 return ready.length===nodes.size
}

export interface V3Folder { id: string; name: string; parent_id: string | null }
export interface V3Mock {
  id: string; name: string; interface_id: string; status: number; headers: Record<string,string>
  body: unknown; version: number; delay: number; timeout: boolean
}
function remapLookup(config:any,aliases:Map<string,string>){
 if(!config)return
 const next=cloneDeep(config),cfg=next.lookup
 if(next.bindings)next.bindings=rewriteNodeRefs(next.bindings,aliases)
 function remap(s:string){const [alias,...tail]=(s||'').split('.');return [aliases.get(alias)||alias,...tail].join('.')}
 if(next.logRef)next.logRef=remap(next.logRef)
 if(cfg?.path)cfg.path=remap(cfg.path)
 for(const rule of cfg?.rules||[])if(rule.via==='node')rule.key=remap(rule.key)
 return next
}
export interface V3Node {
  nodeType?: 'UI_ACTION'
  pairId?: string
  part?: string
  config?:Record<string,any>
  components?: string[]
  mock_id?: string | null
  id: string
  interface_id: string
  alias: string
  x: number
  y: number
  disabled?: boolean
  overrides?: Record<string, any>
  delay_ms?: number
  retry_count?: number
  retry_interval_ms?: number
  expected_failure?: boolean
}

export interface V3Edge {
  id: string
  source: string
  target: string
}

export interface V3Row {
  id: string
  label?: string
  enabled: boolean
  values: Record<string, any>
}

export interface V3Case {
  conclusion_source?:string
  conclusion_time?:string
  owner?:string
  id: string
  title: string
  module_id?: string | null
  priority: string
  tags: string[]
  description: string
  precondition: string
  steps: string
  expected: string
  status: string
  needs_retest?: boolean
  needs_retest_reason?: string
  pass_sublabel?: string | null
  orchestration: { nodes: V3Node[]; edges: V3Edge[] }
  dataset: {
    mode: 'static' | 'dynamic' | string
    source_mode?: string
    rows: V3Row[]
    extraction?: { sql?: string; field_map?: Record<string, string> }
  }
  created_at?: string
  updated_at?: string
  created_by?: string
  last_run_id?: number | null
  last_run_at?: string | null
  last_run_mode?: string | null
  last_run_status?: string | null
  [key: string]: any
}

export interface V3Workspace {
  templates?:any[]
  folders?: V3Folder[]
  mocks?: V3Mock[]
  schema_version?: number
  project_id?: number
  modules: V3Module[]
  interfaces: V3Interface[]
  cases: V3Case[]
  meta?: Record<string, any>
}

export interface V3Clipboard {
  nodes: V3Node[]
  edges: V3Edge[]
  sourceCaseId: string
  sourceCaseTitle: string
}

let saveTimer: any = null
let activeSave: Promise<void> | null = null
let editCounter = 0
let uidCounter = 0

function uid(prefix: string): string {
  uidCounter += 1
  return `${prefix}-${Date.now().toString(36)}-${uidCounter.toString(36)}${Math.floor(Math.random() * 1296).toString(36)}`
}

function nowIso(): string {
  return new Date().toISOString()
}

function rewriteNodeRefs(value: any, aliasMap: Map<string, string>): any {
  if (typeof value === 'string') {
    let out = value
    aliasMap.forEach((newAlias, oldAlias) => {
      out = out.split(`{{nodes.${oldAlias}.`).join(`{{nodes.${newAlias}.`)
    })
    return out
  }
  if (Array.isArray(value)) return value.map((v) => rewriteNodeRefs(v, aliasMap))
  if (value && typeof value === 'object') {
    const result: Record<string, any> = {}
    Object.keys(value).forEach((k) => {
      result[k] = rewriteNodeRefs(value[k], aliasMap)
    })
    return result
  }
  return value
}

export const useV3WorkspaceStore = defineStore('v3Workspace', {
  state: () => ({
    projectId: null as number | null,
    workspace: null as V3Workspace | null,
    loading: false,
    saving: false,
    dirty: false,
    lastSavedAt: '' as string,
    saveError: '' as string,
    envs: [] as any[],
    selectedEnvId: null as number | null,
    tabIds: [] as string[],
    activeCaseId: null as string | null,
    selectedNodeIds: [] as string[],
    selectedEdgeId: null as string | null,
    selectedRowId: null as string | null,
    clipboard: null as V3Clipboard | null,
    runsByCase: {} as Record<string, any>,
    latestRun: null as any | null,
    latestRunCaseId: null as string | null,
    activeRunRowIndex: 0,
    debugResults: {} as Record<string, any>,
    lastDebugNodeId: null as string | null,
    journalKey:'',
    running: false,
    runningMode: '' as string,
    debuggingNodeId: null as string | null,
    inspectorOpen: false,
    inspectorPinned: localStorage.getItem('v3_inspector_pinned') === 'true',
    logCaptureEnabled: localStorage.getItem('v3_log_capture') !== 'false',
    inspectorRequestTab: 'params' as string,
    inspectorRequestSeq: 0,
    resetting: false,
  }),
  getters: {
    modules: (state): V3Module[] => state.workspace?.modules || [],
    interfaces: (state): V3Interface[] => state.workspace?.interfaces || [],
    cases: (state): V3Case[] => state.workspace?.cases || [],
    interfacesById: (state): Record<string, V3Interface> => {
      const map: Record<string, V3Interface> = {}
      ;(state.workspace?.interfaces || []).forEach((i) => {
        map[i.id] = i
      })
      return map
    },
    activeCase(state): V3Case | null {
      if (!state.workspace || !state.activeCaseId) return null
      return state.workspace.cases.find((c) => c.id === state.activeCaseId) || null
    },
    activeNode(state): V3Node | null {
      if (!this.activeCase || state.selectedNodeIds.length !== 1) return null
      return (this.activeCase.orchestration?.nodes || []).find((n) => n.id === state.selectedNodeIds[0]) || null
    },
    openTabs(state): V3Case[] {
      return state.tabIds
        .map((id) => state.workspace?.cases.find((c) => c.id === id))
        .filter((c): c is V3Case => Boolean(c))
    },
    dataFields(): string[] {
      return collectCaseDataFields(this.activeCase, this.interfacesById)
    },
    rowValidation(): ReturnType<typeof validateRows> {
      return validateRows(this.activeCase, this.interfacesById)
    },
    debugWarnings(): string[] {
      return interfaceDebugWarnings(this.activeCase, this.interfacesById)
    },
    selectedRow(state): V3Row | null {
      const rows = this.activeCase?.dataset?.rows || []
      if (!rows.length) return null
      const found = rows.find((r) => r.id === state.selectedRowId)
      if (found) return found
      return rows.find((r) => r.enabled) || rows[0] || null
    },
    envId(state): number | null {
      if (state.selectedEnvId && state.envs.some((e) => e.id === state.selectedEnvId)) return state.selectedEnvId
      return state.envs.length ? state.envs[0].id : null
    },
    realLatestRun(state): any | null {
      if (state.latestRunCaseId && state.latestRunCaseId === state.activeCaseId) return state.latestRun
      return null
    },
  },
  actions: {
    async load(projectId: number, opts: { caseId?: string; force?: boolean } = {}) {
      if (!projectId) return
      if (this.projectId === projectId && this.workspace && !opts.force) {
        if (opts.caseId) this.openCase(opts.caseId)
        return
      }
      if (this.dirty && this.projectId) {
        try {
          await this.saveNow()
        } catch {
          // continue loading; error already surfaced
        }
      }
      this.loading = true
      try {
        const [wsRes, envRes] = await Promise.all([
          api.getV3Workspace(projectId),
          api.listEnvironments(projectId),
        ])
        this.projectId = projectId
        this.workspace = wsRes.data?.payload || { modules: [], interfaces: [], cases: [] }
        this.envs = envRes.data || []
        const storedEnv = Number(localStorage.getItem(`v3_env_${projectId}`) || 0)
        this.selectedEnvId = this.envs.some((e) => e.id === storedEnv) ? storedEnv : (this.envs[0]?.id ?? null)
        this.dirty = false
        this.saveError = ''
        this.lastSavedAt = wsRes.data?.updated_at || ''
        this.runsByCase = {}
        this.latestRun = null
        this.latestRunCaseId = null
        this.activeRunRowIndex = 0
        this.debugResults = {}
        this.lastDebugNodeId = null
        this.selectedNodeIds = []
        this.selectedEdgeId = null
        this.inspectorOpen = false
        this.clipboard = null
        let tabs: string[] = []
        try {
          const raw = localStorage.getItem(`v3_tabs_${projectId}`)
          if (raw) tabs = (JSON.parse(raw) as string[]).filter((id) => this.cases.some((c) => c.id === id))
        } catch {
          tabs = []
        }
        if (!tabs.length) {
          const preferred = this.cases.find((c) => c.id === 'case-001') || this.cases.find((c) => (c.orchestration?.nodes || []).length) || this.cases[0]
          if (preferred) tabs = [preferred.id]
        }
        if (opts.caseId && this.cases.some((c) => c.id === opts.caseId) && !tabs.includes(opts.caseId)) {
          tabs.push(opts.caseId)
        }
        this.tabIds = tabs
        const storedActive = localStorage.getItem(`v3_active_case_${projectId}`)
        const active = opts.caseId && tabs.includes(opts.caseId) ? opts.caseId : storedActive && tabs.includes(storedActive) ? storedActive : tabs[0] || null
        this.activeCaseId = active
        this.resetRowSelection()
        this.persistTabs()
        if (active) void this.hydrateLatestRun(active)
      } finally {
        this.loading = false
      }
    },
    persistTabs() {
      if (!this.projectId) return
      localStorage.setItem(`v3_tabs_${this.projectId}`, JSON.stringify(this.tabIds))
      if (this.activeCaseId) localStorage.setItem(`v3_active_case_${this.projectId}`, this.activeCaseId)
    },
    resetRowSelection() {
      const rows = this.activeCase?.dataset?.rows || []
      const selected = rows.find((r) => r.id === this.selectedRowId)
      this.selectedRowId = selected ? selected.id : rows.find((r) => r.enabled)?.id || rows[0]?.id || null
    },
    setEnv(envId: number | null) {
      this.selectedEnvId = envId
      if (this.projectId && envId) localStorage.setItem(`v3_env_${this.projectId}`, String(envId))
    },
    touch() {
      this.dirty = true
      editCounter += 1
      if (saveTimer) clearTimeout(saveTimer)
      saveTimer = setTimeout(() => {
        saveTimer = null
        void this.saveNow().catch(() => {})
      }, 700)
    },
    // Keep the live graph unchanged until the scene and its binding are accepted together.
    async saveMockChange(change:(draft:V3Workspace)=>void) {
      const pid=this.projectId
      if(!pid||this.running)throw Error('运行中不能修改场景')
      await this.saveNow()
      if(this.dirty||this.saving||!this.workspace||pid!==this.projectId||this.running)throw Error('工作区已变化，请重试')
      const payload=cloneDeep(this.workspace)
      change(payload)
      const version=editCounter
      this.saving=true
      const task=api.saveV3Workspace(pid,payload).then(res=>{
        if(this.projectId!==pid)return
        if(version===editCounter){
          this.applyPayload(res.data.payload)
        }else{
          // Retain unrelated edits made during the request.
          change(this.workspace!)
          this.touch()
        }
        this.lastSavedAt=res.data.updated_at
      }).finally(()=>{this.saving=false;activeSave=null})
      activeSave=task
      await task
    },
    async saveNow(): Promise<void> {
      if (!this.workspace || !this.projectId) return
      if (saveTimer) {
        clearTimeout(saveTimer)
        saveTimer = null
      }
      for (let i = 0; i < 3; i++) {
        if (activeSave) {
          try {
            await activeSave
          } catch {
            // handled below
          }
        }
        if (!this.dirty) return
        const pid = this.projectId
        const version = editCounter
        const payload = cloneDeep(this.workspace)
        this.saving = true
        this.saveError = ''
        const p = (async () => {
          try {
            const res = await api.saveV3Workspace(pid, payload)
            if (this.projectId !== pid) return
            if (version === editCounter) {
              this.workspace = (res.data?.payload as V3Workspace) || this.workspace
              this.dirty = false
              this.lastSavedAt = res.data?.updated_at || new Date().toISOString()
              this.normalizeAfterPayload()
            }
          } catch (e: any) {
            this.saveError = e?.response?.data?.detail || e?.message || '保存失败'
            throw e
          } finally {
            activeSave = null
            this.saving = false
          }
        })()
        activeSave = p
        await p
      }
    },
    normalizeAfterPayload() {
      if (!this.workspace) return
      const caseIds = new Set(this.cases.map((c) => c.id))
      this.tabIds = this.tabIds.filter((id) => caseIds.has(id))
      if (!this.tabIds.length && this.cases.length) {
        const preferred = this.cases.find((c) => c.id === 'case-001') || this.cases[0]
        this.tabIds = [preferred.id]
      }
      if (!this.activeCaseId || !caseIds.has(this.activeCaseId)) {
        this.activeCaseId = this.tabIds[0] || null
      }
      const nodeIds = new Set((this.activeCase?.orchestration?.nodes || []).map((n) => n.id))
      this.selectedNodeIds = this.selectedNodeIds.filter((id) => nodeIds.has(id))
      if (this.selectedEdgeId && !(this.activeCase?.orchestration?.edges || []).some((e) => e.id === this.selectedEdgeId)) {
        this.selectedEdgeId = null
      }
      const rows = this.activeCase?.dataset?.rows || []
      if (!rows.some((r) => r.id === this.selectedRowId)) {
        this.selectedRowId = rows.find((r) => r.enabled)?.id || rows[0]?.id || null
      }
      this.persistTabs()
    },
    async reload() {
      if (!this.projectId) return
      const pid = this.projectId
      const active = this.activeCaseId
      await this.load(pid, { force: true, caseId: active || undefined })
    },
    applyPayload(payload: V3Workspace) {
      this.workspace = payload
      this.dirty = false
      editCounter += 1
      this.normalizeAfterPayload()
    },
    openCase(caseId: string) {
      if (!this.cases.some((c) => c.id === caseId)) return
      if (!this.tabIds.includes(caseId)) this.tabIds.push(caseId)
      this.activeCaseId = caseId
      this.selectedNodeIds = []
      this.selectedEdgeId = null
      this.inspectorOpen = false
      this.latestRun = this.runsByCase[caseId] || null
      this.latestRunCaseId = this.latestRun ? caseId : null
      this.activeRunRowIndex = 0
      this.debugResults = {}
      this.lastDebugNodeId = null
      this.resetRowSelection()
      this.persistTabs()
      void this.hydrateLatestRun(caseId)
    },
    async hydrateLatestRun(caseId?: string) {
      const cid = caseId || this.activeCaseId
      if (!this.projectId || !cid || this.running) return
      try {
        const listRes = await api.listV3CaseRuns(this.projectId, cid, 1)
        const latest = listRes.data?.runs?.[0]
        if (!latest) {
          if (this.latestRunCaseId === cid) {
            this.latestRun = null
            this.latestRunCaseId = null
          }
          return
        }
        if (this.activeCaseId !== cid) return
        if (this.latestRunCaseId === cid && this.latestRun?.id === latest.id) return
        const runRes = await api.getV3Run(this.projectId, latest.id)
        const run = runRes.data?.run
        if (!run || !(run.results || []).length) return
        if (this.activeCaseId !== cid) return
        this.runsByCase[cid] = run
        this.latestRun = run
        this.latestRunCaseId = cid
        const rows = run.results || []
        const failedIdx = rows.findIndex((r: any) => r.status === 'failed')
        this.activeRunRowIndex = failedIdx >= 0 ? failedIdx : 0
      } catch {
        // offline / old runs without details: keep the workbench usable
      }
    },
    setLogCapture(enabled: boolean) {
      this.logCaptureEnabled = enabled
      localStorage.setItem('v3_log_capture', String(enabled))
    },
    setActiveCase(caseId: string) {
      if (caseId === this.activeCaseId) return
      this.openCase(caseId)
    },
    closeTab(caseId: string) {
      const idx = this.tabIds.indexOf(caseId)
      if (idx === -1) return
      this.tabIds.splice(idx, 1)
      if (this.activeCaseId === caseId) {
        const next = this.tabIds[Math.min(idx, this.tabIds.length - 1)] || null
        if (next) {
          this.activeCaseId = next
          this.selectedNodeIds = []
          this.selectedEdgeId = null
          this.inspectorOpen = false
          this.latestRun = this.runsByCase[next] || null
          this.latestRunCaseId = this.latestRun ? next : null
          this.resetRowSelection()
        } else {
          this.activeCaseId = null
        }
      }
      this.persistTabs()
    },
    // ---------------- Cases ----------------
    createCase(data: Partial<V3Case>): V3Case {
      const id = uid('case')
      const c: V3Case = {
        id,
        title: data.title || '未命名用例',
        owner: data.owner || '',
        module_id: data.module_id || null,
        priority: data.priority || 'P1',
        tags: data.tags || [],
        description: data.description || '',
        precondition: data.precondition || '',
        steps: data.steps || '',
        expected: data.expected || '',
        status: 'not_started',
        needs_retest: false,
        needs_retest_reason: '',
        pass_sublabel: null,
        orchestration: { nodes: [], edges: [] },
        dataset: { mode: 'static', source_mode: 'manual', rows: [], extraction: { sql: '', field_map: {} } },
        created_at: nowIso(),
        updated_at: nowIso(),
        last_run_id: null,
        last_run_at: null,
        last_run_mode: null,
        last_run_status: null,
      }
      this.workspace?.cases.push(c)
      this.openCase(id)
      this.touch()
      return c
    },
    updateCase(caseId: string, patch: Partial<V3Case>, save = true) {
      const c = this.cases.find((x) => x.id === caseId)
      if (!c) return
      Object.assign(c, patch)
      c.updated_at = nowIso()
      if (save) this.touch()
    },
    deleteCase(caseId: string) {
      if (!this.workspace) return
      this.workspace.cases = this.workspace.cases.filter((c) => c.id !== caseId)
      this.tabIds = this.tabIds.filter((id) => id !== caseId)
      if (this.activeCaseId === caseId) {
        this.activeCaseId = this.tabIds[0] || this.cases[0]?.id || null
        this.selectedNodeIds = []
        this.selectedEdgeId = null
        this.inspectorOpen = false
        this.resetRowSelection()
      }
      this.persistTabs()
      this.touch()
    },
    // ---------------- Modules & Interfaces ----------------
    addModule(name: string, parentId?: string | null): V3Module | null {
      const n = name.trim()
      if (!n || !this.workspace) return null
      const m: V3Module = { id: uid('mod'), name: n, parent_id: parentId || null, sort: (this.modules.length || 0) + 1 }
      this.workspace.modules.push(m)
      this.touch()
      return m
    },
    createInterface(data: Partial<V3Interface>): V3Interface {
      const id = data.id || uid('if')
      const now = nowIso()
      const iface: V3Interface = {
        id,
        op_name: data.op_name || 'newApi',
        module_id: data.module_id || null,
        summary: data.summary || '',
        doc: data.doc || '',
        method: (data.method || 'GET').toUpperCase(),
        path: data.path || '/',
        headers: data.headers || {},
        query: data.query || {},
        transfer: data.transfer,
        body_type: data.body_type || 'json',
        body: data.body !== undefined ? data.body : null,
        assertions: data.assertions || [],
        extractors: data.extractors || [],
        debug_status: 'undebugged',
        last_debug: null,
        created_at: now,
        updated_at: now,
      }
      this.workspace?.interfaces.push(iface)
      this.touch()
      return iface
    },
    updateInterface(interfaceId: string, patch: Partial<V3Interface>, save = true) {
      const iface = this.interfaces.find((i) => i.id === interfaceId)
      if (!iface) return
      Object.assign(iface, patch)
      iface.updated_at = nowIso()
      if (save) this.touch()
    },
    deleteInterface(interfaceId: string): { ok: boolean; reason?: string } {
      const used = this.cases.filter((c) => (c.orchestration?.nodes || []).some((n) => n.interface_id === interfaceId))
      if (used.length) {
        return { ok: false, reason: `该接口被 ${used.length} 个用例引用（${used.map((c) => c.title).slice(0, 3).join('、')}），请先移除节点或替换绑定` }
      }
      if (!this.workspace) return { ok: true }
      if(this.workspace.mocks?.some(m=>m.interface_id===interfaceId))return {ok:false,reason:'请先处理此接口关联的 Mock 场景'}
      this.workspace.interfaces = this.workspace.interfaces.filter((i) => i.id !== interfaceId)
      if (this.lastDebugNodeId && this.interfacesById[interfaceId]) {
        this.lastDebugNodeId = null
      }
      this.touch()
      return { ok: true }
    },
    uniqueAlias(base: string): string {
      const raw = (base || 'node').replace(/[^A-Za-z0-9_]/g, '') || 'node'
      const names = new Set((this.activeCase?.orchestration?.nodes || []).map((n) => n.alias))
      if (!names.has(raw)) return raw
      let idx = 2
      while (names.has(`${raw}_${idx}`)) idx += 1
      return `${raw}_${idx}`
    },
    // ---------------- Nodes / Edges ----------------
    addNodeToActive(interfaceId: string, x?: number, y?: number): V3Node | null {
      const c = this.activeCase
      const iface = this.interfaces.find((i) => i.id === interfaceId)
      if (!c || !iface) return null
      c.orchestration = c.orchestration || { nodes: [], edges: [] }
      c.orchestration.nodes = c.orchestration.nodes || []
      c.orchestration.edges = c.orchestration.edges || []
      const count = c.orchestration.nodes.length
      const node: V3Node = {
        id: uid('n'),
        interface_id: interfaceId,
        alias: this.uniqueAlias(iface.op_name),
        x: typeof x === 'number' ? Math.max(8, Math.round(x)) : 24 + (count % 4) * 208,
        y: typeof y === 'number' ? Math.max(8, Math.round(y)) : 60 + Math.floor(count / 4) * 126,
        disabled: false,
        overrides: {},
        delay_ms: 0,
        retry_count: 0,
        retry_interval_ms: 1000,
        expected_failure: false,
      }
      c.orchestration.nodes.push(node)
      c.updated_at = nowIso()
      this.selectedNodeIds = [node.id]
      this.selectedEdgeId = null
      this.touch()
      return node
    },
    findNode(nodeId: string): V3Node | null {
      return (this.activeCase?.orchestration?.nodes || []).find((n) => n.id === nodeId) || null
    },
    updateNode(nodeId: string, patch: Partial<V3Node>, save = true) {
      const n = this.findNode(nodeId)
      if (!n) return
      Object.assign(n, patch)
      if (this.activeCase) this.activeCase.updated_at = nowIso()
      if (save) this.touch()
    },
    moveNodes(moves: Array<{ id: string; x: number; y: number }>, save = false) {
      moves.forEach((m) => {
        const n = this.findNode(m.id)
        if (n) {
          n.x = Math.max(8, Math.round(m.x))
          n.y = Math.max(8, Math.round(m.y))
        }
      })
      if (save) this.touch()
    },
    removeNodes(ids: string[]) {
      const c = this.activeCase
      if (!c) return
      const set = new Set(pairedIds(c.orchestration,ids))
      c.orchestration.nodes = (c.orchestration.nodes || []).filter((n) => !set.has(n.id))
      c.orchestration.edges = (c.orchestration.edges || []).filter((e) => !set.has(e.source) && !set.has(e.target))
      this.selectedNodeIds = this.selectedNodeIds.filter((id) => !set.has(id))
      this.selectedEdgeId = null
      this.touch()
    },
    toggleNodeDisabled(nodeId: string) {
      const n = this.findNode(nodeId)
      if (!n) return
      n.disabled = !n.disabled
      this.touch()
    },
    connectNodes(source: string, target: string): { ok: boolean; reason?: string } {
      const c = this.activeCase
      if (!c) return { ok: false, reason: '没有活动用例' }
      const sourceNode=this.findNode(source), targetNode=this.findNode(target)
      const diagnostic=(n?:V3Node|null)=>n?.part&&!n.config?.lookup&&!/^log[A-Z]/.test(n.part)
      const tool=diagnostic(sourceNode)?sourceNode:diagnostic(targetNode)?targetNode:null
      if(tool){
        if(diagnostic(sourceNode)&&diagnostic(targetNode))return {ok:false,reason:'请连接到接口节点'}
        if((tool.part==='stop') !== (tool.id===target))return {ok:false,reason:'从开始或排查组件连向接口，从接口连向结束采集'}
        if(c.orchestration.edges.some(e=>e.source===tool.id||e.target===tool.id))return {ok:false,reason:'先断开该组件的原连线'}
      }
      const check = isDagEdgeValid(c.orchestration.nodes || [], c.orchestration.edges || [], source, target)
      if (!check.ok) return check
      const edge: V3Edge = { id: uid('e'), source, target }
      const g=c.orchestration
      let edges=[...g.edges,edge]
      if(!validPairs({...g,edges})){
        // Insert an existing branch before the bound end in a single graph edit.
        const boundary=g.edges.find(e=>e.source===source&&this.findNode(e.target)?.part==='logClose')
        if(!boundary||targetNode?.pairId)return {ok:false,reason:'不能断开采集配对。请从结束前的节点拖向要插入的分支'}
        const branch=new Set([target])
        for(const id of branch)for(const e of g.edges)if(e.source===id)branch.add(e.target)
        const tails=[...branch].filter(id=>!g.edges.some(e=>e.source===id))
        edges=edges.filter(e=>e.id!==boundary.id)
        for(const tail of tails)edges.push({id:uid('e'),source:tail,target:boundary.target})
        if(!validPairs({...g,edges}))return {ok:false,reason:'连线会破坏日志采集范围，已保留原连接'}
      }
      g.edges=edges
      this.selectedEdgeId = edge.id
      this.selectedNodeIds = []
      c.updated_at = nowIso()
      this.touch()
      return { ok: true }
    },
    removeEdge(edgeId: string) {
      const c = this.activeCase
      if (!c) return
      c.orchestration.edges = (c.orchestration.edges || []).filter((e) => e.id !== edgeId)
      if (this.selectedEdgeId === edgeId) this.selectedEdgeId = null
      this.touch()
    },
    copySelected(): number {
      const c = this.activeCase
      if (!c) return 0
      const ids = new Set(pairedIds(c.orchestration,this.selectedNodeIds,true))
      if (!ids.size) return 0
      const nodes = (c.orchestration.nodes || []).filter((n) => ids.has(n.id)).map((n) => cloneDeep(n))
      const edges = (c.orchestration.edges || []).filter((e) => ids.has(e.source) && ids.has(e.target)).map((e) => cloneDeep(e))
      this.clipboard = { nodes, edges, sourceCaseId: c.id, sourceCaseTitle: c.title }
      return nodes.length
    },
    pasteToActive(): { count: number; crossCase: boolean; warnings: string[] } {
      const c = this.activeCase
      const clip = this.clipboard
      if (!c || !clip || !clip.nodes.length) return { count: 0, crossCase: false, warnings: [] }
      c.orchestration = c.orchestration || { nodes: [], edges: [] }
      const allAliases = new Set((c.orchestration.nodes || []).map((n) => n.alias))
      const aliasMap = new Map<string, string>()
      clip.nodes.forEach((n) => {
        let base = `${n.alias}_copy`
        let alias = base
        let idx = 2
        while (allAliases.has(alias)) {
          alias = `${base}${idx}`
          idx += 1
        }
        allAliases.add(alias)
        aliasMap.set(n.alias, alias)
      })
      const idMap = new Map<string, string>()
      const newNodes: V3Node[] = clip.nodes.map((n) => {
        const newId = uid('n')
        idMap.set(n.id, newId)
        return {
          ...cloneDeep(n),
          id: newId,
          alias: aliasMap.get(n.alias) || n.alias,
          x: Math.round(n.x + 34),
          y: Math.round(n.y + 34),
          overrides: rewriteNodeRefs(cloneDeep(n.overrides || {}), aliasMap),
          config: remapLookup(n.config,aliasMap),
        }
      })
      for(const n of newNodes)if(n.pairId)n.pairId=idMap.get(n.pairId)
      const newEdges: V3Edge[] = clip.edges
        .filter((e) => idMap.has(e.source) && idMap.has(e.target))
        .map((e) => ({ id: uid('e'), source: idMap.get(e.source) as string, target: idMap.get(e.target) as string }))
      c.orchestration.nodes.push(...newNodes)
      c.orchestration.edges.push(...newEdges)
      this.selectedNodeIds = newNodes.map((n) => n.id)
      this.selectedEdgeId = null
      c.updated_at = nowIso()
      this.touch()
      const warnings: string[] = []
      const copiedAliases = new Set(newNodes.map((n) => n.alias))
      const originalAliases = new Set(clip.nodes.map((n) => n.alias))
      newNodes.forEach((n) => {
        const targetAliases = (c.orchestration.nodes || []).map((x) => x.alias)
        const refs = collectNodeRefs(n.overrides || {})
        refs.forEach((ref) => {
          if (!targetAliases.includes(ref) && !copiedAliases.has(ref)) warnings.push(`${n.alias} 引用了不存在的节点 ${ref}`)
        })
      })
      return { count: newNodes.length, crossCase: clip.sourceCaseId !== c.id, warnings }
    },
    // ---------------- Dataset ----------------
    updateDataset(patch: Record<string, any>) {
      const c = this.activeCase
      if (!c) return
      c.dataset = { ...(c.dataset || { rows: [], mode: 'static' }), ...patch }
      this.touch()
    },
    setDatasetMode(mode: 'static' | 'dynamic') {
      const c = this.activeCase
      if (!c) return
      c.dataset = { ...(c.dataset || { rows: [], mode: 'static' }) }
      c.dataset.mode = mode
      if (mode === 'dynamic') {
        c.dataset.source_mode = 'db_dynamic'
        if (!c.dataset.extraction) c.dataset.extraction = { sql: '', field_map: {} }
      } else {
        if (!c.dataset.rows) c.dataset.rows = []
        c.dataset.source_mode = 'manual'
      }
      this.touch()
    },
    setDynamicExtraction(sql: string, fieldMap: Record<string, string>) {
      const c = this.activeCase
      if (!c) return
      c.dataset = { ...(c.dataset || { rows: [] }) }
      c.dataset.mode = 'dynamic'
      c.dataset.source_mode = 'db_dynamic'
      c.dataset.extraction = { sql, field_map: fieldMap }
      this.touch()
    },
    addRow(): V3Row | null {
      const c = this.activeCase
      if (!c) return null
      c.dataset = c.dataset || { mode: 'static', rows: [], extraction: { sql: '', field_map: {} } }
      if (!c.dataset.rows) c.dataset.rows = []
      const values: Record<string, any> = {}
      this.dataFields.forEach((f) => {
        values[f] = ''
      })
      const row: V3Row = {
        id: uid('row'),
        label: `第 ${c.dataset.rows.length + 1} 组`,
        enabled: true,
        values,
      }
      c.dataset.rows.push(row)
      if (!this.selectedRowId) this.selectedRowId = row.id
      this.touch()
      return row
    },
    applyExtractedRows(fields: Record<string, any>[], replace = false, sourceMode = 'db_static') {
      const c = this.activeCase
      if (!c) return 0
      c.dataset = c.dataset || { mode: 'static', rows: [], extraction: { sql: '', field_map: {} } }
      c.dataset.mode = 'static'
      c.dataset.source_mode = sourceMode
      if (!c.dataset.rows) c.dataset.rows = []
      const newRows: V3Row[] = fields.map((values, idx) => ({
        id: uid('row'),
        label: `第 ${idx + 1} 组`,
        enabled: true,
        values: { ...values },
      }))
      c.dataset.rows = replace ? newRows : [...(c.dataset.rows || []), ...newRows]
      if (newRows.length) this.selectedRowId = newRows[0].id
      this.touch()
      return newRows.length
    },
    updateRowField(rowId: string, field: string, value: any) {
      const rows = this.activeCase?.dataset?.rows || []
      const row = rows.find((r) => r.id === rowId)
      if (!row) return
      if (!row.values) row.values = {}
      row.values[field] = value
      this.touch()
    },
    updateRow(rowId: string, patch: Partial<V3Row>, save = true) {
      const row = (this.activeCase?.dataset?.rows || []).find((r) => r.id === rowId)
      if (!row) return
      Object.assign(row, patch)
      if (save) this.touch()
    },
    toggleRowEnabled(rowId: string) {
      const row = (this.activeCase?.dataset?.rows || []).find((r) => r.id === rowId)
      if (!row) return
      row.enabled = !row.enabled
      this.touch()
    },
    removeRow(rowId: string) {
      const c = this.activeCase
      if (!c?.dataset?.rows) return
      c.dataset.rows = c.dataset.rows.filter((r) => r.id !== rowId)
      if (this.selectedRowId === rowId) {
        this.selectedRowId = c.dataset.rows.find((r) => r.enabled)?.id || c.dataset.rows[0]?.id || null
      }
      this.touch()
    },
    duplicateRow(rowId: string) {
      const c = this.activeCase
      const row = (c?.dataset?.rows || []).find((r) => r.id === rowId)
      if (!c || !row) return
      const copy: V3Row = { ...cloneDeep(row), id: uid('row'), label: `${row.label || '数据行'}（副本）` }
      c.dataset.rows.push(copy)
      this.touch()
    },
    setSelectedRow(rowId: string) {
      if (this.selectedRowId !== rowId) this.selectedRowId = rowId
    },
    // ---------------- Runtime ----------------
    async debugNode(nodeId: string): Promise<any> {
      const c = this.activeCase
      const node = this.findNode(nodeId)
      if (!c || !node) throw new Error('请选择要调试的节点')
      if (!this.envId) throw new Error('当前项目没有可用测试环境，请先配置环境')
      if (node.mock_id) throw new Error('此节点已绑定 Mock，请使用编排运行。已阻止单接口真实请求。')
      if (this.debuggingNodeId || this.running) throw Error('请等待当前运行完成')
      const project = this.projectId as number, env = this.envId
      const row = this.selectedRow
      const meta = { at: new Date().toLocaleString(), env: this.envs.find(e=>e.id===env)?.name, row: row?.id }
      const request = { env_id: env, data: cloneDeep(row?.values || {}), overrides: cloneDeep(node.overrides || {}) }
      this.debuggingNodeId = nodeId
      delete this.debugResults[nodeId]
      try {
        await this.saveNow()
        if (project !== this.projectId || c.id !== this.activeCaseId || env !== this.envId) throw Error('调试上下文已变更')
        const res = await api.debugV3Interface(project, node.interface_id, request)
        if (project !== this.projectId || c.id !== this.activeCaseId) return
        const result = { ...res.data.result, meta }
        const updated = res.data.payload?.interfaces?.find((x:any)=>x.id===node.interface_id)
        const current = this.interfacesById[node.interface_id]
        if (updated && current && !this.dirty) Object.assign(current,{debug_status:updated.debug_status,last_debug:updated.last_debug})
        this.debugResults[nodeId] = result
        this.lastDebugNodeId = nodeId
        return result
      } catch (err:any) {
        if (project===this.projectId && c.id===this.activeCaseId)
          this.debugResults[nodeId] = {status:'failed',error:err.message || '调试未完成',meta}
        throw err
      } finally {
        this.debuggingNodeId = null
      }
    },
    async runActiveCase(
      mode: 'single' | 'batch',
      opts: { inputs?:any; firstRowTrial?: boolean; scope?: string; rowId?: string } = {},
    ): Promise<any> {
      const c = this.activeCase
      if (!c) throw new Error('请先打开一个用例')
      if (!this.envId) throw new Error('当前项目没有可用测试环境，请先配置环境')
      this.running = true
      this.runningMode = mode
      this.journalKey=c.orchestration.nodes.some(n=>!n.disabled&&/^log[A-Z]/.test(n.part||''))?crypto.randomUUID():''
      try {
        await this.saveNow()
        const payload: any = {
          env_id: this.envId,
          mode,
          first_row_trial: opts.firstRowTrial !== false,
          scope: opts.scope || 'all',
          write_back: true, inputs:opts.inputs||{},journal_key:this.journalKey,
          capture_logs: this.logCaptureEnabled,
        }
        if (mode === 'single') payload.row_id = opts.rowId || this.selectedRowId || this.selectedRow?.id || null
        const res = await api.runV3Case(this.projectId as number, c.id, payload)
        const run = res.data?.run
        if (res.data?.payload) this.applyPayload(res.data.payload)
        this.runsByCase[c.id] = run
        this.latestRun = run
        this.latestRunCaseId = c.id
        const rows = run?.results || []
        const failedIdx = rows.findIndex((r: any) => r.status === 'failed')
        this.activeRunRowIndex = failedIdx >= 0 ? failedIdx : 0
        return run
      } finally {
        this.running = false
        this.journalKey=''
        this.runningMode = ''
      }
    },
    setActiveRunRow(index: number) {
      this.activeRunRowIndex = index
    },
    async markCase(caseId: string, mark: 'passed' | 'failed' | 'blocked', note = ''): Promise<any> {
      const res = await api.markV3Case(this.projectId as number, caseId, { mark, note })
      if (res.data?.payload) this.applyPayload(res.data.payload)
      return res.data?.case
    },
    async resetDemo(): Promise<void> {
      if (!this.projectId) return
      this.resetting = true
      try {
        const res = await api.resetV3Demo(this.projectId)
        const pid = this.projectId
        if (res.data?.payload) {
          this.workspace = res.data.payload
          this.tabIds = []
          this.activeCaseId = null
          this.selectedNodeIds = []
          this.selectedEdgeId = null
          this.latestRun = null
          this.latestRunCaseId = null
          this.runsByCase = {}
          this.debugResults = {}
          this.lastDebugNodeId = null
          this.dirty = false
          this.lastSavedAt = res.data?.updated_at || ''
          editCounter += 1
          const preferred = this.cases.find((c) => c.id === 'case-001') || this.cases[0]
          if (preferred) this.tabIds = [preferred.id]
          this.activeCaseId = preferred?.id || null
          this.resetRowSelection()
          this.persistTabs()
          localStorage.removeItem(`v3_tabs_${pid}`)
          if (preferred) {
            localStorage.setItem(`v3_tabs_${pid}`, JSON.stringify([preferred.id]))
            localStorage.setItem(`v3_active_case_${pid}`, preferred.id)
          }
        }
      } finally {
        this.resetting = false
      }
    },
    setInspectorOpen(open: boolean) {
      this.inspectorOpen = open
      if (!open) {
        this.inspectorPinned = false
        localStorage.setItem('v3_inspector_pinned', 'false')
      }
    },
    requestInspectorTab(tab: string) {
      this.inspectorRequestTab = tab
      this.inspectorRequestSeq += 1
    },
    togglePinInspector() {
      this.inspectorPinned = !this.inspectorPinned
      localStorage.setItem('v3_inspector_pinned', String(this.inspectorPinned))
      if (this.inspectorPinned) this.inspectorOpen = true
    },
  },
})
