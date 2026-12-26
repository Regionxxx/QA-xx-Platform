<template>
  <div class="v3-wb-root">
    <!-- Top bar: browser-style tabs + actions -->
    <div class="wb-top">
      <div class="wb-tabs-wrap">
        <button
          v-for="tab in store.openTabs"
          :key="tab.id"
          type="button"
          class="wb-tab"
          :class="{ active: tab.id === store.activeCaseId }"
          :title="tab.title"
          @click="switchTab(tab.id)"
        >
          <span class="wb-tab-dot" :class="statusClass(tab.status, Boolean(tab.needs_retest))"></span>
          <span class="wb-tab-title">{{ tab.title }}</span>
          <span class="wb-tab-close" title="关闭标签" @click.stop="closeTab(tab.id)">×</span>
        </button>
        <button type="button" class="wb-tab-add" title="打开用例编排" @click="openCasePicker">
          <el-icon><Plus /></el-icon>
        </button>
      </div>
      <div class="wb-actions">
        <span class="wb-save-chip" :class="{ dirty: store.dirty || store.saving, error: store.saveError }" :title="store.saveError || '编辑后自动保存'">
          <span class="save-dot"></span>
          {{ saveLabel }}
        </span>
        <el-select v-model="envModel" size="small" placeholder="测试环境" style="width: 112px" :disabled="!canEdit || !store.envs.length">
          <el-option v-for="e in store.envs" :key="e.id" :label="e.name" :value="e.id" />
        </el-select>
        <el-button size="small" :disabled="!activeCase" @click="goDetail">用例详情</el-button>
        <el-dropdown trigger="click" :disabled="!canEdit || !activeCase || store.running" @command="handleMark">
          <el-button size="small" :disabled="!canEdit || !activeCase || store.running">
            标记<el-icon class="el-icon--right"><ArrowDown /></el-icon>
          </el-button>
          <template #dropdown>
            <el-dropdown-menu>
              <el-dropdown-item command="passed"><el-icon><CircleCheck /></el-icon>人工通过</el-dropdown-item>
              <el-dropdown-item command="failed"><el-icon><Warning /></el-icon>人工失败</el-dropdown-item>
              <el-dropdown-item command="blocked" divided><el-icon><VideoPlay /></el-icon>人工阻塞</el-dropdown-item>
            </el-dropdown-menu>
          </template>
        </el-dropdown>
        <el-dropdown trigger="click" @command="handleMore">
          <el-button size="small">更多<el-icon class="el-icon--right"><ArrowDown /></el-icon></el-button>
          <template #dropdown>
            <el-dropdown-menu>
              <el-dropdown-item command="save" :disabled="!canEdit"><el-icon><Check /></el-icon>立即保存</el-dropdown-item>
              <el-dropdown-item command="reload"><el-icon><Refresh /></el-icon>重新加载工作区</el-dropdown-item>
              <el-dropdown-item command="reset-demo" divided :disabled="!canEdit"><el-icon><RefreshLeft /></el-icon>重置演示数据</el-dropdown-item>
            </el-dropdown-menu>
          </template>
        </el-dropdown>
        <el-button size="small" :loading="store.running && store.runningMode === 'single'" :disabled="!canEdit || !activeCase || store.running" @click="triggerRun('single')">
          <el-icon v-if="!(store.running && store.runningMode === 'single')"><VideoPlay /></el-icon> 单数据
        </el-button>
        <el-button size="small" type="primary" :loading="store.running && store.runningMode === 'batch'" :disabled="!canEdit || !activeCase || store.running" @click="triggerRun('batch')">
          <el-icon v-if="!(store.running && store.runningMode === 'batch')"><VideoPlay /></el-icon> 批量运行
        </el-button>
      </div>
    </div>

    <div v-if="!canEdit" class="readonly-banner">
      <el-icon><Lock /></el-icon>
      <span>当前角色为只读：可查看编排、参数与运行结果，但不能编辑、调试或执行用例。</span>
    </div>

    <div class="wb-body">
      <!-- Left library -->
      <button v-if="store.inspectorOpen && store.activeNode" type="button" class="asset-toggle" @click="hideAssets=!hideAssets">{{hideAssets?'展开':'收起'}}资产</button>
      <aside v-show="!hideAssets" class="wb-left">
        <div v-if="activeCase" class="cur-case">
          <div class="cur-case-top">
            <span class="cur-kicker">当前用例</span>
            <span class="v3-status-pill" :class="statusClass(activeCase.status, Boolean(activeCase.needs_retest))">{{ caseStatusText(activeCase) }}</span>
            <span v-if="activeCase.pass_sublabel" class="cur-sublabel">{{ activeCase.pass_sublabel }}</span>
          </div>
          <div class="cur-title" :title="activeCase.title">{{ activeCase.title }}</div>
          <div class="cur-meta">
            <span class="v3-prio" :class="priorityClass(activeCase.priority)">{{ activeCase.priority }}</span>
            <span>{{ moduleShort(activeCase.module_id) }}</span>
            <span>{{ activeCase.orchestration?.nodes?.length || 0 }} 节点</span>
            <span>{{ activeCase.orchestration?.edges?.length || 0 }} 连线</span>
            <span>{{ activeCase.dataset?.mode === 'dynamic' ? '动态提取' : ((activeCase.dataset?.rows?.length || 0) + ' 行数据') }}</span>
          </div>
          <div class="cur-tags">
            <span v-for="t in activeCase.tags || []" :key="t" class="v3-tag">{{ t }}</span>
            <span class="v3-tag">TC {{ activeCase.id }}</span>
          </div>
          <div v-if="activeCase.needs_retest" class="cur-warn"><el-icon><Warning /></el-icon>需复测：{{ activeCase.needs_retest_reason || '接口/编排/数据变更后尚未重新验证' }}</div>
        </div>
        <div v-else class="cur-case cur-empty">
          <div class="cur-kicker">当前用例</div>
          <div class="cur-empty-text">还没有打开用例编排</div>
          <el-button size="small" type="primary" plain @click="openCasePicker">打开用例</el-button>
        </div>

        <div class="lib-tabs">
          <button type="button" :class="{ active: libTab === 'interfaces' }" @click="libTab = 'interfaces'">
            <el-icon><Connection /></el-icon> 接口库 <span class="lib-tab-count">{{ store.interfaces.length }}</span>
          </button>
          <button type="button" :class="{ active: libTab === 'cases' }" @click="libTab = 'cases'">
            <el-icon><Tickets /></el-icon> 用例库 <span class="lib-tab-count">{{ store.cases.length }}</span>
          </button>
          <button type="button" :class="{active:libTab==='ui'}" @click="libTab='ui'">UI 动作</button>
          <button type="button" :class="{active:libTab==='parts'}" @click="libTab='parts'">组件</button>
        </div>

        <!-- Interfaces library -->
        <div v-if="libTab === 'interfaces'" class="lib-pane">
          <div class="lib-search">
            <el-input v-model="ifaceSearch" size="small" placeholder="搜索操作名 / 中文摘要 / URL" clearable>
              <template #prefix><el-icon><Search /></el-icon></template>
            </el-input>
          </div>
          <div class="mod-tree-box">
            <button type="button" class="mod-all-btn" :class="{ active: !filterModuleId }" @click="clearModuleFilter">
              <span>全部模块</span><span class="mod-count">{{ store.interfaces.length }}</span>
            </button>
            <el-tree
              ref="treeRef"
              :data="moduleTreeData"
              node-key="id"
              :props="{ label: 'name', children: 'children' }"
              default-expand-all
              highlight-current
              :expand-on-click-node="false"
              @node-click="onModuleClick"
            >
              <template #default="{ data }">
                <span class="tree-node"><span class="tree-dot"></span>{{ data.name }}<span class="tree-count">{{ moduleInterfaceCount(data.id) }}</span></span>
              </template>
            </el-tree>
          </div>
          <div class="lib-toolbar">
            <span class="lib-toolbar-label">{{ currentModuleLabel }} · {{ filteredInterfaces.length }} 个接口</span>
            <span class="flex1"></span>
            <el-button size="small" text type="primary" :disabled="!canEdit" @click="openCreateInterface">
              <el-icon><Plus /></el-icon> 新建接口
            </el-button>
          </div>
          <div class="iface-list">
            <div
              v-for="iface in filteredInterfaces"
              :key="iface.id"
              class="iface-card"
              :class="{ disabled: !canEdit }"
              :draggable="canEdit"
              :title="iface.doc || iface.summary"
              @dragstart="onIfaceDragStart($event, iface)"
              @dblclick="addInterfaceNode(iface)"
            >
              <div class="iface-card-top">
                <span class="v3-method" :class="'m-' + (iface.method || 'GET').toLowerCase()">{{ iface.method }}</span>
                <span class="iface-op">{{ iface.op_name }}</span>
                <span class="debug-dot" :class="iface.debug_status || 'undebugged'" :title="debugStatusText(iface)"></span>
              </div>
              <div class="iface-summary">{{ iface.summary || '未填写中文摘要' }}</div>
              <div class="iface-card-foot">
                <el-button text type="primary" size="small" :disabled="!canEdit" @click.stop="trialId=iface.id" @dblclick.stop>调试</el-button>
                <span class="iface-mod">{{ moduleShort(iface.module_id) }}</span>
                <span class="flex1"></span>
                <button type="button" class="mini-icon-btn" title="编辑接口" :disabled="!canEdit" @click.stop="openEditInterface(iface.id)">
                  <el-icon><Edit /></el-icon>
                </button>
                <button type="button" class="mini-icon-btn add" title="添加到画布" :disabled="!canEdit || !activeCase" @click.stop="addInterfaceNode(iface)">
                  <el-icon><Plus /></el-icon>
                </button>
              </div>
            </div>
            <div v-if="!filteredInterfaces.length" class="lib-empty">
              <div>没有匹配的接口</div>
              <div class="lib-empty-sub">调整搜索/模块筛选，或新建一个接口。接口既是调试对象，也是节点引用的来源。</div>
              <el-button size="small" type="primary" plain :disabled="!canEdit" @click="openCreateInterface">新建接口</el-button>
            </div>
          </div>
          <div class="lib-hint">
            <el-icon><InfoFilled /></el-icon>
            <span>拖拽接口到画布，或双击/点击 ＋ 添加；点击节点后在右侧半浮层配置参数、延时/重试与断言。</span>
          </div>
        </div>

        <div v-else-if="libTab==='ui'" class="lib-pane">
          <el-input v-model="uiQuery" clearable placeholder="搜索动作或模块"/>
          <el-button link type="primary" @click="router.push('/ui-cases')">管理与试跑动作 ↗</el-button>
          <small>拖入或点击添加已发布动作</small>
          <button class="ui-item" v-for="a in uiList" :key="a.id" :draggable="canEdit" @dragstart="$event.dataTransfer?.setData('application/x-ui',String(a.id))" @click="addUI(a)">
           <b>UI</b> {{a.name}}<br><small>{{a.module}} · #{{a.id}} · {{a.steps.length}} 步</small>
          </button>
          <el-empty v-if="!uiList.length" description="没有匹配的已发布动作"/>
        </div>
        <NodeParts v-else-if="libTab==='parts'" @add="addPart" :problem="plan.error"/>
        <!-- Cases library -->
        <div v-else class="lib-pane">

          <div class="lib-search">
            <el-input v-model="caseSearch" size="small" placeholder="搜索用例标题 / ID / 标签" clearable>
              <template #prefix><el-icon><Search /></el-icon></template>
            </el-input>
          </div>
          <CaseModuleTree compact :key="store.projectId||0" v-model="caseModule" v-model:bad-only="caseBad" :cases="matchingCases"/>
          <div class="lib-toolbar">
            <span class="lib-toolbar-label">{{caseModule==='_none'?'未分配模块':caseModule?moduleLabel(store.modules,caseModule):'全部用例'}} · {{ filteredCases.length }}</span>
            <span class="flex1"></span>
            <el-button size="small" text type="primary" @click="router.push({path:'/test-cases',query:{create:'1',module:caseModule}})"><el-icon><Plus /></el-icon> 新建用例</el-button>
          </div>
          <div class="case-mini-list">
            <button
              v-for="c in filteredCases"
              :key="c.id"
              type="button"
              class="case-mini"
              :class="{ active: c.id === store.activeCaseId }"
              @click="openCaseFromLib(c.id)"
            >
              <span class="cm-dot" :class="statusClass(c.status, Boolean(c.needs_retest))"></span>
              <span class="cm-main">

                <span class="cm-title">{{ c.title }}</span>
                <span class="cm-meta"><span class="v3-prio" :class="priorityClass(c.priority)">{{ c.priority }}</span> {{ moduleShort(c.module_id) }} · {{ c.id }}</span>
              </span>
              <span class="cm-status">{{ caseStatusText(c) }}</span>
            </button>
            <div v-if="!filteredCases.length" class="lib-empty">
              <div>没有匹配的用例</div>
              <div class="lib-empty-sub">去用例库调整筛选或新建测试用例。</div>
              <el-button size="small" type="primary" plain @click="goCases">去用例库</el-button>
            </div>
          </div>
          <div class="lib-hint">
            <el-icon><InfoFilled /></el-icon>
            <span>当前用例标签可多开；点击用例在标签页打开。复制节点后切换到另一个用例标签，粘贴时会要求确认目标用例。</span>
          </div>
        </div>
      </aside>

      <!-- Center: canvas + data panel -->
      <main class="wb-center" tabindex="-1" ref="center" @pointerdown.capture="focusCanvas">
        <div class="cv-toolbar">
          <div class="cv-case-line">
            <span class="cv-title">{{ activeCase?.title || '未选择用例' }}</span>
            <template v-if="activeCase">
              <span class="v3-prio" :class="priorityClass(activeCase.priority)">{{ activeCase.priority }}</span>
              <span v-for="t in (activeCase.tags || []).slice(0, 3)" :key="t" class="v3-tag">{{ t }}</span>
              <span v-if="debugWarnings.length" class="cv-warn" :title="'运行前会给出软警告：' + debugWarnings.join('、')">
                <el-icon><Warning /></el-icon>{{ debugWarnings.length }} 个接口未调试/需重调试
              </span>
            </template>
          </div>
          <div class="cv-tools">
            <el-button size="small" :disabled="!canEdit||!historyState?.past.length" @click="restore(false)">撤销</el-button>
            <el-button size="small" :disabled="!canEdit||!historyState?.future.length" @click="restore(true)">重做</el-button>
            <el-button size="small" :disabled="!canEdit || (!store.selectedNodeIds.length && !store.selectedEdgeId)" @click="copySelected">
              <el-icon><CopyDocument /></el-icon>复制
            </el-button>
            <el-button size="small" :disabled="!canEdit || !store.clipboard" @click="pasteClipboard">粘贴</el-button>
            <el-button size="small" type="danger" plain :disabled="!canEdit || (!store.selectedNodeIds.length && !store.selectedEdgeId)" @click="deleteSelected">
              <el-icon><Delete /></el-icon>删除
            </el-button>
            <span class="cv-divider"></span>
            <el-button size="small" text @click="resetView">回到起点</el-button>
            <span class="cv-hint">拖动框选 · 空格平移</span>
          </div>
        </div>

        <div v-if="picked.length" class="batchbar">
         <strong>已选 {{picked.length}} · 接口 {{picked.filter(n=>!n.part&&!n.nodeType).length}} / UI {{picked.filter(n=>n.nodeType).length}} / 组件 {{picked.filter(n=>n.part).length}}</strong>
         <el-button size="small" type="primary" :disabled="!canEdit" @click="runSelection">运行选中</el-button>
         <el-button v-if="picked.length===1&&picked[0].pairId" size="small" @click="locatePair">定位配对端</el-button>
         <el-button size="small" :disabled="!canEdit" @click="togglePicked(false)">启用</el-button>
         <el-button size="small" :disabled="!canEdit" @click="togglePicked(true)">禁用</el-button>
         <el-button size="small" v-if="picked.length>1" :disabled="!canEdit" @click="arrange(false)">左对齐</el-button>
         <el-button size="small" v-if="picked.length>1" :disabled="!canEdit" @click="arrange(true)">等距排列</el-button>
         <el-button size="small" link @click="selectBox([])">取消选择</el-button>
        </div>
        <div v-if="!activeCase" class="wb-no-case">
          <el-icon :size="34"><Connection /></el-icon>
          <h3>打开一个用例编排，开始搭建因果流程图</h3>
          <p>接口统一来自左侧接口库；用例先看详情，再进入自动化编排。可以先打开演示用例「会员订阅全链路」。</p>
          <div class="wb-no-case-actions">
            <el-button type="primary" @click="openCasePicker">打开用例编排</el-button>
            <el-button @click="goCases">去测试用例库</el-button>
          </div>
        </div>
        <template v-else>
          <div ref="canvasWrapRef" class="canvas-wrap" @dragover.prevent @drop.prevent="onCanvasDrop" @wheel="onCanvasWheel">
            <V3Canvas @box="selectBox" :mocks="store.workspace?.mocks" @mock="openMock"
              @parts="(id:string)=>{libTab='parts';store.selectedNodeIds=[id];store.setInspectorOpen(false)}"
              :nodes="activeCase.orchestration?.nodes || []"
              :edges="activeCase.orchestration?.edges || []"
              :interfaces-by-id="store.interfacesById"
              :selected-node-ids="store.selectedNodeIds"
              :selected-edge-id="store.selectedEdgeId"
              :node-statuses="nodeStatuses" :scope-nodes="plan.groups.get(store.selectedNodeIds[0])"
              :readonly="!canEdit"
              @select-node="onSelectNode"
              @select-edge="onSelectEdge"
              @move-nodes="onMoveNodes"
              @move-end="onMoveEnd"
              @connect="onConnect"
              @delete-edge="onDeleteEdge"
              @node-action="onNodeAction"
              @background-click="onCanvasBackground"
            />
            <div v-if="!(activeCase.orchestration?.nodes || []).length" class="canvas-empty">
              <div class="empty-icon"><el-icon :size="30"><Connection /></el-icon></div>
              <h3>从左侧接口库开始搭建因果编排</h3>
              <p>拖拽接口到画布，或点击接口卡片上的 ＋；从节点右侧圆点拖到目标节点建立「成功后继续」依赖。</p>
              <div class="empty-actions">
                <el-button size="small" plain @click="libTab = 'interfaces'">查看接口库</el-button>
              </div>
            </div>
            <div v-if="!store.envs.length" class="env-warning">
              <el-icon><Warning /></el-icon>
              <span>当前项目还没有测试环境，运行前请先到</span>
              <router-link to="/environments">环境配置</router-link>
              <span>创建环境。</span>
            </div>
            <div v-if="store.running" class="run-veil">
              <div class="run-veil-card">
                <span class="spinner"></span>
                <el-button v-if="store.journalKey" @click="endJournal">提前截止日志采集</el-button>
              <div class="run-veil-title">正在执行「{{ activeCase.title }}」…</div>
                <div class="run-veil-sub">{{ store.runningMode === 'single' ? '单数据完整流程运行中，节点级延时/重试会按配置生效' : '批量数据驱动：先试跑第 1 行，通过后继续其余行；每行独立变量上下文' }}</div>
              </div>
            </div>
          </div>
          <V3DataPanel ref="dataPanelRef" @run="handlePanelRun" @select-node="onSelectLogNode" />
        </template>
      </main>

      <PartEditor @pick="rememberPick" v-if="store.inspectorOpen&&store.activeNode?.part" :key="store.activeNode.id" :node="store.activeNode" @close="onCloseInspector"/>
      <ActionInspector v-if="store.inspectorOpen && store.activeNode?.nodeType" :key="store.activeNode.id" :node="store.activeNode" :items="uiItems" :sites="uiSites" :edit="canEdit" @close="onCloseInspector"/>
      <V3Inspector
        v-if="store.inspectorOpen && store.activeNode && !store.activeNode.part && !store.activeNode.nodeType"
        @close="onCloseInspector"
        @edit-interface="openEditInterface"
      />
    </div>

    <!-- Interface editor -->
    <V3InterfaceTrial v-if="trialId" :key="trialId" :id="trialId" @close="trialId=''"/>
    <V3InterfaceDialog
      @trial="trialId=$event"
      v-model="ifaceDialogVisible"
      :interface-id="editingInterfaceId"
      :default-module-id="filterModuleId || null"
      @saved="onInterfaceSaved"
    />

    <!-- Case picker -->
    <el-dialog v-model="casePickerVisible" title="打开用例编排" width="600px" append-to-body>
      <div class="picker-box">
        <el-input v-model="pickerSearch" placeholder="搜索用例标题 / ID / 标签" clearable>
          <template #prefix><el-icon><Search /></el-icon></template>
        </el-input>
        <div class="picker-list">
          <button
            v-for="c in pickerCases"
            :key="c.id"
            type="button"
            class="picker-case"
            :class="{ active: store.openTabs.some((t) => t.id === c.id) }"
            @click="selectPickerCase(c.id)"
          >
            <span class="cm-dot" :class="statusClass(c.status, Boolean(c.needs_retest))"></span>
            <span class="picker-main">
              <span class="picker-title">{{ c.title }}</span>
              <span class="picker-meta"><span class="v3-prio" :class="priorityClass(c.priority)">{{ c.priority }}</span> {{ moduleShort(c.module_id) }} · {{ c.id }} · {{ c.orchestration?.nodes?.length || 0 }} 节点 · {{ caseStatusText(c) }}</span>
            </span>
            <span class="picker-open-tag">{{ store.openTabs.some((t) => t.id === c.id) ? '已打开' : '打开' }}</span>
          </button>
          <div v-if="!pickerCases.length" class="v3-empty">没有匹配的用例</div>
        </div>
        <div class="picker-foot">
          <span class="v3-muted">新用例请在用例库中创建后，再回到编排打开。</span>
          <el-button size="small" text type="primary" @click="casePickerVisible = false; goCases()">去用例库</el-button>
        </div>
      </div>
    </el-dialog>

    <!-- Isolated / disconnected components scope dialog -->
    <el-dialog v-model="scopeDialog.visible" title="检测到孤立节点或不连通子图" width="590px" append-to-body :close-on-click-modal="false">
      <div class="scope-body">
        <p>当前画布中存在 <b>{{ scopeDialog.components.length }}</b> 个互不相连的节点分组（含孤立节点）。运行前请选择本次执行范围：</p>
        <div class="scope-groups">
          <div v-for="(comp, idx) in scopeDialog.components" :key="idx" class="scope-group" :class="{ main: idx === scopeDialog.mainIndex }">
            <span class="scope-tag">{{ idx === scopeDialog.mainIndex ? '主链路（默认）' : '支线 / 孤立' }}</span>
            <span class="scope-nodes">{{ comp.join(' → ') }}</span>
          </div>
        </div>
        <p class="scope-hint">「仅运行主链路」会取节点数最多的分组，其余节点在本次运行中跳过并记录原因；也可以先取消，在画布中右键临时禁用不需要的节点，或补全连线。未调试接口的软警告已优先确认。</p>
      </div>
      <template #footer>
        <el-button @click="scopeDialog.visible = false">取消</el-button>
        <el-button @click="chooseScope('all')">运行全部启用节点</el-button>
        <el-button type="primary" @click="chooseScope('main')">仅运行主链路</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
import { computed, nextTick, onBeforeUnmount, onMounted, reactive, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ElMessage, ElMessageBox } from 'element-plus'
import {
  ArrowDown, ArrowLeft, CircleCheck, Connection, CopyDocument, Delete, Document, Edit,
  InfoFilled, Lock, Plus, Refresh, RefreshLeft, Search, Tickets, VideoPlay, Warning,
} from '@element-plus/icons-vue'
import { useAppStore } from '@/stores/app'
import { useV3WorkspaceStore } from '@/stores/v3Workspace'
import V3Canvas from '@/components/v3/V3Canvas.vue'
import V3Inspector from '@/components/v3/V3Inspector.vue'
import V3DataPanel from '@/components/v3/V3DataPanel.vue'
import V3InterfaceTrial from '@/components/v3/V3InterfaceTrial.vue'
import V3InterfaceDialog from '@/components/v3/V3InterfaceDialog.vue'
import {
  buildModuleTree, caseStatusText, moduleLabel, nodeRunStatus, statusClass,
} from '@/utils/v3'

const app = useAppStore()
const store = useV3WorkspaceStore()
const route = useRoute()
const router = useRouter()

const canEdit = computed(() => app.canWriteAsset&&!store.running)
const activeCase = computed(() => store.activeCase)
const envModel = computed({
  get: () => store.envId,
  set: (v: number | null) => store.setEnv(v),
})

import PartEditor from '@/components/v3/PartEditor.vue'
import NodeParts from '@/components/v3/NodeParts.vue'
import {pairedIds,validPairs} from '@/stores/v3Workspace'
import {capturePlan} from '@/utils/capture'
import {parts} from '@/utils/nodeParts'
const plan=computed(()=>capturePlan(activeCase.value?.orchestration))
const libTab = ref<'interfaces' | 'cases' | 'parts' | 'ui'>('interfaces')
const ifaceSearch = ref('')
import CaseModuleTree from '@/components/v3/CaseModuleTree.vue'
const caseModule=ref(''),caseBad=ref(false)
watch(()=>store.projectId,()=>{caseModule.value='';caseBad.value=false})

const caseSearch = ref('')
const filterModuleId = ref('')
const treeRef = ref<any>(null)
const canvasWrapRef = ref<HTMLElement | null>(null)
const dataPanelRef = ref<any>(null)

const hideAssets=ref(false)
watch(()=>Boolean(store.inspectorOpen&&store.activeNode),open=>{hideAssets.value=open&&window.innerWidth<1450},{immediate:true})
const trialId=ref('')
const ifaceDialogVisible = ref(false)
const editingInterfaceId = ref<string | null>(null)
const casePickerVisible = ref(false)
const pickerSearch = ref('')
const loadError = ref('')

const pendingScope = ref<{ mode: 'single' | 'batch'; opts: any } | null>(null)
const scopeDialog = reactive({
  visible: false,
  components: [] as string[][],
  mainIndex: 0,
})
let loadSeq = 0

const saveLabel = computed(() => {
  if (store.loading) return '加载中…'
  if (store.saving) return '保存中…'
  if (store.saveError) return '保存失败'
  if (store.dirty) return '有未保存修改'
  if (store.lastSavedAt) return '已保存'
  return '自动保存'
})

const moduleTreeData = computed(() => buildModuleTree(store.modules))
const currentModuleLabel = computed(() => (filterModuleId.value ? moduleLabel(store.modules, filterModuleId.value) : '全部模块'))

function moduleSubtreeIds(rootId: string): Set<string> {
  const ids = new Set<string>([rootId])
  let changed = true
  while (changed) {
    changed = false
    store.modules.forEach((m) => {
      if (m.parent_id && ids.has(m.parent_id) && !ids.has(m.id)) {
        ids.add(m.id)
        changed = true
      }
    })
  }
  return ids
}

const filteredInterfaces = computed(() => {
  const allowed = filterModuleId.value ? moduleSubtreeIds(filterModuleId.value) : null
  const kw = ifaceSearch.value.trim().toLowerCase()
  return store.interfaces
    .filter((i) => {
      if (allowed && i.module_id && !allowed.has(i.module_id)) return false
      if (allowed && !i.module_id) return false
      if (!kw) return true
      return [i.op_name, i.summary, i.doc, i.path, moduleLabel(store.modules, i.module_id)].some((x) => String(x || '').toLowerCase().includes(kw))
    })
    .sort((a, b) => String(a.op_name).localeCompare(String(b.op_name)))
})
const matchingCases = computed(() => {
  const kw = caseSearch.value.trim().toLowerCase()
  return store.cases.filter((c) => {

    if (!kw) return true
    return [c.title, c.id, ...(c.tags || []), moduleLabel(store.modules, c.module_id)].some((x) => String(x || '').toLowerCase().includes(kw))
  })
})
const filteredCases=computed(()=>{
 const ids=moduleSubtreeIds(caseModule.value)
 return matchingCases.value.filter(c=>(!caseModule.value||ids.has(c.module_id||'_none'))&&(!caseBad.value||!c.needs_retest&&['failed','blocked'].includes(c.status)))
})
const pickerCases = computed(() => {
  const kw = pickerSearch.value.trim().toLowerCase()
  return store.cases.filter((c) => !kw || [c.title, c.id, ...(c.tags || [])].some((x) => String(x || '').toLowerCase().includes(kw)))
})
const debugWarnings = computed(() => store.debugWarnings)

const priorityClass = (p: string) => String(p || 'P1').toLowerCase()
function moduleShort(id: string | null | undefined): string {
  if (!id) return '未分组'
  const m = store.modules.find((x) => x.id === id)
  return m?.name || '未分组'
}
function moduleInterfaceCount(id: string): number {
  const ids = moduleSubtreeIds(id)
  return store.interfaces.filter((i) => i.module_id && ids.has(i.module_id)).length
}
function debugStatusText(iface: any): string {
  const st = iface.debug_status || 'undebugged'
  return st === 'debugged' ? '已调试' : st === 'needs_debug' ? '需重新调试' : '未调试'
}

const nodeStatuses = computed<Record<string, string>>(() => {
  const map: Record<string, string> = {}
  const nodes = activeCase.value?.orchestration?.nodes || []
  if (store.running) {
    nodes.forEach((n) => {
      map[n.id] = n.disabled ? 'disabled' : 'running'
    })
    return map
  }
  const run = store.realLatestRun
  nodes.forEach((n) => {
    map[n.id] = n.disabled ? 'disabled' : nodeRunStatus(run, store.activeRunRowIndex, n.id)
  })
  return map
})

async function loadWorkspace() {
  const pid = app.currentProjectId
  if (!pid) return
  const seq = ++loadSeq
  loadError.value = ''
  const cid = typeof route.query.caseId === 'string' ? route.query.caseId : undefined
  try {
    await store.load(pid, { caseId: cid })
    if (seq !== loadSeq) return
    if (cid && store.cases.some((c) => c.id === cid)) {
      await router.replace({ path: '/orchestration' })
    }
  } catch (e: any) {
    if (seq === loadSeq) loadError.value = e?.response?.data?.detail || e?.message || '加载 V3 工作区失败'
  }
}

watch(
  () => app.currentProjectId,
  (pid) => {
    if (pid) void loadWorkspace()
  },
  { immediate: true },
)
watch(
  () => route.query.caseId,
  (cid) => {
    if (typeof cid === 'string' && store.cases.some((c) => c.id === cid)) {
      openNormalCase(cid)
      void router.replace({ path: '/orchestration' })
    }
  },
)

function onBeforeUnload() {
  if (store.dirty && store.projectId) {
    void store.saveNow().catch(() => {})
  }
}

onMounted(() => {
  window.addEventListener('keydown', onKeydown)
  window.addEventListener('beforeunload', onBeforeUnload)
})
onBeforeUnmount(() => {
  window.removeEventListener('keydown', onKeydown)
  window.removeEventListener('beforeunload', onBeforeUnload)
  if (store.dirty) void store.saveNow().catch(() => {})
})

import {api,http} from '@/api/client'
async function endJournal(){
 const key=store.journalKey
 try{
 await ElMessageBox.confirm('截止本次运行的来源日志，后续数据行不再采集。业务流程继续，结束节点返回回执。','提前截止')
 await http.post('/projects/'+store.projectId+'/v34/journal-stop/'+key)
 ElMessage.success('截止时间已记录')
 }catch{}
}
const center=ref<HTMLElement>()
const picked=computed(()=>activeCase.value?.orchestration.nodes.filter(n=>store.selectedNodeIds.includes(n.id))||[])
function focusCanvas(e:PointerEvent){
 if(!(e.target as Element).closest('input,textarea,select,[contenteditable]'))center.value?.focus({preventScroll:true})
}
function selectBox(ids:string[]){
 store.selectedNodeIds=ids
 store.selectedEdgeId=null
 store.setInspectorOpen(false)
 center.value?.focus({preventScroll:true})
}
function arrange(horizontal:boolean){
 const nodes=[...picked.value].sort((a,b)=>horizontal?a.x-b.x:a.y-b.y)
 const x=Math.min(...nodes.map(n=>n.x)),y=Math.min(...nodes.map(n=>n.y))
 store.moveNodes(nodes.map((n,i)=>({id:n.id,x:x+(horizontal?216*i:0),y:y+(horizontal?0:i*132)})),true)
}
type HistoryState={past:string[],future:string[],present:string,lastField?:EventTarget|null,stamp?:number}
const histories=reactive(new Map<string,HistoryState>())
const historyKey=computed(()=>store.projectId+'/'+store.activeCaseId)
const historyState=computed(()=>histories.get(historyKey.value))
let moving=false
function recordGraph(){
 if(!activeCase.value||moving)return
 const current=JSON.stringify(activeCase.value.orchestration)
 const h=historyState.value
 if(!h){histories.set(historyKey.value,{present:current,past:[],future:[]});return}
 if(h.present===current)return
 const input=document.activeElement?.matches('input,textarea')?document.activeElement:null
 if(!input||input!==h.lastField||Date.now()-(h.stamp||0)>900)h.past.push(h.present)
 if(h.past.length>50)h.past.shift()
 h.future=[];h.present=current;h.lastField=input;h.stamp=Date.now()
}
watch(()=>[historyKey.value,activeCase.value?.orchestration],recordGraph,{deep:true,immediate:true})
watch(()=>store.projectId,()=>{histories.clear();recordGraph()})
function restore(redo:boolean){
 const h=historyState.value,c=activeCase.value
 if(!h||!c||!canEdit.value)return
 const target=(redo?h.future:h.past).pop()
 if(!target)return
 const dest=redo?h.past:h.future
 dest.push(h.present)
 h.present=target;h.lastField=null
 selectBox([])
 c.orchestration=JSON.parse(target);store.touch()
}
async function togglePicked(disabled:boolean){
 const flow=activeCase.value?.orchestration
 if(!flow||!canEdit.value)return
 const ids=new Set(pairedIds(flow,store.selectedNodeIds))
 const next=flow.nodes.map(n=>ids.has(n.id)?{...n,disabled}:n)
 const issue=capturePlan({...flow,nodes:next}).error
 if(issue&&!plan.value.error){
  const pairs=new Set<string>()
  const complete=capturePlan({...flow,nodes:flow.nodes.map(n=>({...n,disabled:false}))})
  ids.forEach(id=>complete.groups.get(id)?.forEach(i=>{
   const n=flow.nodes.find(n=>n.id===i)
   if(n?.part==='start'||n?.part==='stop')pairs.add(i)
  }))
  if(!pairs.size)return ElMessage.warning(issue)
  try{await ElMessageBox.confirm(issue+'，补选起止边界后请再次确认操作。','采集范围',{confirmButtonText:'补选边界'})}catch{return}
  selectBox([...new Set([...ids,...pairs])]);return
 }
 if(disabled){
  const affected=new Set(ids)
  for(let i=0;i<flow.nodes.length;i++)for(const e of flow.edges)if(affected.has(e.source))affected.add(e.target)
  const names=flow.nodes.filter(n=>!ids.has(n.id)&&affected.has(n.id)).map(n=>n.alias)
  if(names.length)try{await ElMessageBox.confirm('下游可能跳过：'+names.join('、'),'禁用影响')}catch{return}
 }
 for(const n of flow.nodes)if(ids.has(n.id))n.disabled=disabled
 store.touch()
}
const choices=new Map<string,{cfg:string,values:Record<string,string>}>()
function rememberPick(id:string,values?:Record<string,string>){
 if(!values)choices.delete(id)
 else choices.set(id,{cfg:JSON.stringify(store.findNode(id)?.config?.lookup),values})
}
watch(()=>[historyKey.value,store.envId,store.selectedRowId],()=>choices.clear())
async function askInputs(nodes:any[],single=true){
 const inputs:Record<string,Record<string,string>>={}
 for(const n of nodes){
  if(/^log[A-Z]/.test(n.part||'')&&n.config?.logRef==='$input'){
    try{
     const {value}=await ElMessageBox.prompt(n.alias+' · 手机号或订单号（批量共用）','本次查询 · 不保存到模板',{inputValidator:v=>!!v?.trim()&&v.length<=120||'请输入 1 到 120 个字符'})
     inputs[n.id]={keyword:value}
    }catch{return null}
  }
  const choice=choices.get(n.id)
  if(single&&choice?.cfg===JSON.stringify(n.config?.lookup)&&choice){inputs[n.id]=choice.values;choices.delete(n.id);continue}
  for(const r of n.config?.lookup?.rules||[]){
  if(r.via!=='input'||inputs[n.id]?.[r.key]!==undefined)continue
  try{
   const {value}=await ElMessageBox.prompt(n.alias+' · '+r.key+(r.optional?'（可选）':''),'本次运行输入 · 不保存到模板',{inputValidator:v=>r.optional||!!v?.trim()||'请填写条件值'})
   inputs[n.id]??={};inputs[n.id][r.key]=value||''
  }catch{return null}
 }
 }
 return inputs
}
function requestSummary(nodes: import('@/stores/v3Workspace').V3Node[]){
 const real=nodes.filter(n=>!n.part&&!n.mock_id&&!n.nodeType).map(n=>n.alias)
 const ui=nodes.filter(n=>n.nodeType).map(n=>n.config?.name)
 const simulated=nodes.filter(n=>n.mock_id||['users','orders','resources'].includes(n.config?.lookup?.source)).map(n=>n.alias+'（'+(store.workspace?.mocks?.find(m=>m.id===n.mock_id)?.name||'合成查询')+'）')
 const logs=nodes.filter(n=>/^log[A-Z]/.test(n.part||'')).flatMap(n=>n.config?.names||[])
 return (ui.length?'UI 动作 '+ui.join('、')+'。':'')+(logs.length?'读取来源 '+logs.join('、')+'。':'')+'真实请求 '+real.length+' 个 '+real.join('、')+'。模拟 '+simulated.length+' 个 '+simulated.join('、')
}
async function runSelection(){
 const c=activeCase.value
 if(!c||!canEdit.value||!store.projectId||!store.envId)return
 const ids=new Set(store.selectedNodeIds)
 if(!picked.value.some(n=>!n.part||n.config?.lookup||/^log[A-Z]/.test(n.part)))return ElMessage.warning('区间和排查组件需连同目标接口运行，或在右侧切换为单次查找')
 if(picked.value.some(n=>n.disabled))return ElMessage.warning('选区含已禁用节点')
 const sources=c.orchestration.edges.filter(e=>ids.has(e.target)&&!ids.has(e.source))
 if(sources.length){
  try{await ElMessageBox.confirm('选区依赖上游节点，补选后请再次核对运行范围。','缺少上游',{confirmButtonText:'补选全部上游'})}catch{return}
  for(let i=0;i<c.orchestration.nodes.length;i++)for(const e of c.orchestration.edges)if(ids.has(e.target))ids.add(e.source)
  selectBox([...ids]);return
 }
 const real=picked.value.filter(n=>!n.part&&!n.mock_id)
 const mocks=picked.value.filter(n=>n.mock_id)
 const current=historyKey.value,environment=store.envId
 if(real.length||mocks.length||picked.value.some(n=>/^log[A-Z]/.test(n.part||'')))try{
  await ElMessageBox.confirm('环境 '+store.envs.find(e=>e.id===store.envId)?.name+' · '+requestSummary(picked.value)+'。真实请求不可撤销。','局部运行确认')
 }catch{return}
 const inputs=await askInputs(picked.value)
 if(!inputs||current!==historyKey.value||environment!==store.envId)return
 store.running=true
 let message=''
 try{
  await store.saveNow()
  if(current!==historyKey.value||environment!==store.envId||store.dirty)return ElMessage.warning('编排或环境发生变化，请重新确认选区')
  const res=await api.runV3Case(store.projectId,c.id,{selection:[...ids],env_id:store.envId,mode:'single',row_id:store.selectedRow?.id,inputs,write_back:false,capture_logs:store.logCaptureEnabled})
  message=res.data.rows.flat().map((n:any)=>n.alias+' · '+({passed:'通过',failed:'失败',skipped:'跳过'} as Record<string,string>)[n.status]+' '+(n.reason||JSON.stringify(n.extracted_vars))).join('\n')
 }finally{store.running=false}
 if(message)await ElMessageBox.alert(message,'局部运行 · 不计入用例结论',{customClass:'partial-message'}).catch(()=>{})
}
function onKeydown(e: KeyboardEvent) {
  const target = e.target as HTMLElement | null
  if (target && (target.tagName === 'INPUT' || target.tagName === 'TEXTAREA' || target.tagName === 'SELECT' || target.isContentEditable)) return
  if (target?.closest?.('.el-dialog, .el-overlay, .el-message-box')) return
  if(!canEdit.value||e.isComposing||document.querySelector('.el-overlay[style*="z-index"]:not([style*="display: none"])')||!center.value?.contains(target))return
  const mod = e.ctrlKey || e.metaKey
  const key=e.key.toLowerCase()
  if(mod&&['a','d','z','y'].includes(key)){
    e.preventDefault()
    if(key==='a')selectBox(activeCase.value?.orchestration.nodes.map(n=>n.id)||[])
    else if(key==='d'){if(picked.value.length){copySelected();void pasteClipboard()}}
    else restore(key==='y'||e.shiftKey)
    return
  }
  if(e.code==='Space'&&target===center.value)e.preventDefault()
  if(e.key.startsWith('Arrow')&&picked.value.length){
    e.preventDefault()
    const d=e.shiftKey?10:1
    store.moveNodes(picked.value.map(n=>({id:n.id,x:n.x+d*(key==='arrowright'?1:key==='arrowleft'?-1:0),y:n.y+d*(key==='arrowdown'?1:key==='arrowup'?-1:0)})),true)
    return
  }
  if (mod && e.key.toLowerCase() === 's') {
    e.preventDefault()
    if (canEdit.value) void store.saveNow().then(() => ElMessage.success('已保存')).catch(() => {})
  } else if (mod && e.key.toLowerCase() === 'c') {
    if (store.selectedNodeIds.length && !e.shiftKey) {
      e.preventDefault()
      copySelected()
    }
  } else if (mod && e.key.toLowerCase() === 'v') {
    if (store.clipboard) {
      e.preventDefault()
      void pasteClipboard()
    }
  } else if (e.key === 'Delete' || e.key === 'Backspace') {
    if (store.selectedNodeIds.length || store.selectedEdgeId) {
      e.preventDefault()
      void deleteSelected()
    }
  } else if (e.key === 'Escape') {
    selectBox([])
  }
}

function markNormalInspection() {
  store.inspectorRequestTab = 'params'
}
function switchTab(caseId: string) {
  if (caseId === store.activeCaseId) return
  markNormalInspection()
  store.setActiveCase(caseId)
}
function closeTab(caseId: string) {
  store.closeTab(caseId)
  if (!store.activeCaseId) {
    store.setInspectorOpen(false)
  }
}
function openNormalCase(caseId: string) {
  markNormalInspection()
  store.openCase(caseId)
}
function openCaseFromLib(caseId: string) {
  openNormalCase(caseId)
}
function openCasePicker() {
  pickerSearch.value = ''
  casePickerVisible.value = true
}
function selectPickerCase(caseId: string) {
  openCaseFromLib(caseId)
  casePickerVisible.value = false
}
function goDetail() {
  if (activeCase.value) void router.push(`/test-cases/${activeCase.value.id}`)
}
function goCases() {
  casePickerVisible.value = false
  void router.push('/test-cases')
}

function clearModuleFilter() {
  filterModuleId.value = ''
  treeRef.value?.setCurrentKey(null)
}
function onModuleClick(data: any) {
  filterModuleId.value = data.id
}
function onIfaceDragStart(event: DragEvent, iface: any) {
  if (!canEdit.value) {
    event.preventDefault()
    return
  }
  event.dataTransfer?.setData('application/x-v3-interface', iface.id)
  if (event.dataTransfer) event.dataTransfer.effectAllowed = 'copy'
}
function addInterfaceNode(iface: any, x?: number, y?: number) {
  if (!canEdit.value) return
  if (!activeCase.value) {
    ElMessage.warning('请先打开或新建一个用例编排，再添加接口节点')
    return
  }
  const node = store.addNodeToActive(iface.id, x, y)
  if (node) {
    store.setInspectorOpen(true)
    markNormalInspection()
  }
}
function locatePair(){
 const p=picked.value[0]
 const other=activeCase.value?.orchestration.nodes.find(n=>n.id!==p.id&&n.pairId===p.pairId)
 if(!other)return
 selectNode(other.id)
 nextTick(()=>canvasWrapRef.value?.scrollTo({left:Math.max(0,other.x-100),top:Math.max(0,other.y-100),behavior:'smooth'}))
}
function addPart(kind:string,target?:string,x?:number,y?:number){
 const template=store.workspace?.templates?.find(t=>t.id===kind&&!t.archived)
 if(template)kind=template.kind
 const flow=activeCase.value?.orchestration
 if(!canEdit.value||!flow||!Object.hasOwnProperty.call(parts,kind))return
 const wrap=canvasWrapRef.value
 const t=flow.nodes.find(n=>n.id===target)
 const id='part_'+Math.random().toString(36).slice(2,11)
 const px=Math.max(8,x??(t?t.x+(['stop','logClose'].includes(kind)?240:-214):(wrap?.scrollLeft||0)+36))
 let py=Math.max(8,y??(t?t.y+140:(wrap?.scrollTop||0)+28))
 while(flow.nodes.some(n=>Math.abs(n.x-px)<190&&Math.abs(n.y-py)<108))py+=124
 if(kind==='logOpen'||kind==='logClose'){
  const end=id+'_end'
  flow.nodes.push(
    {id,alias:id,interface_id:'',part:'logOpen',pairId:id,config:kind==='logOpen'&&template?JSON.parse(JSON.stringify(template)):undefined,x:px,y:py},
    {id:end,alias:end,interface_id:'',part:'logClose',pairId:id,config:kind==='logClose'&&template?JSON.parse(JSON.stringify(template)):undefined,x:px+280,y:py})
  flow.edges.push({id:crypto.randomUUID(),source:id,target:end})
  ElMessage.success('起止已绑定。从开始节点拖向接口，可自动插入采集区间')
 }else flow.nodes.push({id,alias:id,interface_id:'',part:kind,config:template?JSON.parse(JSON.stringify(template)):undefined,x:px,y:py})
 if(target){
  const res=['stop','logClose'].includes(kind)?store.connectNodes(target,id):store.connectNodes(id,target)
  if(!res.ok)ElMessage.warning(res.reason)
 }
 selectNode(id,false,true)
 store.touch()
 if(wrap&&py+110>wrap.scrollTop+wrap.clientHeight)void nextTick(()=>wrap.scrollTo({top:py-30,behavior:'smooth'}))
}
import ActionInspector from '@/components/v3/ActionInspector.vue'
import {http as actionClient} from '@/api/client'
const uiItems=ref<any[]>([]),uiSites=ref<Record<string,string>>({}),uiQuery=ref('')
const uiList=computed(()=>uiItems.value.filter((a,i,arr)=>arr.findIndex(b=>a.asset===b.asset)===i&&(a.module+a.name).includes(uiQuery.value)))
watch([libTab,()=>store.projectId,()=>store.activeNode?.nodeType],async()=>{
 const pid=store.projectId
 if(!pid || (libTab.value!=='ui'&&!store.activeNode?.nodeType))return
 const {data}=await actionClient.get<any,any>('/projects/'+pid+'/actions')
 if(pid===store.projectId){uiItems.value=data.items.filter((a:any)=>a.published);uiSites.value=data.sites}
},{immediate:true})
function addUI(a:any,x?:number,y?:number){
 const flow=activeCase.value?.orchestration,wrap=canvasWrapRef.value
 if(!flow||!canEdit.value||!a)return
 const id='ui_'+crypto.randomUUID().slice(0,8)
 const px=Math.max(8,x??(wrap?.scrollLeft||0)+24)
 let py=Math.max(8,y??(wrap?.scrollTop||0)+30)
 while(flow.nodes.some(n=>Math.abs(n.x-px)<190&&Math.abs(n.y-py)<106))py+=120
 flow.nodes.push({id,alias:store.uniqueAlias('uiAction'),interface_id:'',nodeType:'UI_ACTION',x:px,y:py,
 config:{name:a.name,revision:a.id,count:a.steps.length,site:a.site,bindings:{...a.inputs}}})
 selectNode(id)
 store.touch()
 nextTick(()=>{
  center.value?.focus({preventScroll:true})
  wrap?.scrollTo({top:Math.max(0,py-140)})
 })
}
function onCanvasDrop(event: DragEvent) {
  if (!canEdit.value) return
  const part=event.dataTransfer?.getData('application/x-v3-part')
  const box=canvasWrapRef.value
  const ui=event.dataTransfer?.getData('application/x-ui')
  if(ui&&box){
    const r=box.getBoundingClientRect()
    return addUI(uiItems.value.find(a=>a.id===Number(ui)),event.clientX-r.left+box.scrollLeft-90,event.clientY-r.top+box.scrollTop-45)
  }
  if(part&&box){
    const rect=box.getBoundingClientRect()
    return addPart(part,undefined,event.clientX-rect.left+box.scrollLeft-90,event.clientY-rect.top+box.scrollTop-46)
  }
  const ifaceId = event.dataTransfer?.getData('application/x-v3-interface')
  if (!ifaceId) return
  const iface = store.interfaces.find((i) => i.id === ifaceId)
  if (!iface) return
  const wrap = canvasWrapRef.value
  if (!wrap) return
  const rect = wrap.getBoundingClientRect()
  const x = event.clientX - rect.left + wrap.scrollLeft - 90
  const y = event.clientY - rect.top + wrap.scrollTop - 46
  addInterfaceNode(iface, Math.max(8, x), Math.max(8, y))
}

function openCreateInterface() {
  editingInterfaceId.value = null
  ifaceDialogVisible.value = true
}
function openEditInterface(interfaceId: string) {
  editingInterfaceId.value = interfaceId
  ifaceDialogVisible.value = true
}
function onInterfaceSaved() {
  hideAssets.value=false
  // Dialog closes itself; store state is already updated and saved by the dialog.
  libTab.value = 'interfaces'
}

function selectNode(id: string, additive = false, openInspector = true) {
  if (additive) {
    const idx = store.selectedNodeIds.indexOf(id)
    if (idx >= 0) store.selectedNodeIds.splice(idx, 1)
    else store.selectedNodeIds.push(id)
  } else {
    store.selectedNodeIds = [id]
  }
  store.selectedEdgeId = null
  if (openInspector) {
    if (store.selectedNodeIds.length === 1) {
      markNormalInspection()
      store.setInspectorOpen(true)
    } else {
      store.setInspectorOpen(false)
    }
  }
}
function openMock(id:string){
 selectNode(id,false,true)
 store.requestInspectorTab('mock')
}
function onSelectNode(payload: { id: string; additive: boolean }) {
  selectNode(payload.id,payload.additive,true)
}
function onSelectEdge(edgeId: string) {
  store.selectedEdgeId = edgeId
  store.selectedNodeIds = []
  if (!store.inspectorPinned) store.setInspectorOpen(false)
}
async function onDeleteEdge(edgeId: string) {
  if (!canEdit.value) return
  const edge=activeCase.value?.orchestration.edges.find(e=>e.id===edgeId)
  if(!edge)return
  const endpoints=[store.findNode(edge.source),store.findNode(edge.target)]
  if(endpoints.some(n=>n?.part==='start'||n?.part==='stop')){
    try{await ElMessageBox.confirm('断开后该采集范围不完整，重新连接前无法运行。','断开采集边界')}catch{return}
  }
  const g=activeCase.value!.orchestration
  if(!validPairs({...g,edges:g.edges.filter(e=>e.id!==edgeId)}))return ElMessage.warning('不能单独断开日志区间，请删除配对端或插入节点')
  store.removeEdge(edgeId)
}
function onMoveNodes(moves: Array<{ id: string; x: number; y: number }>) {
  if (!canEdit.value) return
  moving=true;store.moveNodes(moves, false)
}
function onMoveEnd() {
  moving=false;recordGraph()
  if (canEdit.value) store.touch()
}
function onConnect(payload: { source: string; target: string }) {
  if (!canEdit.value) return
  const res = store.connectNodes(payload.source, payload.target)
  if (!res.ok) {
    ElMessage.warning(res.reason || '无法建立连线')
    return
  }
}
function onCanvasBackground() {
  if (store.inspectorPinned) {
    store.selectedEdgeId = null
    return
  }
  store.selectedNodeIds = []
  store.selectedEdgeId = null
  store.setInspectorOpen(false)
}
function onCloseInspector() {
  store.setInspectorOpen(false)
}

function copySelected() {
  if (!canEdit.value) return
  const n = store.copySelected()
  if (!n) {
    ElMessage.info('请先选中一个或多个节点（Shift/⌘/Ctrl 点击可多选）')
    return
  }
  ElMessage.success(`已复制 ${n} 个节点${store.clipboard?.sourceCaseTitle ? '（来源：' + store.clipboard.sourceCaseTitle + '）' : ''}；可切换到其他用例标签后粘贴`)
}

async function pasteClipboard() {
  if (!canEdit.value) return
  const clip = store.clipboard
  if (!clip || !clip.nodes.length) {
    ElMessage.info('剪贴板为空，请先复制节点')
    return
  }
  if (!activeCase.value) {
    ElMessage.warning('请先打开一个用例编排')
    return
  }
  if (clip.sourceCaseId !== activeCase.value.id) {
    try {
      await ElMessageBox.confirm(
        `即将把 ${clip.nodes.length} 个节点粘贴到当前用例「${activeCase.value.title}」（来源：「${clip.sourceCaseTitle}」）。节点别名会自动加后缀，变量引用会同步改写；请确认目标用例没有选错。`,
        '确认粘贴目标用例',
        { type: 'warning', confirmButtonText: '确认粘贴到此用例', cancelButtonText: '取消' },
      )
    } catch {
      return
    }
  }
  const res = store.pasteToActive()
  if (!res.count) return
  store.setInspectorOpen(res.count === 1)
  markNormalInspection()
  if (res.warnings.length) ElMessage.warning(`已粘贴 ${res.count} 个节点，但存在引用提示：${res.warnings.slice(0, 2).join('；')}`)
  else ElMessage.success(`已粘贴 ${res.count} 个节点（变量引用已随别名改写）`)
}

async function deleteSelected() {
  if (!canEdit.value) return
  if (store.selectedEdgeId) {
    await onDeleteEdge(store.selectedEdgeId)
    return
  }
  if (!store.selectedNodeIds.length) return
  const g=activeCase.value!.orchestration
  const ids=pairedIds(g,store.selectedNodeIds)
  const count=ids.length
  const remaining={nodes:g.nodes.filter(n=>!ids.includes(n.id)),edges:g.edges.filter(e=>!ids.includes(e.source)&&!ids.includes(e.target))}
  if(!validPairs(remaining))return ElMessage.warning('删除将破坏日志区间，请先移除起止配对或补充路径')
  if (count > 1 || store.selectedNodeIds.some(id=>plan.value.groups.has(id))) {
    try {
      await ElMessageBox.confirm(`确定删除 ${count} 个节点及其连线吗？日志起止将成对删除，未选中的业务节点保留。`, '删除节点', { type: 'warning', confirmButtonText: '删除', cancelButtonText: '取消' })
    } catch {
      return
    }
  }
  store.removeNodes(ids)
  ids.forEach(id=>choices.delete(id))
  store.setInspectorOpen(false)
}

async function onNodeAction(payload: { action: string; nodeId: string }) {
  const { action, nodeId } = payload
  const node = store.findNode(nodeId)
  if (!node) return
  if(action==='run-picked')return runSelection()
  if (action === 'toggle-disable') {
    if(!store.selectedNodeIds.includes(nodeId))selectBox([nodeId])
    await togglePicked(!node.disabled)
    return
  }
  if(store.selectedNodeIds.includes(nodeId)&&picked.value.length>1){
    if(action==='copy')return copySelected()
    if(action==='delete')return deleteSelected()
  }
  if (action === 'copy') {
    selectNode(nodeId)
    copySelected()
    return
  }
  if (action === 'delete') {
    selectNode(nodeId)
    return deleteSelected()
  }
  if (action === 'docs') {
    store.selectedNodeIds = [nodeId]
    store.selectedEdgeId = null
    store.inspectorRequestTab = 'doc'
    store.setInspectorOpen(true)
    await nextTick()
    store.requestInspectorTab('doc')
    return
  }
  if (action === 'debug') {
    if(node.mock_id)return ElMessage.warning('此节点已绑定 Mock，已阻止真实调试，请使用编排运行。')
    if (!canEdit.value) return
    store.selectedNodeIds = [nodeId]
    store.selectedEdgeId = null
    store.setInspectorOpen(true)
    markNormalInspection()
    try {
      await nextTick()
      await store.debugNode(nodeId)
      await nextTick()
      store.requestInspectorTab('result')
      ElMessage.success('节点调试完成，可在「本次结果」查看请求/响应/断言证据')
    } catch {
      store.requestInspectorTab('result')
    }
  }
}

function onDeleteEdgeDouble(edgeId: string) {
  onDeleteEdge(edgeId)
}

// ---------------- Run / scope / mark ----------------
function validateBeforeRun(mode: 'single' | 'batch'): string | null {
  const c = activeCase.value
  if (!c) return '当前没有活动用例'
  if(plan.value.error){
    libTab.value='parts'
    if(plan.value.id)selectNode(plan.value.id,false,false)
    store.setInspectorOpen(false)
    return plan.value.error
  }
  if (!store.envId) return '当前项目还没有测试环境，请先到「环境配置」创建环境'
  const ds = c.dataset || {}
  if ((ds.mode || 'static') === 'dynamic') {
    if (!(ds.extraction?.sql || '').trim()) return '当前用例为运行时动态提取模式，请先在底部数据面板配置只读 SQL'
    return null
  }
  if (!store.dataFields.length) return null
  const rows = ds.rows || []
  const rv = store.rowValidation
  if (mode === 'single') {
    if (!rows.length) return '请先在底部数据面板添加、导入或提取数据行'
    const target = store.selectedRow || rows.find((r) => r.enabled)
    if (!target) return '没有可用的数据行，请先启用或添加数据行'
    if (rv.missingByRow[target.id]?.length) return `选中数据行未通过校验，缺少：${rv.missingByRow[target.id].join('、')}`
    return null
  }
  if (!rows.length) return '请先在底部数据面板添加、导入或提取数据行'
  if (!rows.some((r) => r.enabled)) return '至少启用一行数据后才能批量运行'
  if (rv.invalidRowIds.length) return '存在校验未通过的数据行，请补全缺失字段或禁用/删除该行后再批量运行'
  return null
}

function graphComponents(): { components: string[][]; mainIndex: number } {
  const c = activeCase.value
  if (!c) return { components: [], mainIndex: 0 }
  const nodes = (c.orchestration?.nodes || []).filter((n) => !n.disabled)
  const ids = nodes.filter(n=>!n.part||n.config?.lookup||/^log[A-Z]/.test(n.part)).map((n) => n.id)
  const adj: Record<string, Set<string>> = {}
  ids.forEach((id) => {
    adj[id] = new Set()
  })
  ;(c.orchestration?.edges || []).forEach((e) => {
    if (adj[e.source] && adj[e.target]) {
      adj[e.source].add(e.target)
      adj[e.target].add(e.source)
    }
  })
  const seen = new Set<string>()
  const comps: string[][] = []
  ids.forEach((id) => {
    if (seen.has(id)) return
    const stack = [id]
    const comp: string[] = []
    while (stack.length) {
      const cur = stack.pop() as string
      if (seen.has(cur)) continue
      seen.add(cur)
      comp.push(cur)
      adj[cur].forEach((nxt) => stack.push(nxt))
    }
    comps.push(comp)
  })
  comps.sort((a, b) => b.length - a.length)
  return { components: comps, mainIndex: 0 }
}

function aliasesOf(ids: string[]): string[] {
  const c = activeCase.value
  return ids.map((id) => (c?.orchestration?.nodes || []).find((n) => n.id === id)?.alias || id)
}

async function triggerRun(mode: 'single' | 'batch', opts: { firstRowTrial?: boolean; rowId?: string | null } = {}) {
  if (!canEdit.value) {
    ElMessage.warning('只读角色不能运行用例')
    return
  }
  if (!activeCase.value) {
    ElMessage.warning('请先选择一个用例')
    return
  }
  if (store.running) return
  const err = validateBeforeRun(mode)
  if (err) {
    ElMessage.warning(err)
    return
  }
  // Soft warning for un-debugged / needs-debug interfaces (P0: warning can be ignored, no hard gate)
  const warnings = debugWarnings.value
  if (warnings.length) {
    try {
      await ElMessageBox.confirm(
        `以下接口当前处于未调试或需重新调试状态：${warnings.join('、')}。全流程运行前给出警告；确认忽略后可继续运行，运行通过会自动将相关接口反向点亮为「已调试」。`,
        '接口调试状态软警告',
        { type: 'warning', confirmButtonText: '忽略警告并继续运行', cancelButtonText: '先去调试', distinguishCancelAndClose: true },
      )
    } catch {
      return
    }
  }
  const { components } = graphComponents()
  const enabledNodes = (activeCase.value.orchestration?.nodes || []).filter((n) => !n.disabled)
  if (components.length > 1 && enabledNodes.length > 1) {
    pendingScope.value = { mode, opts }
    scopeDialog.components = components.map((comp) => aliasesOf(comp))
    scopeDialog.mainIndex = 0
    scopeDialog.visible = true
    return
  }
  await executeRun(mode, opts, 'all')
}

async function chooseScope(scope: 'all' | 'main') {
  scopeDialog.visible = false
  const pending = pendingScope.value
  pendingScope.value = null
  if (!pending) return
  await executeRun(pending.mode, pending.opts, scope)
}

async function executeRun(mode: 'single' | 'batch', opts: any, scope: 'all' | 'main') {
  try {
    const main=scope==='main'?new Set(graphComponents().components[0]):null
    const planned=activeCase.value?.orchestration.nodes.filter(n=>!n.disabled&&(!main||main.has(n.id)))||[]
    if(planned.some(n=>/^log[A-Z]/.test(n.part||'')||n.mock_id||['users','orders','resources'].includes(n.config?.lookup?.source))){
      await ElMessageBox.confirm(requestSummary(planned)+'。模拟结果不计入真实通过。','运行范围确认',{confirmButtonText:'确认运行'})
    }
    const inputs=await askInputs(activeCase.value?.orchestration.nodes.filter(n=>!n.disabled)||[],mode==="single")
    if(!inputs)return
    const run = await store.runActiveCase(mode, {inputs,
      firstRowTrial: opts.firstRowTrial !== false,
      rowId: opts.rowId || undefined,
      scope,
    })
    await nextTick()
    dataPanelRef.value?.showLog?.()
    if (run.status === 'failed') {
      const row = (run.results || [])[Math.min(Math.max(store.activeRunRowIndex, 0), Math.max((run.results || []).length - 1, 0))]
      const failed = (row?.node_results || []).find((n: any) => n.status === 'failed')
      if (failed) {
        store.selectedNodeIds = [failed.node_id]
        store.selectedEdgeId = null
        store.setInspectorOpen(true)
        store.requestInspectorTab('result')
      }
      ElMessage.error(`运行失败：${run.summary?.failed_rows ?? run.failed_rows}/${run.summary?.total_rows ?? run.total_rows} 行失败；已定位到失败节点，请在运行日志与右侧证据中查看`)
    } else {
      if(run.run_meta?.mock_scenes?.length){
        ElMessage.info('Mock 模拟通过，未计入真实联调结果')
        return
      }
      const lit = run.summary?.reverse_lit_interfaces || []
      const passMsg = run.summary?.stop_trial_failed
        ? '首行试跑失败，未执行其余行'
        : `运行通过：${run.passed_rows}/${run.total_rows} 行；${mode === 'single' ? '自动化通过（单数据通过）' : '自动化通过（数据驱动通过 ' + run.passed_rows + ' 行）'}`
      ElMessage.success(lit.length ? `${passMsg}；已反向点亮 ${lit.length} 个接口` : passMsg)
    }
  } catch {
    // axios interceptor already showed detail; open log area to make failure visible
    await nextTick()
    dataPanelRef.value?.showLog?.()
  }
}

function handlePanelRun(payload: { mode: 'single' | 'batch'; firstRowTrial?: boolean; rowId?: string | null }) {
  void triggerRun(payload.mode, { firstRowTrial: payload.firstRowTrial, rowId: payload.rowId })
}

function onSelectLogNode(nodeId: string) {
  store.selectedNodeIds = [nodeId]
  store.selectedEdgeId = null
  store.setInspectorOpen(true)
  store.requestInspectorTab('result')
}

async function handleMark(command: string) {
  if (!canEdit.value) {
    ElMessage.warning('只读角色不能标记用例结果')
    return
  }
  if (!activeCase.value) return
  const c = activeCase.value
  let note = ''
  try {
    if (command === 'blocked') {
      const res = await ElMessageBox.prompt(`请填写阻塞原因（必填），例如「测试环境发版中」或「依赖上游服务不可用」。`, '人工标记阻塞', {
        confirmButtonText: '确认阻塞', cancelButtonText: '取消', inputPlaceholder: '阻塞原因', inputValidator: (v: string) => (v && v.trim() ? true : '阻塞原因不能为空'), inputType: 'textarea',
      })
      note = (res as any).value || ''
    } else if (command === 'passed') {
      await ElMessageBox.confirm('确认将当前用例人工标记为通过？通过记录会归属到当前账号并计入测试日报。', '人工标记通过', { type: 'success', confirmButtonText: '确认通过', cancelButtonText: '取消' })
      note = '人工确认通过'
    } else if (command === 'failed') {
      const res = await ElMessageBox.prompt('可选：填写标记失败的原因或说明。', '人工标记失败', { confirmButtonText: '确认失败', cancelButtonText: '取消', inputPlaceholder: '失败说明（可选）' })
      note = (res as any).value || '人工标记失败'
    } else {
      return
    }
  } catch {
    return
  }
  try {
    await store.markCase(c.id, command as 'passed' | 'failed' | 'blocked', note)
    ElMessage.success(`已人工标记为${command === 'passed' ? '通过' : command === 'failed' ? '失败' : '阻塞'}`)
  } catch {
    // interceptor
  }
}

async function handleMore(command: string) {
  if (command === 'save') {
    if (!canEdit.value) return
    try {
      await store.saveNow()
      ElMessage.success('已保存')
    } catch {
      // interceptor
    }
  } else if (command === 'reload') {
    try {
      await ElMessageBox.confirm('重新加载工作区将丢弃尚未保存的本地修改，并从服务端读取最新数据。确定继续吗？', '重新加载', { type: 'warning', confirmButtonText: '重新加载', cancelButtonText: '取消' })
    } catch {
      return
    }
    await store.reload()
    ElMessage.success('已重新加载')
  } else if (command === 'reset-demo') {
    if (!canEdit.value) return
    try {
      await ElMessageBox.confirm('将清空当前项目的 V3 演示用例/接口/运行记录/日报事件，并重新生成演示种子数据（含演示运行记录）。不影响 V2 旧数据。确定重置吗？', '重置 V3 演示数据', { type: 'warning', confirmButtonText: '重置演示数据', cancelButtonText: '取消' })
    } catch {
      return
    }
    try {
      await store.resetDemo()
      store.setInspectorOpen(false)
      ElMessage.success('V3 演示数据已重置')
    } catch {
      // interceptor
    }
  }
}

function resetView() {
  const wrap = canvasWrapRef.value
  if (wrap) {
    wrap.scrollTo({ left: 0, top: 0, behavior: 'smooth' })
  }
}

function onCanvasWheel(e: WheelEvent) {
  const wrap = canvasWrapRef.value
  if (!wrap) return
  if (e.shiftKey || Math.abs(e.deltaX) > Math.abs(e.deltaY)) {
    wrap.scrollLeft += e.deltaX || e.deltaY
    e.preventDefault()
  }
}
</script>

<style scoped>
.v3-wb-root {
  height: calc(100vh - 62px);
  display: flex;
  flex-direction: column;
  background: var(--qa-bg);
  overflow: hidden;
  position: relative;
}
.wb-top {
  height: 48px;
  flex-shrink: 0;
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 0 10px 0 12px;
  background: var(--qa-surface);
  border-bottom: 1px solid var(--qa-border);
}
.wb-tabs-wrap {
  flex: 1;
  min-width: 0;
  display: flex;
  align-items: center;
  gap: 4px;
  overflow-x: auto;
  overflow-y: hidden;
  height: 100%;
  padding-top: 5px;
}
.wb-tab {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  height: 36px;
  max-width: 226px;
  flex-shrink: 0;
  padding: 0 8px 0 10px;
  border: 1px solid transparent;
  border-bottom: 0;
  border-radius: 9px 9px 0 0;
  background: transparent;
  color: var(--qa-muted);
  font-size: 12px;
  cursor: pointer;
  transition: background 0.14s, border-color 0.14s, color 0.14s;
}
.wb-tab:hover { background: var(--qa-surface-subtle); color: var(--qa-text); }
.wb-tab.active {
  background: var(--qa-bg);
  border-color: var(--qa-border);
  color: var(--qa-text);
  font-weight: 650;
}
html.dark .wb-tab.active { background: #0f172a; }
.wb-tab-dot { width: 7px; height: 7px; border-radius: 50%; background: #94a3b8; flex-shrink: 0; }
.wb-tab-dot.is-auto-passed, .wb-tab-dot.is-manual-passed { background: #16a34a; }
.wb-tab-dot.is-failed { background: #dc2626; }
.wb-tab-dot.is-blocked { background: #d97706; }
.wb-tab-dot.is-orchestrating { background: #6366f1; }
.wb-tab-dot.is-needs-retest { background: #f97316; }
.wb-tab-title { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.wb-tab-close { width: 17px; height: 17px; border-radius: 4px; display: inline-flex; align-items: center; justify-content: center; font-size: 13px; color: var(--qa-muted); flex-shrink: 0; }
.wb-tab-close:hover { background: #fee2e2; color: #dc2626; }
.wb-tab-add { width: 27px; height: 27px; border: 1px dashed var(--qa-border); border-radius: 7px; background: transparent; color: var(--qa-muted); display: inline-flex; align-items: center; justify-content: center; cursor: pointer; flex-shrink: 0; margin-left: 2px; }
.wb-tab-add:hover { border-color: #818cf8; color: #4f46e5; background: var(--qa-surface); }
.wb-actions { display: flex; align-items: center; gap: 6px; flex-shrink: 0; }
.wb-save-chip { display: inline-flex; align-items: center; gap: 4px; font-size: 10.5px; color: var(--qa-muted); white-space: nowrap; padding: 2px 5px; border-radius: 5px; }
.wb-save-chip .save-dot { width: 6px; height: 6px; border-radius: 50%; background: #22c55e; }
.wb-save-chip.dirty { color: #b45309; }
.wb-save-chip.dirty .save-dot { background: #f59e0b; }
.wb-save-chip.error { color: #dc2626; }
.wb-save-chip.error .save-dot { background: #dc2626; }
html.dark .wb-save-chip.dirty { color: #fcd34d; }
.readonly-banner { display: flex; align-items: center; gap: 6px; padding: 5px 12px; background: #fffbeb; border-bottom: 1px solid #fde68a; color: #92400e; font-size: 11.5px; flex-shrink: 0; }
html.dark .readonly-banner { background: rgba(180, 83, 9, 0.16); border-color: rgba(251, 191, 36, 0.3); color: #fcd34d; }
.asset-toggle{background:var(--qa-surface);color:var(--el-color-primary);border:0;border-right:1px solid var(--qa-border);writing-mode:vertical-rl;padding:3px;cursor:pointer;letter-spacing:3px}
.wb-body { flex: 1; min-height: 0; display: flex; position: relative; }
.wb-left { width: 286px; flex-shrink: 0; display: flex; flex-direction: column; min-height: 0; background: var(--qa-surface); border-right: 1px solid var(--qa-border); }
.cur-case { padding: 10px 12px 9px; border-bottom: 1px solid var(--qa-border); flex-shrink: 0; background: linear-gradient(180deg, #f7f8ff 0%, var(--qa-surface) 100%); }
html.dark .cur-case { background: linear-gradient(180deg, #141c30 0%, var(--qa-surface) 100%); }
.cur-case.cur-empty { text-align: left; display: flex; flex-direction: column; gap: 6px; align-items: flex-start; }
.cur-case-top { display: flex; align-items: center; gap: 6px; margin-bottom: 5px; flex-wrap: wrap; }
.cur-kicker { font-size: 10px; font-weight: 700; letter-spacing: 0.06em; color: var(--qa-muted); text-transform: uppercase; }
.cur-sublabel { font-size: 10.5px; color: #0f766e; font-weight: 600; }
html.dark .cur-sublabel { color: #5eead4; }
.cur-title { font-size: 13.5px; font-weight: 700; color: var(--qa-text); line-height: 1.4; overflow: hidden; text-overflow: ellipsis; display: -webkit-box; -webkit-line-clamp: 2; -webkit-box-orient: vertical; }
.cur-meta { display: flex; flex-wrap: wrap; align-items: center; gap: 4px 8px; margin-top: 6px; font-size: 10.5px; color: var(--qa-muted); }
.cur-tags { display: flex; flex-wrap: wrap; gap: 4px; margin-top: 6px; }
.cur-warn { display: flex; align-items: flex-start; gap: 4px; font-size: 10.5px; line-height: 1.45; color: #b45309; background: #fffbeb; border: 1px solid #fde68a; border-radius: 6px; padding: 4px 6px; margin-top: 6px; }
html.dark .cur-warn { color: #fcd34d; background: rgba(180, 83, 9, 0.16); border-color: rgba(251, 191, 36, 0.3); }
.cur-empty-text { font-size: 12px; color: var(--qa-muted); }
.ui-item{border:1px solid var(--el-border-color);padding:12px;margin:5px 0;border-radius:10px;text-align:left;background:var(--el-bg-color);color:inherit;cursor:grab}.ui-item b{color:#8656ea}.ui-item small{color:var(--qa-muted)}
.lib-tabs { display: flex; align-items: center; gap: 2px; padding: 6px 8px 0; border-bottom: 1px solid var(--qa-border); flex-shrink: 0; }
.lib-tabs button { white-space:nowrap;padding:0 2px;flex:1 1 auto; display: inline-flex; align-items: center; justify-content: center; gap: 5px; height: 31px; border: 0; border-bottom: 2px solid transparent; background: transparent; color: var(--qa-muted); font-size: 12px; font-weight: 600; cursor: pointer; }
.lib-tabs button:hover { color: var(--qa-text); }
.lib-tabs button.active { color: #4338ca; border-bottom-color: #4f46e5; }
html.dark .lib-tabs button.active { color: #c7d2fe; border-bottom-color: #818cf8; }
.lib-tab-count { font-size: 10px; background: var(--qa-surface-subtle); border: 1px solid var(--qa-border); border-radius: 4px; padding: 0 4px; font-weight: 500; }
.lib-pane { flex: 1; min-height: 0; display: flex; flex-direction: column; }
.lib-search { padding: 8px 10px 5px; flex-shrink: 0; }
.mod-tree-box { flex-shrink: 0; max-height: 156px; overflow-y: auto; padding: 0 8px 5px; }
.mod-all-btn { width: 100%; display: flex; align-items: center; justify-content: space-between; border: 0; background: transparent; padding: 5px 7px; border-radius: 6px; font-size: 12px; color: var(--qa-text); cursor: pointer; }
.mod-all-btn:hover { background: var(--qa-surface-subtle); }
.mod-all-btn.active { background: #eef2ff; color: #4338ca; font-weight: 650; }
html.dark .mod-all-btn.active { background: rgba(79, 70, 229, 0.24); color: #c7d2fe; }
.mod-count { font-size: 10px; color: var(--qa-muted); }
.mod-tree-box :deep(.el-tree) { background: transparent; color: var(--qa-text); font-size: 12px; --el-tree-node-hover-bg-color: var(--qa-surface-subtle); }
.mod-tree-box :deep(.el-tree-node__content) { height: 27px; border-radius: 5px; }
.mod-tree-box :deep(.el-tree-node.is-current > .el-tree-node__content) { background: #eef2ff; color: #4338ca; font-weight: 600; }
html.dark .mod-tree-box :deep(.el-tree-node.is-current > .el-tree-node__content) { background: rgba(79, 70, 229, 0.24); color: #c7d2fe; }
.tree-node { display: inline-flex; align-items: center; gap: 5px; min-width: 0; }
.tree-dot { width: 5px; height: 5px; border-radius: 50%; background: #a5b4fc; flex-shrink: 0; }
.tree-count { font-size: 9.5px; color: var(--qa-muted); margin-left: 2px; }
.lib-toolbar { display: flex; align-items: center; gap: 6px; padding: 4px 10px 5px; flex-shrink: 0; }
.lib-toolbar-label { font-size: 10.5px; color: var(--qa-muted); overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.flex1 { flex: 1; }
.iface-list, .case-mini-list { flex: 1; min-height: 0; overflow-y: auto; padding: 2px 8px 8px; }
.iface-card { border: 1px solid var(--qa-border); border-radius: 9px; background: var(--qa-surface); padding: 8px 9px 7px; margin-bottom: 6px; cursor: grab; transition: border-color 0.14s, box-shadow 0.14s, transform 0.14s; }
.iface-card:hover { border-color: #a5b4fc; box-shadow: 0 4px 12px rgba(79, 70, 229, 0.1); }
.iface-card.disabled { cursor: not-allowed; }
.iface-card-top { display: flex; align-items: center; gap: 5px; min-width: 0; }
.iface-op { font-family: 'JetBrains Mono', Consolas, monospace; font-size: 12px; font-weight: 700; color: var(--qa-text); flex: 1; min-width: 0; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.debug-dot { width: 7px; height: 7px; border-radius: 50%; background: #cbd5e1; flex-shrink: 0; }
.debug-dot.debugged { background: #22c55e; }
.debug-dot.needs_debug { background: #f59e0b; }
.iface-summary { font-size: 11.5px; color: var(--qa-muted); line-height: 1.45; margin: 4px 0 5px; overflow: hidden; text-overflow: ellipsis; display: -webkit-box; -webkit-line-clamp: 2; -webkit-box-orient: vertical; }
.iface-card-foot { display: flex; align-items: center; gap: 3px; }
.iface-mod { font-size: 10px; color: var(--qa-muted); overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.mini-icon-btn { width: 22px; height: 22px; border: 0; border-radius: 5px; background: transparent; color: var(--qa-muted); display: inline-flex; align-items: center; justify-content: center; cursor: pointer; font-size: 12px; }
.mini-icon-btn:hover { background: var(--qa-surface-subtle); color: var(--qa-text); }
.mini-icon-btn.add:hover { background: #eef2ff; color: #4f46e5; }
.mini-icon-btn:disabled { opacity: 0.35; cursor: not-allowed; }
.lib-empty { padding: 26px 14px; text-align: center; color: var(--qa-muted); font-size: 12.5px; display: flex; flex-direction: column; align-items: center; gap: 6px; }
.lib-empty-sub { font-size: 11px; line-height: 1.5; }
.lib-hint { display: flex; align-items: flex-start; gap: 5px; font-size: 10.5px; line-height: 1.45; color: var(--qa-muted); padding: 7px 10px; border-top: 1px dashed var(--qa-border); flex-shrink: 0; background: var(--qa-surface-subtle); }
.lib-hint .el-icon { margin-top: 1px; flex-shrink: 0; }
.case-mini { width: 100%; display: flex; align-items: flex-start; gap: 6px; border: 1px solid transparent; background: transparent; border-radius: 8px; padding: 7px 7px; text-align: left; cursor: pointer; margin-bottom: 2px; }
.case-mini:hover { background: var(--qa-surface-subtle); }
.case-mini.active { background: #eef2ff; border-color: #c7d2fe; }
html.dark .case-mini.active { background: rgba(79, 70, 229, 0.22); border-color: rgba(129, 140, 248, 0.35); }
.cm-dot { width: 7px; height: 7px; border-radius: 50%; background: #94a3b8; margin-top: 5px; flex-shrink: 0; }
.cm-dot.is-auto-passed, .cm-dot.is-manual-passed { background: #16a34a; }
.cm-dot.is-failed { background: #dc2626; }
.cm-dot.is-blocked { background: #d97706; }
.cm-dot.is-orchestrating { background: #6366f1; }
.cm-dot.is-needs-retest { background: #f97316; }
.cm-main { flex: 1; min-width: 0; display: flex; flex-direction: column; gap: 2px; }
.cm-title { font-size: 12px; font-weight: 600; color: var(--qa-text); overflow: hidden; text-overflow: ellipsis; display: -webkit-box; -webkit-line-clamp: 2; -webkit-box-orient: vertical; line-height: 1.35; }
.cm-meta { font-size: 10px; color: var(--qa-muted); display: flex; align-items: center; gap: 4px; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.cm-status { font-size: 10px; color: var(--qa-muted); flex-shrink: 0; white-space: nowrap; margin-top: 2px; }
.wb-center { flex: 1; min-width: 0; display: flex; flex-direction: column; position: relative; background: #f8fafc; }
html.dark .wb-center { background: #0b1220; }
.cv-toolbar { height: 46px; flex-shrink: 0; display: flex; align-items: center; gap: 8px; padding: 0 12px; background: var(--qa-surface); border-bottom: 1px solid var(--qa-border); }
.cv-case-line { display: flex; align-items: center; gap: 6px; flex: 1; min-width: 0; overflow: hidden; }
.cv-title { font-size: 12.5px; font-weight: 700; color: var(--qa-text); overflow: hidden; text-overflow: ellipsis; white-space: nowrap; max-width: 240px; }
.cv-warn { display: inline-flex; align-items: center; gap: 3px; font-size: 10.5px; color: #b45309; background: #fffbeb; border: 1px solid #fde68a; border-radius: 5px; padding: 1px 5px; white-space: nowrap; flex-shrink: 0; }
html.dark .cv-warn { color: #fcd34d; background: rgba(180, 83, 9, 0.16); border-color: rgba(251, 191, 36, 0.3); }
.cv-tools { display: flex; align-items: center; gap: 5px; flex-shrink: 0; }
.cv-divider { width: 1px; height: 16px; background: var(--qa-border); margin: 0 3px; }
.cv-hint { font-size: 10px; color: var(--qa-muted); white-space: nowrap; }
.canvas-wrap { flex: 1; min-height: 0; overflow: auto; position: relative; background: #f8fafc; }
html.dark .canvas-wrap { background: #0b1220; }
.canvas-empty { position: absolute; inset: 0; display: flex; flex-direction: column; align-items: center; justify-content: center; gap: 8px; text-align: center; pointer-events: none; padding: 22px; }
.canvas-empty .empty-icon { width: 58px; height: 58px; border-radius: 16px; background: #eef2ff; color: #4f46e5; display: flex; align-items: center; justify-content: center; margin-bottom: 3px; }
html.dark .canvas-empty .empty-icon { background: rgba(79, 70, 229, 0.25); color: #a5b4fc; }
.canvas-empty h3 { margin: 0; font-size: 15px; color: var(--qa-text); }
.canvas-empty p { margin: 0; font-size: 12px; color: var(--qa-muted); max-width: 430px; line-height: 1.6; }
.empty-actions { pointer-events: auto; margin-top: 5px; }
.run-veil { position: absolute; inset: 0; background: rgba(248, 250, 252, 0.6); backdrop-filter: blur(1px); display: flex; align-items: center; justify-content: center; z-index: 20; }
html.dark .run-veil { background: rgba(2, 6, 23, 0.55); }
.run-veil-card { background: var(--qa-surface); border: 1px solid var(--qa-border); border-radius: 14px; padding: 18px 22px; box-shadow: 0 14px 36px rgba(15, 23, 42, 0.14); display: flex; flex-direction: column; align-items: center; gap: 7px; max-width: 440px; text-align: center; }
.spinner { width: 24px; height: 24px; border-radius: 50%; border: 2px solid #e0e7ff; border-top-color: #4f46e5; animation: spin 0.8s linear infinite; }
@keyframes spin { to { transform: rotate(360deg); } }
.run-veil-title { font-size: 13px; font-weight: 650; color: var(--qa-text); }
.run-veil-sub { font-size: 11.5px; color: var(--qa-muted); line-height: 1.5; }
.wb-no-case { flex: 1; display: flex; flex-direction: column; align-items: center; justify-content: center; gap: 8px; text-align: center; padding: 24px; color: var(--qa-muted); }
.wb-no-case h3 { margin: 0; font-size: 16px; color: var(--qa-text); }
.wb-no-case p { margin: 0; font-size: 12.5px; line-height: 1.6; max-width: 480px; }
.wb-no-case-actions { display: flex; gap: 8px; margin-top: 6px; }
.env-warning { position: absolute; left: 12px; bottom: 10px; z-index: 22; display: flex; align-items: center; gap: 5px; background: #fffbeb; border: 1px solid #fde68a; color: #92400e; border-radius: 7px; padding: 5px 8px; font-size: 11px; }
.env-warning a { color: #4f46e5; font-weight: 600; }
html.dark .env-warning { background: rgba(180, 83, 9, 0.2); border-color: rgba(251, 191, 36, 0.35); color: #fcd34d; }
html.dark .env-warning a { color: #c7d2fe; }
.picker-box { display: flex; flex-direction: column; gap: 9px; }
.picker-list { max-height: 360px; overflow-y: auto; display: flex; flex-direction: column; gap: 4px; }
.picker-case { display: flex; align-items: flex-start; gap: 8px; border: 1px solid var(--qa-border); border-radius: 9px; background: var(--qa-surface); padding: 8px 10px; text-align: left; cursor: pointer; }
.picker-case:hover { border-color: #a5b4fc; background: var(--qa-surface-subtle); }
.picker-case.active { border-color: #c7d2fe; background: #f5f7ff; }
html.dark .picker-case.active { background: rgba(79, 70, 229, 0.16); border-color: rgba(129, 140, 248, 0.35); }
.picker-main { flex: 1; min-width: 0; display: flex; flex-direction: column; gap: 3px; }
.picker-title { font-size: 12.5px; font-weight: 650; color: var(--qa-text); }
.picker-meta { font-size: 10.5px; color: var(--qa-muted); display: flex; align-items: center; gap: 4px; flex-wrap: wrap; }
.picker-open-tag { font-size: 10.5px; color: #4f46e5; white-space: nowrap; padding-top: 2px; }
html.dark .picker-open-tag { color: #a5b4fc; }
.picker-foot { display: flex; align-items: center; justify-content: space-between; gap: 8px; font-size: 11.5px; }
.scope-body { font-size: 12.5px; line-height: 1.65; color: var(--qa-text); }
.scope-body p { margin: 0 0 8px; }
.scope-groups { display: flex; flex-direction: column; gap: 6px; margin-bottom: 10px; }
.scope-group { display: flex; align-items: center; gap: 7px; border: 1px solid var(--qa-border); border-radius: 8px; padding: 7px 9px; background: var(--qa-surface-subtle); }
.scope-group.main { border-color: #a5b4fc; background: #f5f7ff; }
html.dark .scope-group.main { background: rgba(79, 70, 229, 0.16); border-color: rgba(129, 140, 248, 0.38); }
.scope-tag { font-size: 10px; font-weight: 700; color: var(--qa-muted); border: 1px solid var(--qa-border); background: var(--qa-surface); border-radius: 4px; padding: 1px 5px; white-space: nowrap; }
.scope-group.main .scope-tag { color: #4338ca; border-color: #c7d2fe; background: #eef2ff; }
html.dark .scope-group.main .scope-tag { color: #c7d2fe; background: rgba(79, 70, 229, 0.25); border-color: rgba(129, 140, 248, 0.35); }
.scope-nodes { font-family: 'JetBrains Mono', Consolas, monospace; font-size: 11px; color: var(--qa-text); word-break: break-word; }
.scope-hint { font-size: 11.5px; color: var(--qa-muted); }
@media (max-width: 1420px) {
  .cv-hint { display: none; }
  .cv-title { max-width: 180px; }
  .cv-tools .el-button { padding-left: 7px; padding-right: 7px; }
  .wb-actions .el-button { padding-left: 8px; padding-right: 8px; }
  .wb-left { width: 268px; }
}
@media (max-width: 1180px) {
  .dp-size-hint { display: none; }
  .wb-save-chip { display: none; }
}
:global(.partial-message .el-message-box__message){white-space:pre-wrap;max-height:55vh;overflow:auto;overflow-wrap:anywhere}@media(max-width:1450px){.wb-top{height:auto;min-height:48px;flex-wrap:wrap;padding-block:5px}.wb-tabs-wrap{flex:1 1 180px;height:36px}.wb-actions{flex-wrap:wrap;flex-shrink:1}}
.wb-center:focus{outline:none}.batchbar{display:flex;flex-wrap:wrap;align-items:center;padding:6px 12px;font-size:12px;gap:6px;background:var(--el-color-primary-light-9);color:var(--el-color-primary)}
.cv-toolbar{height:auto;min-height:44px;flex-wrap:wrap;padding:6px 10px}.cv-tools{flex-wrap:wrap;flex-shrink:1}.cv-tools .el-button,.batchbar .el-button{margin:0}.cv-case-line{flex:1 1 125px}
@media(max-width:1450px){.cv-hint{display:none}}
@media(max-width:1200px){.wb-body:has(.side) .wb-left{display:none}}
</style>
