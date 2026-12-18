<template>
  <div class="v3-toolbox-page">
    <PartEditor v-if="store.workspace" :key="store.projectId||0"/>
    <section class="tb-hero">
      <div class="tb-hero-main">
        <div class="tb-eyebrow">V3.4 · PUBLIC COMPONENTS &amp; ADAPTERS</div>
        <h2 class="tb-title">公共组件</h2>
        <p class="tb-subtitle">可复用的测试能力组件与适配器</p>
        <p class="tb-lead">给测试同学可复用的测试能力组件与适配器：已可用组件 + 预留适配器，统一入口、契约与扩展点；日志、数据库只读、失败证据与 AI-MCP 在此沉淀，JMeter / 调度 / 通知 / CI / 截图先以契约预留。</p>
        <div class="tb-badges">
          <span class="tb-badge"><el-icon><Collection /></el-icon>可复用</span>
          <span class="tb-badge"><el-icon><Finished /></el-icon>契约化</span>
          <span class="tb-badge"><el-icon><Connection /></el-icon>可扩展</span>
        </div>
      </div>
      <div class="tb-hero-side">
        <div class="tb-hero-stats">
          <div class="tb-hero-stat"><b>{{ readyCount }}</b><span>已可用组件</span></div>
          <div class="tb-hero-stat"><b>{{ reservedCount }}</b><span>预留适配器</span></div>
          <div class="tb-hero-stat"><b>{{ totalCount }}</b><span>注册表条目</span></div>
        </div>
        <div class="tb-hero-actions">
          <span v-if="projectName" class="tb-project-chip" :title="'当前项目：' + projectName"><el-icon><Folder /></el-icon>{{ projectName }}</span>
          <el-button :icon="Refresh" :loading="refreshing" :disabled="!pid" @click="refreshAll">刷新</el-button>
        </div>
      </div>
    </section>

    <!-- 无项目 -->
    <div v-if="!pid" class="tb-state">
      <div class="tb-state-icon"><el-icon :size="28"><Folder /></el-icon></div>
      <h3 class="tb-state-title">请先选择项目</h3>
      <p class="tb-state-desc">公共组件与适配器按项目隔离。请在页面顶部的项目选择器中选择一个项目，再查看已可用组件、数据库只读组件与预留适配器契约。</p>
    </div>

    <!-- 首次加载 -->
    <div v-else-if="initialLoading" class="tb-loading">
      <div class="tb-skeleton"><el-skeleton :rows="5" animated /></div>
      <div class="tb-skeleton"><el-skeleton :rows="7" animated /></div>
    </div>

    <template v-else>
      <div v-if="registryError" class="tb-notice warn">
        <el-icon><Warning /></el-icon>
        <div class="tb-notice-body">
          <b>适配器注册表接口暂不可用，已切换到内置兜底契约。</b>
          <span>{{ registryError }}。当前仍可查看完整组件 / 适配器说明并使用数据库只读组件；注册表恢复后点击右上角「刷新」加载服务端最新定义。</span>
        </div>
      </div>
      <div v-if="workspaceError" class="tb-notice error">
        <el-icon><Warning /></el-icon>
        <div class="tb-notice-body">
          <b>V3 工作区加载失败：</b>
          <span>{{ workspaceError }}。当前用例信息、提取映射与写回暂不可用；只读查询仍可独立使用。</span>
        </div>
        <el-button size="small" :icon="Refresh" :loading="workspaceLoading" @click="loadWorkspace">重试</el-button>
      </div>

      <!-- 已可用组件 -->
      <section id="components" class="tb-section">
        <div class="tb-section-head">
          <div>
            <div class="tb-section-kicker">AVAILABLE · 已可用组件</div>
            <h3 class="tb-section-title">已可用组件 <span class="tb-count-pill">{{ components.length }}</span></h3>
            <p class="tb-section-desc">来自注册表 <code>GET /projects/{pid}/v3/adapters</code> 的 <code>components</code>：卡片展示名称、状态、摘要、入口、契约与复用位置，可直接跳转到对应页面或本页实操区。</p>
          </div>
          <span class="tb-section-hint">ready / beta · 本轮已可用</span>
        </div>
        <div v-if="components.length" class="tb-component-grid">
          <article v-for="c in components" :key="c.key" class="tb-component-card">
            <div class="tb-card-top">
              <div class="tb-card-icon" :class="'tone-' + (c.kind || 'default')">
                <el-icon :size="18"><component :is="componentIcon(c.key)" /></el-icon>
              </div>
              <div class="tb-card-heading">
                <div class="tb-card-title-row">
                  <h4 class="tb-card-title">{{ c.name || c.key }}</h4>
                  <span class="tb-status" :class="'is-' + (c.status || 'ready')">{{ statusLabel(c.status) }}</span>
                </div>
                <div class="tb-card-key">
                  <code>{{ c.key }}</code><span v-if="c.kind"> · {{ c.kind }}</span>
                </div>
              </div>
            </div>
            <p class="tb-card-summary">{{ c.summary || '暂无摘要' }}</p>
            <dl class="tb-meta-list">
              <div class="tb-meta-row">
                <dt>入口</dt>
                <dd>{{ c.entry || '—' }}</dd>
              </div>
              <div v-if="c.contract" class="tb-meta-row">
                <dt>契约</dt>
                <dd>
                  <ul class="tb-contract-list">
                    <li v-for="(val, key) in c.contract" :key="key">
                      <span class="tb-contract-key">{{ key }}</span>
                      <span class="tb-contract-val">{{ contractValueText(val) }}</span>
                    </li>
                  </ul>
                </dd>
              </div>
              <div v-if="asArray(c.reuse).length" class="tb-meta-row">
                <dt>复用</dt>
                <dd class="tb-reuse-chips">
                  <span v-for="r in asArray(c.reuse)" :key="r" class="tb-tag">{{ r }}</span>
                </dd>
              </div>
            </dl>
            <div class="tb-card-foot">
              <button v-for="a in componentActions(c)" :key="a.label" type="button" class="tb-action-link" :class="{ primary: a.primary }" @click="runComponentAction(a)">
                {{ a.label }}<el-icon><ArrowRight /></el-icon>
              </button>
            </div>
          </article>
        </div>
        <div v-else class="tb-inline-empty">注册表暂未返回组件条目，请点击右上角「刷新」重试。</div>
      </section>

      <!-- 日志采集组件 -->
      <section id="mock" class="tb-section">
        <h2>Mock 场景</h2><p>在编排页选中接口，通过「组件」绑定场景。仅模拟选中节点，其他接口仍真实执行。</p>
        <MockScenes/>
      </section>
      <section id="log-capture" class="tb-section">
        <div class="tb-section-head">
          <div>
            <div class="tb-section-kicker">OBSERVABILITY · 日志采集</div>
            <h3 class="tb-section-title">日志采集组件 <span class="tb-mini-status is-ready">READY</span></h3>
            <p class="tb-section-desc">开始 / 关闭执行日志提取；开关持久化到浏览器（localStorage <code>v3_log_capture</code>），并在后续 V3 运行中携带 <code>capture_logs</code>。工作台执行日志 Tab 内嵌同一个组件。</p>
          </div>
          <button type="button" class="tb-section-anchor" @click="scrollToAnchor('#components')">查看组件契约 ↑</button>
        </div>
        <div class="tb-log-card">
          <div class="tb-log-main">
            <div class="tb-log-state-label">当前状态</div>
            <div class="tb-log-state-row">
              <span class="tb-log-state-dot" :class="{ on: store.logCaptureEnabled }"></span>
              <span class="tb-log-state-text">{{ store.logCaptureEnabled ? '日志采集已开启' : '日志采集已关闭' }}</span>
              <span class="tb-log-state-note">{{ store.logCaptureEnabled ? '后续运行将采集执行日志' : '后续运行不采集执行日志' }}</span>
            </div>
            <div class="tb-log-switch-wrap">
              <V3LogCaptureSwitch :model-value="store.logCaptureEnabled" @update:model-value="store.setLogCapture" />
            </div>
            <div class="tb-log-hint">
              <el-icon><InfoFilled /></el-icon>
              <span>影响范围：之后发起的 V3 运行。开启后请求携带 <code>capture_logs=true</code>，记录 <code>execution_logs</code>、<code>run_meta</code> 与 <code>failure_analysis</code>；关闭后 <code>execution_logs</code> 为空、<code>run_meta.capture_logs=false</code>，失败分类 / 证据仍以本次引擎输出为准。正在运行的批次不受切换影响。</span>
            </div>
          </div>
          <div class="tb-log-side">
            <div class="tb-log-entry">
              <div class="tb-log-entry-icon"><el-icon><Document /></el-icon></div>
              <div>
                <div class="tb-log-entry-title">运行日志 <span>结果导向</span></div>
                <p>按数据行查看节点通过 / 失败、耗时与请求 / 响应证据。</p>
              </div>
            </div>
            <div class="tb-log-entry">
              <div class="tb-log-entry-icon accent"><el-icon><Monitor /></el-icon></div>
              <div>
                <div class="tb-log-entry-title">执行日志 <span>过程导向</span></div>
                <p>run / row / node / attempt 阶段日志，含 traceId、操作人、环境、HTTP / 断言 / 提取 / 重试摘要；失败时可据此研判并转缺陷。</p>
              </div>
            </div>
            <div class="tb-log-actions">
              <el-button type="primary" :icon="VideoPlay" @click="goWorkbench()">去工作台运行并查看执行日志</el-button>
              <el-button :icon="ArrowRight" @click="scrollToAnchor('#evidence')">失败证据与缺陷组件</el-button>
            </div>
            <p class="tb-log-current">
              <template v-if="activeCase">当前用例：<code>{{ activeCase.id }}</code> · {{ activeCase.title }}。运行后在底部面板切换到「执行日志」Tab（与「运行日志」并列）。</template>
              <template v-else>当前还没有打开用例；去工作台后打开或选择用例并点击运行，再查看底部面板的「执行日志」。</template>
            </p>
          </div>
        </div>
      </section>

      <!-- 数据库只读组件 -->
      <section id="db-workbench" class="tb-section">
        <div class="tb-section-head">
          <div>
            <div class="tb-section-kicker">DATA · 数据库只读</div>
            <h3 class="tb-section-title">数据库只读组件 <span class="tb-mini-status is-ready">READY</span></h3>
            <p class="tb-section-desc">支持「查询 / 提取 / 使用」三种模式：只读 SQL 查询 → 列映射为当前用例数据 → 生成 SQL 断言模板 / 数据行 JSON / 写回静态数据或设为动态提取。复用工作台同一只读守卫与 dataset action。</p>
          </div>
          <button type="button" class="tb-section-anchor" @click="scrollToAnchor('#db-workbench')">本页实操 ↓</button>
        </div>
        <V3DbWorkbench :project-id="pid" :can-write="appStore.canWriteAsset" @go-workbench="goWorkbench" />
      </section>

      <!-- 失败证据与缺陷 -->
      <section id="evidence" class="tb-section">
        <div class="tb-section-head">
          <div>
            <div class="tb-section-kicker">EVIDENCE &amp; DEFECT · 失败闭环</div>
            <h3 class="tb-section-title">失败证据与缺陷组件 <span class="tb-mini-status is-ready">READY</span></h3>
            <p class="tb-section-desc">运行失败后，在工作台「执行日志」查看确定性失败分类与现场证据，人工确认后一键转 V2 缺陷中心；本页不重复实现弹窗，只提供入口与契约说明。</p>
          </div>
          <button type="button" class="tb-section-anchor" @click="scrollToAnchor('#components')">查看 evidence_defect 契约 ↑</button>
        </div>
        <div class="tb-evidence-card">
          <div class="tb-evidence-steps">
            <div class="tb-evidence-step">
              <span class="tb-step-no">1</span>
              <div><b>运行失败</b><span>断言 / HTTP / 提取 / SQL 落库等节点失败</span></div>
            </div>
            <el-icon class="tb-step-arrow"><ArrowRight /></el-icon>
            <div class="tb-evidence-step">
              <span class="tb-step-no">2</span>
              <div><b>执行日志与研判</b><span>failure_analysis 分类 + 日志摘要 + 请求 / 响应 / 断言 / SQL 证据 + SVG 现场快照</span></div>
            </div>
            <el-icon class="tb-step-arrow"><ArrowRight /></el-icon>
            <div class="tb-evidence-step">
              <span class="tb-step-no">3</span>
              <div><b>人工确认</b><span>缺陷弹窗可调整分类 / 严重级并预览证据快照</span></div>
            </div>
            <el-icon class="tb-step-arrow"><ArrowRight /></el-icon>
            <div class="tb-evidence-step">
              <span class="tb-step-no">4</span>
              <div><b>写入缺陷中心</b><span>人工提交后写入 V2 缺陷并携带证据，不自动建单</span></div>
            </div>
          </div>
          <div class="tb-evidence-grid">
            <div class="tb-evidence-info">
              <h4>组件能力</h4>
              <ul>
                <li><b>失败分类</b>：疑似功能缺陷 / 疑似数据错误 / 配置参数错误 / 环境服务异常 / 待人工研判；规则可解释，不替代人工判断。</li>
                <li><b>现场证据</b>：execution_logs、run_meta（traceId / 操作人 / 环境）、request / response、assertions、sql_evidence、SVG 证据快照。</li>
                <li><b>缺陷闭环</b>：人工确认分类与严重级 → 写入 V2 缺陷与研判中心 → 跳转缺陷详情查看；不自动建单。</li>
                <li><b>复用位置</b>：工作台执行日志 Tab、缺陷与研判、未来定时巡检 / CI 失败回流。</li>
              </ul>
            </div>
            <div class="tb-evidence-actions">
              <div class="tb-evidence-action">
                <div><b>去工作台执行日志</b><span>运行用例后，在底部面板切换到「执行日志」，查看失败研判并「转缺陷」。</span></div>
                <el-button type="primary" :icon="Monitor" @click="goWorkbench()">去工作台</el-button>
              </div>
              <div class="tb-evidence-action">
                <div><b>去缺陷中心</b><span>查看已上报缺陷、证据快照与 V2 缺陷模块（V3.1 继续复用）。</span></div>
                <el-button :icon="Warning" @click="router.push('/defects')">去缺陷中心</el-button>
              </div>
              <p class="tb-evidence-note"><el-icon><InfoFilled /></el-icon>「转缺陷」弹窗与失败分类规则由工作台执行日志 Tab 提供；完整契约见上方 <code>evidence_defect</code> 组件卡。</p>
            </div>
          </div>
        </div>
      </section>

      <!-- 待接入适配器 / 开发者预留 -->
      <section id="adapters" class="tb-section">
        <div class="tb-section-head">
          <div>
            <div class="tb-section-kicker">RESERVED · 扩展点与契约</div>
            <h3 class="tb-section-title">待接入适配器 / 开发者预留 <span class="tb-count-pill reserved">{{ adapters.length }}</span></h3>
            <p class="tb-section-desc"><code>status=reserved</code> 仅表示契约与提醒已预留，<b>不代表已执行真实能力</b>。接入前请按契约补齐独立 runner、鉴权 / 白名单、SSRF 与限流校验，并同步注册表与文档。</p>
          </div>
          <span class="tb-section-hint">当前均未执行真实能力</span>
        </div>
        <div v-if="notes.length" class="tb-notes">
          <el-icon><InfoFilled /></el-icon>
          <ul>
            <li v-for="(n, i) in notes" :key="i">{{ n }}</li>
          </ul>
        </div>
        <div v-if="!adapters.length" class="tb-inline-empty">注册表暂未返回适配器条目，请点击右上角「刷新」重试，或查看下方开发者接入说明。</div>
        <div v-else class="tb-adapter-list">
          <article v-for="a in adapters" :key="a.key" class="tb-adapter-card" :class="{ featured: a.key === 'jmeter' }">
            <div class="tb-adapter-head">
              <div class="tb-adapter-title-wrap">
                <div class="tb-card-icon adapter" :class="'tone-' + (a.kind || 'default')">
                  <el-icon :size="18"><component :is="adapterIcon(a.key)" /></el-icon>
                </div>
                <div class="tb-adapter-heading">
                  <div class="tb-card-title-row">
                    <h4 class="tb-card-title">{{ a.name || a.key }}</h4>
                    <span class="tb-status is-reserved">{{ statusLabel(a.status) }}</span>
                    <span v-if="a.phase" class="tb-phase-pill">{{ a.phase }} 阶段</span>
                    <span v-if="a.key === 'jmeter'" class="tb-featured-pill">重点预留</span>
                  </div>
                  <div class="tb-card-key">
                    <code>{{ a.key }}</code><span v-if="a.kind"> · {{ a.kind }}</span><span v-if="a.contract && a.contract.engine"> · engine <code>{{ a.contract.engine }}</code></span><span> · target <code>{{ a.target || '—' }}</code></span>
                  </div>
                </div>
              </div>
              <div class="tb-adapter-head-actions">
                <el-button v-if="targetPath(a)" size="small" :icon="ArrowRight" @click="openAdapterTarget(a)">前往 {{ targetPath(a) }}</el-button>
                <el-button size="small" :icon="CopyDocument" @click="copyContract(a)">复制契约 JSON</el-button>
              </div>
            </div>
            <div v-if="a.key === 'jmeter'" class="tb-jmeter-callout">
              <el-icon><InfoFilled /></el-icon>
              <div>
                <b>当前不执行真实 JMeter；接入契约与扩展点已预留。</b>
                <span>性能压测中心仍使用内置异步压测引擎（任务、报告、Locust 导出保持可用且行为不变）；JMeter 不提供可点击的假运行入口，待独立 runner 与安全校验接入后再开放。</span>
              </div>
            </div>
            <p class="tb-adapter-summary">{{ a.summary || '暂无摘要' }}</p>
            <div v-if="asArray(a.reuse).length" class="tb-adapter-reuse">
              <span class="tb-reuse-label">复用</span>
              <span v-for="r in asArray(a.reuse)" :key="r" class="tb-tag">{{ r }}</span>
            </div>
            <div v-if="contractSections(a).length" class="tb-contract-grid" :class="{ single: contractSections(a).length === 1 }">
              <div v-for="sec in contractSections(a)" :key="sec.title" class="tb-contract-section" :class="{ danger: sec.tone === 'danger' }">
                <div class="tb-contract-title"><el-icon v-if="sec.tone === 'danger'"><Warning /></el-icon>{{ sec.title }}</div>
                <ul class="tb-contract-items">
                  <li v-for="(item, i) in sec.items" :key="i">
                    <span v-if="item.key" class="tb-contract-key">{{ item.key }}</span>
                    <span class="tb-contract-val">{{ item.value }}</span>
                  </li>
                </ul>
              </div>
            </div>
            <details class="tb-contract-details">
              <summary>查看完整契约 JSON <span>{{ a.key }}.contract</span></summary>
              <el-button link size="small" @click="wrapJson=!wrapJson">{{wrapJson?'原格式':'自动换行'}}</el-button>
              <pre class="tb-json" :class="{wrapped:wrapJson}">{{ prettyJson(a.contract) }}</pre>
            </details>
          </article>
        </div>
        <div class="tb-dev-note">
          <div class="tb-dev-title"><el-icon><Setting /></el-icon>开发者接入说明</div>
          <ol class="tb-dev-steps">
            <li>在 <code>backend/app/services/v3_adapters.py</code> 注册条目：<code>key / status / phase / summary / target / contract</code>；<code>status=reserved</code> 时不得在 UI 暴露真实运行入口。</li>
            <li>按 <code>contract</code> 实现服务：JMeter runner、APScheduler 定时任务、Webhook 发送器、CI 回调、截图 / 录屏适配器；复用 V3Run / 证据 / 日报。</li>
            <li>接入前完成安全评审：白名单、SSRF / 路径校验、凭据与脱敏、执行隔离、体积与保留期；通过后再把 <code>status</code> 升级为 <code>ready</code>。</li>
            <li>同步更新 <code>docs/v3</code> 与本页契约，并在 <code>notes</code> 标注能力边界，避免“预留 = 已可用”的误解。</li>
          </ol>
        </div>
      </section>

      <footer class="tb-foot">
        <span>V3.1 公共组件 · 契约与边界见 <code>docs/v3/v3.1/01-iteration-plan-analysis.md</code> 第 3.6.4 节</span>
        <span class="tb-foot-dot">·</span>
        <span>status=reserved 仅表示契约预留，不代表真实能力已接入</span>
      </footer>
    </template>
  </div>
</template>

<script setup lang="ts">
const wrapJson=ref(true)
import PartEditor from '@/components/v3/PartEditor.vue'
import { computed, nextTick, onMounted, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import {
  ArrowRight,
  Bell,
  Camera,
  Coin,
  Collection,
  Connection,
  CopyDocument,
  Document,
  Finished,
  Folder,
  InfoFilled,
  MagicStick,
  Monitor,
  Odometer,
  Promotion,
  Refresh,
  Setting,
  Timer,
  VideoPlay,
  Warning,
} from '@element-plus/icons-vue'
import { api } from '@/api/client'
import { useAppStore } from '@/stores/app'
import { useV3WorkspaceStore } from '@/stores/v3Workspace'
import V3LogCaptureSwitch from '@/components/v3/V3LogCaptureSwitch.vue'
import V3DbWorkbench from '@/components/v3/V3DbWorkbench.vue'

interface ToolboxAction {
  label: string
  to?: string
  anchor?: string
  primary?: boolean
}

interface RegistryComponent {
  key: string
  name?: string
  status?: string
  kind?: string
  summary?: string
  entry?: string
  target?: string
  phase?: string
  contract?: Record<string, any>
  reuse?: string[]
  docs?: string
  [key: string]: any
}

interface AdapterRegistry {
  schema_version?: number
  generated_at?: string
  notes: string[]
  components: RegistryComponent[]
  adapters: RegistryComponent[]
}

interface ContractItem {
  key?: string
  value: string
}

interface ContractSection {
  title: string
  tone?: 'danger'
  items: ContractItem[]
}

const FALLBACK_NOTES = [
  'status=ready 表示本轮已可用；status=beta 表示可用但能力边界仍会演进；status=reserved 表示仅预留契约与提醒，尚未执行真实能力。',
  '公共组件应保持单一职责、明确 props/emits 或 API 契约、无隐式提权；新增适配器请同时更新注册表与 docs/v3。',
]

function fallbackRegistry(): AdapterRegistry {
  return {
    schema_version: 1,
    generated_at: '',
    notes: [...FALLBACK_NOTES],
    components: [
      {
        key: 'log_capture',
        name: '执行日志采集',
        status: 'ready',
        kind: 'observability',
        summary: '运行期间按 run/row/node/attempt 阶段采集结构化日志、traceId 与操作人/环境信息；支持开始/关闭提取。',
        entry: '/orchestration → 运行日志 → 执行日志',
        contract: {
          start: '设置 logCaptureEnabled=true，运行请求携带 capture_logs=true',
          stop: '设置 logCaptureEnabled=false，运行请求携带 capture_logs=false（当次不采集）',
          output: 'run.execution_logs[] + run.run_meta + run.failure_analysis',
          masking: 'Authorization / Cookie / Token / 密码沿用脱敏规则；日志只记摘要',
        },
        reuse: ['工作台执行日志 Tab', '公共组件页', 'AI-MCP 只读运行摘要'],
      },
      {
        key: 'db_readonly',
        name: '数据库只读提取 / 查询 / 使用',
        status: 'ready',
        kind: 'data',
        summary: '只读 SELECT/WITH 查询本地测试库；结果可仅查询、映射为数据行提取，或用于当前用例静态/动态数据与断言模板。',
        entry: '/toolbox · /orchestration 数据面板',
        contract: {
          api: 'POST /api/v1/projects/{pid}/v3/db/preview',
          modes: ['query', 'extract', 'use'],
          guard: '单条 SELECT/WITH；拦截 DML/DDL/多语句；默认最多 500 行',
          use_actions: ['复制 JSON/CSV/SQL', '写入当前用例静态数据', '设为当前用例动态提取', '复制为 SQL 断言模板'],
        },
        reuse: ['工作台数据面板', '公共组件页', '运行时动态提取配置'],
      },
      {
        key: 'evidence_defect',
        name: '失败证据快照与缺陷上报',
        status: 'ready',
        kind: 'evidence',
        summary: '失败运行自动生成可解释的失败分类与运行现场 SVG 证据快照；人工确认后写入 V2 缺陷中心并同步日志/请求/响应/断言/SQL 证据。',
        entry: '/orchestration → 执行日志 → 转缺陷；/defects',
        contract: {
          evidence: ['execution_logs', 'failure_analysis', 'request/response/assertions/sql_evidence', 'SVG snapshot'],
          target: 'V2 缺陷与研判中心（v2Workspace.defects）',
          manual_gate: '不自动建单；缺陷弹窗可调整分类/严重级后提交',
        },
        reuse: ['执行日志 Tab', '缺陷与研判', '未来定时巡检/CI 失败回流'],
      },
      {
        key: 'ai_mcp',
        name: 'AI-MCP 安全提案',
        status: 'beta',
        kind: 'collaboration',
        summary: 'AI 只读查询用例/接口/运行，并提交新用例草案提案；人工审批后才追加新用例，不提供删除或修改既有资产的工具。',
        entry: '/ai-mcp',
        contract: {
          mode: 'proposal-only',
          manifest: 'GET /api/v1/projects/{pid}/v3/ai-mcp/manifest',
          mcp_server: 'backend/scripts/v3_mcp_server.py',
          guard: '无删除/无直接写/无审批工具；审批仅 admin 或项目 owner；应用只追加新用例',
        },
        reuse: ['AI 协作页', '外部 MCP Client', '未来需求拆解/回归集生成'],
      },
    ],
    adapters: [
      {
        key: 'jmeter',
        name: 'JMeter 性能执行适配器',
        status: 'reserved',
        phase: 'P1',
        kind: 'performance',
        summary: '将性能压测从内置异步引擎扩展为可插拔执行引擎；JMeter 作为独立 runner 执行 JMX 并回传 JTL/HTML 报告。当前仅预留契约与提醒，不执行真实 JMeter。',
        target: '/perf',
        contract: {
          engine: 'jmeter',
          input: {
            jmx_path: 'string（上传/仓库内 .jmx 路径）',
            target_url: 'string（覆盖测试环境 base_url）',
            threads: 'int',
            ramp_up_seconds: 'int',
            duration_seconds: 'int',
            env_vars: 'record<string,string>（例如 QA_TOKEN、BASE_URL）',
          },
          output: {
            samples: 'int',
            error_rate: 'number',
            p95_ms: 'number',
            p99_ms: 'number',
            rps: 'number',
            raw_jtl_path: 'string',
            report_html_path: 'string',
            logs: 'string[]',
          },
          extension_points: [
            'backend/app/services/v3_perf_engine.py（新增 V3PerfEngineAdapter 协议）',
            '独立 runner 进程/容器（禁止在 API 进程内直接执行 javac/java）',
            'PerfView.vue 引擎选择 + 报告入库（复用 V3Run/证据/日报）',
          ],
          security: [
            'JMX 白名单校验，拒绝任意 BeanShell/JSR223 执行不可信代码',
            'target_url 受环境 base_url/SSRF 守卫约束',
            'JTL/HTML 报告大小与保留期限制',
          ],
        },
        reuse: ['性能压测中心', '未来 CI/定时巡检性能任务'],
      },
      {
        key: 'scheduler',
        name: 'APScheduler · V3 编排定时巡检',
        status: 'reserved',
        phase: 'P1',
        kind: 'scheduling',
        summary: '当前 V2 模块级巡检可用；V3 编排尚未接入定时调度。预留选择 V3 用例、scope、Cron、失败重跑、回写开关与通知事件。',
        target: '/schedules',
        contract: {
          trigger_type: 'schedule',
          task: '{task_id, project_id, case_id, env_id, scope, cron, retry, write_back, webhook}',
          run: '调用现有 run_orchestration；写入 V3Run(trigger_type=schedule, task_id)',
          write_back: 'false 时不计入日报/不改用例主状态；true 时按 5.5/7.11 口径',
          events: ['run_started', 'run_finished', 'run_failed'],
        },
        reuse: ['V2 定时巡检页', 'V3 日报', 'Webhook 通知组件'],
      },
      {
        key: 'webhook',
        name: 'Webhook / IM 告警通知',
        status: 'reserved',
        phase: 'P1',
        kind: 'notification',
        summary: '统一钉钉/企业微信/飞书/自定义 Webhook 事件发送；供定时巡检失败、缺陷分派、CI 门禁失败复用。',
        target: '/schedules · /defects',
        contract: {
          events: ['run_failed', 'defect_created', 'defect_assigned', 'ci_gate_failed'],
          payload: '{event, project_id, case_id, run_id, defect_id, summary, evidence_url}',
          retry: '指数退避 + 幂等键（event + resource_id + attempt）',
        },
        reuse: ['V2 缺陷通知模拟', '定时巡检', 'CI 门禁'],
      },
      {
        key: 'jenkins',
        name: 'Jenkins / CI 异步门禁',
        status: 'reserved',
        phase: 'P1',
        kind: 'ci',
        summary: 'Jenkins 触发 V3 回归执行、异步等待结果并回写门禁结论；当前仅保留附录 I 契约。',
        target: '/reports · /toolbox',
        contract: {
          trigger: 'POST /api/v1/.../v3/ci/runs（待建）',
          auth: '项目级 CI Token（Scope: v3:run + v3:read）',
          callback: 'run_finished → gate pass/fail；证据链接与报告',
        },
        reuse: ['Jenkins Pipeline', 'V3 回归集（未来）'],
      },
      {
        key: 'screenshot',
        name: '真实截图 / 录屏证据适配器',
        status: 'reserved',
        phase: 'P1',
        kind: 'evidence',
        summary: 'API 运行当前自动生成 SVG 现场快照；真实浏览器/UI 执行截图与录屏由本适配器接入（Playwright 等），供执行日志与缺陷证据复用。',
        target: '/toolbox · /orchestration · /defects',
        contract: {
          input: "{run_id, case_id, node_id, format: 'png'|'webp'|'mp4', selector?}",
          output: '{label, mime, data_url | url, width, height, captured_at}',
          storage: '对象存储/临时目录 + 缺陷证据引用；遵循脱敏与保留策略',
        },
        reuse: ['失败证据快照', '缺陷附件', 'UI 自动化报告'],
      },
    ],
  }
}

import MockScenes from '@/components/v3/MockScenes.vue'
const appStore = useAppStore()
const store = useV3WorkspaceStore()
const route = useRoute()
const router = useRouter()

const pid = computed(() => appStore.currentProjectId)
const activeCase = computed(() => store.activeCase)
const projectName = computed(() => appStore.projects.find((p) => p.id === pid.value)?.name || '')

const registry = ref<AdapterRegistry | null>(null)
const registryError = ref('')
const workspaceError = ref('')
const adaptersLoading = ref(false)
const workspaceLoading = ref(false)

const components = computed(() => registry.value?.components || [])
const adapters = computed(() => registry.value?.adapters || [])
const notes = computed(() => registry.value?.notes || [])
const readyCount = computed(() => components.value.filter((c) => c.status === 'ready' || c.status === 'beta').length)
const reservedCount = computed(() => adapters.value.filter((a) => a.status === 'reserved').length)
const totalCount = computed(() => components.value.length + adapters.value.length)
const refreshing = computed(() => adaptersLoading.value || workspaceLoading.value)
const initialLoading = computed(() => {
  if (!pid.value) return false
  if (adaptersLoading.value || workspaceLoading.value) return true
  if (!registry.value && !registryError.value) return true
  if (!store.workspace && !workspaceError.value) return true
  return false
})

const COMPONENT_ICONS: Record<string, any> = {
  log_capture: Document,
  db_readonly: Coin,
  evidence_defect: Warning,
  ai_mcp: MagicStick,
}
const ADAPTER_ICONS: Record<string, any> = {
  jmeter: Odometer,
  scheduler: Timer,
  webhook: Bell,
  jenkins: Promotion,
  screenshot: Camera,
}

function componentIcon(key: string) {
  return COMPONENT_ICONS[key] || Collection
}
function adapterIcon(key: string) {
  return ADAPTER_ICONS[key] || Setting
}

const COMPONENT_ACTIONS: Record<string, ToolboxAction[]> = {
  log_capture: [
    { label: '去工作台运行并查看执行日志', to: '/orchestration', primary: true },
    { label: '查看日志开关实操', anchor: '#log-capture' },
  ],
  db_readonly: [
    { label: '前往数据库只读组件', anchor: '#db-workbench', primary: true },
  ],
  evidence_defect: [
    { label: '去工作台执行日志', to: '/orchestration', primary: true },
    { label: '去缺陷中心', to: '/defects' },
  ],
  ai_mcp: [
    { label: '进入 AI 协作', to: '/ai-mcp', primary: true },
  ],
}

function componentActions(c: RegistryComponent): ToolboxAction[] {
  if (COMPONENT_ACTIONS[c.key]) return COMPONENT_ACTIONS[c.key]
  const entry = String(c.entry || '')
  const path = entry.match(/\/[a-z][a-z0-9-]*/i)?.[0]
  return path ? [{ label: '前往入口', to: path, primary: true }] : []
}

function statusLabel(status?: string): string {
  if (status === 'ready') return '已可用 · ready'
  if (status === 'beta') return 'Beta 可用'
  if (status === 'reserved') return '预留 · reserved'
  return status || '未知'
}

function asArray(value: any): string[] {
  if (Array.isArray(value)) return value.map((x) => (typeof x === 'string' ? x : JSON.stringify(x)))
  if (typeof value === 'string' && value) return [value]
  return []
}

function prettyJson(value: any): string {
  try {
    return JSON.stringify(value, null, 2)
  } catch {
    return String(value)
  }
}

function contractValueText(value: any): string {
  if (Array.isArray(value)) return value.map((x) => (typeof x === 'string' ? x : JSON.stringify(x))).join('；')
  if (value && typeof value === 'object') return Object.entries(value).map(([k, v]) => k + ': ' + (typeof v === 'string' ? v : JSON.stringify(v))).join('；')
  return String(value ?? '—')
}

const CONTRACT_LABELS: Record<string, string> = {
  engine: '引擎', input: '输入', output: '输出', extension_points: '扩展点', security: '安全提示',
  trigger_type: '触发类型', task: '任务模型', run: '执行方式', write_back: '回写开关', events: '事件',
  payload: '事件负载', retry: '重试策略', trigger: '触发入口', auth: '鉴权', callback: '回调', storage: '存储',
}

function fieldLabel(key: string): string {
  return CONTRACT_LABELS[key] || key
}

function objectItems(value: any): ContractItem[] {
  if (!value || typeof value !== 'object' || Array.isArray(value)) return []
  return Object.entries(value).map(([k, v]) => ({ key: k, value: typeof v === 'string' ? v : JSON.stringify(v) }))
}

function listItems(value: any): ContractItem[] {
  return asArray(value).map((v) => ({ value: v }))
}

function contractSections(a: RegistryComponent): ContractSection[] {
  const c = a?.contract
  if (!c || typeof c !== 'object' || Array.isArray(c)) return []
  if (a.key === 'jmeter') {
    const sections: ContractSection[] = []
    if (c.input) sections.push({ title: '输入契约', items: objectItems(c.input) })
    if (c.output) sections.push({ title: '输出契约', items: objectItems(c.output) })
    if (c.extension_points) sections.push({ title: '扩展点', items: listItems(c.extension_points) })
    if (c.security) sections.push({ title: '安全提示', tone: 'danger', items: listItems(c.security) })
    return sections
  }
  const scalars: ContractItem[] = []
  const sections: ContractSection[] = []
  Object.entries(c).forEach(([k, v]) => {
    if (Array.isArray(v)) {
      sections.push({ title: fieldLabel(k), items: listItems(v) })
    } else if (v && typeof v === 'object') {
      sections.push({ title: fieldLabel(k), items: objectItems(v) })
    } else {
      scalars.push({ key: fieldLabel(k), value: String(v ?? '') })
    }
  })
  if (scalars.length) sections.unshift({ title: '契约要点', items: scalars })
  return sections
}

function targetPath(a: RegistryComponent): string {
  const first = String(a?.target || '').trim().split(/\s*[·,，;；]\s*/)[0] || ''
  return /^\/[a-z0-9-]+$/i.test(first) && first !== '/toolbox' ? first : ''
}

function extractError(e: any): string {
  const detail = e?.response?.data?.detail
  if (typeof detail === 'string' && detail) return detail
  if (Array.isArray(detail)) return detail.map((x: any) => x?.msg || String(x)).join('；')
  if (detail && typeof detail === 'object' && (detail as any).message) return (detail as any).message
  return e?.message || '请求失败，请稍后重试'
}

let registrySeq = 0
let workspaceSeq = 0

async function loadRegistry() {
  const projectId = pid.value
  if (!projectId) return
  const seq = ++registrySeq
  adaptersLoading.value = true
  registryError.value = ''
  try {
    const res = await api.getV3Adapters(projectId)
    if (seq !== registrySeq || pid.value !== projectId) return
    const data = res?.data
    if (!data || !Array.isArray(data.components) || !Array.isArray(data.adapters)) {
      throw new Error('注册表响应格式不符合预期（缺少 components / adapters）')
    }
    registry.value = {
      schema_version: data.schema_version,
      generated_at: data.generated_at,
      notes: Array.isArray(data.notes) ? data.notes : [],
      components: data.components,
      adapters: data.adapters,
    }
  } catch (e: any) {
    if (seq !== registrySeq || pid.value !== projectId) return
    registry.value = fallbackRegistry()
    registryError.value = e?.response?.status ? 'HTTP ' + e.response.status + ' · ' + extractError(e) : extractError(e)
  } finally {
    if (seq === registrySeq) adaptersLoading.value = false
  }
}

async function loadWorkspace() {
  const projectId = pid.value
  if (!projectId) {
    workspaceError.value = ''
    return
  }
  const seq = ++workspaceSeq
  workspaceLoading.value = true
  workspaceError.value = ''
  try {
    await store.load(projectId)
    if (seq !== workspaceSeq || pid.value !== projectId) return
  } catch (e: any) {
    if (seq !== workspaceSeq || pid.value !== projectId) return
    workspaceError.value = extractError(e)
  } finally {
    if (seq === workspaceSeq) workspaceLoading.value = false
  }
}

async function refreshAll() {
  if (!pid.value || refreshing.value) return
  await Promise.all([loadRegistry(), loadWorkspace()])
  if (workspaceError.value) {
    ElMessage.error('刷新未全部成功：' + workspaceError.value)
  } else if (registryError.value) {
    ElMessage.warning('适配器注册表接口暂不可用，已使用内置兜底契约')
  } else {
    ElMessage.success('公共组件与注册表已刷新')
  }
}

function handleLogCaptureChange(enabled: boolean) {
  store.setLogCapture(enabled)
  ElMessage.success(enabled ? '已开启日志采集：后续运行将采集执行日志' : '已关闭日志采集：后续运行不再采集执行日志')
}

function scrollToAnchor(anchor: string, smooth = true) {
  const id = String(anchor || '').replace(/^#/, '')
  if (!id) return
  const el = document.getElementById(id)
  if (el) el.scrollIntoView({ behavior: smooth ? 'smooth' : 'auto', block: 'start' })
}

function goWorkbench(payload?: { caseId?: string }) {
  const cid = payload?.caseId || store.activeCaseId
  if (cid) void router.push({ path: '/orchestration', query: { caseId: cid } })
  else void router.push('/orchestration')
}

function runComponentAction(action: ToolboxAction) {
  if (action.anchor) {
    scrollToAnchor(action.anchor)
    return
  }
  if (!action.to) return
  if (action.to === '/orchestration') {
    goWorkbench()
    return
  }
  if (action.to === '/toolbox') {
    scrollToAnchor('#adapters')
    return
  }
  void router.push(action.to)
}

function openAdapterTarget(a: RegistryComponent) {
  const path = targetPath(a)
  if (path) void router.push(path)
}

function legacyCopy(text: string): boolean {
  try {
    const ta = document.createElement('textarea')
    ta.value = text
    ta.setAttribute('readonly', '')
    ta.style.position = 'fixed'
    ta.style.top = '-9999px'
    ta.style.left = '-9999px'
    ta.style.opacity = '0'
    document.body.appendChild(ta)
    ta.select()
    ta.setSelectionRange(0, text.length)
    const ok = document.execCommand('copy')
    document.body.removeChild(ta)
    return ok
  } catch {
    return false
  }
}

async function copyText(text: string, label: string) {
  if (!text) { ElMessage.warning('没有可复制的内容'); return }
  let ok = false
  try {
    if (typeof navigator !== 'undefined' && navigator.clipboard && typeof navigator.clipboard.writeText === 'function') {
      await navigator.clipboard.writeText(text)
      ok = true
    }
  } catch {
    ok = false
  }
  if (!ok) ok = legacyCopy(text)
  if (ok) {
    ElMessage.success(`${label} 已复制`)
    return
  }
  ElMessage.warning('复制失败：浏览器未允许写入剪贴板，请展开「查看完整契约 JSON」手动复制' + label)
}

function copyContract(a: RegistryComponent) {
  if (!a?.contract) {
    ElMessage.warning('该适配器没有契约内容')
    return
  }
  void copyText(prettyJson(a.contract), (a.name || a.key || '适配器') + ' 契约 JSON')
}

function handleHashScroll() {
  const hash = route.hash || ''
  if (!hash) return
  const id = hash.slice(1)
  if (!id) return
  const run = (attempt: number) => {
    if (initialLoading.value || refreshing.value) {
      if (attempt < 60) window.setTimeout(() => run(attempt + 1), 100)
      return
    }
    window.setTimeout(() => scrollToAnchor('#' + id, true), 80)
  }
  void nextTick(() => run(0))
}

watch(
  pid,
  (id) => {
    registrySeq += 1
    workspaceSeq += 1
    adaptersLoading.value = false
    workspaceLoading.value = false
    if (!id) {
      registry.value = null
      registryError.value = ''
      workspaceError.value = ''
      return
    }
    registry.value = null
    registryError.value = ''
    workspaceError.value = ''
    void loadRegistry()
    void loadWorkspace()
  },
  { immediate: true },
)

watch(
  () => route.hash,
  () => { handleHashScroll() },
)
watch(initialLoading, (loading) => {
  if (!loading) handleHashScroll()
})

onMounted(() => {
  if (route.hash) handleHashScroll()
})
</script>

<style scoped>
.v3-toolbox-page {
  --tb-mono: 'JetBrains Mono', Consolas, Monaco, monospace;
  max-width: 1800px;
  margin: 0 auto;
  padding-bottom: 36px;
}

.tb-hero {
  position: relative;
  display: flex;
  align-items: flex-end;
  justify-content: space-between;
  gap: 20px;
  flex-wrap: wrap;
  margin-bottom: 16px;
  padding: 24px 26px;
  border: 1px solid var(--qa-border);
  border-radius: 18px;
  background: var(--qa-surface);
  background-image: radial-gradient(620px 240px at 100% 0%, rgba(99, 102, 241, 0.13), transparent 72%);
  box-shadow: var(--qa-shadow-sm);
  overflow: hidden;
}
.tb-hero-main { flex: 1 1 560px; min-width: 0; position: relative; z-index: 1; }
.tb-eyebrow {
  display: inline-flex;
  align-items: center;
  gap: 8px;
  margin-bottom: 8px;
  font-size: 11px;
  font-weight: 700;
  letter-spacing: 0.1em;
  color: var(--el-color-primary);
  text-transform: uppercase;
}
.tb-eyebrow::before {
  content: '';
  width: 16px;
  height: 2px;
  border-radius: 2px;
  background: currentColor;
}
.tb-title {
  margin: 0;
  font-size: 26px;
  line-height: 1.28;
  font-weight: 800;
  letter-spacing: -0.02em;
  color: var(--qa-text);
}
.tb-subtitle {
  margin: 5px 0 0;
  font-size: 15px;
  font-weight: 600;
  color: var(--qa-text);
}
.tb-lead {
  margin: 7px 0 0;
  max-width: 780px;
  font-size: 12.5px;
  line-height: 1.75;
  color: var(--qa-muted);
}
.tb-badges { display: flex; gap: 7px; flex-wrap: wrap; margin-top: 12px; }
.tb-badge {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  padding: 4px 10px;
  border-radius: 999px;
  font-size: 11.5px;
  font-weight: 600;
  color: var(--el-color-primary);
  background: var(--el-color-primary-light-9);
  border: 1px solid var(--el-color-primary-light-8);
}
.tb-badge .el-icon { font-size: 12px; }
.tb-hero-side {
  position: relative;
  z-index: 1;
  flex: 0 1 auto;
  display: flex;
  flex-direction: column;
  align-items: flex-end;
  gap: 10px;
}
.tb-hero-stats {
  display: flex;
  gap: 18px;
  padding: 9px 15px;
  border-radius: 12px;
  background: rgba(99, 102, 241, 0.06);
  border: 1px solid rgba(99, 102, 241, 0.16);
}
.tb-hero-stat { display: flex; flex-direction: column; align-items: center; gap: 1px; min-width: 64px; }
.tb-hero-stat b { font-size: 20px; font-weight: 800; line-height: 1.2; letter-spacing: -0.02em; color: var(--qa-text); }
.tb-hero-stat span { font-size: 10.5px; color: var(--qa-muted); white-space: nowrap; }
.tb-hero-actions { display: flex; align-items: center; gap: 8px; flex-wrap: wrap; justify-content: flex-end; }
.tb-project-chip {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  max-width: 260px;
  padding: 4px 9px;
  border-radius: 999px;
  border: 1px solid var(--qa-border);
  background: var(--qa-surface-subtle);
  font-size: 11.5px;
  color: var(--qa-muted);
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.tb-notice {
  display: flex;
  align-items: flex-start;
  gap: 9px;
  flex-wrap: wrap;
  margin-bottom: 12px;
  padding: 11px 13px;
  border-radius: 12px;
  font-size: 12.5px;
  line-height: 1.65;
}
.tb-notice > .el-icon { margin-top: 2px; font-size: 16px; flex-shrink: 0; }
.tb-notice.warn { background: rgba(245, 158, 11, 0.08); border: 1px solid rgba(245, 158, 11, 0.28); color: #92400e; }
.tb-notice.error { background: rgba(220, 38, 38, 0.06); border: 1px solid rgba(220, 38, 38, 0.24); color: #991b1b; }
.tb-notice-body { flex: 1 1 360px; min-width: 0; display: flex; flex-direction: column; gap: 2px; }
.tb-notice-body b { font-weight: 700; }
.tb-notice-body span { opacity: 0.92; }

.tb-state {
  display: flex;
  flex-direction: column;
  align-items: center;
  text-align: center;
  gap: 6px;
  padding: 52px 20px;
  border: 1px solid var(--qa-border);
  border-radius: 16px;
  background: var(--qa-surface);
  box-shadow: var(--qa-shadow-sm);
}
.tb-state-icon {
  width: 56px;
  height: 56px;
  border-radius: 16px;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  margin-bottom: 4px;
  color: var(--el-color-primary);
  background: var(--el-color-primary-light-9);
  border: 1px solid var(--el-color-primary-light-8);
}
.tb-state-title { margin: 0; font-size: 16px; font-weight: 700; color: var(--qa-text); }
.tb-state-desc { margin: 0; max-width: 520px; font-size: 13px; line-height: 1.75; color: var(--qa-muted); }
.tb-loading { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 12px; }
.tb-skeleton { border: 1px solid var(--qa-border); border-radius: 14px; background: var(--qa-surface); padding: 18px 20px; box-shadow: var(--qa-shadow-sm); }

.tb-section { margin-bottom: 22px; scroll-margin-top: 76px; }
.tb-section-head { display: flex; align-items: flex-end; justify-content: space-between; gap: 12px; flex-wrap: wrap; margin-bottom: 10px; }
.tb-section-head > div { flex: 1 1 520px; min-width: 0; }
.tb-section-kicker { display: inline-flex; align-items: center; gap: 6px; margin-bottom: 4px; font-size: 10.5px; font-weight: 700; letter-spacing: 0.09em; color: var(--el-color-primary); text-transform: uppercase; }
.tb-section-title { margin: 0; display: flex; align-items: center; gap: 7px; flex-wrap: wrap; font-size: 17px; font-weight: 800; letter-spacing: -0.01em; color: var(--qa-text); }
.tb-section-desc { margin: 5px 0 0; max-width: 920px; font-size: 12.5px; line-height: 1.7; color: var(--qa-muted); }
.tb-section-desc code, .tb-evidence-note code { font-family: var(--tb-mono); font-size: 11px; color: var(--qa-text); background: var(--qa-surface-subtle); border: 1px solid var(--qa-border); border-radius: 4px; padding: 0 4px; }
.tb-section-hint { padding: 3px 9px; border-radius: 999px; border: 1px dashed var(--qa-border); font-size: 11px; color: var(--qa-muted); white-space: nowrap; }
.tb-count-pill {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  min-width: 22px;
  height: 20px;
  padding: 0 7px;
  border-radius: 999px;
  font-size: 11px;
  font-weight: 800;
  color: var(--el-color-primary);
  background: var(--el-color-primary-light-9);
  border: 1px solid var(--el-color-primary-light-8);
}
.tb-count-pill.reserved { color: #b45309; background: rgba(245, 158, 11, 0.1); border-color: rgba(245, 158, 11, 0.3); }
.tb-section-anchor { border: 0; background: transparent; padding: 0; font-family: inherit; font-size: 12px; font-weight: 600; color: var(--el-color-primary); cursor: pointer; white-space: nowrap; }
.tb-section-anchor:hover { text-decoration: underline; }
.tb-inline-empty { padding: 16px; border: 1px dashed var(--qa-border); border-radius: 12px; font-size: 12.5px; color: var(--qa-muted); text-align: center; background: var(--qa-surface); }

.tb-component-grid { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 12px; align-items: stretch; }
.tb-component-card {
  display: flex;
  flex-direction: column;
  min-width: 0;
  padding: 16px 17px;
  border: 1px solid var(--qa-border);
  border-radius: 14px;
  background: var(--qa-surface);
  box-shadow: var(--qa-shadow-sm);
  transition: border-color 0.16s ease, box-shadow 0.16s ease;
}
.tb-component-card:hover { border-color: rgba(99, 102, 241, 0.4); box-shadow: var(--qa-shadow-md); }
.tb-card-top { display: flex; align-items: flex-start; gap: 10px; margin-bottom: 9px; }
.tb-card-icon {
  width: 36px;
  height: 36px;
  border-radius: 11px;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
  color: #4f46e5;
  background: rgba(99, 102, 241, 0.1);
  border: 1px solid rgba(99, 102, 241, 0.2);
}
.tb-card-icon.tone-observability { color: #0369a1; background: rgba(14, 165, 233, 0.1); border-color: rgba(14, 165, 233, 0.22); }
.tb-card-icon.tone-data { color: #0f766e; background: rgba(20, 184, 166, 0.1); border-color: rgba(20, 184, 166, 0.22); }
.tb-card-icon.tone-evidence, .tb-card-icon.tone-performance { color: #b45309; background: rgba(245, 158, 11, 0.1); border-color: rgba(245, 158, 11, 0.25); }
.tb-card-icon.tone-collaboration, .tb-card-icon.tone-ci { color: #7e22ce; background: rgba(168, 85, 247, 0.1); border-color: rgba(168, 85, 247, 0.24); }
.tb-card-icon.tone-scheduling, .tb-card-icon.tone-notification { color: #0369a1; background: rgba(14, 165, 233, 0.1); border-color: rgba(14, 165, 233, 0.22); }
.tb-card-heading { min-width: 0; flex: 1; }
.tb-card-title-row { display: flex; align-items: center; gap: 7px; flex-wrap: wrap; }
.tb-card-title { margin: 0; font-size: 14px; font-weight: 700; line-height: 1.45; color: var(--qa-text); }
.tb-card-key { margin-top: 3px; display: flex; align-items: center; gap: 4px; flex-wrap: wrap; font-size: 11px; line-height: 1.6; color: var(--qa-muted); }
.tb-card-key code { font-family: var(--tb-mono); font-size: 10.5px; color: var(--qa-muted); background: var(--qa-surface-subtle); border: 1px solid var(--qa-border); border-radius: 4px; padding: 0 4px; }
.tb-status {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  padding: 1px 7px;
  border-radius: 999px;
  font-size: 10.5px;
  font-weight: 700;
  line-height: 17px;
  border: 1px solid transparent;
  white-space: nowrap;
}
.tb-status::before { content: ''; width: 5px; height: 5px; border-radius: 50%; background: currentColor; }
.tb-status.is-ready { color: #047857; background: rgba(16, 185, 129, 0.1); border-color: rgba(16, 185, 129, 0.24); }
.tb-status.is-beta { color: #4338ca; background: rgba(99, 102, 241, 0.1); border-color: rgba(99, 102, 241, 0.24); }
.tb-status.is-reserved { color: #b45309; background: rgba(245, 158, 11, 0.1); border-color: rgba(245, 158, 11, 0.28); }
.tb-mini-status { display: inline-flex; align-items: center; padding: 1px 7px; border-radius: 999px; font-size: 10px; font-weight: 800; letter-spacing: 0.06em; border: 1px solid transparent; }
.tb-mini-status.is-ready { color: #047857; background: rgba(16, 185, 129, 0.1); border-color: rgba(16, 185, 129, 0.24); }
.tb-card-summary { margin: 0 0 10px; font-size: 12.5px; line-height: 1.7; color: var(--qa-muted); }
.tb-meta-list { margin: 0; display: flex; flex-direction: column; gap: 7px; }
.tb-meta-row { display: flex; align-items: flex-start; gap: 8px; font-size: 11.5px; line-height: 1.65; }
.tb-meta-row dt { flex: 0 0 34px; font-weight: 700; color: var(--qa-muted); padding-top: 1px; }
.tb-meta-row dd { margin: 0; min-width: 0; flex: 1; color: var(--qa-text); word-break: break-word; }
.tb-contract-list { margin: 0; padding: 0; list-style: none; display: flex; flex-direction: column; gap: 2px; }
.tb-contract-list li { display: flex; align-items: baseline; gap: 5px; flex-wrap: wrap; font-size: 11px; line-height: 1.65; color: var(--qa-muted); }
.tb-contract-key { font-family: var(--tb-mono); font-size: 10.5px; font-weight: 700; color: var(--qa-text); background: var(--qa-surface-subtle); border: 1px solid var(--qa-border); border-radius: 4px; padding: 0 4px; white-space: nowrap; }
.tb-contract-val { min-width: 0; word-break: break-word; }
.tb-reuse-chips { display: flex; flex-wrap: wrap; gap: 4px; }
.tb-tag { display: inline-flex; align-items: center; padding: 1px 7px; border-radius: 5px; font-size: 10.5px; line-height: 17px; color: var(--qa-muted); background: var(--qa-surface-subtle); border: 1px solid var(--qa-border); white-space: nowrap; }
.tb-card-foot { display: flex; align-items: center; gap: 6px; flex-wrap: wrap; margin-top: auto; padding-top: 11px; border-top: 1px dashed var(--qa-border); }
.tb-component-card .tb-meta-list { margin-bottom: 12px; }
.tb-action-link {
  display: inline-flex;
  align-items: center;
  gap: 3px;
  padding: 4px 9px;
  border: 1px solid var(--qa-border);
  border-radius: 8px;
  background: var(--qa-surface);
  color: var(--qa-text);
  font-family: inherit;
  font-size: 11.5px;
  font-weight: 600;
  cursor: pointer;
  transition: all 0.15s ease;
}
.tb-action-link:hover { border-color: rgba(99, 102, 241, 0.5); color: var(--el-color-primary); }
.tb-action-link.primary { color: #fff; background: #4f46e5; border-color: #4f46e5; }
.tb-action-link.primary:hover { background: #4338ca; color: #fff; }
.tb-action-link .el-icon { font-size: 11px; }

.tb-log-card { display: grid; grid-template-columns: minmax(0, 1.05fr) minmax(0, 1fr); border: 1px solid var(--qa-border); border-radius: 14px; background: var(--qa-surface); box-shadow: var(--qa-shadow-sm); overflow: hidden; }
.tb-log-main { padding: 17px 18px; background: linear-gradient(160deg, rgba(99, 102, 241, 0.06), transparent 60%); border-right: 1px solid var(--qa-border); }
.tb-log-state-label { margin-bottom: 6px; font-size: 10.5px; font-weight: 700; letter-spacing: 0.07em; color: var(--qa-muted); text-transform: uppercase; }
.tb-log-state-row { display: flex; align-items: center; gap: 7px; flex-wrap: wrap; margin-bottom: 12px; }
.tb-log-state-dot { width: 9px; height: 9px; border-radius: 50%; background: #94a3b8; box-shadow: 0 0 0 3px rgba(148, 163, 184, 0.16); }
.tb-log-state-dot.on { background: #10b981; box-shadow: 0 0 0 3px rgba(16, 185, 129, 0.16); }
.tb-log-state-text { font-size: 15px; font-weight: 800; letter-spacing: -0.01em; color: var(--qa-text); }
.tb-log-state-note { font-size: 11.5px; color: var(--qa-muted); }
.tb-log-switch-wrap { margin-bottom: 12px; }
.tb-log-switch-wrap :deep(.v3-log-capture) { gap: 12px; }
.tb-log-switch-wrap :deep(.lc-status) { padding: 7px 12px; font-size: 12.5px; gap: 7px; }
.tb-log-switch-wrap :deep(.lc-dot) { width: 8px; height: 8px; }
.tb-log-switch-wrap :deep(.lc-btn) { padding: 8px 15px; font-size: 13px; border-radius: 9px; }
.tb-log-hint { display: flex; align-items: flex-start; gap: 6px; font-size: 11.5px; line-height: 1.75; color: var(--qa-muted); }
.tb-log-hint .el-icon { margin-top: 3px; flex-shrink: 0; }
.tb-log-hint code { font-family: var(--tb-mono); font-size: 10.5px; color: var(--qa-text); background: var(--qa-surface-subtle); border: 1px solid var(--qa-border); border-radius: 4px; padding: 0 4px; }
.tb-log-side { display: flex; flex-direction: column; gap: 9px; padding: 15px 17px; }
.tb-log-entry { display: flex; align-items: flex-start; gap: 9px; padding: 9px 10px; border: 1px solid var(--qa-border); border-radius: 10px; background: var(--qa-surface-subtle); }
.tb-log-entry-icon { width: 28px; height: 28px; border-radius: 8px; display: inline-flex; align-items: center; justify-content: center; flex-shrink: 0; color: #0369a1; background: rgba(14, 165, 233, 0.1); border: 1px solid rgba(14, 165, 233, 0.22); }
.tb-log-entry-icon.accent { color: #4338ca; background: rgba(99, 102, 241, 0.1); border-color: rgba(99, 102, 241, 0.22); }
.tb-log-entry-title { display: flex; align-items: center; gap: 6px; flex-wrap: wrap; font-size: 12.5px; font-weight: 700; color: var(--qa-text); }
.tb-log-entry-title span { padding: 0 5px; border-radius: 999px; border: 1px solid var(--qa-border); background: var(--qa-surface); font-size: 10px; font-weight: 600; color: var(--qa-muted); }
.tb-log-entry p { margin: 2px 0 0; font-size: 11.5px; line-height: 1.65; color: var(--qa-muted); }
.tb-log-actions { display: flex; gap: 7px; flex-wrap: wrap; margin-top: 2px; }
.tb-log-actions :deep(.el-button + .el-button) { margin-left: 0; }
.tb-log-current { margin: 0; font-size: 11.5px; line-height: 1.65; color: var(--qa-muted); }
.tb-log-current code { font-family: var(--tb-mono); font-size: 10.5px; color: var(--qa-text); background: var(--qa-surface-subtle); border: 1px solid var(--qa-border); border-radius: 4px; padding: 0 4px; }

.tb-evidence-card { padding: 16px 18px; border: 1px solid var(--qa-border); border-radius: 14px; background: var(--qa-surface); box-shadow: var(--qa-shadow-sm); }
.tb-evidence-steps { display: flex; align-items: stretch; gap: 8px; flex-wrap: wrap; margin-bottom: 14px; }
.tb-evidence-step { flex: 1 1 175px; display: flex; align-items: flex-start; gap: 8px; padding: 9px 10px; border-radius: 10px; background: var(--qa-surface-subtle); border: 1px solid var(--qa-border); }
.tb-step-no { width: 22px; height: 22px; border-radius: 7px; display: inline-flex; align-items: center; justify-content: center; flex-shrink: 0; font-size: 11px; font-weight: 800; color: var(--el-color-primary); background: rgba(99, 102, 241, 0.1); border: 1px solid rgba(99, 102, 241, 0.22); }
.tb-evidence-step > div { min-width: 0; }
.tb-evidence-step b { display: block; font-size: 12px; font-weight: 700; line-height: 1.5; color: var(--qa-text); }
.tb-evidence-step > div > span { display: block; margin-top: 1px; font-size: 11px; line-height: 1.6; color: var(--qa-muted); }
.tb-step-arrow { align-self: center; color: var(--qa-muted); font-size: 13px; flex-shrink: 0; }
.tb-evidence-grid { display: grid; grid-template-columns: minmax(0, 1.2fr) minmax(0, 1fr); gap: 16px; align-items: start; }
.tb-evidence-info h4 { margin: 0 0 6px; font-size: 12.5px; font-weight: 700; color: var(--qa-text); }
.tb-evidence-info ul { margin: 0; padding-left: 16px; display: flex; flex-direction: column; gap: 5px; font-size: 12px; line-height: 1.7; color: var(--qa-muted); }
.tb-evidence-info li b { color: var(--qa-text); }
.tb-evidence-actions { display: flex; flex-direction: column; gap: 8px; }
.tb-evidence-action { display: flex; align-items: center; justify-content: space-between; gap: 10px; flex-wrap: wrap; padding: 9px 11px; border: 1px solid var(--qa-border); border-radius: 10px; background: var(--qa-surface-subtle); }
.tb-evidence-action > div { flex: 1 1 220px; min-width: 0; }
.tb-evidence-action b { display: block; font-size: 12px; font-weight: 700; color: var(--qa-text); }
.tb-evidence-action span { display: block; margin-top: 1px; font-size: 11px; line-height: 1.6; color: var(--qa-muted); }
.tb-evidence-note { margin: 0; display: flex; align-items: flex-start; gap: 5px; font-size: 11px; line-height: 1.65; color: var(--qa-muted); }
.tb-evidence-note .el-icon { margin-top: 3px; flex-shrink: 0; }

.tb-notes { display: flex; align-items: flex-start; gap: 8px; margin-bottom: 11px; padding: 10px 12px; border-radius: 11px; border: 1px solid rgba(99, 102, 241, 0.2); background: rgba(99, 102, 241, 0.05); font-size: 11.5px; line-height: 1.7; color: var(--qa-muted); }
.tb-notes > .el-icon { margin-top: 3px; flex-shrink: 0; color: var(--el-color-primary); }
.tb-notes ul { margin: 0; padding-left: 16px; display: flex; flex-direction: column; gap: 2px; }
.tb-adapter-list { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 12px; align-items: start; }
.tb-adapter-card { min-width: 0; padding: 15px 16px; border: 1px solid var(--qa-border); border-radius: 14px; background: var(--qa-surface); box-shadow: var(--qa-shadow-sm); }
.tb-adapter-card.featured { grid-column: 1 / -1; border-color: rgba(99, 102, 241, 0.4); background-image: radial-gradient(620px 220px at 100% 0%, rgba(99, 102, 241, 0.1), transparent 70%); }
.tb-adapter-head { display: flex; align-items: flex-start; justify-content: space-between; gap: 10px; flex-wrap: wrap; margin-bottom: 8px; }
.tb-adapter-title-wrap { display: flex; align-items: flex-start; gap: 10px; flex: 1 1 300px; min-width: 0; }
.tb-adapter-heading { flex: 1; min-width: 0; }
.tb-adapter-head-actions { display: flex; align-items: center; gap: 6px; flex-wrap: wrap; }
.tb-adapter-head-actions :deep(.el-button + .el-button) { margin-left: 0; }
.tb-phase-pill { display: inline-flex; align-items: center; padding: 1px 7px; border-radius: 999px; font-size: 10px; font-weight: 700; color: var(--qa-muted); background: var(--qa-surface-subtle); border: 1px dashed var(--qa-border); white-space: nowrap; }
.tb-featured-pill { display: inline-flex; align-items: center; padding: 1px 7px; border-radius: 999px; font-size: 10px; font-weight: 700; color: #4338ca; background: rgba(99, 102, 241, 0.1); border: 1px solid rgba(99, 102, 241, 0.26); white-space: nowrap; }
.tb-jmeter-callout { display: flex; align-items: flex-start; gap: 8px; margin-bottom: 9px; padding: 9px 11px; border-radius: 10px; border: 1px solid rgba(245, 158, 11, 0.3); background: rgba(245, 158, 11, 0.07); color: #92400e; }
.tb-jmeter-callout > .el-icon { margin-top: 2px; flex-shrink: 0; }
.tb-jmeter-callout b { display: block; font-size: 12.5px; font-weight: 700; line-height: 1.55; }
.tb-jmeter-callout span { display: block; margin-top: 2px; font-size: 11.5px; line-height: 1.65; }
.tb-adapter-summary { margin: 0 0 9px; font-size: 12.5px; line-height: 1.7; color: var(--qa-muted); }
.tb-adapter-reuse { display: flex; align-items: center; gap: 5px; flex-wrap: wrap; margin-bottom: 9px; }
.tb-reuse-label { font-size: 10.5px; font-weight: 700; letter-spacing: 0.04em; color: var(--qa-muted); }
.tb-contract-grid { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 8px; margin-bottom: 9px; }
.tb-contract-grid.single { grid-template-columns: 1fr; }
.tb-contract-section { min-width: 0; padding: 8px 10px; border: 1px solid var(--qa-border); border-radius: 10px; background: var(--qa-surface-subtle); }
.tb-contract-section.danger { border-color: rgba(245, 158, 11, 0.3); background: rgba(245, 158, 11, 0.05); }
.tb-contract-title { display: flex; align-items: center; gap: 5px; margin-bottom: 5px; font-size: 11px; font-weight: 700; letter-spacing: 0.02em; color: var(--qa-text); }
.tb-contract-section.danger .tb-contract-title { color: #92400e; }
.tb-contract-items { margin: 0; padding: 0; list-style: none; display: flex; flex-direction: column; gap: 4px; }
.tb-contract-items li { display: flex; align-items: baseline; gap: 5px; flex-wrap: wrap; font-size: 11px; line-height: 1.65; color: var(--qa-muted); }
.tb-contract-details { border: 1px dashed var(--qa-border); border-radius: 9px; overflow: hidden; }
.tb-contract-details summary { display: flex; align-items: center; gap: 5px; padding: 7px 10px; cursor: pointer; list-style: none; font-size: 11.5px; font-weight: 600; color: var(--qa-muted); user-select: none; }
.tb-contract-details summary::-webkit-details-marker { display: none; }
.tb-contract-details summary::before { content: '▸'; font-size: 10px; transition: transform 0.15s ease; }
.tb-contract-details[open] summary::before { transform: rotate(90deg); }
.tb-contract-details summary span { margin-left: auto; font-family: var(--tb-mono); font-size: 10.5px; font-weight: 500; opacity: 0.85; }
.tb-contract-details summary:hover { color: var(--el-color-primary); }
.tb-json.wrapped{white-space:pre-wrap;overflow-wrap:anywhere}
.tb-json { margin: 0; padding: 10px 11px; border-top: 1px solid #1e293b; background: #0b1120; color: #e2e8f0; font-family: var(--tb-mono); font-size: 11px; line-height: 1.6; overflow: auto; max-height: 320px; white-space: pre; }
.tb-dev-note { margin-top: 12px; padding: 12px 14px; border: 1px dashed var(--qa-border); border-radius: 12px; background: var(--qa-surface-subtle); }
.tb-dev-title { display: flex; align-items: center; gap: 6px; margin-bottom: 5px; font-size: 12.5px; font-weight: 700; color: var(--qa-text); }
.tb-dev-steps { margin: 0; padding-left: 18px; display: flex; flex-direction: column; gap: 4px; font-size: 11.5px; line-height: 1.75; color: var(--qa-muted); }
.tb-dev-steps code { font-family: var(--tb-mono); font-size: 10.5px; color: var(--qa-text); background: var(--qa-surface); border: 1px solid var(--qa-border); border-radius: 4px; padding: 0 4px; }
.tb-foot { display: flex; align-items: center; justify-content: center; gap: 6px; flex-wrap: wrap; padding: 6px 0 4px; font-size: 11px; color: var(--qa-muted); text-align: center; }
.tb-foot code { font-family: var(--tb-mono); font-size: 10.5px; }
.tb-foot-dot { opacity: 0.5; }

/* dark mode */
html.dark .tb-hero { background-image: radial-gradient(620px 240px at 100% 0%, rgba(99, 102, 241, 0.2), transparent 72%); }
html.dark .tb-hero-stats { background: rgba(99, 102, 241, 0.12); border-color: rgba(129, 140, 248, 0.22); }
html.dark .tb-badge, html.dark .tb-count-pill { color: #c7d2fe; background: rgba(79, 70, 229, 0.22); border-color: rgba(129, 140, 248, 0.32); }
html.dark .tb-count-pill.reserved, html.dark .tb-status.is-reserved { color: #fcd34d; background: rgba(180, 83, 9, 0.2); border-color: rgba(251, 191, 36, 0.32); }
html.dark .tb-status.is-ready, html.dark .tb-mini-status.is-ready { color: #6ee7b7; background: rgba(6, 95, 70, 0.24); border-color: rgba(52, 211, 153, 0.3); }
html.dark .tb-status.is-beta { color: #c7d2fe; background: rgba(79, 70, 229, 0.24); border-color: rgba(129, 140, 248, 0.34); }
html.dark .tb-notice.warn { color: #fcd34d; background: rgba(180, 83, 9, 0.16); border-color: rgba(251, 191, 36, 0.28); }
html.dark .tb-notice.error { color: #fca5a5; background: rgba(185, 28, 28, 0.16); border-color: rgba(248, 113, 113, 0.3); }
html.dark .tb-state-icon { color: #c7d2fe; background: rgba(79, 70, 229, 0.24); border-color: rgba(129, 140, 248, 0.32); }
html.dark .tb-section-anchor, html.dark .tb-action-link:hover { color: #a5b4fc; }
html.dark .tb-card-icon { color: #a5b4fc; background: rgba(79, 70, 229, 0.22); border-color: rgba(129, 140, 248, 0.3); }
html.dark .tb-card-icon.tone-observability, html.dark .tb-log-entry-icon, html.dark .tb-card-icon.tone-scheduling, html.dark .tb-card-icon.tone-notification { color: #7dd3fc; background: rgba(3, 105, 161, 0.22); border-color: rgba(56, 189, 248, 0.28); }
html.dark .tb-card-icon.tone-data { color: #5eead4; background: rgba(13, 148, 136, 0.2); border-color: rgba(45, 212, 191, 0.28); }
html.dark .tb-card-icon.tone-evidence, html.dark .tb-card-icon.tone-performance { color: #fcd34d; background: rgba(180, 83, 9, 0.2); border-color: rgba(251, 191, 36, 0.28); }
html.dark .tb-card-icon.tone-collaboration, html.dark .tb-card-icon.tone-ci { color: #d8b4fe; background: rgba(126, 34, 206, 0.2); border-color: rgba(192, 132, 252, 0.3); }
html.dark .tb-log-entry-icon.accent { color: #a5b4fc; background: rgba(79, 70, 229, 0.22); border-color: rgba(129, 140, 248, 0.3); }
html.dark .tb-action-link { background: var(--qa-surface-subtle); }
html.dark .tb-action-link.primary { background: #4f46e5; color: #fff; }
html.dark .tb-card-key code, html.dark .tb-dev-steps code { color: #a5b4fc; }
html.dark .tb-notes { background: rgba(99, 102, 241, 0.1); border-color: rgba(129, 140, 248, 0.22); }
html.dark .tb-adapter-card.featured { border-color: rgba(129, 140, 248, 0.42); background-image: radial-gradient(620px 220px at 100% 0%, rgba(99, 102, 241, 0.18), transparent 70%); }
html.dark .tb-featured-pill { color: #c7d2fe; background: rgba(79, 70, 229, 0.24); border-color: rgba(129, 140, 248, 0.34); }
html.dark .tb-jmeter-callout { color: #fcd34d; background: rgba(180, 83, 9, 0.16); border-color: rgba(251, 191, 36, 0.3); }
html.dark .tb-contract-section.danger .tb-contract-title { color: #fcd34d; }
html.dark .tb-contract-details summary:hover { color: #a5b4fc; }

@media (max-width: 1060px) {
  .tb-evidence-grid { grid-template-columns: 1fr; }
  .tb-log-card { grid-template-columns: 1fr; }
  .tb-log-main { border-right: 0; border-bottom: 1px solid var(--qa-border); }
}
@media (max-width: 860px) {
  .tb-component-grid { grid-template-columns: 1fr; }
  .tb-adapter-list { grid-template-columns: 1fr; }
  .tb-loading { grid-template-columns: 1fr; }
  .tb-hero { padding: 18px 16px; }
  .tb-hero-side { align-items: flex-start; }
  .tb-hero-actions { justify-content: flex-start; }
  .tb-step-arrow { display: none; }
  .tb-evidence-step { flex-basis: 100%; }
}
@media (max-width: 540px) {
  .tb-title { font-size: 22px; }
  .tb-hero-stats { gap: 12px; padding: 8px 11px; }
  .tb-hero-stat { min-width: 56px; }
  .tb-card-foot .tb-action-link { flex: 1 1 auto; justify-content: center; }
  .tb-contract-grid { grid-template-columns: 1fr; }
  .tb-evidence-card { padding: 13px 12px; }
  .tb-section { scroll-margin-top: 60px; }
  .tb-section-hint { white-space: normal; }
  .tb-adapter-head-actions { width: 100%; }
  .tb-adapter-head-actions :deep(.el-button) { flex: 1 1 auto; }
}
</style>
