<template>
  <div class="v3-cases-page" :class="{expandedStats}">
    <div class="page-head">
      <div class="head-main">
        <div class="eyebrow">TEST CASES · 用例资产</div>
        <h2 class="page-title">测试用例库</h2>
        <p class="page-subtitle">先看完整描述，再一键进入自动化编排；用例状态、最近运行与数据配置在这里统一沉淀。</p>
      </div>
      <div class="head-actions">
        <el-button class="stats-toggle" @click="expandedStats=!expandedStats">{{expandedStats?'收起统计':'统计详情'}}</el-button>
        <el-button
          :icon="Refresh"
          :loading="refreshing"
          :disabled="!appStore.currentProjectId"
          @click="loadCases('refresh')"
        >
          刷新
        </el-button>
        <el-button v-if="appStore.canWriteAsset" type="primary" :icon="Plus" @click="openCreateDialog">
          新建用例
        </el-button>
      </div>
    </div>

    <div v-if="!appStore.currentProjectId" class="state-card">
      <div class="state-icon"><el-icon :size="28"><Folder /></el-icon></div>
      <h3 class="state-title">请先选择项目</h3>
      <p class="state-desc">测试用例库按项目隔离。请在页面顶部的项目选择器中选择一个项目后再查看用例。</p>
    </div>

    <template v-else>
      <div v-if="pageLoading" class="skeleton-panel">
        <el-skeleton :rows="8" animated />
      </div>

      <div v-else-if="loadError" class="state-card">
        <div class="state-icon error"><el-icon :size="28"><Warning /></el-icon></div>
        <h3 class="state-title">用例库加载失败</h3>
        <p class="state-desc">{{ loadError }}</p>
        <div class="state-actions">
          <el-button type="primary" :icon="Refresh" @click="loadCases('retry')">重新加载</el-button>
        </div>
      </div>

      <template v-else>
        <div v-if="store.cases.length" class="stat-strip">
          <div class="v3-stat">
            <div class="stat-icon tone-indigo"><el-icon :size="18"><Document /></el-icon></div>
            <div class="stat-content">
              <div class="stat-label">用例总数</div>
              <div class="stat-value">{{ stats.total }}<span class="stat-unit">条</span></div>
              <div class="stat-hint">覆盖 {{ stats.moduleCount }} 个业务模块</div>
            </div>
          </div>
          <div class="v3-stat">
            <div class="stat-icon tone-green"><el-icon :size="18"><CircleCheck /></el-icon></div>
            <div class="stat-content">
              <div class="stat-label">已完成</div>
              <div class="stat-value">{{ stats.passed }}<span class="stat-unit">条</span></div>
              <div class="stat-hint">完成率 {{ stats.completedRate }}% · 不含需复测</div>
            </div>
          </div>
          <div class="v3-stat">
            <div class="stat-icon tone-amber"><el-icon :size="18"><Warning /></el-icon></div>
            <div class="stat-content">
              <div class="stat-label">需关注</div>
              <div class="stat-value">{{ stats.attention }}<span class="stat-unit">条</span></div>
              <div class="stat-hint">失败 {{ stats.failed }} · 阻塞 {{ stats.blocked }} · 需复测 {{ stats.retest }}</div>
            </div>
          </div>
          <div class="v3-stat">
            <div class="stat-icon tone-sky"><el-icon :size="18"><Connection /></el-icon></div>
            <div class="stat-content">
              <div class="stat-label">待执行</div>
              <div class="stat-value">{{ stats.pending }}<span class="stat-unit">条</span></div>
              <div class="stat-hint">未开始 {{ stats.notStarted }} · 编排中 {{ stats.orchestrating }}</div>
            </div>
          </div>
        </div>

        <div class="scope-line">
          <el-button @click="showFilters=!showFilters">{{showFilters?'收起筛选':'目录与筛选'}}</el-button>
          <div class="scope-summary">
            <button v-if="moduleFilter" type="button" class="module-chip" :title="currentPath + ' · 清除模块筛选'" aria-label="清除已选模块" @click="clearModuleFilter">
              <el-icon><Folder /></el-icon><span>{{ currentPath }}</span><b aria-hidden="true">×</b>
            </button>
            <span v-if="scopeLabel" class="scope-label" :title="scopeLabel">{{ scopeLabel }}</span>
            <span class="scope-count" aria-live="polite">{{filteredCases.length}} 条</span>
            <el-button v-if="hasActiveFilter || badOnly" link @click="resetFilters">重置</el-button>
          </div>
            <div class="sort-tools">
            <el-select v-model="sortBy" class="filter-select sort-select" aria-label="排序方式">
              <el-option v-for="opt in SORT_OPTIONS" :key="opt.value" :label="opt.label" :value="opt.value" />
            </el-select>
            <div class="density-switch" role="group" aria-label="列表密度切换" title="切换列表密度：舒适 / 紧凑">
              <button
                type="button"
                class="density-option"
                :class="{ active: density === 'comfortable' }"
                :aria-pressed="density === 'comfortable'"
                title="舒适视图：显示描述、标签与完整信息"
                @click="density = 'comfortable'"
              >
                舒适
              </button>
              <button
                type="button"
                class="density-option"
                :class="{ active: density === 'compact' }"
                :aria-pressed="density === 'compact'"
                title="紧凑视图：隐藏描述与次要信息，缩小卡片间距"
                @click="density = 'compact'"
              >
                紧凑
              </button>
            </div>
            </div>
        </div>
        <div class="case-browser" :class="{short: pagedCases.length <= 2}">
        <div v-if="showFilters" class="filter-shade" @click="showFilters=false"></div>
        <div v-show="showFilters" class="filter-card">
          <details v-if="folders.length" class="business-legacy">
            <summary>旧目录与模块对应预览</summary>
            <p>原目录保留。需要调整时请编辑用例的业务模块。</p>
            <p v-for="c in store.cases.filter(i=>i.folder_id)" :key="c.id">{{c.id}} · {{folderPath(folders,c.folder_id)}} → {{modulePath(c.module_id)||'未分配'}}</p>
          </details>
          <strong>筛选条件</strong>
          <div class="filter-left">
            <el-input v-model="keyword" class="kw-input" clearable placeholder="搜索标题、编号、标签…">
              <template #prefix><el-icon><Search /></el-icon></template>
            </el-input>
            <CaseModuleTree :key="store.projectId||0" v-model="moduleFilter" v-model:bad-only="badOnly" :cases="matchedCases" @open="openDetail"/>
            <div class="filter-selects">
              <el-select v-model="statusFilter" class="filter-select status-select" clearable placeholder="全部状态">
                <el-option v-for="opt in STATUS_OPTIONS" :key="opt.value" :label="opt.label" :value="opt.value" />
              </el-select>
              <el-select v-model="priorityFilter" class="filter-select priority-select" clearable placeholder="全部优先级">
                <el-option v-for="p in PRIORITIES" :key="p" :label="p + ' 优先级'" :value="p" />
              </el-select>
            </div>
          </div>
          <div class="filter-right">
            <el-button v-if="hasActiveFilter||badOnly" link type="primary" @click="resetFilters">清除筛选</el-button>
            <el-button class="show-results" type="primary" @click="showFilters=false">查看 {{filteredCases.length}} 条结果</el-button>
          </div>
        </div>

        <div class="case-results">
        <div v-if="!store.cases.length" class="state-card">
          <div class="state-icon"><el-icon :size="28"><Document /></el-icon></div>
          <h3 class="state-title">还没有测试用例</h3>
          <p class="state-desc">新建一条用例，补充描述、步骤与预期结果，再进入自动化编排，把接口节点串成可执行的流程。</p>
          <div class="state-actions">
            <el-button v-if="appStore.canWriteAsset" type="primary" :icon="Plus" @click="openCreateDialog">
              新建用例
            </el-button>
            <el-button :icon="Refresh" @click="loadCases('refresh')">刷新</el-button>
          </div>
        </div>

        <div v-else-if="!filteredCases.length" class="state-card compact">
          <div class="state-icon"><el-icon :size="26"><Search /></el-icon></div>
          <h3 class="state-title">没有匹配的用例</h3>
          <p class="state-desc">当前筛选条件下没有结果，共 {{ store.cases.length }} 条用例。试试调整关键词，或清除筛选条件。</p>
          <div class="state-actions">
            <el-button @click="resetFilters">清除全部筛选</el-button>
          </div>
        </div>

        <template v-else>
          <div ref="listAnchorRef" tabindex="0" role="region" aria-label="用例列表" class="case-list" :class="{ 'is-compact': isCompact }">
            <div
              v-for="c in pagedCases"
              :key="c.id"
              class="case-card" :data-case-id="c.id"
              :class="statusClass(c.status, c.needs_retest)"
              role="link"
              tabindex="0"
              :aria-label="'查看用例：' + c.title"
              @click="openDetail(c)"
              @keydown.enter.self="openDetail(c)"
            >
              <div class="case-main">

                <el-tag v-if="c.last_mock" size="small" type="warning">上次模拟 #{{c.last_mock.run_id}} · {{c.last_mock.status==='passed'?'通过':'失败'}}</el-tag>
                <div class="case-title-row">
                  <span class="tc-id" :title="'用例编号：' + c.id">{{ c.id }}</span>
                  <span class="v3-prio" :class="priorityClass(c.priority)">{{ c.priority }}</span>
                  <h3 class="case-title">{{ c.title }}</h3>
                </div>
                <div class="case-meta-row">
                  <span v-if="!moduleFilter || (moduleFilter !== '_none' && c.module_id !== moduleFilter)" class="meta-item">
                    <el-icon><Folder /></el-icon>{{ modulePath(c.module_id) }}
                  </span>
                  <span v-if="!isCompact || moduleFilter" class="meta-item" :title="'最近更新：' + formatDateTime(c.updated_at)">
                    <el-icon><Clock /></el-icon>更新于 {{ formatShortDateTime(c.updated_at) }}
                  </span>
                  <span v-if="!isCompact && c.created_by" class="meta-item">
                    <el-icon><User /></el-icon>{{ c.created_by }}
                  </span>
                  <span v-if="!isCompact && c.tags && c.tags.length" class="case-tags">
                    <span v-for="tag in c.tags" :key="tag" class="v3-tag">{{ tag }}</span>
                  </span>
                </div>
                <p v-if="(!isCompact || pagedCases.length === 1) && c.description" class="case-desc">{{ c.description }}</p>
              </div>

              <div class="case-status-col"><small class="column-label">{{c.conclusion_source||"当前"}}结论 {{c.conclusion_time?formatShortDateTime(c.conclusion_time):""}}</small>
                <span class="v3-status-pill" :class="statusClass(c.status, c.needs_retest)">
                  {{ caseStatusText(c) }}
                </span>
                <span
                  v-if="!isCompact && sublabelOf(c)"
                  class="status-sub"
                  :title="c.needs_retest ? (c.needs_retest_reason || '需重新运行全流程验证') : ''"
                >
                  {{ sublabelOf(c) }}
                </span>
              </div>

              <div class="case-run-col"><small class="column-label">最近自动化</small>
                <div class="run-line">
                  <span class="run-dot" :class="runTone(c)"></span>
                  <span class="run-result" :class="runTone(c)">{{ lastRunTitle(c) }}</span>
                </div>
                <div v-if="c.last_run_at" class="run-sub">{{ lastRunMeta(c) }}</div>
              </div>

              <div class="case-actions" @click.stop>
                <el-button class="go-btn" type="primary" size="small" :icon="Connection" @click="goOrchestration(c)">
                  去编排
                </el-button>
                <div class="action-links">
                  <el-button link type="primary" size="small" @click="openDetail(c)">查看详情</el-button>
                  <el-dropdown v-if="appStore.canWriteAsset" trigger="click">
                    <el-button link size="small">更多 ▾</el-button>
                    <template #dropdown><el-dropdown-menu>
                     <el-dropdown-item @click="openEditDialog(c)">编辑</el-dropdown-item>
                     <el-dropdown-item @click="copyCase(c)">复制用例</el-dropdown-item>
                     <el-dropdown-item divided :disabled="deletingId===c.id" @click="handleDelete(c)">删除</el-dropdown-item>
                    </el-dropdown-menu></template>
                  </el-dropdown>
                </div>
              </div>
            </div>
          </div>

          <div v-if="filteredCases.length" class="pager-card">
            <div class="pager-summary">
              <span class="pager-range">第 <b>{{ rangeStart }}–{{ rangeEnd }}</b> 条</span>
              <span class="pager-slash">/</span>
              <span class="pager-total">共 <b>{{ filteredCases.length }}</b> 条</span>
            </div>
            <el-pagination
              :current-page="safePage"
              :page-size="pageSize"
              :page-sizes="PAGE_SIZES"
              :total="filteredCases.length"
              layout="sizes, prev, pager, next, jumper"
              background
              aria-label="用例列表分页"
              @current-change="handlePageChange"
              @size-change="handlePageSizeChange"
            />
          </div>
        </template>
        </div></div>
      </template>
    </template>

    <el-dialog
      v-model="dialogVisible"
      width="min(760px, 94vw)"
      :close-on-click-modal="false"
      :close-on-press-escape="!saving"
      :show-close="!saving"
      @closed="onDialogClosed"
    >
      <template #header>
        <div class="dialog-head">
          <div class="dialog-head-icon"><el-icon :size="18"><Document /></el-icon></div>
          <div>
            <div class="dialog-title">{{ dialogMode === 'create' ? '新建测试用例' : '编辑测试用例' }}</div>
            <div class="dialog-sub">
              {{ dialogMode === 'create' ? '补充完整描述、步骤与预期结果，保存后进入用例详情' : '修改用例基本信息与描述，保存后立即写入当前项目工作区' }}
            </div>
          </div>
        </div>
      </template>

      <el-form
        ref="formRef"
        :model="form"
        :rules="formRules"
        label-position="top"
        class="case-form"
        @submit.prevent
      >
        <div class="form-grid">
          <el-form-item label="用例标题" prop="title" class="span-2">
            <el-input
              v-model="form.title"
              maxlength="120"
              show-word-limit
              placeholder="例如：会员订阅全链路（含过期权益校验）"
            />
          </el-form-item>
          <el-form-item label="所属模块" prop="module_id">
            <el-select v-model="form.module_id" clearable filterable placeholder="搜索或选择业务模块" style="width: 100%">
              <el-option v-for="opt in moduleOptions" :key="opt.id" :label="opt.label" :value="opt.id" />
            </el-select>
          </el-form-item>
          <el-form-item label="用例负责人"><el-input v-model="form.owner" placeholder="选填，未指定时保留为空" maxlength="60"/></el-form-item>
          <el-form-item label="优先级" prop="priority">
            <el-radio-group v-model="form.priority" class="prio-radio">
              <el-radio-button v-for="p in PRIORITIES" :key="p" :value="p">{{ p }}</el-radio-button>
            </el-radio-group>
          </el-form-item>
          <el-form-item label="标签" prop="tags" class="span-2">
            <el-select
              v-model="form.tags"
              multiple
              filterable
              allow-create
              default-first-option
              :reserve-keyword="false"
              placeholder="选择已有标签，或输入标签后按回车创建"
              style="width: 100%"
              @change="handleTagsChange"
            >
              <el-option v-for="tag in tagOptions" :key="tag" :label="tag" :value="tag" />
            </el-select>
            <div class="form-hint">可从已有标签中选择，或输入新标签后按回车；输入逗号可一次创建多个标签（如 core, smoke）。</div>
          </el-form-item>
          <el-form-item label="用例描述" prop="description" class="span-2">
            <el-input
              v-model="form.description"
              type="textarea"
              :rows="3"
              maxlength="2000"
              show-word-limit
              placeholder="说明测试目标、业务背景与覆盖范围"
            />
          </el-form-item>
          <el-form-item label="前置条件" prop="precondition" class="span-2">
            <el-input
              v-model="form.precondition"
              type="textarea"
              :rows="2"
              maxlength="1000"
              placeholder="执行前需要满足的环境、账号、数据或配置前提"
            />
          </el-form-item>
          <el-form-item label="测试步骤" prop="steps" class="span-2">
            <el-input
              v-model="form.steps"
              type="textarea"
              :rows="4"
              maxlength="3000"
              show-word-limit
              placeholder="按序号分行编写操作步骤，例如：1. 进入自动化编排打开本用例；2. 检查上游变量与数据行；"
            />
          </el-form-item>
          <el-form-item label="预期结果" prop="expected" class="span-2">
            <el-input
              v-model="form.expected"
              type="textarea"
              :rows="3"
              maxlength="2000"
              show-word-limit
              placeholder="描述每个步骤的预期结果、最终状态与断言依据"
            />
          </el-form-item>
        </div>
      </el-form>

      <template #footer>
        <div class="dialog-footer">
          <div v-if="dialogError" class="dialog-error">
            <el-icon><Warning /></el-icon><span>{{ dialogError }}</span>
          </div>
          <span v-else class="dialog-hint">带 <b>*</b> 的为必填项；保存后将同步更新用例更新时间。</span>
          <div class="dialog-actions">
            <el-button :disabled="saving" @click="dialogVisible = false">取消</el-button>
            <el-button type="primary" :loading="saving" @click="submitForm">
              {{ dialogMode === 'create' ? '创建并查看' : '保存修改' }}
            </el-button>
          </div>
        </div>
      </template>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
import { computed, nextTick, reactive, ref, watch, onBeforeUnmount } from 'vue'
import { useRouter } from 'vue-router'
import {
  CircleCheck,
  Clock,
  Connection,
  Document,
  Folder,
  Plus,
  Refresh,
  Search,
  User,
  Warning,
} from '@element-plus/icons-vue'
import { ElMessage, ElMessageBox, type FormInstance, type FormRules } from 'element-plus'
import { useAppStore } from '@/stores/app'
import { useV3WorkspaceStore, type V3Case, type V3Module } from '@/stores/v3Workspace'
import {
  caseStatusText,
  formatDateTime,
  formatShortDateTime,
  moduleLabel,
  statusClass,
  statusLabel,
} from '@/utils/v3'

const router = useRouter()
const appStore = useAppStore()
import CaseModuleTree from '@/components/v3/CaseModuleTree.vue'
import {folderPath} from '@/utils/folders'
const badOnly=ref(false)
const narrow = window.matchMedia('(max-width:1180px)')
const showFilters = ref(!narrow.matches)
function layoutChange(){showFilters.value=!narrow.matches}
narrow.addEventListener('change',layoutChange)
onBeforeUnmount(()=>narrow.removeEventListener('change',layoutChange))
const store = useV3WorkspaceStore()
const folders = computed(()=>store.workspace?.folders||[])
const currentPath = computed(() => moduleFilter.value === '_none' ? '未分配模块' : selectedModuleNode.value?.path || '全部模块')
const scopeLabel = computed(() => [
  badOnly.value && '仅异常',
  keyword.value.trim(),
  STATUS_OPTIONS.find(s => s.value === statusFilter.value)?.label,
  priorityFilter.value,
].filter(Boolean).join(' · ') || (moduleFilter.value ? '' : '全部用例'))

const PRIORITIES = ['P0', 'P1', 'P2'] as const
type PriorityValue = (typeof PRIORITIES)[number]

const STATUS_OPTIONS = [
  { value: 'not_started', label: '未开始' },
  { value: 'orchestrating', label: '编排中' },
  { value: 'auto_passed', label: '自动化通过' },
  { value: 'manual_passed', label: '人工通过' },
  { value: 'blocked', label: '人工阻塞' },
  { value: 'failed', label: '失败' },
  { value: 'needs_retest', label: '需复测（叠加）' },
] as const

type SortValue = 'updated_desc' | 'last_run_desc' | 'priority_asc' | 'attention_first'
const SORT_OPTIONS: Array<{ value: SortValue; label: string }> = [
  { value: 'updated_desc', label: '最近更新优先' },
  { value: 'last_run_desc', label: '最近运行优先' },
  { value: 'priority_asc', label: '优先级 P0 → P2' },
  { value: 'attention_first', label: '需关注优先' },
]

const PAGE_SIZES = [12, 24, 48, 96]
const DEFAULT_PAGE_SIZE = 12
type DensityValue = 'comfortable' | 'compact'

const keyword = ref('')
const moduleFilter = ref('')
const statusFilter = ref('')
const priorityFilter = ref('')
const sortBy = ref<SortValue>('updated_desc')
const density = ref<DensityValue>('compact')
const currentPage = ref(1)
const pageSize = ref(DEFAULT_PAGE_SIZE)

const pageLoading = ref(false)
const refreshing = ref(false)
const loadError = ref('')
const deletingId = ref('')
const expandedStats=ref(false)
const listAnchorRef = ref<HTMLElement | null>(null)
let loadSeq = 0

interface ModuleOption {
  id: string
  label: string
}

interface ModuleTreeNode {
  id: string
  name: string
  /** 完整模块路径，作为选中后的展示值与默认搜索文本 */
  label: string
  path: string
  directCount: number
  caseCount: number
  children: ModuleTreeNode[]
}

const MODULE_TREE_PROPS = { label: 'label', children: 'children' }

interface CaseFormState {
  owner:string
  title: string
  module_id: string
  priority: PriorityValue
  tags: string[]
  description: string
  precondition: string
  steps: string
  expected: string
}

function emptyForm(): CaseFormState {
  return {
    title: '',
    module_id: '',
    owner:'',
    priority: 'P1',
    tags: [],
    description: '',
    precondition: '',
    steps: '',
    expected: '',
  }
}

const form = reactive<CaseFormState>(emptyForm())
const dialogVisible = ref(false)
const dialogMode = ref<'create' | 'edit'>('create')
const editingCaseId = ref('')
const saving = ref(false)
const dialogError = ref('')
const formRef = ref<FormInstance>()

const formRules: FormRules = {
  title: [
    {
      required: true,
      trigger: 'blur',
      validator: (_rule: unknown, value: unknown, callback: (error?: Error) => void) => {
        const text = String(value === null || value === undefined ? '' : value).trim()
        if (!text) {
          callback(new Error('请输入用例标题'))
        } else if (text.length < 2) {
          callback(new Error('用例标题至少需要 2 个字符'))
        } else if (text.length > 120) {
          callback(new Error('用例标题不能超过 120 个字符'))
        } else {
          callback()
        }
      },
    },
  ],
  priority: [{ required: true, message: '请选择优先级', trigger: 'change' }],
}

// 模块树：从 store.modules 的 parent_id 关系递归构建（支持任意层级），并聚合每个节点的用例数。
// 计数为“本模块 + 所有子孙模块”的用例总数，与选中父模块后 isDescendantOf 的筛选结果保持一致。
const moduleTreeData = computed<ModuleTreeNode[]>(() => {
  const modules: V3Module[] = store.modules || []
  const cases: V3Case[] = store.cases || []
  const byId = new Map(modules.map((m) => [m.id, m]))
  const childrenByParent = new Map<string, V3Module[]>()
  modules.forEach((m) => {
    const pid = m.parent_id
    if (pid && pid !== m.id && byId.has(pid)) {
      const list = childrenByParent.get(pid)
      if (list) list.push(m)
      else childrenByParent.set(pid, [m])
    }
  })
  const directCounts = new Map<string, number>()
  cases.forEach((c) => {
    if (!c.module_id) return
    directCounts.set(c.module_id, (directCounts.get(c.module_id) || 0) + 1)
  })
  const sortModules = (list: V3Module[]) =>
    [...list].sort(
      (a, b) => (a.sort || 0) - (b.sort || 0) || String(a.name || '').localeCompare(String(b.name || ''), 'zh-CN'),
    )
  const visited = new Set<string>()
  const buildNode = (m: V3Module, parentPath: string, ancestors: Set<string>): ModuleTreeNode => {
    visited.add(m.id)
    const name = m.name || '未命名模块'
    const path = parentPath ? parentPath + ' / ' + name : name
    const trail = new Set(ancestors)
    trail.add(m.id)
    const children = sortModules(
      (childrenByParent.get(m.id) || []).filter((ch) => !trail.has(ch.id) && !visited.has(ch.id)),
    ).map((ch) => buildNode(ch, path, trail))
    const directCount = directCounts.get(m.id) || 0
    return {
      id: m.id,
      name,
      label: path,
      path,
      directCount,
      caseCount: directCount + children.reduce((sum, ch) => sum + ch.caseCount, 0),
      children,
    }
  }
  // 根节点：无父模块、父模块缺失/自引用；其余无法从根到达的节点（环形引用等异常数据）也会补在末尾，保证模块不丢失
  const roots = sortModules(
    modules.filter((m) => {
      const pid = m.parent_id
      return !pid || pid === m.id || !byId.has(pid)
    }),
  ).map((m) => buildNode(m, '', new Set()))
  sortModules(modules.filter((m) => !visited.has(m.id))).forEach((m) => roots.push(buildNode(m, '', new Set())))
  return roots
})

const modulePathById = computed(() => {
  const map = new Map<string, string>()
  const walk = (nodes: ModuleTreeNode[]) => {
    nodes.forEach((node) => {
      map.set(node.id, node.path)
      if (node.children.length) walk(node.children)
    })
  }
  walk(moduleTreeData.value)
  return map
})

function modulePath(moduleId?: string | null): string {
  if (!moduleId) return '未分组'
  return modulePathById.value.get(moduleId) || moduleLabel(store.modules, moduleId)
}

function findModuleNode(nodes: ModuleTreeNode[], id: string): ModuleTreeNode | null {
  for (const node of nodes) {
    if (node.id === id) return node
    const hit = findModuleNode(node.children, id)
    if (hit) return hit
  }
  return null
}

// 默认展开一级：仅根模块展开，直接看到一级子模块；更深的层级按需展开或搜索命中后自动展开
const defaultExpandedModuleKeys = computed(() => moduleTreeData.value.map((node) => node.id))

const selectedModuleNode = computed<ModuleTreeNode | null>(() => {
  if (!moduleFilter.value) return null
  return findModuleNode(moduleTreeData.value, moduleFilter.value)
})

function clearModuleFilter() {
  moduleFilter.value = ''
}

const moduleOptions = computed<ModuleOption[]>(() => {
  const opts: ModuleOption[] = []
  const walk = (nodes: ModuleTreeNode[]) => {
    nodes.forEach((node) => {
      opts.push({ id: node.id, label: node.path })
      if (node.children.length) walk(node.children)
    })
  }
  walk(moduleTreeData.value)
  return opts
})

const tagOptions = computed<string[]>(() => {
  const set = new Set<string>()
  store.cases.forEach((c) => {
    ;(c.tags || []).forEach((t) => {
      if (t) set.add(t)
    })
  })
  ;(form.tags || []).forEach((t) => {
    if (t) set.add(t)
  })
  return Array.from(set).sort((a, b) => a.localeCompare(b))
})

const hasActiveFilter = computed(() =>
  Boolean(keyword.value.trim() || moduleFilter.value || statusFilter.value || priorityFilter.value),
)

const stats = computed(() => {
  const all = store.cases
  let passed = 0
  let failed = 0
  let blocked = 0
  let retest = 0
  let notStarted = 0
  let orchestrating = 0
  let attention = 0
  const modulesUsed = new Set<string>()
  all.forEach((c) => {
    if (c.module_id) modulesUsed.add(c.module_id)
    if (c.status === 'failed') failed += 1
    if (c.status === 'blocked') blocked += 1
    if (c.needs_retest) retest += 1
    if (c.status === 'not_started') notStarted += 1
    if (c.status === 'orchestrating') orchestrating += 1
    if (c.needs_retest || c.status === 'failed' || c.status === 'blocked') attention += 1
    if (!c.needs_retest && (c.status === 'auto_passed' || c.status === 'manual_passed')) passed += 1
  })
  const total = all.length
  return {
    total,
    passed,
    attention,
    pending: notStarted + orchestrating,
    completedRate: total ? Math.round((passed / total) * 100) : 0,
    failed,
    blocked,
    retest,
    notStarted,
    orchestrating,
    moduleCount: modulesUsed.size,
  }
})

const matchedCases = computed<V3Case[]>(() => {
  const kw = keyword.value.trim().toLowerCase()
  return store.cases.filter((c) => {
    if (statusFilter.value) {
      if (statusFilter.value === 'needs_retest') {
        if (!c.needs_retest) return false
      } else if (c.status !== statusFilter.value || c.needs_retest) {
        return false
      }
    }
    if (priorityFilter.value && c.priority !== priorityFilter.value) return false
    if (kw) {
      const hay = [
        c.id,
        c.title,
        c.description || '',
        c.precondition || '',
        c.steps || '',
        c.expected || '',
        c.created_by || '',
        modulePath(c.module_id),
        ...(c.tags || []),
      ]
        .join(' ')
        .toLowerCase()
      if (!hay.includes(kw)) return false
    }
    return true
  })
})
const filteredCases = computed<V3Case[]>(() => {
  const sorted = matchedCases.value.filter(c=>(!badOnly.value||!c.needs_retest&&['failed','blocked'].includes(c.status))&&(!moduleFilter.value||(moduleFilter.value==='_none'?!c.module_id:isDescendantOf(c.module_id,moduleFilter.value))))
  sorted.sort((a, b) => {
    if (sortBy.value === 'priority_asc') {
      const diff = priorityRank(a.priority) - priorityRank(b.priority)
      if (diff !== 0) return diff
      return timeValue(b.updated_at || b.created_at) - timeValue(a.updated_at || a.created_at)
    }
    if (sortBy.value === 'last_run_desc') {
      const diff = timeValue(b.last_run_at) - timeValue(a.last_run_at)
      if (diff !== 0) return diff
      return timeValue(b.updated_at || b.created_at) - timeValue(a.updated_at || a.created_at)
    }
    if (sortBy.value === 'attention_first') {
      const diff = attentionRank(a) - attentionRank(b)
      if (diff !== 0) return diff
      const prio = priorityRank(a.priority) - priorityRank(b.priority)
      if (prio !== 0) return prio
      return timeValue(b.updated_at || b.created_at) - timeValue(a.updated_at || a.created_at)
    }
    return timeValue(b.updated_at || b.created_at) - timeValue(a.updated_at || a.created_at)
  })
  return sorted
})

// 客户端分页：始终对 filteredCases 做 slice，排序/筛选/项目切换/越界回退均作用在完整结果集上。
const isCompact = computed(() => density.value === 'compact')
const totalPages = computed(() => Math.max(1, Math.ceil(filteredCases.value.length / pageSize.value)))
// 渲染时以 safePage 为准，即使数据收缩的瞬间 currentPage 尚未被 watcher 收敛，也不会出现空白页。
const safePage = computed(() => Math.min(Math.max(1, currentPage.value), totalPages.value))
const pagedCases = computed<V3Case[]>(() => {
  const start = (safePage.value - 1) * pageSize.value
  return filteredCases.value.slice(start, start + pageSize.value)
})
const rangeStart = computed(() => (filteredCases.value.length ? (safePage.value - 1) * pageSize.value + 1 : 0))
const rangeEnd = computed(() => Math.min(safePage.value * pageSize.value, filteredCases.value.length))

// 关键词 / 模块 / 状态 / 优先级 / 排序变化 -> 自动回第 1 页（项目切换由 resetFilters 处理）。
watch([badOnly,keyword, moduleFilter, statusFilter, priorityFilter, sortBy], () => {
  currentPage.value = 1
})

// 数据变化 / 删除 / 筛选导致总页数收缩时，页码自动回退到最后一页（删空一页时回退到新的末页）。
watch([badOnly,keyword,moduleFilter,statusFilter,priorityFilter,sortBy,currentPage,pageSize],()=>{
  if(listAnchorRef.value)listAnchorRef.value.scrollTop=0
},{flush:'post'})
watch([totalPages, pageSize], () => {
  const max = totalPages.value
  if (currentPage.value > max) currentPage.value = max
  else if (currentPage.value < 1) currentPage.value = 1
})

watch(
  () => appStore.currentProjectId,
  (pid, oldPid) => {
    if (pid !== oldPid) resetFilters()
    void loadCases('initial').then(()=>{
      const q=router.currentRoute.value.query
      if(q.create==='1'){
        moduleFilter.value=store.modules.find(m=>m.id===q.module)?.id||''
        openCreateDialog()
        void router.replace({path:'/test-cases'})
      }else if(oldPid===undefined){
        const saved=sessionStorage.getItem('qa:case-filter:'+pid)
        if(saved){
         // 只在返回列表时恢复一次，避免清空条件后刷新又回到旧筛选。
         sessionStorage.removeItem('qa:case-filter:'+pid)
         const s=JSON.parse(saved)
         keyword.value=s.keyword;moduleFilter.value=s.module;statusFilter.value=s.status;priorityFilter.value=s.priority;badOnly.value=s.bad
         if(s.sort)sortBy.value=s.sort
         if(s.density)density.value=s.density
         if(s.size)pageSize.value=s.size
         nextTick(()=>{currentPage.value=s.page||1;nextTick(()=>{
          const list=listAnchorRef.value
          if(!list||store.projectId!==pid)return
          list.scrollTop=s.top||0
          const row=list.querySelector<HTMLElement>('[data-case-id="'+CSS.escape(s.id)+'"]')
          if(row){
            const bounds=list.getBoundingClientRect(),rect=row.getBoundingClientRect()
            if(rect.top<bounds.top||rect.bottom>bounds.bottom) list.scrollTop+=rect.top-bounds.top
          }
         })})
        }
      }
    })
  },
  { immediate: true },
)

function extractError(e: any, fallback: string): string {
  const detail = e?.response?.data?.detail
  if (typeof detail === 'string' && detail.trim()) return detail
  if (e?.message) return String(e.message)
  return fallback
}

async function loadCases(mode: 'initial' | 'refresh' | 'retry' = 'initial') {
  const pid = appStore.currentProjectId
  if (!pid) return
  const seq = ++loadSeq
  loadError.value = ''
  if (mode === 'initial' && store.projectId === pid && store.workspace) return
  if (mode === 'refresh') {
    refreshing.value = true
  } else {
    pageLoading.value = true
  }
  try {
    const opts: { force?: boolean } = mode === 'initial' ? {} : { force: true }
    await store.load(pid, opts)
  } catch (e: any) {
    if (seq === loadSeq) loadError.value = extractError(e, '加载用例库失败，请稍后重试')
  } finally {
    if (seq === loadSeq) {
      pageLoading.value = false
      refreshing.value = false
    }
  }
}

function resetFilters() {
  badOnly.value=false
  keyword.value = ''
  moduleFilter.value = ''
  statusFilter.value = ''
  priorityFilter.value = ''
  currentPage.value = 1
}

function handlePageChange(page: number) {
  const parsed = Number(page)
  const next = Math.min(Math.max(1, Number.isFinite(parsed) ? Math.trunc(parsed) : 1), totalPages.value)
  if (next === currentPage.value) return
  currentPage.value = next
  // 从页脚翻页后回到列表顶部，避免停留在上一页的页脚位置。
  void nextTick(() => {
    if(listAnchorRef.value)listAnchorRef.value.scrollTop=0
  })
}

function handlePageSizeChange(size: number) {
  const next = PAGE_SIZES.includes(Number(size)) ? Number(size) : DEFAULT_PAGE_SIZE
  if (pageSize.value !== next) pageSize.value = next
  currentPage.value = 1
}

function priorityRank(priority: string): number {
  if (priority === 'P0') return 0
  if (priority === 'P1') return 1
  if (priority === 'P2') return 2
  return 9
}

function attentionRank(c: V3Case): number {
  if (c.needs_retest) return 0
  if (c.status === 'failed') return 1
  if (c.status === 'blocked') return 2
  if (c.status === 'orchestrating') return 3
  if (c.status === 'not_started') return 4
  return 5
}

function timeValue(value?: string | null): number {
  if (!value) return 0
  const t = new Date(value).getTime()
  return Number.isNaN(t) ? 0 : t
}

function isDescendantOf(moduleId: string | null | undefined, ancestorId: string): boolean {
  if (!moduleId) return false
  let current: V3Module | undefined = store.modules.find((m) => m.id === moduleId)
  let depth = 0
  while (current && depth < 12) {
    if (current.id === ancestorId) return true
    const parentId = current.parent_id
    current = parentId ? store.modules.find((m) => m.id === parentId) : undefined
    depth += 1
  }
  return false
}

function priorityClass(priority: string): string {
  if (priority === 'P0') return 'p0'
  if (priority === 'P1') return 'p1'
  return 'p2'
}

function sublabelOf(c: V3Case): string {
  if (c.pass_sublabel) return c.pass_sublabel
  return c.needs_retest ? statusLabel(c.status) : ''
}

function runTone(c: V3Case): 'ok' | 'bad' | 'none' {
  if (c.last_run_status === 'passed') return 'ok'
  if (c.last_run_status === 'failed') return 'bad'
  return 'none'
}

function lastRunTitle(c: V3Case): string {
  if (c.last_run_status === 'passed') {
    const sub = c.pass_sublabel || ''
    return sub && sub.indexOf('人工') === -1 ? sub : '运行通过'
  }
  if (c.last_run_status === 'failed') return '运行失败'
  if (c.last_run_at) return '已执行'
  return '暂无运行'
}

function lastRunMeta(c: V3Case): string {
  if (!c.last_run_at && !c.last_run_status) return '尚未在编排工作台执行'
  const mode = c.last_run_mode === 'single' ? '单数据' : c.last_run_mode === 'batch' ? '数据驱动' : '自动化'
  return mode + ' · ' + formatShortDateTime(c.last_run_at)
}

function rememberList(c:V3Case){
  sessionStorage.setItem('qa:case-filter:'+store.projectId,JSON.stringify({keyword:keyword.value,module:moduleFilter.value,status:statusFilter.value,priority:priorityFilter.value,bad:badOnly.value,density:density.value,sort:sortBy.value,page:currentPage.value,size:pageSize.value,id:c.id,top:listAnchorRef.value?.scrollTop}))
}
function openDetail(c: V3Case) {
  rememberList(c)
  void router.push({ path: '/test-cases/' + encodeURIComponent(c.id) })
}

function goOrchestration(c: V3Case) {
  rememberList(c)
  void router.push({ path: '/orchestration', query: { caseId: c.id } })
}

function openCreateDialog() {
  if (!appStore.canWriteAsset) return
  dialogMode.value = 'create'
  editingCaseId.value = ''
  Object.assign(form, emptyForm())
  form.module_id=moduleFilter.value==='_none'?'':moduleFilter.value
  dialogError.value = ''
  dialogVisible.value = true
  void nextTick(() => {
    formRef.value?.clearValidate()
  })
}

async function copyCase(c:V3Case){
 try{await ElMessageBox.confirm('复制基本信息、编排和测试数据，不复制执行记录及证据。','复制用例')}catch{return}
 const created=store.createCase({...c,tags:[...c.tags],title:c.title+' · 副本'})
 created.orchestration=JSON.parse(JSON.stringify(c.orchestration))
 created.dataset=JSON.parse(JSON.stringify(c.dataset))
 await store.saveNow()
 ElMessage.success('已复制 '+created.title)
}
function openEditDialog(c: V3Case) {
  if (!appStore.canWriteAsset) return
  dialogMode.value = 'edit'
  editingCaseId.value = c.id
  const rawPriority = c.priority
  const priority: PriorityValue = rawPriority === 'P0' || rawPriority === 'P1' || rawPriority === 'P2' ? rawPriority : 'P1'
  Object.assign(form, {
    title: c.title || '',
    module_id: c.module_id || '',
    owner:c.owner||'',
    priority,
    tags: [...(c.tags || [])],
    description: c.description || '',
    precondition: c.precondition || '',
    steps: c.steps || '',
    expected: c.expected || '',
  })
  dialogError.value = ''
  dialogVisible.value = true
  void nextTick(() => {
    formRef.value?.clearValidate()
  })
}

function normalizeTags(tags: string[]): string[] {
  const out: string[] = []
  const seen = new Set<string>()
  ;(tags || []).forEach((raw) => {
    String(raw)
      .split(/[,，]/)
      .forEach((part) => {
        const t = part.trim()
        if (t && !seen.has(t)) {
          seen.add(t)
          out.push(t)
        }
      })
  })
  return out
}

function handleTagsChange(value: string[]) {
  form.tags = normalizeTags(value || [])
}

function onDialogClosed() {
  dialogError.value = ''
}

async function submitForm() {
  if (saving.value || !formRef.value) return
  dialogError.value = ''
  let valid = false
  try {
    valid = await formRef.value.validate()
  } catch {
    valid = false
  }
  if (!valid) return
  const payload: Partial<V3Case> = {
    title: form.title.trim(),
    module_id: form.module_id || null,
    owner:form.owner.trim(),
    priority: form.priority,
    tags: normalizeTags(form.tags),
    description: form.description.trim(),
    precondition: form.precondition.trim(),
    steps: form.steps.trim(),
    expected: form.expected.trim(),
  }
  saving.value = true
  const isCreate = dialogMode.value === 'create'
  let createdId = ''
  try {
    if (isCreate) {
      const created = store.createCase(payload)

      createdId = created.id
      await store.saveNow()
      dialogVisible.value = false
      ElMessage.success('用例已创建')
      await router.push({ path: '/test-cases/' + encodeURIComponent(created.id) })
    } else if (editingCaseId.value) {
      store.updateCase(editingCaseId.value, payload)
      await store.saveNow()
      dialogVisible.value = false
      ElMessage.success('用例已保存')
    }
  } catch (e: any) {
    dialogError.value = store.saveError || extractError(e, '保存失败，请稍后重试')
    if (isCreate && createdId) {
      store.deleteCase(createdId)
      store.dirty = false
    }
  } finally {
    saving.value = false
  }
}

async function handleDelete(c: V3Case) {
  if (!appStore.canWriteAsset || deletingId.value) return
  try {
    await ElMessageBox.confirm(
      '删除后，用例「' + c.title + '」的描述、编排节点与数据配置将一并移除，且不可恢复。',
      '删除测试用例',
      {
        type: 'warning',
        confirmButtonText: '确认删除',
        cancelButtonText: '取消',
        confirmButtonClass: 'el-button--danger',
        closeOnClickModal: false,
      },
    )
  } catch {
    return
  }
  deletingId.value = c.id
  try {
    store.deleteCase(c.id)
    await store.saveNow()
    ElMessage.success('用例已删除')
  } catch {
    const pid = appStore.currentProjectId
    if (pid) {
      try {
        await store.load(pid, { force: true })
      } catch {
        // 错误已由拦截器提示
      }
    }
  } finally {
    deletingId.value = ''
  }
}
</script>

<style scoped>
.v3-cases-page {
  max-width: none;
  margin: 0 auto;
  padding-bottom: 36px;
}

.page-head {
  display: flex;
  align-items: flex-end;
  justify-content: space-between;
  gap: 16px;
  flex-wrap: wrap;
  margin-bottom: 18px;
}

.eyebrow {
  display: inline-flex;
  align-items: center;
  gap: 8px;
  font-size: 11px;
  font-weight: 700;
  letter-spacing: 0.1em;
  color: var(--el-color-primary);
  text-transform: uppercase;
  margin-bottom: 7px;
}

.eyebrow::before {
  content: '';
  width: 16px;
  height: 2px;
  border-radius: 2px;
  background: currentColor;
}

.page-title {
  font-size: 24px;
  line-height: 1.3;
  letter-spacing: -0.02em;
}

.page-subtitle {
  margin-top: 6px;
  max-width: 720px;
}

.head-actions {
  display: flex;
  align-items: center;
  gap: 10px;
  flex-wrap: wrap;
}

.head-actions :deep(.el-button) {
  height: 36px;
  padding: 0 15px;
}

.stat-strip {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 12px;
  margin-bottom: 14px;
}

.v3-stat {
  display: flex;
  align-items: flex-start;
  gap: 12px;
  padding: 14px 16px;
  border: 1px solid var(--qa-border);
  border-radius: 14px;
  background: var(--qa-surface);
  box-shadow: var(--qa-shadow-sm);
  transition: border-color 0.16s ease, box-shadow 0.16s ease;
}

.v3-stat:hover {
  border-color: rgba(99, 102, 241, 0.4);
  box-shadow: var(--qa-shadow-md);
}

.stat-icon {
  width: 36px;
  height: 36px;
  border-radius: 11px;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
}

.stat-icon.tone-indigo {
  color: #4f46e5;
  background: rgba(79, 70, 229, 0.1);
}

.stat-icon.tone-green {
  color: #15803d;
  background: rgba(22, 163, 74, 0.11);
}

.stat-icon.tone-amber {
  color: #b45309;
  background: rgba(217, 119, 6, 0.12);
}

.stat-icon.tone-sky {
  color: #0369a1;
  background: rgba(2, 132, 199, 0.11);
}

.stat-content {
  min-width: 0;
  flex: 1;
}

.stat-label {
  font-size: 12px;
  font-weight: 600;
  color: var(--qa-muted);
  line-height: 1.4;
}

.stat-value {
  display: flex;
  align-items: baseline;
  gap: 4px;
  margin-top: 3px;
  font-size: 25px;
  font-weight: 700;
  line-height: 1.2;
  letter-spacing: -0.02em;
  color: var(--qa-text);
}

.stat-unit {
  font-size: 11px;
  font-weight: 500;
  color: var(--qa-muted);
}

.stat-hint {
  margin-top: 4px;
  font-size: 11px;
  color: var(--qa-muted);
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.filter-card {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
  flex-wrap: wrap;
  padding: 12px 14px;
  margin-bottom: 14px;
  border: 1px solid var(--qa-border);
  border-radius: 14px;
  background: var(--qa-surface);
  box-shadow: var(--qa-shadow-sm);
}

.filter-left {
  display: flex;
  align-items: center;
  gap: 10px;
  flex-wrap: wrap;
  flex: 1 1 auto;
  min-width: 0;
}

.filter-right {
  display: flex;
  align-items: center;
  gap: 10px;
  flex-wrap: wrap;
}

.kw-input {
  width: 260px;
  min-width: 200px;
  flex: 1 1 240px;
  max-width: 330px;
}

.filter-select {
  width: 150px;
}

.module-select {
  width: 210px;
}

.priority-select {
  width: 132px;
}

.sort-select {
  width: 166px;
}

.filter-card :deep(.el-input__wrapper),
.filter-card :deep(.el-select__wrapper) {
  border-radius: 9px;
}

.result-count {
  font-size: 12px;
  color: var(--qa-muted);
  white-space: nowrap;
}

.result-count b {
  color: var(--qa-text);
  font-weight: 700;
}

/* 密度切换：沿用筛选栏的圆角、边框与主色 token，做成轻量分段按钮 */
.density-switch {
  display: inline-flex;
  align-items: center;
  gap: 2px;
  padding: 2px;
  border: 1px solid var(--qa-border);
  border-radius: 9px;
  background: var(--qa-surface-subtle);
}

.density-option {
  height: 26px;
  padding: 0 10px;
  border: 0;
  border-radius: 7px;
  background: transparent;
  color: var(--qa-muted);
  font-family: inherit;
  font-size: 12px;
  font-weight: 600;
  line-height: 1;
  white-space: nowrap;
  cursor: pointer;
  transition: color 0.16s ease, background-color 0.16s ease, box-shadow 0.16s ease;
}

.density-option:hover {
  color: var(--qa-text);
}

.density-option.active {
  color: var(--el-color-primary);
  background: var(--el-color-primary-light-9);
  box-shadow: 0 1px 2px rgba(15, 23, 42, 0.08);
}

.density-option:focus-visible {
  outline: 2px solid var(--el-color-primary);
  outline-offset: 1px;
}

.scope-summary,.module-chip { display:flex; align-items:center; min-width:0; gap:8px }
.scope-summary { flex:1; }
.scope-count { white-space:nowrap }
.module-chip {
  max-width:100%; min-width:0; padding:5px 9px; border:1px solid var(--el-color-primary-light-7);
  border-radius:7px; background:var(--el-color-primary-light-9); color:var(--el-color-primary);
  font:inherit; cursor:pointer;
}
.module-chip span,.scope-label { overflow:hidden; text-overflow:ellipsis; white-space:nowrap }
.module-chip b { font-size:15px; line-height:1 }
.module-chip:hover { border-color:var(--el-color-primary) }
.filter-selects { display:grid; gap:12px }

/* 模块树下拉（teleport 到 body）：只限制高度/宽度，配色由 Element Plus 深色变量与下方节点样式负责 */
:global(.module-tree-popper) {
  min-width: 268px;
}

:global(.module-tree-popper .el-tree) {
  max-height: 320px;
  overflow-y: auto;
  padding: 4px 0;
}

.module-tree-node {
  display: inline-flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  width: 100%;
  min-width: 0;
  padding-right: 8px;
}

.module-tree-name {
  min-width: 0;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  font-size: 12.5px;
  line-height: 22px;
  color: var(--qa-text);
}

.module-tree-count {
  flex-shrink: 0;
  min-width: 23px;
  padding: 0 6px;
  border: 1px solid var(--qa-border);
  border-radius: 999px;
  background: var(--qa-surface-subtle);
  color: var(--qa-muted);
  font-size: 10.5px;
  font-variant-numeric: tabular-nums;
  font-weight: 700;
  line-height: 17px;
  text-align: center;
}

.module-tree-count.zero {
  opacity: 0.55;
}

.skeleton-panel {
  padding: 22px 24px;
  border: 1px solid var(--qa-border);
  border-radius: 16px;
  background: var(--qa-surface);
}

.case-list {
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.case-card {
  position: relative;
  display: grid;
  grid-template-columns: minmax(0, 1fr) 112px 176px 128px;
  grid-template-areas: 'main status run actions';
  gap: 18px;
  align-items: center;
  padding: 15px 18px 15px 22px;
  border: 1px solid var(--qa-border);
  border-radius: 14px;
  background: var(--qa-surface);
  box-shadow: var(--qa-shadow-sm);
  cursor: pointer;
  overflow: hidden;
  transition: border-color 0.16s ease, box-shadow 0.16s ease, transform 0.16s ease;
}

.case-card::before {
  content: '';
  position: absolute;
  left: 0;
  top: 0;
  bottom: 0;
  width: 3px;
  background: #94a3b8;
}

.case-card.is-auto-passed::before {
  background: #16a34a;
}

.case-card.is-manual-passed::before {
  background: #0d9488;
}

.case-card.is-orchestrating::before {
  background: #4f46e5;
}

.case-card.is-not-started::before {
  background: #94a3b8;
}

.case-card.is-failed::before {
  background: #dc2626;
}

.case-card.is-blocked::before {
  background: #d97706;
}

.case-card.is-needs-retest::before {
  background: #ea580c;
}

.case-card.is-needs-retest {
  border-color: rgba(234, 88, 12, 0.3);
}

.case-card:hover {
  border-color: rgba(99, 102, 241, 0.5);
  box-shadow: var(--qa-shadow-md);
  transform: translateY(-1px);
}

.case-card:focus-visible {
  outline: 2px solid var(--el-color-primary);
  outline-offset: 2px;
}

.case-main {
  grid-area: main;
  min-width: 0;
}

.case-title-row {
  display: flex;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
}

.tc-id {
  display: inline-flex;
  align-items: center;
  padding: 2px 7px;
  border-radius: 6px;
  font-family: 'JetBrains Mono', Consolas, Monaco, monospace;
  font-size: 11px;
  font-weight: 700;
  letter-spacing: 0.01em;
  color: var(--el-color-primary);
  background: var(--el-color-primary-light-9);
  border: 1px solid var(--el-color-primary-light-8);
  white-space: nowrap;
}

.case-title {
  margin: 0;
  font-size: 15px;
  font-weight: 650;
  line-height: 1.45;
  color: var(--qa-text);
  word-break: break-word;
  transition: color 0.16s ease;
}

.case-card:hover .case-title {
  color: var(--el-color-primary);
}

.case-meta-row {
  display: flex;
  align-items: center;
  gap: 6px 12px;
  flex-wrap: wrap;
  margin-top: 8px;
  font-size: 12px;
  color: var(--qa-muted);
}

.meta-item {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  line-height: 1.5;
}

.meta-item .el-icon {
  font-size: 13px;
}

.case-tags {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  flex-wrap: wrap;
}

.case-desc {
  margin: 8px 0 0;
  font-size: 12.5px;
  line-height: 1.65;
  color: var(--qa-muted);
  display: -webkit-box;
  -webkit-line-clamp: 2;
  -webkit-box-orient: vertical;
  overflow: hidden;
}

.case-status-col {
  grid-area: status;
  display: flex;
  flex-direction: column;
  align-items: flex-start;
  gap: 4px;
  min-width: 0;
}

.status-sub {
  font-size: 11px;
  line-height: 1.45;
  color: var(--qa-muted);
  word-break: break-word;
}

.case-run-col {
  grid-area: run;
  min-width: 0;
}

.run-line {
  display: flex;
  align-items: center;
  gap: 6px;
  font-size: 12.5px;
  font-weight: 600;
  line-height: 1.45;
}

.run-dot {
  width: 7px;
  height: 7px;
  border-radius: 50%;
  flex-shrink: 0;
  background: #94a3b8;
}

.run-dot.ok {
  background: #16a34a;
}

.run-dot.bad {
  background: #dc2626;
}

.run-result {
  color: var(--qa-muted);
  word-break: break-word;
}

.run-result.ok {
  color: #15803d;
}

.run-result.bad {
  color: #b91c1c;
}

.run-sub {
  margin-top: 3px;
  font-size: 11px;
  line-height: 1.5;
  color: var(--qa-muted);
}

.case-actions {
  grid-area: actions;
  display: flex;
  flex-direction: column;
  align-items: flex-end;
  gap: 6px;
}

.go-btn {
  height: 28px;
  padding: 0 11px;
  font-size: 12px;
}

.action-links {
  display: flex;
  align-items: center;
  gap: 1px;
  flex-wrap: wrap;
  justify-content: flex-end;
}

.action-links :deep(.el-button) {
  height: auto;
  padding: 1px 3px;
  margin-left: 0;
  font-size: 11.5px;
}

/* 紧凑密度：隐藏描述/标签/次要信息后，缩小卡片内边距与行距，保留标题、编号、优先级、模块、状态、最近运行与全部操作 */
.case-list.is-compact .case-card {
  padding: 9px 16px 9px 20px;
  gap: 12px;
}

.case-list.is-compact .case-title {
  font-size: 14px;
  line-height: 1.4;
}

.case-list.is-compact .case-title-row {
  gap: 7px;
}

.case-list.is-compact .case-meta-row {
  margin-top: 3px;
  gap: 4px 10px;
}

.case-list.is-compact .case-actions {
  gap: 2px;
}

.case-list.is-compact .go-btn {
  height: 26px;
}

/* 分页页脚：沿用卡片边框/圆角/阴影，与筛选卡和 case-card 同一视觉语言 */
.pager-card {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px 16px;
  flex-wrap: wrap;
  margin-top: 14px;
  padding: 10px 14px;
  border: 1px solid var(--qa-border);
  border-radius: 14px;
  background: var(--qa-surface);
  box-shadow: var(--qa-shadow-sm);
}

.pager-summary {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  flex-wrap: wrap;
  font-size: 12px;
  line-height: 1.6;
  color: var(--qa-muted);
  white-space: nowrap;
}

.pager-summary b {
  color: var(--qa-text);
  font-weight: 700;
  font-variant-numeric: tabular-nums;
}

.pager-slash {
  opacity: 0.45;
}

.pager-card :deep(.el-pagination) {
  --el-pagination-font-size: 12px;
  --el-pagination-button-width: 30px;
  --el-pagination-button-height: 30px;
  --el-pagination-item-gap: 12px;
  --el-pagination-border-radius: 8px;
  --el-pagination-bg-color: var(--qa-surface);
  --el-pagination-button-bg-color: var(--qa-surface-subtle);
  --el-pagination-text-color: var(--qa-text);
  --el-pagination-button-color: var(--qa-text);
  flex-wrap: wrap;
  row-gap: 8px;
  justify-content: flex-end;
  padding: 0;
  background: transparent;
}

.pager-card :deep(.el-pagination__total),
.pager-card :deep(.el-pagination__sizes),
.pager-card :deep(.el-pagination__jump) {
  color: var(--qa-muted);
}

.pager-card :deep(.el-pagination.is-background .btn-prev),
.pager-card :deep(.el-pagination.is-background .btn-next),
.pager-card :deep(.el-pagination.is-background .el-pager li) {
  background-color: var(--qa-surface-subtle);
  border: 1px solid var(--qa-border);
  color: var(--qa-text);
  font-weight: 600;
}

.pager-card :deep(.el-pagination.is-background .btn-prev:disabled),
.pager-card :deep(.el-pagination.is-background .btn-next:disabled) {
  background-color: var(--qa-surface-subtle);
  border-color: var(--qa-border);
  color: var(--qa-muted);
  opacity: 0.55;
}

.pager-card :deep(.el-pagination.is-background .el-pager li.is-active) {
  background-color: var(--el-color-primary);
  border-color: var(--el-color-primary);
  color: #fff;
}

.pager-card :deep(.el-pagination.is-background .el-pager li:not(.is-active):hover),
.pager-card :deep(.el-pagination.is-background .btn-prev:not(:disabled):hover),
.pager-card :deep(.el-pagination.is-background .btn-next:not(:disabled):hover) {
  color: var(--el-color-primary);
  border-color: var(--el-color-primary-light-7);
}

.pager-card :deep(.el-pagination .el-select__wrapper),
.pager-card :deep(.el-pagination .el-input__wrapper) {
  border-radius: 8px;
}

.pager-card :deep(.el-pagination .el-select__wrapper) {
  min-height: 30px;
}

.state-card {
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  text-align: center;
  gap: 6px;
  padding: 56px 24px;
  border: 1px dashed var(--qa-border);
  border-radius: 16px;
  background: var(--qa-surface);
}

.state-card.compact {
  padding: 40px 24px;
}

.state-icon {
  width: 56px;
  height: 56px;
  border-radius: 16px;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  margin-bottom: 6px;
  color: var(--el-color-primary);
  background: var(--el-color-primary-light-9);
  border: 1px solid var(--el-color-primary-light-8);
}

.state-icon.error {
  color: #b91c1c;
  background: rgba(220, 38, 38, 0.08);
  border-color: rgba(220, 38, 38, 0.22);
}

.state-title {
  margin: 0;
  font-size: 16px;
  font-weight: 700;
  color: var(--qa-text);
}

.state-desc {
  margin: 0;
  max-width: 520px;
  font-size: 13px;
  line-height: 1.75;
  color: var(--qa-muted);
}

.state-actions {
  display: flex;
  align-items: center;
  gap: 10px;
  flex-wrap: wrap;
  justify-content: center;
  margin-top: 12px;
}

.dialog-head {
  display: flex;
  align-items: center;
  gap: 11px;
}

.dialog-head-icon {
  width: 36px;
  height: 36px;
  border-radius: 10px;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
  color: var(--el-color-primary);
  background: var(--el-color-primary-light-9);
  border: 1px solid var(--el-color-primary-light-8);
}

.dialog-title {
  font-size: 16px;
  font-weight: 700;
  line-height: 1.4;
  color: var(--qa-text);
}

.dialog-sub {
  margin-top: 2px;
  font-size: 12px;
  line-height: 1.5;
  color: var(--qa-muted);
}

.case-form {
  padding-top: 2px;
}

.form-grid {
  display: grid;
  grid-template-columns: minmax(0, 1fr) minmax(0, 1fr);
  gap: 0 16px;
}

.form-grid .span-2 {
  grid-column: 1 / -1;
}

.case-form :deep(.el-form-item) {
  margin-bottom: 15px;
}

.case-form :deep(.el-form-item__label) {
  padding-bottom: 4px;
  font-size: 12.5px;
  font-weight: 600;
  color: var(--qa-text);
  line-height: 1.5;
}

.case-form :deep(.el-input__wrapper),
.case-form :deep(.el-select__wrapper),
.case-form :deep(.el-textarea__inner) {
  border-radius: 9px;
}

.case-form :deep(.el-textarea__inner) {
  font-family: inherit;
  line-height: 1.7;
  padding: 8px 11px;
}

.form-hint {
  margin-top: 4px;
  font-size: 11.5px;
  line-height: 1.55;
  color: var(--qa-muted);
}

.prio-radio :deep(.el-radio-button__inner) {
  padding: 7px 18px;
  font-weight: 600;
}

.dialog-footer {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  flex-wrap: wrap;
}

.dialog-hint {
  font-size: 12px;
  color: var(--qa-muted);
}

.dialog-hint b {
  color: #dc2626;
}

.dialog-error {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  font-size: 12px;
  color: #b91c1c;
  line-height: 1.5;
}

.dialog-actions {
  display: flex;
  align-items: center;
  gap: 8px;
  margin-left: auto;
}

html.dark .eyebrow {
  color: #a5b4fc;
}

html.dark .tc-id {
  color: #c7d2fe;
}

html.dark .stat-icon.tone-indigo {
  color: #a5b4fc;
  background: rgba(99, 102, 241, 0.18);
}

html.dark .stat-icon.tone-green {
  color: #86efac;
  background: rgba(22, 163, 74, 0.18);
}

html.dark .stat-icon.tone-amber {
  color: #fcd34d;
  background: rgba(180, 83, 9, 0.2);
}

html.dark .stat-icon.tone-sky {
  color: #7dd3fc;
  background: rgba(2, 132, 199, 0.2);
}

html.dark .run-result.ok {
  color: #86efac;
}

html.dark .run-result.bad {
  color: #fca5a5;
}

html.dark .case-card:hover .case-title {
  color: #a5b4fc;
}

html.dark .state-icon.error {
  color: #fca5a5;
  background: rgba(185, 28, 28, 0.18);
  border-color: rgba(248, 113, 113, 0.3);
}

html.dark .dialog-error {
  color: #fca5a5;
}

html.dark .dialog-hint b {
  color: #fca5a5;
}

html.dark .density-option.active {
  color: #c7d2fe;
  background: rgba(79, 70, 229, 0.28);
  box-shadow: none;
}

html.dark .density-option:focus-visible {
  outline-color: #a5b4fc;
}

html.dark .pager-card :deep(.el-pagination.is-background .el-pager li:not(.is-active):hover),
html.dark .pager-card :deep(.el-pagination.is-background .btn-prev:not(:disabled):hover),
html.dark .pager-card :deep(.el-pagination.is-background .btn-next:not(:disabled):hover) {
  color: #c7d2fe;
  border-color: #4f46e5;
}

@media (max-width: 1180px) {
  .stat-strip {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }

  .case-card {
    grid-template-columns: minmax(0, 1fr) auto;
    grid-template-areas:
      'main status'
      'run actions';
    gap: 12px 16px;
    align-items: start;
  }

  .case-status-col {
    align-items: flex-end;
    text-align: right;
  }

  .case-actions {
    align-items: flex-end;
  }

  .kw-input {
    max-width: none;
  }
}

@media (max-width: 720px) {
  .page-title {
    font-size: 21px;
  }

  .stat-strip {
    grid-template-columns: minmax(0, 1fr);
  }

  .filter-left,
  .filter-right {
    width: 100%;
  }

  .kw-input,
  .filter-select,
  .module-select,
  .priority-select,
  .sort-select {
    width: 100%;
    max-width: none;
    flex: 1 1 100%;
  }

  .result-count {
    margin-right: auto;
  }

  .pager-card {
    flex-direction: column;
    align-items: stretch;
    gap: 8px;
    padding: 10px 12px;
  }

  .pager-card :deep(.el-pagination) {
    --el-pagination-item-gap: 4px;
    flex-wrap: wrap;
    justify-content: flex-start;
  }

  .case-card {
    grid-template-columns: minmax(0, 1fr);
    grid-template-areas:
      'status'
      'main'
      'run'
      'actions';
    padding: 14px 14px 14px 18px;
  }

  .case-status-col {
    flex-direction: row;
    align-items: center;
    flex-wrap: wrap;
    text-align: left;
  }

  .case-actions {
    flex-direction: row;
    align-items: center;
    justify-content: space-between;
    flex-wrap: wrap;
    padding-top: 2px;
    border-top: 1px dashed var(--qa-border);
    width: 100%;
  }

  .action-links {
    justify-content: flex-end;
  }

  .form-grid {
    grid-template-columns: minmax(0, 1fr);
  }

  .form-grid .span-2 {
    grid-column: auto;
  }

  .dialog-footer {
    align-items: flex-start;
  }
}
.case-browser,.scope-line{display:flex;align-items:flex-start;gap:16px}
.sort-tools{display:flex;gap:12px;margin-left:auto;align-items:center}.sort-tools .sort-select{width:168px}
.scope-line{align-items:center;font-size:13px;flex-wrap:wrap;margin:14px 0;color:var(--qa-muted)}
.case-results{min-width:0;flex:1;display:flex;flex-direction:column;align-self:flex-start;container-type:inline-size}
.case-results .pager-card{margin:0}
.case-results .case-list{padding-bottom:14px}
.case-browser .filter-card{position:sticky;top:4px;flex:0 0 250px;padding:15px;max-height:calc(100vh - 94px);overflow:auto;font-size:13px;margin:0}
.case-browser :is(.filter-card,.filter-left,.filter-right){display:flex;flex-direction:column;align-items:stretch;flex-wrap:nowrap;gap:12px}
.case-browser :is(.filter-left,.filter-right,.kw-input,.filter-select,.module-select,.sort-select){width:100%;min-width:0;max-width:none;flex:none}
.business-legacy{max-height:150px;overflow:auto;cursor:pointer;font-size:12px}.folder-caption{color:var(--qa-muted);font-size:12px;margin-bottom:5px}
.show-results,.filter-shade{display:none}
@container(max-width:699px){
.case-results .case-card{grid-template-columns:minmax(0,1fr) 138px;grid-template-areas:'main actions' 'status run';gap:10px}
}
@media(max-width:1180px){
.case-browser .filter-card{position:fixed;inset:0 auto 0 0;width:min(320px,92vw);z-index:1910;max-height:100dvh;border-radius:0}
.filter-shade{display:block;position:fixed;inset:0;background:#0f172a70;z-index:1909}
.show-results{display:block}
}
.column-label{display:block;color:var(--qa-muted);font-size:11px;margin-bottom:3px}
.case-results .case-desc{max-width:80ch}.case-results .case-list.is-compact{gap:6px}
@container(min-width:700px){.case-results .case-card{grid-template-columns:minmax(0,1fr) 108px 154px 128px;grid-template-areas:'main status run actions';gap:12px}}
@container(max-width:540px){.case-results .case-card{grid-template-columns:1fr 1fr;grid-template-areas:'main main' 'status run' 'actions actions'}}

/* Only the cards scroll. The footer follows a short list and remains visible for a long one. */
.v3-cases-page{height:100%;min-height:0;padding:0;display:flex;flex-direction:column;overflow:hidden}
.page-head,.stat-strip,.scope-line,.case-results .pager-card{flex:none}
.v3-cases-page .case-browser{flex:0 1 auto;min-height:0;align-items:stretch}
.case-browser .case-results{align-self:stretch;min-height:0;overflow:hidden}
.case-results .case-list{flex:1 1 auto;min-height:0;padding:0 4px 0 0;overflow:auto;overscroll-behavior:contain;scrollbar-gutter:stable;outline-offset:-2px}
.case-list .case-card{flex:none}
.case-results .case-list+.pager-card{margin-top:14px}
.case-browser .filter-card{min-height:0;max-height:100%;position:relative;top:auto;overflow:auto;overscroll-behavior:contain;align-self:stretch}
.case-browser .filter-card .filter-left{flex:1 1 auto;min-height:0}
.filter-left>:not(.business){flex:none}
.filter-card :deep(.business){flex:1 1 auto;min-height:94px;display:flex;flex-direction:column}
.filter-card :deep(.business .tree-scroll){min-height:60px;overflow:auto;overscroll-behavior:contain;max-height:none}
.filter-card :deep(.branch.root),.filter-card :deep(.owner){flex:none}
.case-results > .state-card {flex:1}
@media(min-width:1181px){
 /* The results set the row height. Long trees scroll without stretching short result sets. */
 .case-browser .filter-card {contain:size;contain-intrinsic-block-size:260px;flex-basis:276px}
 .case-browser .filter-selects {grid-template-columns:repeat(2,minmax(0,1fr));gap:6px}
 .case-browser .filter-right {display:none}
 .case-browser.short .filter-card > strong {display:none}
 .case-browser .filter-card :deep(.tree-scroll){flex:1}
 .case-browser .filter-card :deep(.owner){padding:5px 8px;margin:4px 0 0}
 .case-browser.short .case-card {flex:1 0 auto}
}
@media(max-width:760px){
 .scope-line .scope-summary {flex-basis:55%}
 .scope-line .sort-tools {width:100%;justify-content:space-between}
}
.state-card,.skeleton-panel{overflow:auto;overscroll-behavior:contain}
.stats-toggle{display:none}
@media(max-height:900px),(max-width:1180px){
 .page-head{margin:0 0 10px;align-items:center}
 .page-head .eyebrow,.page-head .page-subtitle{display:none}
 .page-head .page-title{font-size:21px;margin:0}
 .stats-toggle{display:inline-flex}
 .stat-strip{grid-template-columns:repeat(4,minmax(0,1fr));margin-bottom:0;gap:8px}
 .v3-stat{padding:9px 12px;gap:8px}
 .v3-cases-page:not(.expandedStats) :is(.stat-hint,.stat-icon){display:none}
 .v3-cases-page:not(.expandedStats) .stat-content{display:flex;align-items:center;gap:10px}
 .stat-value{font-size:18px;line-height:1.3;margin:0}
 .scope-line{margin:10px 0;gap:8px}
 .case-browser .filter-card{padding:12px}
}
@media(max-width:1180px){
 .case-browser .filter-card{position:fixed;inset:0 auto 0 0;height:100dvh;max-height:100dvh}
}
@media(max-width:760px),(max-height:600px){
 .page-head{flex-direction:row;flex-wrap:wrap;gap:6px}
 .head-actions{width:auto;flex-wrap:wrap;gap:4px}
 .head-actions .el-button{margin:0;padding:6px 8px}
 .stat-strip{display:none}
 .expandedStats .stat-strip{display:grid;grid-template-columns:1fr 1fr;max-height:100px;overflow:auto}
 .scope-line{max-height:80px;overflow:auto}
 .case-results .pager-summary{display:none}
 .case-results .pager-card{padding:6px;max-height:92px;overflow:auto}
 .case-results .pager-card :deep(.el-pagination){flex-wrap:wrap;row-gap:4px}
 .case-results .pager-card :deep(.el-pagination__jump){display:none}
}
</style>
