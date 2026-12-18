<template>
  <div>
    <div class="page-header">
      <div>
        <h2 class="page-title">模块化接口调试与数据驱动自动化</h2>
        <p class="page-subtitle">
          左树右表按业务模块归类接口，异常接口秒级定位模块与责任开发；支持表格化/CSV 数据驱动批量执行与定时巡检联动
        </p>
      </div>
      <div v-if="appStore.canWriteAsset" style="display: flex; gap: 8px; flex-wrap: wrap">
        <el-button plain @click="openCronModal">⏰ 模块定时巡检 ({{ v2.moduleCrons.length }})</el-button>
        <el-button type="success" plain :loading="batchRunning" @click="runCurrentModuleBatch">
          ⚡ 批量执行当前模块 ({{ filteredApis.length }})
        </el-button>
        <el-button type="primary" @click="openCreateApi">+ 新建模块接口</el-button>
      </div>
    </div>

    <el-row :gutter="16" class="module-split-row">
      <!-- Left Shared Module Tree (mode=apis shows red badges on modules with broken endpoints!) -->
      <el-col :xs="24" :lg="6" class="module-split-tree">
        <ModuleTreePanel mode="apis" />
      </el-col>

      <!-- Right Grouped API Workspace -->
      <el-col :xs="24" :lg="18">
        <el-card shadow="never" class="module-split-card">
          <div class="toolbar-row">
            <div style="display: flex; gap: 10px; align-items: center; flex-wrap: wrap">
              <el-tag type="primary" effect="plain">
                当前定位：{{ v2.selectedModuleId === 'ALL' ? '全部业务模块' : v2.getModulePath(v2.selectedModuleId) }}
              </el-tag>
              <el-input v-model="kw" placeholder="搜索接口编号 / 名称 / URL..." clearable style="width: 215px" />
              <el-select v-model="sortBy" style="width: 175px">
                <el-option label="按模块编号 A→Z 排序" value="code_asc" />
                <el-option label="🚨 异常/失败接口优先" value="failed_first" />
                <el-option label="🗄️ 含 SQL 落库规则优先" value="sql_first" />
              </el-select>
              <el-checkbox v-model="onlyFailed">只看报错接口</el-checkbox>
            </div>
            <el-button link type="primary" @click="router.push('/test-cases')">← 返回测试用例库</el-button>
          </div>

          <el-table :data="filteredApis" stripe>
            <el-table-column prop="apiCode" label="接口索书编号" width="136" sortable>
              <template #default="{ row }">
                <code style="white-space: nowrap; font-weight: 600">{{ row.apiCode }}</code>
              </template>
            </el-table-column>
            <el-table-column label="方法" width="80">
              <template #default="{ row }">
                <el-tag size="small" :type="methodTag(row.method)" effect="dark">{{ row.method }}</el-tag>
              </template>
            </el-table-column>
            <el-table-column label="接口名称 / 路径 / 所属模块" min-width="230">
              <template #default="{ row }">
                <div style="font-weight: 600">{{ row.name }}</div>
                <div style="font-size: 12px; color: var(--qa-muted)">
                  <code>{{ row.path }}</code> · {{ v2.getModulePath(row.moduleId) }}
                </div>
              </template>
            </el-table-column>
            <el-table-column label="关联用例" width="150">
              <template #default="{ row }">
                <div v-if="row.linkedCaseIds.length" style="display: flex; gap: 4px; flex-wrap: wrap">
                  <el-tag
                    v-for="cid in row.linkedCaseIds"
                    :key="cid"
                    size="small"
                    effect="plain"
                    style="cursor: pointer"
                    @click="router.push('/test-cases')"
                  >
                    {{ caseCodeById(cid) }}
                  </el-tag>
                </div>
                <span v-else style="font-size: 12px; color: var(--qa-muted)">未关联</span>
              </template>
            </el-table-column>
            <el-table-column label="数据驱动 / 落库" width="150">
              <template #default="{ row }">
                <el-tag size="small" type="info" style="margin-right: 4px">{{ row.datasetRows?.length || 1 }} 组</el-tag>
                <el-tag size="small" :type="row.sqlAssertions?.length ? 'success' : 'info'" effect="plain">
                  SQL {{ row.sqlAssertions?.length || 0 }}
                </el-tag>
              </template>
            </el-table-column>
            <el-table-column label="最近状态" width="135">
              <template #default="{ row }">
                <div v-if="row.lastStatus === 'passed'">
                  <el-tag size="small" type="success">通过 · {{ row.lastDurationMs }}ms</el-tag>
                </div>
                <div v-else-if="row.lastStatus === 'failed'">
                  <el-tooltip :content="row.lastError || '断言失败'" placement="top">
                    <el-tag size="small" type="danger" style="cursor: help">❌ 失败 (悬停看原因)</el-tag>
                  </el-tooltip>
                </div>
                <el-tag v-else size="small" type="info" effect="plain">未执行</el-tag>
              </template>
            </el-table-column>
            <el-table-column label="操作" width="240">
              <template #default="{ row }">
                <el-button link type="primary" @click="openDrawer(row)">数据 &amp; SQL落库</el-button>
                <el-button
                  v-if="appStore.canWriteAsset"
                  link
                  type="success"
                  :loading="runningApiId === row.id"
                  @click="handleRunApi(row)"
                >
                  执行验证
                </el-button>
                <el-button
                  v-if="row.lastStatus === 'failed'"
                  link
                  type="danger"
                  @click="router.push('/defects')"
                >
                  去提Bug
                </el-button>
              </template>
            </el-table-column>
          </el-table>
        </el-card>
      </el-col>
    </el-row>

    <!-- API Debug & Table Data-Driven Orchestration Drawer -->
    <el-drawer
      v-model="drawerVisible"
      :title="activeApi ? `接口编排与数据驱动：${activeApi.name}` : '接口编排'"
      size="60%"
    >
      <div v-if="activeApi" style="display: flex; flex-direction: column; gap: 14px">
        <div class="drawer-top-bar">
          <div>
            <span style="font-size: 12px; color: var(--qa-muted)">
              所属模块：<strong>{{ v2.getModulePath(activeApi.moduleId) }}</strong> · 责任开发：
              <strong>{{ v2.getModuleById(activeApi.moduleId)?.devOwner }}</strong>
            </span>
          </div>
          <div style="display: flex; gap: 10px; align-items: center">
            <el-checkbox v-model="directBugOnFail">失败直接提 Bug 通知模块开发</el-checkbox>
            <el-button
              v-if="appStore.canWriteAsset"
              type="primary"
              :loading="runningApiId === activeApi.id"
              @click="handleRunApi(activeApi, directBugOnFail)"
            >
              🚀 运行全部数据驱动 ({{ activeApi.datasetRows.length }} 组)
            </el-button>
          </div>
        </div>

        <el-row :gutter="10">
          <el-col :span="5">
            <el-select v-model="activeApi.method" style="width: 100%" @change="v2.persist()">
              <el-option v-for="m in ['GET', 'POST', 'PUT', 'DELETE', 'PATCH']" :key="m" :label="m" :value="m" />
            </el-select>
          </el-col>
          <el-col :span="11">
            <el-input v-model="activeApi.path" placeholder="/api/v1/demo/orders" @change="v2.persist()" />
          </el-col>
          <el-col :span="8">
            <el-select v-model="activeApi.moduleId" style="width: 100%" @change="v2.persist()">
              <el-option v-for="m in v2.modules" :key="m.id" :label="v2.getModulePath(m.id)" :value="m.id" />
            </el-select>
          </el-col>
        </el-row>

        <el-tabs v-model="drawerTab">
          <el-tab-pane :label="`📊 数据驱动测试集 (${activeApi.datasetRows.length} 组)`" name="dataset">
            <div style="display: flex; justify-content: space-between; align-items: center; margin-bottom: 8px">
              <span style="font-size: 12px; color: var(--qa-muted)">
                每行代表一组正例/边界/异常测试数据，自动替换请求路径与 Body 中的 <code v-pre>{{变量}}</code> 并校验期望状态码
              </span>
              <div v-if="appStore.canWriteAsset" style="display: flex; gap: 8px">
                <el-upload :auto-upload="false" :show-file-list="false" accept=".csv" :on-change="handleCsvDataset">
                  <el-button size="small" plain>导入 CSV 数据集</el-button>
                </el-upload>
                <el-button
                  size="small"
                  type="primary"
                  plain
                  @click="
                    activeApi.datasetRows.push({
                      label: `新增场景 #${activeApi.datasetRows.length + 1}`,
                      paramsJson: '{}',
                      expectedStatus: 200,
                      expectedDbValid: true,
                    })
                  "
                >
                  + 新增测试数据行
                </el-button>
              </div>
            </div>

            <el-table :data="activeApi.datasetRows" size="small" border>
              <el-table-column label="测试数据场景说明" width="185">
                <template #default="{ row }">
                  <el-input v-model="row.label" size="small" @change="v2.persist()" />
                </template>
              </el-table-column>
              <el-table-column label="驱动变量 JSON（替换模板参数）" min-width="230">
                <template #default="{ row }">
                  <el-input v-model="row.paramsJson" size="small" @change="v2.persist()" />
                </template>
              </el-table-column>
              <el-table-column label="期望HTTP码" width="115">
                <template #default="{ row }">
                  <el-input-number v-model="row.expectedStatus" size="small" :min="100" :max="599" style="width: 95px" @change="v2.persist()" />
                </template>
              </el-table-column>
              <el-table-column v-if="appStore.canWriteAsset" label="操作" width="65">
                <template #default="{ $index }">
                  <el-button
                    link
                    type="danger"
                    size="small"
                    @click="activeApi.datasetRows.splice($index, 1); v2.persist()"
                  >
                    删除
                  </el-button>
                </template>
              </el-table-column>
            </el-table>
          </el-tab-pane>

          <el-tab-pane
            :label="`🗄️ SQL 落库与数据变化校验 (${activeApi.sqlAssertions?.length || 0})`"
            name="sql"
          >
            <div style="display: flex; justify-content: space-between; align-items: center; margin-bottom: 10px; flex-wrap: wrap; gap: 6px">
              <span style="font-size: 12px; color: var(--qa-muted)">
                支持写 SQL 核查落库字段，或选择「请求前后数据变化 (Pre/Post Delta)」精准校验余额/配额/库存扣减量！
              </span>
              <div style="display: flex; gap: 8px">
                <el-button size="small" link type="primary" @click="router.push('/environments')">
                  管理被测数据库地址 →
                </el-button>
                <el-button v-if="appStore.canWriteAsset" size="small" type="success" plain @click="addSqlAssertion">
                  + 新增 SQL 落库校验
                </el-button>
              </div>
            </div>

            <div v-if="!activeApi.sqlAssertions || activeApi.sqlAssertions.length === 0" class="sql-empty">
              尚未添加数据库落库校验，点击右上角「+ 新增 SQL 落库校验」确保底层数据真实写入无误
            </div>

            <div v-for="(rule, sIdx) in activeApi.sqlAssertions" :key="rule.id" class="sql-rule-card">
              <div style="display: flex; justify-content: space-between; align-items: center; margin-bottom: 8px; gap: 8px">
                <div style="display: flex; gap: 8px; align-items: center; flex: 1">
                  <el-switch v-model="rule.enabled" size="small" @change="v2.persist()" />
                  <el-input
                    v-model="rule.description"
                    size="small"
                    placeholder="落库校验目的（如：核对订单主表 status 与配额表扣减量）"
                    @change="v2.persist()"
                  />
                </div>
                <el-button
                  v-if="appStore.canWriteAsset"
                  link
                  type="danger"
                  size="small"
                  @click="activeApi.sqlAssertions.splice(sIdx, 1); v2.persist()"
                >
                  删除
                </el-button>
              </div>

              <el-row :gutter="8" style="margin-bottom: 8px">
                <el-col :span="9">
                  <el-select v-model="rule.dbId" size="small" style="width: 100%" @change="v2.persist()">
                    <el-option v-for="d in v2.dbConnections" :key="d.id" :label="`${d.alias} (${d.host})`" :value="d.id" />
                  </el-select>
                </el-col>
                <el-col :span="8">
                  <el-select v-model="rule.mode" size="small" style="width: 100%" @change="v2.persist()">
                    <el-option label="后置落库字段核对 (Post-SQL)" value="post_field" />
                    <el-option label="请求前后变化对比 (Pre/Post Delta)" value="pre_post_delta" />
                  </el-select>
                </el-col>
                <el-col :span="7" style="text-align: right">
                  <el-button size="small" plain @click="previewSqlRule(rule)">试运行 SQL</el-button>
                </el-col>
              </el-row>

              <el-input
                v-model="rule.sql"
                type="textarea"
                :rows="2"
                placeholder="SELECT status, quantity FROM t_cloud_orders WHERE order_id = '{{order_id}}';"
                style="margin-bottom: 8px; font-family: Consolas, monospace"
                @change="v2.persist()"
              />

              <el-row :gutter="8">
                <el-col :span="7">
                  <el-input v-model="rule.targetField" size="small" placeholder="校验列名 (如 status)" @change="v2.persist()" />
                </el-col>
                <el-col :span="6">
                  <el-select v-model="rule.operator" size="small" style="width: 100%" @change="v2.persist()">
                    <el-option label="等于 ==" value="eq" />
                    <el-option label="前后增量 Delta ==" value="delta_eq" />
                    <el-option label="大于 >" value="gt" />
                    <el-option label="返回行数 ==" value="row_count_eq" />
                  </el-select>
                </el-col>
                <el-col :span="5">
                  <el-input v-model="rule.expectedValue" size="small" placeholder="期望值 (如 CREATED / 1)" @change="v2.persist()" />
                </el-col>
                <el-col :span="6">
                  <el-input v-model="rule.extractToVar" size="small" placeholder="提取为变量(可选)" @change="v2.persist()" />
                </el-col>
              </el-row>
            </div>

            <div v-if="activeApi.lastSqlLogs && activeApi.lastSqlLogs.length" style="margin-top: 12px">
              <div style="font-size: 12.5px; font-weight: 600; margin-bottom: 6px">最近一次数据库落库 &amp; 前后变化执行日志</div>
              <div v-for="(lg, lIdx) in activeApi.lastSqlLogs" :key="lIdx" class="sql-log-item">
                <div style="display: flex; justify-content: space-between; align-items: center">
                  <span>
                    <el-tag size="small" :type="lg.passed ? 'success' : 'danger'" style="margin-right: 6px">
                      {{ lg.passed ? 'SQL通过' : '落库异常' }}
                    </el-tag>
                    <strong>{{ lg.dbAlias }}</strong> · {{ lg.ruleDesc }}
                  </span>
                </div>
                <div style="font-size: 12px; color: var(--qa-muted); margin: 4px 0">
                  <code>{{ lg.renderedSql }}</code>
                </div>
                <div v-if="lg.beforeRow" style="font-size: 12px">
                  请求前快照：<code>{{ JSON.stringify(lg.beforeRow) }}</code> → 请求后快照：<code>{{ JSON.stringify(lg.afterRow) }}</code>
                </div>
                <div v-else style="font-size: 12px">
                  查询落库行：<code>{{ JSON.stringify(lg.afterRow) }}</code>
                </div>
                <div :style="{ fontSize: '12px', marginTop: '3px', color: lg.passed ? '#10b981' : '#ef4444' }">
                  {{ lg.diffSummary }}
                </div>
              </div>
            </div>
          </el-tab-pane>

          <el-tab-pane label="请求模板与关联提取" name="template">
            <el-form label-position="top">
              <el-form-item label="Headers (JSON)">
                <el-input v-model="activeApi.headersJson" type="textarea" :rows="2" @change="v2.persist()" />
              </el-form-item>
              <el-form-item label="Body 模板（支持 {{变量名}} 与 {{$uuid}} / {{$timestamp}}）">
                <el-input v-model="activeApi.bodyJson" type="textarea" :rows="4" @change="v2.persist()" />
              </el-form-item>
              <el-row :gutter="12">
                <el-col :span="12">
                  <el-form-item label="提取变量名">
                    <el-input v-model="activeApi.extractorVar" placeholder="如 order_id" @change="v2.persist()" />
                  </el-form-item>
                </el-col>
                <el-col :span="12">
                  <el-form-item label="JSONPath 提取表达式">
                    <el-input v-model="activeApi.extractorExpr" placeholder="如 $.data.order_id" @change="v2.persist()" />
                  </el-form-item>
                </el-col>
              </el-row>
            </el-form>
          </el-tab-pane>
        </el-tabs>

        <el-alert
          v-if="activeApi.lastError"
          :title="`最近执行发现失败：${activeApi.lastError}（现场证据已同步至缺陷管理）`"
          type="error"
          show-icon
          :closable="false"
        />
      </div>
    </el-drawer>

    <!-- Create Grouped API Modal -->
    <el-dialog v-model="createVisible" title="新建模块接口编排" width="540px">
      <el-form :model="newApiForm" label-position="top">
        <el-form-item label="归属业务模块（决定异常告警路由给哪位开发）">
          <el-select v-model="newApiForm.moduleId" style="width: 100%">
            <el-option v-for="m in v2.modules" :key="m.id" :label="v2.getModulePath(m.id)" :value="m.id" />
          </el-select>
        </el-form-item>
        <el-form-item label="关联功能测试用例（可多选，执行后自动回填实际结果）">
          <el-select v-model="newApiForm.linkedCaseIds" multiple style="width: 100%">
            <el-option
              v-for="c in v2.cases.filter((x: any) => x.reviewStatus !== 'ai_draft')"
              :key="c.id"
              :label="`${c.caseCode} · ${c.title}`"
              :value="c.id"
            />
          </el-select>
        </el-form-item>
        <el-row :gutter="10">
          <el-col :span="7">
            <el-form-item label="方法">
              <el-select v-model="newApiForm.method" style="width: 100%">
                <el-option v-for="m in ['GET', 'POST', 'PUT', 'DELETE']" :key="m" :label="m" :value="m" />
              </el-select>
            </el-form-item>
          </el-col>
          <el-col :span="17">
            <el-form-item label="接口路径">
              <el-input v-model="newApiForm.path" placeholder="/api/v1/demo/orders" />
            </el-form-item>
          </el-col>
        </el-row>
        <el-form-item label="接口名称">
          <el-input v-model="newApiForm.name" placeholder="例如：订单退款申请接口" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="createVisible = false">取消</el-button>
        <el-button type="primary" @click="handleSaveNewApi">创建并打开数据驱动编排</el-button>
      </template>
    </el-dialog>

    <!-- Module-Level Cron Schedule Linkage Modal -->
    <el-dialog v-model="cronVisible" title="⏰ 模块级动态定时巡检与缺陷联动" width="680px">
      <el-alert
        title="按业务模块动态巡检：只要在该模块文件夹下新增了对应优先级的自动化用例，定时任务会自动纳入执行，无需每次手动改测试套件！"
        type="info"
        show-icon
        :closable="false"
        style="margin-bottom: 12px"
      />
      <el-table :data="v2.moduleCrons" size="small" border style="margin-bottom: 14px">
        <el-table-column prop="name" label="巡检规则名" min-width="170" />
        <el-table-column label="目标模块" min-width="140">
          <template #default="{ row }">{{ v2.getModulePath(row.moduleId) }}</template>
        </el-table-column>
        <el-table-column prop="cronExpr" label="Cron" width="95" />
        <el-table-column label="失败转Bug策略" width="150">
          <template #default="{ row }">
            <el-tag size="small" :type="row.autoCreateBugOnFail ? 'danger' : 'warning'">
              {{ row.autoCreateBugOnFail ? '直通提单通知开发' : '进入待研判池' }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column label="操作" width="110">
          <template #default="{ row }">
            <el-button link type="success" @click="triggerModuleCronNow(row)">立即巡检</el-button>
          </template>
        </el-table-column>
      </el-table>

      <el-divider content-position="left">新增模块巡检规则</el-divider>
      <el-row :gutter="10">
        <el-col :span="9">
          <el-input v-model="cronForm.name" placeholder="规则名称 (如：IAM鉴权每小时巡检)" />
        </el-col>
        <el-col :span="7">
          <el-select v-model="cronForm.moduleId" style="width: 100%">
            <el-option v-for="m in v2.modules" :key="m.id" :label="v2.getModulePath(m.id)" :value="m.id" />
          </el-select>
        </el-col>
        <el-col :span="8">
          <el-input v-model="cronForm.cronExpr" placeholder="0 * * * *" />
        </el-col>
      </el-row>
      <div style="margin-top: 10px; display: flex; justify-content: space-between; align-items: center">
        <el-checkbox v-model="cronForm.autoCreateBugOnFail">
          开启「核心防线直通模式」：巡检失败直接生成缺陷并推送该模块责任开发（不开启则进待研判池）
        </el-checkbox>
        <el-button type="primary" size="small" @click="handleAddModuleCron">+ 添加规则</el-button>
      </div>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
import { computed, onMounted, reactive, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import ModuleTreePanel from '@/components/ModuleTreePanel.vue'
import { useAppStore } from '@/stores/app'
import {
  useV2WorkspaceStore,
  type FunctionalCase,
  type GroupedApiItem,
  type ModuleCronRule,
} from '@/stores/v2Workspace'

const route = useRoute()
const router = useRouter()
const appStore = useAppStore()
const v2 = useV2WorkspaceStore()

const kw = ref('')
const sortBy = ref<'code_asc' | 'failed_first' | 'sql_first'>('code_asc')
const onlyFailed = ref(false)
const drawerVisible = ref(false)
const drawerTab = ref('dataset')
const activeApi = ref<GroupedApiItem | null>(null)
const runningApiId = ref<string | null>(null)
const batchRunning = ref(false)
const directBugOnFail = ref(false)

const createVisible = ref(false)
const newApiForm = reactive({
  moduleId: v2.modules[0]?.id || '',
  linkedCaseIds: [] as string[],
  method: 'POST' as GroupedApiItem['method'],
  path: '/api/v1/demo/orders',
  name: '',
})

const cronVisible = ref(false)
const cronForm = reactive({
  name: '',
  moduleId: v2.modules[0]?.id || '',
  cronExpr: '0 * * * *',
  autoCreateBugOnFail: false,
})

function methodTag(m: string) {
  if (m === 'GET') return 'success'
  if (m === 'POST') return 'primary'
  if (m === 'DELETE') return 'danger'
  return 'warning'
}

function caseCodeById(cid: string) {
  return v2.cases.find((c: FunctionalCase) => c.id === cid)?.caseCode || cid
}

const allowedModuleIds = computed(() => new Set(v2.getDescendantModuleIds(v2.selectedModuleId)))

const filteredApis = computed(() => {
  const q = kw.value.trim().toLowerCase()
  const list = v2.apis.filter((a: GroupedApiItem) => {
    if (!allowedModuleIds.value.has(a.moduleId)) return false
    if (onlyFailed.value && a.lastStatus !== 'failed') return false
    if (
      q &&
      !a.apiCode.toLowerCase().includes(q) &&
      !a.name.toLowerCase().includes(q) &&
      !a.path.toLowerCase().includes(q)
    ) {
      return false
    }
    return true
  })
  return list.slice().sort((a: GroupedApiItem, b: GroupedApiItem) => {
    if (sortBy.value === 'failed_first') {
      const fa = a.lastStatus === 'failed' ? 0 : 1
      const fb = b.lastStatus === 'failed' ? 0 : 1
      if (fa !== fb) return fa - fb
    } else if (sortBy.value === 'sql_first') {
      const sa = a.sqlAssertions?.length || 0
      const sb = b.sqlAssertions?.length || 0
      if (sa !== sb) return sb - sa
    }
    return a.apiCode.localeCompare(b.apiCode)
  })
})

function openDrawer(row: GroupedApiItem, defaultTab: 'dataset' | 'sql' = 'dataset') {
  activeApi.value = row
  drawerTab.value = defaultTab
  drawerVisible.value = true
}

function checkFocusQuery() {
  const focusId = route.query.focusApiId as string | undefined
  const tab = (route.query.tab as 'dataset' | 'sql' | undefined) || 'dataset'
  if (focusId) {
    const found = v2.apis.find((a: GroupedApiItem) => a.id === focusId)
    if (found) {
      openDrawer(found, tab)
    }
  }
}

onMounted(checkFocusQuery)
watch(() => [route.query.focusApiId, route.query.tab], checkFocusQuery)

async function handleRunApi(row: GroupedApiItem, autoBug = false) {
  runningApiId.value = row.id
  try {
    const res = await v2.executeGroupedApi(row.id, { source: '批量数据驱动', autoCreateBug: autoBug })
    if (res && res.failed === 0) {
      ElMessage.success(`接口「${row.name}」${res.passed}/${res.total} 组数据全部通过，结果已回填关联用例！`)
    } else if (res) {
      ElMessage.error(
        autoBug
          ? `发现 ${res.failed} 组数据失败，已自动创建 Bug 并通知模块开发 ${v2.getModuleById(row.moduleId)?.devOwner}！`
          : `发现 ${res.failed} 组数据失败，已冻结证据送入「缺陷管理 -> 待研判池」！`,
      )
    }
  } finally {
    runningApiId.value = null
  }
}

async function runCurrentModuleBatch() {
  if (filteredApis.value.length === 0) return
  batchRunning.value = true
  let passApis = 0
  let failApis = 0
  try {
    for (const item of filteredApis.value) {
      const r = await v2.executeGroupedApi(item.id, { source: '批量数据驱动' })
      if (r && r.failed === 0) passApis++
      else failApis++
    }
    ElMessage.success(`当前模块批量回归完成：通过 ${passApis} 个接口，失败 ${failApis} 个（可打开只看报错接口定位）`)
  } finally {
    batchRunning.value = false
  }
}

function handleCsvDataset(uploadFile: any) {
  const raw = uploadFile?.raw
  if (!raw || !activeApi.value) return
  const reader = new FileReader()
  reader.onload = () => {
    const lines = String(reader.result || '')
      .split(/\r?\n/)
      .map((l) => l.trim())
      .filter(Boolean)
    if (lines.length < 2) return
    const headers = lines[0].split(',').map((h) => h.trim())
    for (let i = 1; i < lines.length; i++) {
      const vals = lines[i].split(',').map((v) => v.trim())
      const obj: Record<string, any> = {}
      let expStatus = 200
      let label = `CSV行 #${i}`
      headers.forEach((h, idx) => {
        if (h === '_expected_status') expStatus = Number(vals[idx] || 200)
        else if (h === '_label') label = vals[idx] || label
        else obj[h] = Number.isNaN(Number(vals[idx])) ? vals[idx] : Number(vals[idx])
      })
      activeApi.value!.datasetRows.push({
        label,
        paramsJson: JSON.stringify(obj),
        expectedStatus: expStatus,
        expectedDbValid: true,
      })
    }
    v2.persist()
    ElMessage.success('CSV 数据集已导入到当前接口！')
  }
  reader.readAsText(raw, 'utf-8')
}

function addSqlAssertion() {
  if (!activeApi.value) return
  if (!activeApi.value.sqlAssertions) activeApi.value.sqlAssertions = []
  activeApi.value.sqlAssertions.push({
    id: `sql-${Date.now().toString(36)}`,
    enabled: true,
    dbId: v2.dbConnections[0]?.id || 'db-bill-mysql',
    mode: 'post_field',
    sql: "SELECT status, quantity FROM t_cloud_orders WHERE order_id = '{{order_id}}';",
    targetField: 'status',
    operator: 'eq',
    expectedValue: 'CREATED',
    extractToVar: '',
    description: '核对业务主表真实落库状态',
  })
  v2.persist()
}

async function previewSqlRule(rule: any) {
  const res = await v2.runSqlProbeAsync(rule.dbId, rule.sql, { order_id: 'ORD-2026A81', username: 'gov_tenant', quantity: 1 })
  if (!res.ok) {
    ElMessage.error(res.error || 'SQL 执行失败')
  } else {
    ElMessage.success(`试运行成功 (${res.dbAlias})：返回 ${JSON.stringify(res.rows[0] || {})}`)
  }
}

function openCreateApi() {
  newApiForm.moduleId = v2.selectedModuleId !== 'ALL' ? v2.selectedModuleId : v2.modules[0]?.id || ''
  newApiForm.name = ''
  newApiForm.linkedCaseIds = []
  createVisible.value = true
}

function handleSaveNewApi() {
  if (!newApiForm.name.trim()) {
    ElMessage.warning('请填写接口名称')
    return
  }
  const created: GroupedApiItem = {
    id: `api-${Date.now().toString(36)}`,
    apiCode: v2.nextApiCode(newApiForm.moduleId),
    moduleId: newApiForm.moduleId,
    linkedCaseIds: [...newApiForm.linkedCaseIds],
    name: newApiForm.name.trim(),
    method: newApiForm.method,
    path: newApiForm.path.trim() || '/api/v1/demo/orders',
    headersJson: '{"Content-Type": "application/json"}',
    bodyJson: newApiForm.method === 'GET' ? '' : '{"product": "ecs-4c8g", "quantity": 1}',
    extractorExpr: '$.data.order_id',
    extractorVar: 'order_id',
    expectedStatus: 200,
    expectedJsonExpr: '$.code',
    expectedJsonVal: '0',
    datasetRows: [
      { label: '默认正向参数组', paramsJson: '{"product": "ecs-4c8g", "quantity": 1}', expectedStatus: 200, expectedDbValid: true },
    ],
    sqlAssertions: [],
    lastSqlLogs: [],
    lastStatus: 'never',
    lastDurationMs: 0,
    lastRunAt: null,
    lastError: null,
  }
  v2.apis.unshift(created)
  for (const cid of created.linkedCaseIds) {
    const tc = v2.cases.find((c: FunctionalCase) => c.id === cid)
    if (tc) tc.linkedApiId = created.id
  }
  v2.persist()
  createVisible.value = false
  openDrawer(created)
}

function openCronModal() {
  cronForm.moduleId = v2.selectedModuleId !== 'ALL' ? v2.selectedModuleId : v2.modules[0]?.id || ''
  cronVisible.value = true
}

function handleAddModuleCron() {
  if (!cronForm.name.trim()) {
    ElMessage.warning('请输入模块巡检规则名')
    return
  }
  v2.moduleCrons.unshift({
    id: `mcron-${Date.now().toString(36)}`,
    name: cronForm.name.trim(),
    moduleId: cronForm.moduleId,
    priorities: ['P0', 'P1'],
    cronExpr: cronForm.cronExpr.trim() || '0 * * * *',
    autoCreateBugOnFail: cronForm.autoCreateBugOnFail,
    enabled: true,
    lastRunAt: null,
    lastResult: null,
  })
  cronForm.name = ''
  v2.persist()
  ElMessage.success('已添加模块动态定时巡检规则')
}

async function triggerModuleCronNow(rule: ModuleCronRule) {
  const ids = new Set(v2.getDescendantModuleIds(rule.moduleId))
  const targetApis = v2.apis.filter((a: GroupedApiItem) => ids.has(a.moduleId))
  let pass = 0
  let fail = 0
  for (const a of targetApis) {
    const r = await v2.executeGroupedApi(a.id, {
      source: '定时巡检',
      autoCreateBug: rule.autoCreateBugOnFail,
    })
    if (r && r.failed === 0) pass++
    else fail++
  }
  rule.lastRunAt = new Date().toLocaleString()
  rule.lastResult = `共跑 ${targetApis.length} 接口：${pass} 通过 / ${fail} 失败`
  v2.persist()
  ElMessage[fail === 0 ? 'success' : 'warning'](
    `模块巡检执行完成：${rule.lastResult}${fail > 0 ? (rule.autoCreateBugOnFail ? '（已自动直通提Bug通知模块开发！）' : '（失败证据已进入待研判池！）') : ''}`,
  )
}
</script>

<style scoped>
.toolbar-row {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
  margin-bottom: 12px;
}
.drawer-top-bar {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 10px;
  flex-wrap: wrap;
  padding: 10px 12px;
  border-radius: 10px;
  background: var(--qa-surface-subtle);
  border: 1px solid var(--qa-border);
}
.sql-empty {
  padding: 20px;
  text-align: center;
  font-size: 13px;
  color: var(--qa-muted);
  border: 1px dashed var(--qa-border);
  border-radius: 10px;
}
.sql-rule-card {
  padding: 12px;
  border-radius: 10px;
  border: 1px solid var(--qa-border);
  background: var(--qa-surface-subtle);
  margin-bottom: 10px;
}
.sql-log-item {
  padding: 10px 12px;
  border-radius: 8px;
  border: 1px solid var(--qa-border);
  margin-bottom: 8px;
  background: var(--qa-surface);
}
</style>
