<template>
  <el-dialog
    :model-value="modelValue"
    width="780px"
    top="7vh"
    :show-close="true"
    class="catalog-dialog"
    @update:model-value="(v: boolean) => emit('update:modelValue', v)"
    @opened="focusInput"
  >
    <template #header>
      <div class="catalog-header">
        <span class="catalog-badge">LIBRARY CATALOG</span>
        <span class="catalog-title">测试资产图书馆 · 前台全局检索与 A-Z 索书号导览</span>
        <span class="catalog-shortcut">Ctrl + K</span>
      </div>
    </template>

    <div class="catalog-body">
      <el-input
        ref="searchInputRef"
        v-model="query"
        size="large"
        clearable
        placeholder="输入索书号 (BILL / ECS / IAM / MKT / OPS)、编号 (TC-* / API-* / BUG-*)、URL、SQL表名或责任开发..."
      >
        <template #prefix>
          <span style="font-size: 16px; margin-right: 4px">🔍</span>
        </template>
      </el-input>

      <!-- Category Filter Pills -->
      <div class="cat-pills">
        <button
          v-for="cat in categories"
          :key="cat.key"
          type="button"
          class="cat-pill"
          :class="{ active: activeCat === cat.key }"
          @click="activeCat = cat.key"
        >
          <span>{{ cat.label }}</span>
          <span class="cat-count">{{ cat.count }}</span>
        </button>
      </div>

      <!-- A-Z Module Call-Number Bookshelf -->
      <div v-if="!query.trim() && (activeCat === 'all' || activeCat === 'module')" class="shelf-section">
        <div class="sec-heading">
          <span>📚 A-Z 业务模块索书号导航架（按字母序编目）</span>
          <span class="sec-tip">点击模块书架直达该分馆资产</span>
        </div>
        <div class="shelf-grid">
          <div
            v-for="shelf in rootShelves"
            :key="shelf.id"
            class="shelf-card"
            @click="jumpToModuleShelf(shelf.id)"
          >
            <div class="shelf-top">
              <span class="call-code">{{ shelf.code }}</span>
              <span v-if="shelf.anomalyCount > 0" class="shelf-alert">{{ shelf.anomalyCount }} 异常</span>
              <span v-else class="shelf-ok">健康</span>
            </div>
            <div class="shelf-name">{{ shelf.cleanName }}</div>
            <div class="shelf-owner">👤 {{ shelf.devOwner }}</div>
            <div class="shelf-stats">
              <span>用例 {{ shelf.caseCount }}</span>
              <span>·</span>
              <span>接口 {{ shelf.apiCount }}</span>
              <span>·</span>
              <span>SQL {{ shelf.sqlCount }}</span>
            </div>
          </div>
        </div>
      </div>

      <!-- Indexed Catalog Results -->
      <div class="results-section">
        <div class="sec-heading">
          <span>🗂️ 馆藏编目索引 ({{ filteredResults.length }} 条匹配)</span>
          <span class="sec-tip">均按「索书号 A→Z · 标准编号」有序排列</span>
        </div>

        <el-empty v-if="filteredResults.length === 0" description="未检索到匹配的测试资产，请尝试搜索 BILL、t_cloud_orders、王工 或 P0" :image-size="68" />

        <div v-else class="result-list">
          <div
            v-for="item in filteredResults.slice(0, 30)"
            :key="item.uid"
            class="result-row"
            @click="handleSelectResult(item)"
          >
            <div class="res-left">
              <span class="res-kind" :class="item.kind">{{ item.kindLabel }}</span>
              <code class="res-code">{{ item.code }}</code>
              <div class="res-main">
                <div class="res-title">{{ item.title }}</div>
                <div class="res-meta">
                  <span>📁 [{{ item.modCode }}] {{ item.modulePath }}</span>
                  <span>· 👤 {{ item.devOwner }}</span>
                  <span v-if="item.extra" class="res-extra">· {{ item.extra }}</span>
                </div>
              </div>
            </div>
            <span class="res-go">直达定位 →</span>
          </div>
        </div>
      </div>
    </div>
  </el-dialog>
</template>

<script setup lang="ts">
import { computed, nextTick, ref } from 'vue'
import { useRouter } from 'vue-router'
import {
  useV2WorkspaceStore,
  type DefectItem,
  type FunctionalCase,
  type GroupedApiItem,
  type ModuleNode,
  type SqlAssertionRule,
} from '@/stores/v2Workspace'

const props = defineProps<{ modelValue: boolean }>()
const emit = defineEmits<{ (e: 'update:modelValue', val: boolean): void }>()

const router = useRouter()
const v2 = useV2WorkspaceStore()

const searchInputRef = ref<any>(null)
const query = ref('')
const activeCat = ref<'all' | 'module' | 'case' | 'api' | 'sql' | 'bug'>('all')

interface CatalogEntry {
  uid: string
  kind: 'module' | 'case' | 'api' | 'sql' | 'bug'
  kindLabel: string
  modCode: string
  code: string
  title: string
  moduleId: string
  modulePath: string
  devOwner: string
  extra: string
  searchText: string
  targetId: string
}

function focusInput() {
  nextTick(() => {
    searchInputRef.value?.focus?.()
  })
}

const rootShelves = computed(() => {
  return v2.modules
    .filter((m: ModuleNode) => m.parentId === null)
    .slice()
    .sort((a: ModuleNode, b: ModuleNode) => a.code.localeCompare(b.code))
    .map((root: ModuleNode) => {
      const ids = new Set(v2.getDescendantModuleIds(root.id))
      const modCases = v2.cases.filter((c: FunctionalCase) => ids.has(c.moduleId))
      const modApis = v2.apis.filter((a: GroupedApiItem) => ids.has(a.moduleId))
      const sqlCount = modApis.reduce((acc: number, a: GroupedApiItem) => acc + (a.sqlAssertions?.length || 0), 0)
      const failApis = modApis.filter((a: GroupedApiItem) => a.lastStatus === 'failed').length
      const openBugs = v2.defects.filter(
        (b: DefectItem) => ids.has(b.moduleId) && !['closed', 'rejected'].includes(b.status),
      ).length
      return {
        ...root,
        cleanName: root.name.replace(/^[A-Z0-9]+\s*·\s*/, ''),
        caseCount: modCases.length,
        apiCount: modApis.length,
        sqlCount,
        anomalyCount: failApis + openBugs,
      }
    })
})

const allEntries = computed<CatalogEntry[]>(() => {
  const entries: CatalogEntry[] = []

  // 1. Modules
  for (const m of v2.modules) {
    const path = v2.getModulePath(m.id)
    entries.push({
      uid: `mod-${m.id}`,
      kind: 'module',
      kindLabel: '模块架',
      modCode: m.code,
      code: `MOD-${m.code}`,
      title: path,
      moduleId: m.id,
      modulePath: path,
      devOwner: m.devOwner,
      extra: m.devContact,
      searchText: `${m.code} ${path} ${m.devOwner} ${m.devContact}`.toLowerCase(),
      targetId: m.id,
    })
  }

  // 2. Test Cases
  for (const c of v2.cases) {
    const mod = v2.getModuleById(c.moduleId)
    const modCode = mod?.code || 'GEN'
    const path = v2.getModulePath(c.moduleId)
    const owner = mod?.devOwner || '未分配'
    entries.push({
      uid: `case-${c.id}`,
      kind: 'case',
      kindLabel: c.reviewStatus === 'ai_draft' ? 'AI草稿' : '测试用例',
      modCode,
      code: c.caseCode,
      title: `[${c.priority}] ${c.title}`,
      moduleId: c.moduleId,
      modulePath: path,
      devOwner: owner,
      extra: c.requirementRef || c.caseType,
      searchText: `${c.caseCode} ${modCode} ${c.priority} ${c.title} ${c.requirementRef} ${c.sqlCheckNote} ${path} ${owner}`.toLowerCase(),
      targetId: c.id,
    })
  }

  // 3. Grouped APIs & 4. SQL Persistence Rules
  for (const a of v2.apis) {
    const mod = v2.getModuleById(a.moduleId)
    const modCode = mod?.code || 'GEN'
    const path = v2.getModulePath(a.moduleId)
    const owner = mod?.devOwner || '未分配'
    entries.push({
      uid: `api-${a.id}`,
      kind: 'api',
      kindLabel: '接口编排',
      modCode,
      code: a.apiCode,
      title: `${a.method} ${a.path} — ${a.name}`,
      moduleId: a.moduleId,
      modulePath: path,
      devOwner: owner,
      extra: `${a.datasetRows?.length || 1}组数据驱动`,
      searchText: `${a.apiCode} ${modCode} ${a.method} ${a.path} ${a.name} ${path} ${owner}`.toLowerCase(),
      targetId: a.id,
    })

    for (const s of a.sqlAssertions || ([] as SqlAssertionRule[])) {
      entries.push({
        uid: `sql-${a.id}-${s.id}`,
        kind: 'sql',
        kindLabel: s.mode === 'pre_post_delta' ? 'SQL前后对比' : 'SQL落库',
        modCode,
        code: `${a.apiCode}#SQL`,
        title: s.description || s.sql,
        moduleId: a.moduleId,
        modulePath: path,
        devOwner: owner,
        extra: s.sql.slice(0, 58),
        searchText: `${a.apiCode} ${modCode} sql ${s.description} ${s.sql} ${s.targetField} ${path} ${owner}`.toLowerCase(),
        targetId: a.id,
      })
    }
  }

  // 5. Defects
  for (const b of v2.defects) {
    const mod = v2.getModuleById(b.moduleId)
    const modCode = mod?.code || 'GEN'
    const path = v2.getModulePath(b.moduleId)
    entries.push({
      uid: `bug-${b.id}`,
      kind: 'bug',
      kindLabel: `缺陷·${b.severity}`,
      modCode,
      code: b.bugCode,
      title: b.title,
      moduleId: b.moduleId,
      modulePath: path,
      devOwner: b.assigneeDev,
      extra: b.status,
      searchText: `${b.bugCode} ${modCode} ${b.severity} ${b.title} ${b.assigneeDev} ${path}`.toLowerCase(),
      targetId: b.id,
    })
  }

  // Sort strictly A->Z by Module Call-Number, then by asset code!
  return entries.sort((x, y) => {
    const cmpMod = x.modCode.localeCompare(y.modCode)
    if (cmpMod !== 0) return cmpMod
    return x.code.localeCompare(y.code)
  })
})

const categories = computed(() => {
  const list = allEntries.value
  return [
    { key: 'all' as const, label: '全部馆藏', count: list.length },
    { key: 'module' as const, label: '📚 模块索书架', count: list.filter((i) => i.kind === 'module').length },
    { key: 'case' as const, label: '📘 测试用例', count: list.filter((i) => i.kind === 'case').length },
    { key: 'api' as const, label: '🔌 接口编排', count: list.filter((i) => i.kind === 'api').length },
    { key: 'sql' as const, label: '🗄️ SQL落库校验', count: list.filter((i) => i.kind === 'sql').length },
    { key: 'bug' as const, label: '🐞 缺陷跟踪', count: list.filter((i) => i.kind === 'bug').length },
  ]
})

const filteredResults = computed(() => {
  const q = query.value.trim().toLowerCase()
  return allEntries.value.filter((item) => {
    if (activeCat.value !== 'all' && item.kind !== activeCat.value) return false
    if (!q) return item.kind !== 'module' || activeCat.value === 'module'
    return item.searchText.includes(q)
  })
})

function close() {
  if (props.modelValue) {
    emit('update:modelValue', false)
  }
}

function jumpToModuleShelf(moduleId: string) {
  v2.selectedModuleId = moduleId
  close()
  router.push('/test-cases')
}

function handleSelectResult(item: CatalogEntry) {
  v2.selectedModuleId = item.moduleId
  close()
  if (item.kind === 'module') {
    router.push('/test-cases')
  } else if (item.kind === 'case') {
    router.push({ path: '/test-cases', query: { focusCaseId: item.targetId } })
  } else if (item.kind === 'api') {
    router.push({ path: '/api-cases', query: { focusApiId: item.targetId, tab: 'dataset' } })
  } else if (item.kind === 'sql') {
    router.push({ path: '/api-cases', query: { focusApiId: item.targetId, tab: 'sql' } })
  } else if (item.kind === 'bug') {
    router.push({ path: '/defects', query: { focusBugId: item.targetId } })
  }
}
</script>

<style scoped>
.catalog-header {
  display: flex;
  align-items: center;
  gap: 10px;
}
.catalog-badge {
  font-size: 11px;
  font-weight: 700;
  letter-spacing: 0.06em;
  padding: 2px 8px;
  border-radius: 6px;
  background: rgba(79, 70, 229, 0.12);
  color: #4f46e5;
}
.catalog-title {
  font-size: 15px;
  font-weight: 700;
  color: var(--qa-text);
}
.catalog-shortcut {
  margin-left: auto;
  margin-right: 24px;
  font-size: 11px;
  font-family: Consolas, monospace;
  padding: 2px 7px;
  border-radius: 5px;
  border: 1px solid var(--qa-border);
  color: var(--qa-muted);
}
.catalog-body {
  display: flex;
  flex-direction: column;
  gap: 14px;
}
.cat-pills {
  display: flex;
  gap: 8px;
  flex-wrap: wrap;
}
.cat-pill {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  padding: 5px 11px;
  border-radius: 999px;
  border: 1px solid var(--qa-border);
  background: var(--qa-surface-subtle);
  color: var(--qa-text);
  font-size: 12.5px;
  cursor: pointer;
  transition: all 0.15s;
}
.cat-pill:hover {
  border-color: #6366f1;
}
.cat-pill.active {
  background: #4f46e5;
  border-color: #4f46e5;
  color: #ffffff;
}
.cat-count {
  font-size: 11px;
  opacity: 0.85;
  padding: 0 5px;
  border-radius: 999px;
  background: rgba(255, 255, 255, 0.16);
}
.sec-heading {
  display: flex;
  justify-content: space-between;
  align-items: center;
  font-size: 12.5px;
  font-weight: 600;
  color: var(--qa-text);
  margin-bottom: 8px;
}
.sec-tip {
  font-size: 11.5px;
  font-weight: 400;
  color: var(--qa-muted);
}
.shelf-grid {
  display: grid;
  grid-template-columns: repeat(5, minmax(0, 1fr));
  gap: 8px;
}
@media (max-width: 760px) {
  .shelf-grid {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
}
.shelf-card {
  padding: 10px;
  border-radius: 10px;
  border: 1px solid var(--qa-border);
  background: var(--qa-surface-subtle);
  cursor: pointer;
  transition: all 0.16s;
}
.shelf-card:hover {
  border-color: #4f46e5;
  transform: translateY(-1px);
}
.shelf-top {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 6px;
}
.call-code {
  font-family: Consolas, monospace;
  font-weight: 700;
  font-size: 12px;
  padding: 1px 6px;
  border-radius: 5px;
  background: rgba(79, 70, 229, 0.12);
  color: #4f46e5;
}
.shelf-alert {
  font-size: 11px;
  color: #ef4444;
  font-weight: 600;
}
.shelf-ok {
  font-size: 11px;
  color: #10b981;
}
.shelf-name {
  font-size: 12.5px;
  font-weight: 600;
  color: var(--qa-text);
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}
.shelf-owner {
  font-size: 11px;
  color: var(--qa-muted);
  margin-top: 3px;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}
.shelf-stats {
  margin-top: 6px;
  display: flex;
  gap: 4px;
  font-size: 11px;
  color: var(--qa-muted);
}
.result-list {
  max-height: 310px;
  overflow-y: auto;
  display: flex;
  flex-direction: column;
  gap: 6px;
}
.result-row {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
  padding: 9px 12px;
  border-radius: 9px;
  border: 1px solid var(--qa-border);
  background: var(--qa-surface);
  cursor: pointer;
  transition: all 0.14s;
}
.result-row:hover {
  border-color: #4f46e5;
  background: var(--qa-surface-subtle);
}
.res-left {
  display: flex;
  align-items: center;
  gap: 9px;
  min-width: 0;
}
.res-kind {
  font-size: 11px;
  font-weight: 600;
  padding: 2px 7px;
  border-radius: 5px;
  white-space: nowrap;
}
.res-kind.module {
  background: rgba(99, 102, 241, 0.12);
  color: #4f46e5;
}
.res-kind.case {
  background: rgba(16, 185, 129, 0.12);
  color: #059669;
}
.res-kind.api {
  background: rgba(14, 165, 233, 0.12);
  color: #0284c7;
}
.res-kind.sql {
  background: rgba(245, 158, 11, 0.14);
  color: #d97706;
}
.res-kind.bug {
  background: rgba(239, 68, 68, 0.12);
  color: #dc2626;
}
.res-code {
  font-size: 12px;
  font-weight: 700;
  white-space: nowrap;
}
.res-main {
  min-width: 0;
}
.res-title {
  font-size: 13px;
  font-weight: 600;
  color: var(--qa-text);
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
  max-width: 430px;
}
.res-meta {
  font-size: 11.5px;
  color: var(--qa-muted);
  display: flex;
  gap: 6px;
  flex-wrap: wrap;
}
.res-extra {
  font-family: Consolas, monospace;
}
.res-go {
  font-size: 12px;
  font-weight: 600;
  color: #4f46e5;
  white-space: nowrap;
}
</style>
