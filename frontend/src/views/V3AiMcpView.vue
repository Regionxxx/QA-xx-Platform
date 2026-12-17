<template>
  <div class="ai-mcp-page">
    <!-- ============================== Hero ============================== -->
    <section class="hero" aria-label="AI 协作概览">
      <div class="hero-art" aria-hidden="true"></div>
      <div class="hero-main">
        <div class="hero-kicker">
          <span class="hero-kicker-icon"><el-icon :size="14"><MagicStick /></el-icon></span>
          <span>AI 协作</span>
          <span class="kicker-sep">/</span>
          <span class="kicker-project">{{ currentProjectName || '未选择项目' }}</span>
        </div>
        <div class="hero-title-row">
          <h1 class="hero-title">AI 协作</h1>
          <span class="hero-badge primary"><el-icon :size="13"><Lock /></el-icon>提案制 · 人工审批 · 只增不改</span>
        </div>
        <p class="hero-desc">
          让外部 AI 通过 MCP 只读了解接口、用例与运行结果，并以提案方式提交新用例草案。提案不会直接生效：先由管理员或项目负责人审阅需求、风险、节点与数据，人工批准后仅追加 1 条新用例，不改动任何既有接口与用例。
        </p>
        <div class="hero-badges">
          <span class="hero-badge"><el-icon :size="13"><Connection /></el-icon>MCP stdio · JSON-RPC 2.0</span>
          <span class="hero-badge"><el-icon :size="13"><View /></el-icon>只读工具 + 提交提案</span>
          <span class="hero-badge"><el-icon :size="13"><MagicStick /></el-icon>离线演示（非大模型）</span>
        </div>
        <div v-if="pid" class="hero-summary">
          <el-icon class="hs-icon"><Tickets /></el-icon>
          <template v-if="listLoading && !listLoaded">正在读取提案收件箱…</template>
          <template v-else-if="listError && !listLoaded">提案收件箱暂不可用：{{ listError }}</template>
          <template v-else>
            <span>收件箱共 <b>{{ proposals.length }}</b> 条提案</span>
            <span class="hs-sep">·</span>
            <span class="hs-pending">待审批 <b>{{ pendingCount }}</b></span>
            <span class="hs-sep">·</span>
            <span>已应用 <b>{{ appliedCount }}</b></span>
            <span class="hs-sep">·</span>
            <span>已驳回 <b>{{ rejectedCount }}</b></span>
          </template>
        </div>
      </div>
      <div class="hero-side">
        <el-button type="primary" @click="accessOpen=true">MCP 接入与规则</el-button>
        <div class="hero-user">
          <span class="hero-avatar">{{ (appStore.user?.username || 'Q').slice(0, 1).toUpperCase() }}</span>
          <div class="hero-user-text">
            <div class="hero-user-name">{{ appStore.user?.username || '未登录' }}</div>
            <div class="hero-user-role"><el-icon :size="11"><Lock /></el-icon>{{ accessLabel }}</div>
          </div>
        </div>
        <el-button :icon="Refresh" :loading="refreshing" :disabled="!pid || refreshing" @click="refreshAll">刷新</el-button>
      </div>
    </section>

    <!-- ============================== Safety guardrails ============================== -->


    <!-- ============================== No project ============================== -->
    <div v-if="!pid" class="state-card no-project-state">
      <div class="state-icon"><el-icon :size="26"><FolderOpened /></el-icon></div>
      <h3 class="state-title">请先选择项目</h3>
      <p class="state-desc">提案收件箱、MCP 接入与工具清单都按项目隔离。请在页面顶部的项目选择器中选择项目；若还没有项目，可先前往项目管理创建。</p>
      <div class="state-actions">
        <el-button type="primary" :icon="FolderOpened" @click="router.push('/projects')">前往项目管理</el-button>
      </div>
    </div>

    <template v-else>
      <div class="main-grid">
        <div class="main-col">
          <!-- ============================== Demo proposal ============================== -->
          <section ref="demoPanelEl" class="panel demo-card" aria-label="生成演示提案">
            <div class="panel-head">
              <div class="panel-head-main">
                <div class="panel-title-row">
                  <span class="panel-icon indigo"><el-icon :size="18"><MagicStick /></el-icon></span>
                  <div>
                    <div class="panel-kicker">DEMO PROPOSAL</div>
                    <h3 class="panel-title">演示提案：说需求，生成新用例草案</h3>
                  </div>
                </div>
                <p class="panel-desc">离线演示不会调用任何大模型：它只克隆一条既有用例作为副本，提交到提案收件箱；在你批准前，不会写入或改动工作区。</p>
              </div>
              <span class="soft-pill"><el-icon :size="12"><InfoFilled /></el-icon>离线演示 · 非大模型</span>
            </div>

            <div class="demo-body">
              <div class="field">
                <div class="field-head">
                  <label class="field-label">需求描述</label>
                  <span class="field-hint">真实 AI 由外部 MCP 客户端接入后按需求拆解；这里仅做离线占位演示</span>
                </div>
                <el-input
                  v-model="demoRequirement"
                  type="textarea"
                  :rows="3"
                  maxlength="1000"
                  show-word-limit
                  :disabled="demoSubmitting || !appStore.canWriteAsset"
                  aria-label="需求描述"
                  placeholder="例如：基于会员订阅全链路，生成一条新的支付回查用例，保留原用例不动"
                />
              </div>
              <div class="demo-options">
                <div class="field">
                  <div class="field-head">
                    <label class="field-label">基准用例（可选）</label>
                    <span class="field-hint">草案会克隆该用例的编排与数据</span>
                  </div>
                  <el-select
                    v-model="demoBaseCaseId"
                    clearable
                    filterable
                    :loading="casesLoading"
                    :disabled="demoSubmitting || !appStore.canWriteAsset"
                    placeholder="不指定则自动选择演示用例"
                    aria-label="基准用例（可选）"
                  >
                    <el-option v-for="c in baseCaseOptions" :key="c.id" :label="c.title + '（' + c.id + '）'" :value="c.id" />
                  </el-select>
                  <div v-if="casesError" class="field-error">
                    <el-icon><WarningFilled /></el-icon>
                    <span>{{ casesError }}</span>
                    <el-button link type="primary" size="small" @click="loadBaseCases(false)">重试</el-button>
                  </div>
                  <div v-else-if="casesLoaded && !baseCaseOptions.length" class="field-hint">当前项目暂无可选既有用例，可不指定基准用例直接生成。</div>
                </div>
                <div class="field">
                  <div class="field-head">
                    <label class="field-label">提案标题（可选）</label>
                    <span class="field-hint">留空由服务端生成</span>
                  </div>
                  <el-input
                    v-model="demoTitle"
                    maxlength="80"
                    :disabled="demoSubmitting || !appStore.canWriteAsset"
                    aria-label="提案标题（可选）"
                    placeholder="例如：支付回查用例（AI 草案）"
                  />
                </div>
              </div>
              <div v-if="!appStore.canWriteAsset" class="perm-note">
                <el-icon><Lock /></el-icon>
                <span>当前账号为只读角色：可以查看提案与详情，但不能生成演示提案。</span>
              </div>
              <div v-if="demoError" class="inline-error">
                <el-icon><WarningFilled /></el-icon>
                <div class="inline-error-body"><div>生成演示提案失败：{{ demoError }}</div></div>
                <el-button text size="small" @click="demoError = ''">关闭</el-button>
              </div>
              <div class="demo-foot">
                <div class="demo-note">
                  <el-icon><Lock /></el-icon>
                  <span>生成后进入“待审批”，不会改动既有用例；真实 AI 请通过右侧 MCP 接入提交自定义草案。</span>
                </div>
                <el-button
                  type="primary"
                  :icon="MagicStick"
                  :loading="demoSubmitting"
                  :disabled="!appStore.canWriteAsset || demoSubmitting || !demoRequirement.trim()"
                  @click="submitDemo"
                >生成演示提案（离线演示，非大模型）</el-button>
              </div>
            </div>
          </section>

          <!-- ============================== Proposal inbox ============================== -->
          <section class="panel inbox-card" aria-label="提案收件箱">
            <div class="panel-head">
              <div class="panel-head-main">
                <div class="panel-title-row">
                  <span class="panel-icon amber"><el-icon :size="18"><Tickets /></el-icon></span>
                  <div>
                    <div class="panel-kicker">PROPOSAL INBOX</div>
                    <h3 class="panel-title">提案收件箱<span class="title-count">{{ proposals.length }}</span></h3>
                  </div>
                </div>
                <p class="panel-desc">审阅来自 MCP、离线演示或 API 的新用例草案；每条提案都保留需求原文、风险提示、校验结果与审计记录。</p>
              </div>
              <el-button :icon="Refresh" :loading="listLoading" :disabled="listLoading" @click="loadProposals()">刷新列表</el-button>
            </div>

            <div v-if="lastApplied" class="applied-banner">
              <div class="applied-icon"><el-icon :size="20"><CircleCheckFilled /></el-icon></div>
              <div class="applied-main">
                <div class="applied-title">提案 #{{ lastApplied.proposalId }} 已应用：仅追加 1 条新用例</div>
                <div class="applied-desc">
                  {{ lastApplied.caseId ? '新用例 ' + lastApplied.caseId + ' 已写入工作区' : '新用例已写入工作区' }}；原有接口与用例均未改动，审批记录与应用前快照已留存。
                  <template v-if="storeReloadError"> {{ storeReloadError }}</template>
                </div>
                <div class="applied-actions">
                  <el-button
                    type="primary"
                    size="small"
                    :icon="Connection"
                    :loading="navigating"
                    :disabled="!lastApplied.caseId || postApplyBusy || navigating"
                    @click="openOrchestration(lastApplied.caseId)"
                  >打开新用例编排</el-button>
                  <el-button size="small" text @click="openDetail(lastApplied.proposalId)">查看提案</el-button>
                  <span v-if="postApplyBusy" class="applied-busy"><el-icon class="is-loading"><Loading /></el-icon>正在刷新提案与编排缓存…</span>
                </div>
              </div>
              <el-button text circle size="small" :icon="Close" aria-label="关闭成功提示" @click="lastApplied = null" />
            </div>

            <el-input v-if="proposals.length" v-model="proposalSearch" placeholder="搜索提案标题、需求或提案人" clearable/>
            <div class="inbox-toolbar">
              <div class="filter-tabs" role="tablist" aria-label="按状态筛选提案">
                <button
                  v-for="tab in filterTabs"
                  :key="tab.value || 'all'"
                  type="button"
                  role="tab"
                  class="filter-tab"
                  :class="{ active: statusFilter === tab.value }"
                  :aria-selected="statusFilter === tab.value"
                  @click="statusFilter = tab.value"
                >
                  {{ tab.label }}
                  <span class="tab-count" :class="{ hot: tab.value === 'pending' && tab.count > 0 }">{{ tab.count }}</span>
                </button>
              </div>
              <span class="toolbar-summary">显示 <b>{{ filteredProposals.length }}</b> / {{ proposals.length }} 条</span>
            </div>

            <!-- error, first load failed -->
            <div v-if="listError && !listLoaded" class="state-card compact">
              <div class="state-icon error"><el-icon :size="26"><WarningFilled /></el-icon></div>
              <h3 class="state-title">提案收件箱加载失败</h3>
              <p class="state-desc">{{ listError }}</p>
              <div class="state-actions">
                <el-button type="primary" :icon="Refresh" :loading="listLoading" @click="loadProposals()">重新加载</el-button>
              </div>
            </div>

            <!-- skeleton -->
            <div v-else-if="listLoading && !listLoaded" class="inbox-skeleton" aria-busy="true" aria-label="提案列表加载中">
              <div v-for="i in 3" :key="i" class="skeleton-row"><el-skeleton :rows="2" animated /></div>
            </div>

            <template v-else>
              <div v-if="listError" class="inline-error list-error">
                <el-icon><WarningFilled /></el-icon>
                <div class="inline-error-body"><div>提案列表刷新失败：{{ listError }}</div></div>
                <el-button size="small" text :icon="Refresh" :loading="listLoading" @click="loadProposals()">重试</el-button>
              </div>

              <!-- empty inbox -->
              <div v-if="!proposals.length" class="state-card compact">
                <div class="state-icon"><el-icon :size="26"><Tickets /></el-icon></div>
                <h3 class="state-title">收件箱还是空的</h3>
                <p class="state-desc">外部 AI 可通过 MCP 提交新用例提案；也可以先用上方离线演示生成一条草案（仅克隆现有用例副本，非大模型）。批准前不会改动任何既有资产。</p>
                <div class="state-actions">
                  <el-button v-if="appStore.canWriteAsset" type="primary" :icon="MagicStick" @click="focusDemo">用离线演示生成一条</el-button>
                  <el-button :icon="Refresh" :loading="listLoading" @click="loadProposals()">刷新</el-button>
                </div>
              </div>

              <!-- empty filtered -->
              <div v-else-if="!filteredProposals.length" class="state-card compact">
                <div class="state-icon"><el-icon :size="26"><Tickets /></el-icon></div>
                <h3 class="state-title">没有符合筛选条件的提案</h3>
                <p class="state-desc">当前筛选为“{{ statusText(statusFilter) }}”，收件箱共有 {{ proposals.length }} 条提案。切换状态或查看全部提案。</p>
                <div class="state-actions">
                  <el-button type="primary" @click="statusFilter = '';proposalSearch=''">查看全部提案</el-button>
                </div>
              </div>

              <!-- list -->
              <div v-else class="proposal-list" style="max-height:65vh;overflow:auto">
                <article
                  v-for="p in filteredProposals"
                  :key="p.id"
                  class="proposal-item"
                  :class="'st-' + p.status"
                  role="button"
                  tabindex="0"
                  :aria-label="'查看提案 #' + p.id + '：' + (p.title || '未命名提案')"
                  @click="openDetail(p.id, p)"
                  @keydown.enter.prevent="openDetail(p.id, p)"
                  @keydown.space.prevent="openDetail(p.id, p)"
                >
                  <div class="pi-main">
                    <div class="pi-top">
                      <span class="pi-id">#{{ p.id }}</span>
                      <span class="v3-status-pill" :class="statusPill(p.status)">{{ statusText(p.status) }}</span>
                      <span class="source-chip" :class="sourceClass(p.source)">
                        <el-icon v-if="p.source === 'mcp'" :size="11"><Connection /></el-icon>{{ sourceLabel(p.source) }}
                      </span>
                      <span class="pi-time"><el-icon :size="12"><Clock /></el-icon>{{ formatDateTime(p.created_at) }}</span>
                    </div>
                    <h4 class="pi-title">{{ p.title || '未命名提案' }}</h4>
                    <p class="pi-req">{{ p.requirement || '未填写需求原文' }}</p>
                    <div class="pi-meta">
                      <span class="pi-meta-item"><el-icon :size="13"><FolderOpened /></el-icon>基于：{{ baseCaseBrief(p.base_case_id) }}</span>
                      <span class="pi-meta-item"><el-icon :size="13"><User /></el-icon>{{ p.created_by_name || '未知提案人' }}</span>
                      <span class="pi-meta-item"><el-icon :size="13"><Connection /></el-icon>{{ nodeCount(p) }} 节点 · {{ edgeCount(p) }} 连线 · {{ rowCount(p) }} 行数据</span>
                      <span v-if="p.reviewed_by_name" class="pi-meta-item"><el-icon :size="13"><Finished /></el-icon>{{ p.status === 'applied' ? '审批' : '驳回' }}：{{ p.reviewed_by_name }}</span>
                    </div>
                  </div>
                  <div class="pi-side">
                    <span class="pi-view-link">查看详情<el-icon :size="13"><ArrowRight /></el-icon></span>
                  </div>
                </article>
              </div>
            </template>
          </section>
        </div>

        <!-- ============================== MCP access card ============================== -->
        <el-drawer v-model="accessOpen" title="MCP 接入与规则" size="min(540px, 96vw)" append-to-body>
        <aside class="side-col" aria-label="MCP 接入">
          <section class="panel mcp-card">
            <div class="mcp-head">
              <div class="panel-title-row">
                <span class="panel-icon sky"><el-icon :size="18"><Connection /></el-icon></span>
                <div>
                  <div class="panel-kicker">MCP ACCESS</div>
                  <h3 class="panel-title">MCP 接入</h3>
                </div>
              </div>
              <span class="manifest-state" :class="manifestLoading ? 'loading' : manifestError ? 'err' : manifestLoaded ? 'ok' : ''">
                <span class="state-dot"></span>{{ manifestLoading ? '读取 manifest…' : manifestError ? (manifestLoaded ? 'manifest 刷新失败' : 'manifest 不可用') : manifestLoaded ? 'manifest 已同步' : '未加载' }}
              </span>
            </div>
            <p class="mcp-lead">把 MCP 客户端（Claude Desktop / Cursor 等）接入当前项目：AI 先只读了解工作区，再以提案方式提交新用例草案。</p>

            <div class="mcp-safety">
              <div class="ms-title"><el-icon :size="14"><Lock /></el-icon>安全声明</div>
              <p class="ms-text">外部 AI 只能读取 + 提交提案，不能批准 / 驳回 / 删除。没有 apply、approve、delete、update 既有资产的工具；审批只在 AI 协作页由人工完成。</p>
              <div v-if="safetyFlags.length" class="safety-flags">
                <span v-for="f in safetyFlags" :key="f.label" class="safety-flag" :class="'tone-' + f.tone">{{ f.label }}：{{ f.value }}</span>
              </div>
              <div v-if="safetyApprovalText" class="ms-approval">
                <el-icon :size="12"><UserFilled /></el-icon><span>审批要求：{{ safetyApprovalText }}</span>
              </div>
            </div>

            <div v-if="manifestError" class="inline-error mcp-error">
              <el-icon><WarningFilled /></el-icon>
              <div class="inline-error-body">
                <div>读取 manifest 失败：{{ manifestError }}</div>
                <div class="inline-error-hint">{{ manifestLoaded ? '当前展示的是上次成功读取的清单。' : '启动命令仍按默认值展示；工具清单与服务端护栏需 manifest 可用后显示。' }}</div>
              </div>
              <el-button size="small" text :icon="Refresh" :loading="manifestLoading" @click="loadManifest()">重试</el-button>
            </div>

            <div class="mcp-block">
              <div class="block-head">
                <span class="block-title"><el-icon><Promotion /></el-icon>启动命令（PowerShell）</span>
                <el-button size="small" text :icon="CopyDocument" @click="copyText(startCommand, '启动命令')">复制命令</el-button>
              </div>
              <pre class="code-block mcp-command">{{ startCommand }}</pre>
              <div class="env-table">
                <div class="env-row"><span class="env-key v3-mono">QA_API_BASE</span><span class="env-val">{{ commandApiBase }}</span></div>
                <div class="env-row"><span class="env-key v3-mono">QA_TOKEN</span><span class="env-val">&lt;管理员或测试人员 JWT&gt;</span></div>
                <div class="env-row"><span class="env-key v3-mono">QA_PROJECT_ID</span><span class="env-val">{{ commandProjectId }}</span></div>
              </div>
              <div class="mcp-tip"><el-icon><InfoFilled /></el-icon><span>QA_TOKEN 可直接复用浏览器 localStorage 中的 qa_token；脚本路径与 JWT 请按实际环境替换，勿提交到版本库。</span></div>
            </div>

            <div class="mcp-block">
              <div class="block-head">
                <span class="block-title"><el-icon><Key /></el-icon>工具清单</span>
                <span v-if="tools.length" class="tools-summary">{{ toolsSummary }}</span>
              </div>
              <ul v-if="tools.length" class="tool-list">
                <li v-for="t in tools" :key="t.name" class="tool-item">
                  <div class="tool-top">
                    <span class="tool-name v3-mono">{{ t.name }}</span>
                    <span class="tool-kind" :class="'kind-' + toolKind(t).tone">{{ toolKind(t).label }}</span>
                  </div>
                  <p class="tool-desc">{{ t.description || '暂无说明' }}</p>
                </li>
              </ul>
              <div v-else class="tool-empty">
                {{ manifestLoading ? '正在读取工具清单…' : manifestError ? 'manifest 不可用，暂时无法展示工具清单。' : manifestLoaded ? 'manifest 未返回任何工具。' : '工具清单待加载。' }}
              </div>
              <div v-if="limitItems.length" class="limits-line">
                <span class="limits-k">服务端限制</span>
                <span v-for="li in limitItems" :key="li.label" class="limit-chip">{{ li.label }} ≤ {{ li.value }}</span>
              </div>
              <div class="mcp-tip"><el-icon><Lock /></el-icon><span>外部 AI 只能读取 + 提交提案，不能批准 / 驳回 / 删除，也没有修改既有接口或用例的工具。</span></div>
            </div>

            <div class="mcp-block">
              <div class="block-head">
                <span class="block-title"><el-icon><Document /></el-icon>mcpServers 配置示例</span>
                <el-button size="small" text @click="configOpen = !configOpen">
                  <el-icon class="toggle-icon" :class="{ open: configOpen }"><ArrowRight /></el-icon>{{ configOpen ? '收起' : '展开' }}
                </el-button>
              </div>
              <div v-if="configOpen" class="config-wrap">
                <pre class="code-block mcp-json">{{ mcpConfigJson }}</pre>
                <div class="config-actions">
                  <el-button size="small" :icon="CopyDocument" @click="copyText(mcpConfigJson, 'mcpServers 配置')">复制 JSON</el-button>
                  <span class="config-hint">args 中脚本路径按实际仓库位置调整；Token 请替换为真实 JWT。</span>
                </div>
              </div>
            </div>

            <div v-if="manifestGuardrails.length || manifestSafetyNotes.length" class="mcp-guardrails">
              <div class="mg-title"><el-icon :size="13"><Finished /></el-icon>服务端护栏（manifest）</div>
              <ul class="mg-list">
                <li v-for="(g, i) in manifestGuardrails" :key="'guard-' + i">{{ g }}</li>
                <li v-for="(n, i) in manifestSafetyNotes" :key="'note-' + i">{{ n }}</li>
              </ul>
            </div>
          </section>
    <section class="guard-section" aria-label="安全护栏">
      <div class="section-head">
        <div class="section-head-main">
          <span class="section-kicker">SAFETY GUARDRAILS</span>
          <h2 class="section-title">安全护栏</h2>
        </div>
        <span class="section-meta"><el-icon :size="13"><Lock /></el-icon>安全规则写入 manifest 并由服务端强制，不依赖提示词</span>
      </div>
      <div class="guard-grid" style="grid-template-columns:1fr">
        <article v-for="(g, idx) in GUARDRAILS" :key="g.title" class="guard-card">
          <div class="guard-top">
            <span class="guard-icon" :class="'tone-' + g.tone"><el-icon :size="18"><component :is="g.icon" /></el-icon></span>
            <span class="guard-index">0{{ idx + 1 }}</span>
          </div>
          <div class="guard-title">{{ g.title }}</div>
          <p class="guard-desc">{{ g.desc }}</p>
          <span class="guard-tag">{{ g.tag }}</span>
        </article>
      </div>
    </section>
        </aside>
        </el-drawer>
      </div>
    </template>

    <!-- ============================== Proposal detail drawer ============================== -->
    <el-drawer
      v-model="detailVisible"
      class="ai-mcp-detail-drawer"
      size="min(800px, 96vw)"
      :title="detail?.title || '提案详情'"
      :close-on-click-modal="!approving && !rejecting"
      :close-on-press-escape="!approving && !rejecting"
      :show-close="!approving && !rejecting"
      @closed="onDetailClosed"
    >
      <template #header>
        <div class="drawer-head">
          <div class="dh-top">
            <span class="dh-id">提案 #{{ detail?.id ?? detailId ?? '—' }}</span>
            <span v-if="detail" class="v3-status-pill" :class="statusPill(detail.status)">{{ statusText(detail.status) }}</span>
            <span v-if="detail" class="source-chip" :class="sourceClass(detail.source)">{{ sourceLabel(detail.source) }}</span>
            <span v-if="detailLoading" class="dh-sync"><el-icon class="is-loading"><Loading /></el-icon>同步最新详情</span>
          </div>
          <div class="dh-title">{{ detail?.title || (detailError ? '提案详情加载失败' : '提案详情') }}</div>
        </div>
      </template>

      <div class="drawer-body">
        <!-- initial loading (no cached seed) -->
        <div v-if="detailLoading && !detail" class="drawer-loading" aria-busy="true" aria-label="提案详情加载中">
          <div class="d-section"><el-skeleton :rows="4" animated /></div>
          <div class="d-section"><el-skeleton :rows="5" animated /></div>
          <div class="d-section"><el-skeleton :rows="6" animated /></div>
        </div>

        <!-- load failed, no data -->
        <div v-else-if="detailError && !detail" class="state-card compact">
          <div class="state-icon error"><el-icon :size="26"><WarningFilled /></el-icon></div>
          <h3 class="state-title">提案详情加载失败</h3>
          <p class="state-desc">{{ detailError }}</p>
          <div class="state-actions">
            <el-button type="primary" :icon="Refresh" :loading="detailLoading" @click="retryDetail">重新加载</el-button>
            <el-button @click="detailVisible = false">关闭</el-button>
          </div>
        </div>

        <template v-else-if="detail">
          <div v-if="detailError" class="inline-error">
            <el-icon><WarningFilled /></el-icon>
            <div class="inline-error-body"><div>详情同步失败：{{ detailError }}（当前显示列表缓存，可能不是最新状态）</div></div>
            <el-button size="small" text :icon="Refresh" :loading="detailLoading" @click="retryDetail">重试</el-button>
          </div>
          <div v-if="actionError && !approveVisible && !rejectVisible" class="inline-error">
            <el-icon><WarningFilled /></el-icon>
            <div class="inline-error-body"><div>{{ actionError }}</div></div>
            <el-button size="small" text @click="actionError = ''">关闭</el-button>
          </div>

          <!-- applied result -->
          <div v-if="detail.status === 'applied'" class="applied-result">
            <el-icon class="ar-icon" :size="22"><CircleCheckFilled /></el-icon>
            <div class="ar-main">
              <div class="ar-title">{{ justApplied ? '批准成功：已应用提案，仅追加 1 条新用例' : '该提案已应用：仅追加 1 条新用例' }}</div>
              <div class="ar-desc">
                新用例 <span class="mono-chip">{{ detail.applied_case_id || '（ID 待刷新）' }}</span> 已写入工作区；原有接口与用例均未改动，审批记录与应用前快照已留存。
                <template v-if="storeReloadError"> {{ storeReloadError }}</template>
              </div>
              <div class="ar-actions">
                <el-button
                  type="primary"
                  size="small"
                  :icon="Connection"
                  :loading="navigating"
                  :disabled="!appliedCaseId || approving || postApplyBusy || navigating"
                  @click="openOrchestration(appliedCaseId)"
                >打开新用例编排</el-button>
                <span v-if="postApplyBusy" class="ar-busy"><el-icon class="is-loading"><Loading /></el-icon>正在刷新提案与编排缓存…</span>
                <span v-else-if="!appliedCaseId" class="ar-warn">未获取到新用例 ID，请点击详情刷新后重试。</span>
              </div>
            </div>
          </div>

          <section class="d-section" v-if="detailNodes.length">
            <strong>流程预览 · {{detailNodes.length}} 个节点</strong>
            <div class="flow-lines">
              <span v-for="edge in detailEdgeViews" :key="edge.key">{{edge.from}} → {{edge.to}}</span>
              <span v-if="!detailEdgeViews.length" v-for="n in detailNodes" :key="n.id">{{n.alias}}</span>
            </div>
          </section>
          <!-- requirement -->
          <section class="d-section">
            <div class="d-section-head">
              <span class="d-label">需求原文</span>
              <span class="d-hint">提案人：{{ detail.created_by_name || '—' }} · {{ formatDateTime(detail.created_at) }}</span>
            </div>
            <p v-if="detail.requirement" class="req-quote">{{ detail.requirement }}</p>
            <p v-else class="req-empty">提案未提供需求原文，请结合标题、草案内容与风险提示审阅。</p>
          </section>

          <!-- risk notes -->
          <section class="d-section risk-section">
            <div class="d-section-head">
              <span class="d-label">风险提示</span>
              <span class="d-hint">人工审阅要点</span>
            </div>
            <div v-if="detail.risk_notes" class="risk-text">
              <el-icon :size="15"><WarningFilled /></el-icon>
              <span>{{ detail.risk_notes }}</span>
            </div>
            <p v-else class="risk-empty">提案未附带额外风险提示，请结合下方节点、连线、数据行与校验结果人工审阅。</p>
          </section>

          <!-- server validation -->
          <section v-if="validationView.present" class="d-section">
            <div class="d-section-head">
              <span class="d-label">服务端校验</span>
              <span class="d-hint">schema · 接口引用 · DAG · 数据上限</span>
            </div>
            <div v-if="validationView.errors.length" class="val-box error">
              <el-icon><CircleClose /></el-icon>
              <div>
                <div class="val-box-title">校验错误（errors）</div>
                <ul class="val-list"><li v-for="(item, i) in validationView.errors" :key="'err-' + i">{{ item }}</li></ul>
              </div>
            </div>
            <div v-if="validationView.warnings.length" class="val-box warn">
              <el-icon><WarningFilled /></el-icon>
              <div>
                <div class="val-box-title">校验警告（warnings）</div>
                <ul class="val-list"><li v-for="(item, i) in validationView.warnings" :key="'warn-' + i">{{ item }}</li></ul>
              </div>
            </div>
            <div v-if="validationView.dropped.length" class="val-box warn">
              <el-icon><WarningFilled /></el-icon>
              <div>
                <div class="val-box-title">已丢弃的未知字段（dropped_fields）</div>
                <ul class="val-list"><li v-for="(item, i) in validationView.dropped" :key="'drop-' + i">{{ item }}</li></ul>
              </div>
            </div>
            <div v-if="validationView.normalizations.length" class="val-box info">
              <el-icon><InfoFilled /></el-icon>
              <div>
                <div class="val-box-title">服务端已规范化（normalizations）</div>
                <ul class="val-list"><li v-for="(item, i) in validationView.normalizations" :key="'norm-' + i">{{ item }}</li></ul>
              </div>
            </div>
            <div
              v-if="!validationView.errors.length && !validationView.warnings.length && !validationView.dropped.length && !validationView.normalizations.length && validationView.ok !== false"
              class="val-box ok"
            >
              <el-icon><CircleCheck /></el-icon>
              <div>校验通过：未返回 warnings、丢弃字段或错误。</div>
            </div>
          </section>

          <!-- append-only declaration -->
          <div class="append-note">
            <el-icon class="append-icon" :size="18"><Lock /></el-icon>
            <div class="append-body">
              <div class="append-title">“仅追加”安全声明</div>
              <p class="append-text">
                批准后只会向工作区追加 <b>1 条新用例</b>，不修改、不删除任何既有接口、用例与数据<template v-if="detail.base_case_id">；基准用例 <b>{{ baseCaseText(detail.base_case_id) }}</b> 保持原样</template>。应用前服务端会重新校验接口存在、DAG 无环、别名唯一与数据行上限；校验失败不会应用。
              </p>
              <ul v-if="detailSafetyNotes.length" class="append-list">
                <li v-for="(n, i) in detailSafetyNotes" :key="'sn-' + i">{{ n }}</li>
              </ul>
            </div>
          </div>

          <!-- proposed case preview -->
          <article class="case-preview" aria-label="新用例草案预览">
            <div class="cp-head">
              <div class="cp-kicker-row">
                <span class="cp-kicker">NEW CASE DRAFT · 新用例草案</span>
                <span class="cp-state" :class="'st-' + detail.status">{{ detail.status === 'pending' ? '待审批 · 尚未写入' : detail.status === 'applied' ? '已应用' : '已驳回 · 未写入' }}</span>
              </div>
              <h4 class="cp-title">{{ proposedCase.title || '（未命名用例）' }}</h4>
              <div class="cp-tags">
                <span v-if="proposedCase.priority" class="v3-prio" :class="prioClass(proposedCase.priority)">{{ proposedCase.priority }}</span>
                <span class="v3-tag cp-tag"><el-icon :size="12"><FolderOpened /></el-icon>{{ proposedModuleLabel }}</span>
                <span v-for="tag in detailTags" :key="tag" class="v3-tag">#{{ tag }}</span>
              </div>
              <p class="cp-desc">{{ proposedCase.description || '未填写用例描述' }}</p>
            </div>

            <div class="cp-body">
              <div class="cp-stats">
                <div class="cp-stat"><div class="cp-stat-num">{{ detailNodeViews.length }}</div><div class="cp-stat-label">节点</div></div>
                <div class="cp-stat"><div class="cp-stat-num">{{ detailEdgeViews.length }}</div><div class="cp-stat-label">连线</div></div>
                <div class="cp-stat"><div class="cp-stat-num">{{ detailRowViews.length }}</div><div class="cp-stat-label">数据行</div></div>
                <div class="cp-stat"><div class="cp-stat-num">{{ enabledRowCount }}</div><div class="cp-stat-label">启用行</div></div>
              </div>

              <!-- nodes -->
              <div class="preview-block">
                <div class="preview-block-head">
                  <span class="pb-title"><el-icon><Connection /></el-icon>节点列表</span>
                  <span class="pb-sub">数据模式：{{ datasetModeLabel }} · 延时 / 重试 / 预期失败</span>
                </div>
                <div v-if="!detailNodeViews.length" class="pb-empty">草案未包含编排节点（orchestration.nodes 为空）。</div>
                <div v-else class="node-list">
                  <div
                    v-for="nv in detailNodeViews"
                    :key="nv.key"
                    class="node-item"
                    :class="{ 'is-off': nv.disabled, 'is-missing': nv.missing }"
                  >
                    <span class="node-seq">{{ nv.index }}</span>
                    <div class="node-body">
                      <div class="node-line">
                        <span class="node-alias v3-mono">{{ nv.alias }}</span>
                        <el-icon class="node-arrow" :size="13"><Right /></el-icon>
                        <span class="node-op" :title="nv.tooltip">{{ nv.opName }}</span>
                        <span v-if="nv.method" class="v3-method" :class="'m-' + nv.method.toLowerCase()">{{ nv.method }}</span>
                        <span v-if="nv.missing" class="mini-warn">接口未找到</span>
                        <span v-if="nv.disabled" class="mini-muted">已禁用</span>
                      </div>
                      <div class="node-flags">
                        <span class="flag">延时 {{ nv.delay }} ms</span>
                        <span class="flag">重试 {{ nv.retry }}<template v-if="nv.retry > 0 && nv.retryInterval"> · 间隔 {{ nv.retryInterval }} ms</template></span>
                        <span class="flag" :class="{ warn: nv.expectedFailure }">{{ nv.expectedFailure ? '预期失败' : '正常判定' }}</span>
                        <span v-if="nv.overrideKeys.length" class="flag override" :title="'覆盖字段：' + nv.overrideKeys.join('、')">覆盖 {{ nv.overrideKeys.length }} 项：{{ nv.overrideKeys.join('、') }}</span>
                      </div>
                    </div>
                  </div>
                </div>
              </div>

              <!-- edges -->
              <div class="preview-block">
                <div class="preview-block-head">
                  <span class="pb-title"><el-icon><Share /></el-icon>连线关系（alias）</span>
                  <span class="pb-sub">{{ detailEdgeViews.length }} 条边 · 由节点 ID 映射为 alias</span>
                </div>
                <div v-if="!detailEdgeViews.length" class="pb-empty">无连线：单节点流程。</div>
                <div v-else class="edge-list">
                  <div v-for="ev in detailEdgeViews" :key="ev.key" class="edge-item" :class="{ 'is-missing': ev.missing }">
                    <span class="edge-alias v3-mono">{{ ev.from }}</span>
                    <el-icon class="edge-arrow" :size="13"><Right /></el-icon>
                    <span class="edge-alias v3-mono">{{ ev.to }}</span>
                    <span v-if="ev.missing" class="mini-warn">节点未找到</span>
                  </div>
                </div>
              </div>

              <!-- data rows -->
              <div class="preview-block">
                <div class="preview-block-head">
                  <span class="pb-title"><el-icon><Grid /></el-icon>数据行摘要</span>
                  <span class="pb-sub">{{ detailRowViews.length }} 行 · 启用 {{ enabledRowCount }} 行 · 模式：{{ datasetModeLabel }}</span>
                </div>
                <div v-if="!detailRowViews.length" class="pb-empty">草案未包含数据行（dataset.rows 为空）。</div>
                <div v-else class="row-list">
                  <div v-for="rv in detailRowViews" :key="rv.key" class="data-row" :class="{ 'is-off': !rv.enabled }">
                    <div class="data-row-head">
                      <span class="row-seq">{{ rv.index }}</span>
                      <span class="row-label">{{ rv.label }}</span>
                      <span class="row-state" :class="{ off: !rv.enabled }">{{ rv.enabled ? '启用' : '未启用' }}</span>
                    </div>
                    <div v-if="rv.values.length" class="row-fields">
                      <span v-for="fv in rv.values" :key="fv.key" class="row-field">
                        <span class="rf-k v3-mono">{{ fv.key }}</span>
                        <span class="rf-v" :title="fv.text">{{ fv.text }}</span>
                      </span>
                    </div>
                    <div v-else class="row-fields-empty">该行未填写数据字段。</div>
                  </div>
                </div>
              </div>
            </div>
          </article>

          <!-- audit trail -->
          <section class="d-section">
            <div class="d-section-head">
              <span class="d-label">提案与审批记录</span>
              <span class="d-hint">审计留痕 · 提案人 / 审批人 / 时间 / 需求 / 风险 / 快照</span>
            </div>
            <div class="audit-grid">
              <div class="audit-cell">
                <div class="audit-k">来源</div>
                <div class="audit-v"><span class="source-chip" :class="sourceClass(detail.source)">{{ sourceLabel(detail.source) }}</span></div>
              </div>
              <div class="audit-cell">
                <div class="audit-k">提案人</div>
                <div class="audit-v">{{ detail.created_by_name || '—' }}</div>
              </div>
              <div class="audit-cell">
                <div class="audit-k">提交时间</div>
                <div class="audit-v">{{ formatDateTime(detail.created_at) }}</div>
              </div>
              <div class="audit-cell">
                <div class="audit-k">基于用例</div>
                <div class="audit-v">{{ baseCaseText(detail.base_case_id) }}</div>
              </div>
              <template v-if="detail.status !== 'pending'">
                <div class="audit-cell">
                  <div class="audit-k">审批人</div>
                  <div class="audit-v">{{ detail.reviewed_by_name || '—' }}</div>
                </div>
                <div class="audit-cell">
                  <div class="audit-k">审批时间</div>
                  <div class="audit-v">{{ formatDateTime(detail.reviewed_at) }}</div>
                </div>
                <div class="audit-cell wide">
                  <div class="audit-k">{{ detail.status === 'rejected' ? '驳回原因' : '审批备注' }}</div>
                  <div class="audit-v">{{ detail.review_note || '未填写' }}</div>
                </div>
                <div v-if="detail.status === 'applied'" class="audit-cell wide">
                  <div class="audit-k">应用结果</div>
                  <div class="audit-v">新用例 <span class="mono-chip">{{ detail.applied_case_id || '—' }}</span> 已追加到工作区，既有接口与用例未改动</div>
                </div>
              </template>
              <div v-else class="audit-cell wide">
                <div class="audit-k">审批状态</div>
                <div class="audit-v">待审批：尚未写入工作区，既有接口 / 用例 / 数据均未改动</div>
              </div>
              <div class="audit-cell wide">
                <div class="audit-k">应用前快照（before_snapshot）</div>
                <div class="audit-v">{{ snapshotText }}</div>
              </div>
            </div>
          </section>
        </template>
      </div>

      <template #footer>
        <div class="drawer-footer">
          <template v-if="detail">
            <template v-if="detail.status === 'pending'">
              <div class="df-hint" :class="{ warn: !detailCanApprove || approvalDenied }">
                <el-icon><Lock /></el-icon>
                <span v-if="!detailCanApprove">仅管理员或项目负责人可审批<template v-if="isProposer">；你作为提案人可驳回自己的提案</template></span>
                <span v-else-if="approvalDenied">后端已拒绝当前账号审批该提案，请查看上方错误详情</span>
                <span v-else>应用后仅追加 1 条新用例，不修改任何现有接口/用例</span>
              </div>
              <div class="df-actions">
                <el-button :icon="Close" :disabled="approving || rejecting || postApplyBusy || !canRejectDetail" @click="openReject">驳回提案</el-button>
                <el-tooltip :disabled="!approveDisabledReason" :content="approveDisabledReason" placement="top">
                  <span class="btn-wrap">
                    <el-button
                      type="primary"
                      :icon="Select"
                      :loading="approving"
                      :disabled="!detailCanApproveNow || approving || rejecting || postApplyBusy"
                      @click="openApprove"
                    >批准并应用</el-button>
                  </span>
                </el-tooltip>
              </div>
            </template>
            <template v-else-if="detail.status === 'applied'">
              <div class="df-hint ok"><el-icon><CircleCheck /></el-icon><span>已应用：仅追加新用例，原有接口与用例未改动</span></div>
              <div class="df-actions">
                <el-button @click="detailVisible = false">关闭</el-button>
                <el-button
                  type="primary"
                  :icon="Connection"
                  :loading="navigating"
                  :disabled="!appliedCaseId || approving || postApplyBusy || navigating"
                  @click="openOrchestration(appliedCaseId)"
                >打开新用例编排</el-button>
              </div>
            </template>
            <template v-else>
              <div class="df-hint"><el-icon><InfoFilled /></el-icon><span>该提案已驳回，工作区未做任何改动</span></div>
              <div class="df-actions"><el-button @click="detailVisible = false">关闭</el-button></div>
            </template>
          </template>
          <template v-else>
            <div class="df-hint">
              <el-icon v-if="detailLoading" class="is-loading"><Loading /></el-icon>
              <span>{{ detailLoading ? '正在读取提案详情…' : '提案详情尚未加载' }}</span>
            </div>
            <div class="df-actions"><el-button @click="detailVisible = false">关闭</el-button></div>
          </template>
        </div>
      </template>
    </el-drawer>

    <!-- ============================== Approve confirm dialog ============================== -->
    <el-dialog
      v-model="approveVisible"
      width="min(560px, 94vw)"
      align-center
      append-to-body
      :close-on-click-modal="false"
      :close-on-press-escape="!approving"
      :show-close="!approving"
      @closed="onApproveClosed"
    >
      <template #header>
        <div class="dg-head">
          <span class="dg-icon approve"><el-icon :size="18"><Select /></el-icon></span>
          <div class="dg-head-text">
            <div class="dg-title">批准并应用提案</div>
            <div class="dg-sub">提案 #{{ approveTarget?.id }} · {{ approveTarget?.title || '未命名提案' }}</div>
          </div>
        </div>
      </template>
      <div class="dg-body">
        <div class="confirm-note">
          <el-icon class="cn-icon" :size="18"><Lock /></el-icon>
          <div>
            <div class="cn-title">应用后仅追加 1 条新用例，不修改任何现有接口/用例</div>
            <p class="cn-text">服务端会重新校验接口存在、DAG 无环、别名唯一与数据行上限，再追加 1 条新用例，并写入审批记录与 before_snapshot 审计快照。原用例与接口保持不变。</p>
          </div>
        </div>
        <div v-if="approveTarget" class="dg-summary">
          <div class="sum-row"><span class="sum-k">新用例标题</span><span class="sum-v">{{ approveTarget.proposed_case?.title || '—' }}</span></div>
          <div class="sum-row"><span class="sum-k">编排规模</span><span class="sum-v">{{ nodeCount(approveTarget) }} 个节点 · {{ edgeCount(approveTarget) }} 条连线 · {{ rowCount(approveTarget) }} 行数据</span></div>
          <div class="sum-row"><span class="sum-k">基于用例</span><span class="sum-v">{{ baseCaseText(approveTarget.base_case_id) }}</span></div>
        </div>
        <div class="dg-field">
          <label class="field-label">审批备注（可选）</label>
          <el-input
            v-model="approveNote"
            type="textarea"
            :rows="2"
            maxlength="300"
            show-word-limit
            :disabled="approving"
            aria-label="审批备注（可选）"
            placeholder="例如：已核对节点、数据与风险，同意仅追加 1 条新用例"
          />
        </div>
        <div v-if="approveError" class="inline-error dialog-error">
          <el-icon><WarningFilled /></el-icon>
          <div class="inline-error-body"><div>{{ approveError }}</div></div>
        </div>
      </div>
      <template #footer>
        <div class="dg-footer">
          <el-button :disabled="approving" @click="approveVisible = false">取消</el-button>
          <el-button type="primary" :icon="Select" :loading="approving" :disabled="approving || approvalDenied" @click="confirmApprove">确认批准并应用</el-button>
        </div>
      </template>
    </el-dialog>

    <!-- ============================== Reject dialog ============================== -->
    <el-dialog
      v-model="rejectVisible"
      width="min(540px, 94vw)"
      align-center
      append-to-body
      :close-on-click-modal="false"
      :close-on-press-escape="!rejecting"
      :show-close="!rejecting"
      @closed="onRejectClosed"
    >
      <template #header>
        <div class="dg-head">
          <span class="dg-icon reject"><el-icon :size="18"><Close /></el-icon></span>
          <div class="dg-head-text">
            <div class="dg-title">驳回提案</div>
            <div class="dg-sub">提案 #{{ rejectTarget?.id }} · {{ rejectTarget?.title || '未命名提案' }}</div>
          </div>
        </div>
      </template>
      <div class="dg-body">
        <div class="confirm-note neutral">
          <el-icon class="cn-icon" :size="18"><InfoFilled /></el-icon>
          <div>
            <div class="cn-title">驳回不会改动工作区</div>
            <p class="cn-text">提案将保留为“已驳回”审计记录；建议填写原因，便于提案人调整后重新提交。{{ !detailCanApprove && isProposer ? '你是本提案的提案人，可以驳回自己的提案。' : '' }}</p>
          </div>
        </div>
        <div class="dg-field">
          <label class="field-label">驳回原因（建议填写）</label>
          <el-input
            v-model="rejectReason"
            type="textarea"
            :rows="3"
            maxlength="500"
            show-word-limit
            :disabled="rejecting"
            aria-label="驳回原因（建议填写）"
            placeholder="例如：节点顺序与需求不符，请补充支付回查断言后重新提交"
          />
        </div>
        <div v-if="rejectError" class="inline-error dialog-error">
          <el-icon><WarningFilled /></el-icon>
          <div class="inline-error-body"><div>{{ rejectError }}</div></div>
        </div>
      </div>
      <template #footer>
        <div class="dg-footer">
          <el-button :disabled="rejecting" @click="rejectVisible = false">取消</el-button>
          <el-button type="danger" :icon="Close" :loading="rejecting" :disabled="rejecting" @click="confirmReject">确认驳回</el-button>
        </div>
      </template>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
import { computed, onBeforeUnmount, ref, watch } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import {
  ArrowRight,
  CircleCheck,
  CircleCheckFilled,
  CircleClose,
  Clock,
  Close,
  Connection,
  CopyDocument,
  Document,
  DocumentAdd,
  Finished,
  FolderOpened,
  Grid,
  InfoFilled,
  Key,
  Loading,
  Lock,
  MagicStick,
  Memo,
  Promotion,
  Refresh,
  Right,
  Select,
  Share,
  Tickets,
  User,
  UserFilled,
  View,
  WarningFilled,
} from '@element-plus/icons-vue'
import { api } from '@/api/client'
import { useAppStore } from '@/stores/app'
import { useV3WorkspaceStore } from '@/stores/v3Workspace'
import { formatDateTime, moduleLabel } from '@/utils/v3'

/* ------------------------------------------------------------------ */
/* Types                                                               */
/* ------------------------------------------------------------------ */

type StatusFilter = '' | 'pending' | 'applied' | 'rejected'

interface ProposalNode {
  id?: string
  interface_id?: string
  alias?: string
  delay_ms?: number | null
  retry_count?: number | null
  retry_interval_ms?: number | null
  expected_failure?: boolean
  overrides?: Record<string, any> | null
  disabled?: boolean
  [key: string]: any
}

interface ProposalEdge {
  id?: string
  source?: string
  target?: string
  [key: string]: any
}

interface ProposalRow {
  id?: string
  label?: string
  enabled?: boolean
  values?: Record<string, any>
  [key: string]: any
}

interface ProposedCase {
  id?: string
  title?: string
  module_id?: string | null
  priority?: string
  tags?: string[]
  description?: string
  precondition?: string
  steps?: string
  expected?: string
  orchestration?: { nodes?: ProposalNode[]; edges?: ProposalEdge[] }
  dataset?: { mode?: string; source_mode?: string; rows?: ProposalRow[]; extraction?: any }
  [key: string]: any
}

interface Proposal {
  id: number
  project_id?: number
  title?: string
  requirement?: string
  status: string
  source?: string
  base_case_id?: string | null
  proposed_case?: ProposedCase
  risk_notes?: string
  validation?: any
  created_by?: number | null
  created_by_name?: string
  reviewed_by?: number | null
  reviewed_by_name?: string
  reviewed_at?: string | null
  review_note?: string
  applied_case_id?: string | null
  before_snapshot?: Record<string, any> | null
  created_at?: string
  safety_notes?: string[]
  [key: string]: any
}

interface AiTool {
  name: string
  description?: string
  read_only?: boolean
  destructive?: boolean
  inputSchema?: any
  input_schema?: any
  [key: string]: any
}

interface Manifest {
  protocol?: string
  server_script?: string
  api_base?: string
  safety?: Record<string, any>
  guardrails?: any[]
  tools?: AiTool[]
  approval?: Record<string, any>
  limits?: Record<string, any>
  safety_notes?: string[]
  [key: string]: any
}

interface NodeView {
  key: string
  index: number
  alias: string
  opName: string
  method: string
  missing: boolean
  delay: number
  retry: number
  retryInterval: number
  expectedFailure: boolean
  disabled: boolean
  overrideKeys: string[]
  tooltip: string
}

interface EdgeView {
  key: string
  from: string
  to: string
  missing: boolean
}

interface RowView {
  key: string
  index: number
  label: string
  enabled: boolean
  values: Array<{ key: string; text: string }>
}

interface ValidationView {
  present: boolean
  ok: boolean | null
  warnings: string[]
  errors: string[]
  dropped: string[]
  normalizations: string[]
}

interface AppliedResult {
  proposalId: number
  caseId: string
  title: string
}

/* ------------------------------------------------------------------ */
/* Constants                                                           */
/* ------------------------------------------------------------------ */

const DEFAULT_REQUIREMENT = '基于会员订阅全链路，生成一条新的支付回查用例，保留原用例不动'
const DEFAULT_API_BASE = 'http://127.0.0.1:8000/api/v1'
const DEFAULT_SERVER_SCRIPT = 'backend/scripts/v3_mcp_server.py'

const GUARDRAILS = [
  {
    icon: View,
    tone: 'indigo',
    title: '只读 + 提案',
    desc: 'AI 没有删除或直接写入的工具，只能读取工作区，并以提案方式提交新用例草案。',
    tag: '无删除 · 无直接写',
  },
  {
    icon: UserFilled,
    tone: 'sky',
    title: '人工审批',
    desc: '只有管理员（admin）或项目负责人（owner）可以在本页人工批准；AI 无法自行批准。',
    tag: 'admin / 项目 owner',
  },
  {
    icon: DocumentAdd,
    tone: 'green',
    title: '只追加新用例',
    desc: '批准后仅追加 1 条新用例，不修改、不删除任何既有接口、用例与数据；应用前重新校验。',
    tag: '只增不改',
  },
  {
    icon: Memo,
    tone: 'amber',
    title: '审计留痕',
    desc: '记录提案人、审批人、时间、需求原文、风险提示与应用前快照，全程可追溯。',
    tag: '人 · 时间 · 快照',
  },
]

const STATUS_META: Record<string, { label: string; pill: string }> = {
  pending: { label: '待审批', pill: 'is-blocked' },
  applied: { label: '已应用', pill: 'is-auto-passed' },
  rejected: { label: '已驳回', pill: 'is-failed' },
}

const SOURCE_META: Record<string, { label: string; cls: string }> = {
  mcp: { label: 'MCP', cls: 'src-mcp' },
  ui_demo: { label: '离线演示', cls: 'src-demo' },
  demo: { label: '离线演示', cls: 'src-demo' },
  api: { label: 'API', cls: 'src-api' },
}

const LIMIT_LABELS: Record<string, string> = {
  max_nodes: '节点',
  max_edges: '连线',
  max_rows: '数据行',
  max_tags: '标签',
  max_title_length: '标题字数',
  max_requirement_length: '需求字数',
  max_alias_length: '别名长度',
  max_description_length: '描述字数',
}

/* ------------------------------------------------------------------ */
/* Stores / router                                                     */
/* ------------------------------------------------------------------ */

const appStore = useAppStore()
const v3Store = useV3WorkspaceStore()
const router = useRouter()

const pid = computed<number | null>(() => appStore.currentProjectId)

const currentProject = computed<any>(() => {
  const id = pid.value
  if (!id) return null
  return (appStore.projects as any[]).find((p: any) => p.id === id) || null
})
const currentProjectName = computed(() => String(currentProject.value?.name || ''))

const isAdmin = computed(() => appStore.user?.role === 'admin')
const isProjectOwner = computed(() => {
  const user: any = appStore.user
  const project: any = currentProject.value
  if (!user || !project) return false
  if (project.owner_id !== undefined && project.owner_id !== null && Number(project.owner_id) === Number(user.id)) return true
  const ownerName = project.owner_username || project.owner_name || ''
  return Boolean(ownerName && ownerName === user.username)
})
const accessLabel = computed(() => {
  if (!appStore.user) return '未登录'
  if (isAdmin.value) return '管理员 · 可审批'
  if (pid.value && isProjectOwner.value) return '项目负责人 · 可审批'
  if (appStore.canWriteAsset) return '可提交提案 · 审批需管理员/负责人'
  return '只读角色 · 不可提交或审批'
})

/* ------------------------------------------------------------------ */
/* Small helpers                                                       */
/* ------------------------------------------------------------------ */

function errorStatus(e: any): number {
  return Number(e?.response?.status || 0)
}

function errorText(e: any, fallback = '请求失败'): string {
  const raw = e?.response?.data?.detail
  if (typeof raw === 'string' && raw.trim()) return raw
  if (Array.isArray(raw)) {
    const msg = raw
      .map((it: any) => {
        if (typeof it === 'string') return it
        const loc = Array.isArray(it?.loc) ? it.loc[it.loc.length - 1] : ''
        return (loc ? String(loc) + '：' : '') + String(it?.msg || JSON.stringify(it))
      })
      .join('；')
    if (msg) return msg
  }
  if (raw && typeof raw === 'object') {
    if (typeof raw.message === 'string' && raw.message) return raw.message
    try {
      return JSON.stringify(raw)
    } catch {
      /* ignore */
    }
  }
  const dataMsg = e?.response?.data?.message
  if (typeof dataMsg === 'string' && dataMsg) return dataMsg
  if (typeof e?.message === 'string' && e.message) return e.message
  return fallback
}

function textList(value: any): string[] {
  if (value === null || value === undefined) return []
  if (typeof value === 'string') return value.trim() ? [value.trim()] : []
  if (Array.isArray(value)) {
    return value
      .map((it) => {
        if (typeof it === 'string') return it
        if (it && typeof it === 'object') return String(it.message || it.text || it.detail || it.description || '')
        return it === null || it === undefined ? '' : String(it)
      })
      .map((s) => s.trim())
      .filter(Boolean)
  }
  if (typeof value === 'object') {
    return Object.keys(value)
      .map((k) => String(value[k] ?? ''))
      .filter(Boolean)
  }
  return [String(value)]
}

function statusText(status?: string | null): string {
  return STATUS_META[status || '']?.label || status || '未知状态'
}
function statusPill(status?: string | null): string {
  return STATUS_META[status || '']?.pill || 'is-not-started'
}
function sourceLabel(source?: string | null): string {
  const s = String(source || '')
  return SOURCE_META[s]?.label || (s ? s.toUpperCase() : '未知来源')
}
function sourceClass(source?: string | null): string {
  return SOURCE_META[String(source || '')]?.cls || 'src-other'
}
function prioClass(priority?: string | null): string {
  const s = String(priority || '').toLowerCase()
  return s === 'p0' || s === 'p1' || s === 'p2' ? s : 'p2'
}

function normalizeProposal(raw: any): Proposal {
  const p: any = { ...(raw || {}) }
  const idNum = Number(p.id)
  p.id = Number.isFinite(idNum) ? idNum : 0
  p.title = String(p.title || '')
  p.requirement = String(p.requirement || '')
  p.status = String(p.status || 'pending')
  p.source = String(p.source || 'api')
  p.risk_notes = String(p.risk_notes || '')
  p.review_note = String(p.review_note || '')
  if (!p.proposed_case || typeof p.proposed_case !== 'object' || Array.isArray(p.proposed_case)) p.proposed_case = {}
  if (!Array.isArray(p.safety_notes)) p.safety_notes = textList(p.safety_notes)
  return p as Proposal
}

function extractProposals(res: any): Proposal[] {
  const data = res?.data
  let list: any[] = []
  if (Array.isArray(data)) list = data
  else if (data && typeof data === 'object') {
    if (Array.isArray(data.proposals)) list = data.proposals
    else if (Array.isArray(data.items)) list = data.items
    else if (Array.isArray(data.list)) list = data.list
    else if (Array.isArray(data.data)) list = data.data
  }
  return list.filter((it) => it && typeof it === 'object').map((it) => normalizeProposal(it))
}

function extractProposal(res: any): Proposal | null {
  const data = res?.data
  if (!data || typeof data !== 'object' || Array.isArray(data)) return null
  const raw = data.proposal && typeof data.proposal === 'object' && !Array.isArray(data.proposal) ? data.proposal : data
  if (!raw || typeof raw !== 'object' || Array.isArray(raw)) return null
  if (raw.id === undefined && raw.proposed_case === undefined && raw.status === undefined) return null
  return normalizeProposal(raw)
}

function nodeCount(p: Proposal | null | undefined): number {
  const nodes = p?.proposed_case?.orchestration?.nodes
  return Array.isArray(nodes) ? nodes.length : 0
}
function edgeCount(p: Proposal | null | undefined): number {
  const edges = p?.proposed_case?.orchestration?.edges
  return Array.isArray(edges) ? edges.length : 0
}
function rowCount(p: Proposal | null | undefined): number {
  const rows = p?.proposed_case?.dataset?.rows
  return Array.isArray(rows) ? rows.length : 0
}

function displayValue(value: any): string {
  if (value === null || value === undefined) return '—'
  if (typeof value === 'string') return value.length ? value : '""'
  if (typeof value === 'number' || typeof value === 'boolean') return String(value)
  try {
    return JSON.stringify(value)
  } catch {
    return String(value)
  }
}

/* ------------------------------------------------------------------ */
/* Proposal list state                                                 */
/* ------------------------------------------------------------------ */

const proposals = ref<Proposal[]>([])
const listLoading = ref(false)
const listLoaded = ref(false)
const listError = ref('')
const proposalSearch=ref('')
const statusFilter = ref<StatusFilter>('')
let listSeq = 0

const pendingCount = computed(() => proposals.value.filter((p) => p.status === 'pending').length)
const appliedCount = computed(() => proposals.value.filter((p) => p.status === 'applied').length)
const rejectedCount = computed(() => proposals.value.filter((p) => p.status === 'rejected').length)

const filteredProposals = computed(() => {
  const q=proposalSearch.value.trim().toLowerCase()
  return proposals.value.filter(p=>(!statusFilter.value||p.status===statusFilter.value)&&
    (!q||[p.title,p.requirement,p.created_by_name].join(' ').toLowerCase().includes(q)))
})

const filterTabs = computed(() => [
  { value: '' as StatusFilter, label: '全部', count: proposals.value.length },
  { value: 'pending' as StatusFilter, label: '待审批', count: pendingCount.value },
  { value: 'applied' as StatusFilter, label: '已应用', count: appliedCount.value },
  { value: 'rejected' as StatusFilter, label: '已驳回', count: rejectedCount.value },
])

const lastApplied = ref<AppliedResult | null>(null)
const storeReloadError = ref('')

async function loadProposals() {
  const projectId = pid.value
  if (!projectId) return
  const seq = ++listSeq
  listLoading.value = true
  listError.value = ''
  try {
    const res = await api.listV3AiProposals(projectId, { status: 'all' })
    if (seq !== listSeq || pid.value !== projectId) return
    proposals.value = extractProposals(res)
    listLoaded.value = true
  } catch (e: any) {
    if (seq !== listSeq || pid.value !== projectId) return
    listError.value = errorText(e, '提案列表加载失败')
  } finally {
    if (seq === listSeq) listLoading.value = false
  }
}

/* ------------------------------------------------------------------ */
/* Manifest state                                                      */
/* ------------------------------------------------------------------ */

const manifest = ref<Manifest | null>(null)
const manifestLoading = ref(false)
const manifestLoaded = ref(false)
const manifestError = ref('')
let manifestSeq = 0
const configOpen = ref(false)

async function loadManifest() {
  const projectId = pid.value
  if (!projectId) return
  const seq = ++manifestSeq
  manifestLoading.value = true
  manifestError.value = ''
  try {
    const res = await api.getV3AiManifest(projectId)
    if (seq !== manifestSeq || pid.value !== projectId) return
    const data = res?.data
    if (data && typeof data === 'object' && !Array.isArray(data)) {
      manifest.value = data as Manifest
      manifestLoaded.value = true
    } else {
      manifestError.value = 'manifest 响应格式异常'
    }
  } catch (e: any) {
    if (seq !== manifestSeq || pid.value !== projectId) return
    manifestError.value = errorText(e, 'MCP manifest 加载失败')
  } finally {
    if (seq === manifestSeq) manifestLoading.value = false
  }
}

/* ------------------------------------------------------------------ */
/* Base cases (from the shared V3 workspace store)                     */
/* ------------------------------------------------------------------ */

const casesLoading = ref(false)
const casesLoaded = ref(false)
const casesError = ref('')
let casesSeq = 0

const baseCaseOptions = computed<any[]>(() => (v3Store.projectId === pid.value ? v3Store.cases : []))

async function loadBaseCases(force = false) {
  const projectId = pid.value
  if (!projectId) return
  const already = v3Store.projectId === projectId && !!v3Store.workspace
  if (!force && already) {
    casesLoaded.value = true
    casesError.value = ''
    return
  }
  const seq = ++casesSeq
  casesLoading.value = true
  casesError.value = ''
  try {
    await v3Store.load(projectId, force ? { force: true } : {})
    if (seq !== casesSeq || pid.value !== projectId) return
    casesLoaded.value = true
  } catch (e: any) {
    if (seq !== casesSeq || pid.value !== projectId) return
    casesError.value = errorText(e, '基准用例列表加载失败')
    casesLoaded.value = false
  } finally {
    if (seq === casesSeq) casesLoading.value = false
  }
}

function baseCaseTitle(id?: string | null): string {
  if (!id) return ''
  const hit = baseCaseOptions.value.find((c: any) => c.id === id)
  return hit ? String(hit.title || '') : ''
}
function baseCaseBrief(id?: string | null): string {
  if (!id) return '—'
  return baseCaseTitle(id) || String(id)
}
function baseCaseText(id?: string | null): string {
  if (!id) return '未基于既有用例'
  const title = baseCaseTitle(id)
  return title ? title + '（' + id + '）' : String(id)
}

/* ------------------------------------------------------------------ */
/* Refresh / copy / demo                                               */
/* ------------------------------------------------------------------ */

const refreshing = ref(false)

async function refreshAll() {
  const projectId = pid.value
  if (!projectId || refreshing.value) return
  refreshing.value = true
  try {
    await Promise.all([loadManifest(), loadProposals(), loadBaseCases(true)])
    if (pid.value === projectId && !manifestError.value && !listError.value && !casesError.value) {
      ElMessage.success('已刷新提案收件箱与 MCP 接入信息')
    }
  } finally {
    refreshing.value = false
  }
}

async function copyText(text: string, label: string) {
  const value = String(text || '')
  if (!value) {
    ElMessage.warning('没有可复制的内容')
    return
  }
  try {
    if (!navigator.clipboard || typeof navigator.clipboard.writeText !== 'function') {
      throw new Error('clipboard unavailable')
    }
    await navigator.clipboard.writeText(value)
    ElMessage.success(label + '已复制')
  } catch {
    ElMessage.warning('复制失败，请手动选中文本复制')
  }
}

const accessOpen=ref(false)
const demoPanelEl = ref<HTMLElement | null>(null)
const demoRequirement = ref(DEFAULT_REQUIREMENT)
const demoBaseCaseId = ref('')
const demoTitle = ref('')
const demoSubmitting = ref(false)
const demoError = ref('')

function focusDemo() {
  const el = demoPanelEl.value
  if (!el) return
  el.scrollIntoView({ behavior: 'smooth', block: 'center' })
  window.setTimeout(() => {
    const input = el.querySelector('textarea') as HTMLTextAreaElement | null
    if (input) input.focus()
  }, 260)
}

async function submitDemo() {
  const projectId = pid.value
  if (!projectId || demoSubmitting.value) return
  if (!appStore.canWriteAsset) {
    ElMessage.warning('当前账号为只读角色，无法生成演示提案')
    return
  }
  const requirement = demoRequirement.value.trim()
  if (!requirement) {
    ElMessage.warning('请先填写需求描述')
    return
  }
  demoSubmitting.value = true
  demoError.value = ''
  try {
    const payload: { requirement: string; base_case_id?: string; title?: string } = { requirement }
    if (demoBaseCaseId.value) payload.base_case_id = demoBaseCaseId.value
    const title = demoTitle.value.trim()
    if (title) payload.title = title
    const res = await api.createV3AiDemoProposal(projectId, payload)
    if (pid.value !== projectId) return
    const created = extractProposal(res)
    ElMessage.success('演示提案已生成，等待人工审阅')
    if (statusFilter.value && statusFilter.value !== 'pending') statusFilter.value = ''
    await loadProposals()
    if (pid.value !== projectId) return
    const createdId = created && created.id ? created.id : 0
    if (createdId) {
      const seed = proposals.value.find((p) => p.id === createdId) || created || undefined
      openDetail(createdId, seed)
    } else if (proposals.value.length) {
      const first = proposals.value[0]
      openDetail(first.id, first)
    }
  } catch (e: any) {
    demoError.value = errorText(e, '生成演示提案失败')
  } finally {
    demoSubmitting.value = false
  }
}

/* ------------------------------------------------------------------ */
/* Detail drawer state                                                 */
/* ------------------------------------------------------------------ */

const detailVisible = ref(false)
const detail = ref<Proposal | null>(null)
const detailId = ref<number | null>(null)
const detailLoading = ref(false)
const detailError = ref('')
const actionError = ref('')
const approvalDenied = ref(false)
let detailSeq = 0

const detailSafetyNotes = computed(() => textList(detail.value?.safety_notes))
const justApplied = computed(() => Boolean(lastApplied.value && detail.value && lastApplied.value.proposalId === detail.value.id))
const appliedCaseId = computed(() => {
  const p = detail.value
  if (!p) return ''
  if (p.applied_case_id) return String(p.applied_case_id)
  if (lastApplied.value && lastApplied.value.proposalId === p.id && lastApplied.value.caseId) return lastApplied.value.caseId
  return ''
})

async function fetchDetail(idArg?: number | null, projectArg?: number | null) {
  const id = idArg !== undefined ? idArg : detailId.value
  const projectId = projectArg !== undefined ? projectArg : pid.value
  if (!id || !projectId) return
  const seq = ++detailSeq
  detailLoading.value = true
  detailError.value = ''
  try {
    const res = await api.getV3AiProposal(projectId, id)
    if (seq !== detailSeq || pid.value !== projectId || detailId.value !== id) return
    const fetched = extractProposal(res)
    if (fetched) {
      detail.value = fetched
      detailId.value = fetched.id || id
    } else {
      detailError.value = '服务端返回了无法识别的提案详情'
    }
  } catch (e: any) {
    if (seq !== detailSeq || pid.value !== projectId || detailId.value !== id) return
    detailError.value = errorText(e, '提案详情加载失败')
  } finally {
    if (seq === detailSeq) detailLoading.value = false
  }
}

function openDetail(id: number, seed?: Proposal) {
  const projectId = pid.value
  if (!projectId || !id) return
  detailId.value = id
  detail.value = seed ? normalizeProposal(seed) : null
  detailError.value = ''
  actionError.value = ''
  approvalDenied.value = false
  approveVisible.value = false
  rejectVisible.value = false
  detailVisible.value = true
  void fetchDetail(id, projectId)
}

function retryDetail() {
  void fetchDetail(detailId.value, pid.value)
}

function onDetailClosed() {
  if (detailVisible.value) return
  detailSeq++
  detailLoading.value = false
  detail.value = null
  detailId.value = null
  detailError.value = ''
  actionError.value = ''
  approvalDenied.value = false
  approveVisible.value = false
  rejectVisible.value = false
}

/* ------------------------------------------------------------------ */
/* Detail derived data                                                 */
/* ------------------------------------------------------------------ */

const proposedCase = computed<ProposedCase>(() => detail.value?.proposed_case || {})
const detailNodes = computed<ProposalNode[]>(() => {
  const nodes = proposedCase.value?.orchestration?.nodes
  return Array.isArray(nodes) ? nodes : []
})
const detailEdges = computed<ProposalEdge[]>(() => {
  const edges = proposedCase.value?.orchestration?.edges
  return Array.isArray(edges) ? edges : []
})
const detailRows = computed<ProposalRow[]>(() => {
  const rows = proposedCase.value?.dataset?.rows
  return Array.isArray(rows) ? rows : []
})
const detailTags = computed<string[]>(() => {
  const tags = proposedCase.value?.tags
  return Array.isArray(tags) ? tags.map((t) => String(t)).filter(Boolean) : []
})

const proposedModuleLabel = computed(() => {
  const mid = proposedCase.value?.module_id
  if (!mid) return '未分组'
  if (v3Store.projectId === pid.value) {
    const modules = v3Store.modules || []
    if (modules.some((m: any) => m.id === mid)) return moduleLabel(modules, String(mid))
  }
  return String(mid)
})

const datasetModeLabel = computed(() => {
  const mode = proposedCase.value?.dataset?.mode
  if (mode === 'static') return '静态数据'
  if (mode === 'dynamic') return '运行时动态提取'
  return mode ? String(mode) : '—'
})

const detailNodeViews = computed<NodeView[]>(() => {
  const ifaces = v3Store.projectId === pid.value ? (v3Store.interfacesById as Record<string, any>) : {}
  return detailNodes.value.map((node, i) => {
    const interfaceId = String(node.interface_id || '')
    const iface: any = interfaceId ? ifaces[interfaceId] : null
    const method = iface?.method ? String(iface.method).toUpperCase() : ''
    const overrides = node.overrides && typeof node.overrides === 'object' && !Array.isArray(node.overrides) ? node.overrides : {}
    const overrideKeys = Object.keys(overrides).filter((k) => overrides[k] !== undefined && overrides[k] !== null)
    const alias = String(node.alias || node.id || 'node-' + (i + 1))
    return {
      key: String(node.id || 'node-' + i),
      index: i + 1,
      alias,
      opName: iface ? String(iface.op_name || iface.id || interfaceId) : interfaceId || '未指定接口',
      method,
      missing: !iface,
      delay: typeof node.delay_ms === 'number' && Number.isFinite(node.delay_ms) ? node.delay_ms : 0,
      retry: typeof node.retry_count === 'number' && Number.isFinite(node.retry_count) ? node.retry_count : 0,
      retryInterval: typeof node.retry_interval_ms === 'number' && node.retry_interval_ms > 0 ? node.retry_interval_ms : 0,
      expectedFailure: node.expected_failure === true,
      disabled: node.disabled === true,
      overrideKeys,
      tooltip: iface ? [method, iface.path, '(接口 ' + interfaceId + ')'].filter(Boolean).join(' ') : '当前工作区未找到接口 ID：' + (interfaceId || '—'),
    }
  })
})

const aliasMap = computed<Record<string, string>>(() => {
  const map: Record<string, string> = {}
  detailNodes.value.forEach((node, i) => {
    const key = String(node.id || '')
    if (key) map[key] = String(node.alias || node.id || 'node-' + (i + 1))
  })
  return map
})

const detailEdgeViews = computed<EdgeView[]>(() =>
  detailEdges.value.map((edge, i) => {
    const source = String(edge?.source ?? '')
    const target = String(edge?.target ?? '')
    return {
      key: String(edge?.id || source + '->' + target + '-' + i),
      from: aliasMap.value[source] || source || '?',
      to: aliasMap.value[target] || target || '?',
      missing: Boolean((source && !aliasMap.value[source]) || (target && !aliasMap.value[target])),
    }
  }),
)

const detailRowViews = computed<RowView[]>(() =>
  detailRows.value.map((row, i) => {
    const raw = row && row.values && typeof row.values === 'object' && !Array.isArray(row.values) ? row.values : {}
    const values = Object.keys(raw).map((k) => ({ key: k, text: displayValue(raw[k]) }))
    return {
      key: String(row?.id ?? i),
      index: i + 1,
      label: String(row?.label || row?.id || '第 ' + (i + 1) + ' 行'),
      enabled: row?.enabled !== false,
      values,
    }
  }),
)
const enabledRowCount = computed(() => detailRowViews.value.filter((r) => r.enabled).length)

const validationView = computed<ValidationView>(() => {
  const empty: ValidationView = { present: false, ok: null, warnings: [], errors: [], dropped: [], normalizations: [] }
  const v: any = detail.value?.validation
  if (v === null || v === undefined) return empty
  if (Array.isArray(v)) {
    const warnings = textList(v)
    return { ...empty, present: warnings.length > 0, warnings, ok: warnings.length ? null : true }
  }
  if (typeof v === 'string') {
    const text = v.trim()
    return { ...empty, present: Boolean(text), warnings: text ? [text] : [], ok: null }
  }
  if (typeof v !== 'object') return empty
  const warnings = textList(v.warnings ?? v.warns)
  const errors = textList(v.errors ?? v.error)
  const dropped = textList(v.dropped_fields ?? v.dropped)
  const normalizations = textList(v.normalizations ?? v.normalized)
  let ok: boolean | null = null
  if (typeof v.ok === 'boolean') ok = v.ok
  else if (typeof v.valid === 'boolean') ok = v.valid
  const present = Object.keys(v).length > 0
  return { present, ok, warnings, errors, dropped, normalizations }
})

const snapshotView = computed<{ parts: string[]; capturedAt: string } | null>(() => {
  const s: any = detail.value?.before_snapshot
  if (!s || typeof s !== 'object' || Array.isArray(s) || !Object.keys(s).length) return null
  const parts: string[] = []
  const caseCount = typeof s.case_count === 'number' ? s.case_count : Array.isArray(s.case_ids) ? s.case_ids.length : null
  const ifaceCount = typeof s.interface_count === 'number' ? s.interface_count : typeof s.interfaces_count === 'number' ? s.interfaces_count : null
  const moduleCount = typeof s.modules_count === 'number' ? s.modules_count : typeof s.module_count === 'number' ? s.module_count : null
  if (caseCount !== null) parts.push(caseCount + ' 条用例')
  if (ifaceCount !== null) parts.push(ifaceCount + ' 个接口')
  if (moduleCount !== null) parts.push(moduleCount + ' 个模块')
  return { parts, capturedAt: String(s.captured_at || s.workspace_updated_at || '') }
})

const snapshotText = computed(() => {
  const p = detail.value
  if (!p) return '—'
  if (p.status === 'pending') return '待批准：应用前将自动留存 before_snapshot（用例 / 接口 / 模块快照）'
  const snap = snapshotView.value
  if (!snap) return p.status === 'applied' ? '未返回快照摘要（服务端可能已留存 before_snapshot）' : '未产生快照'
  const parts = snap.parts.length ? snap.parts.join(' · ') : '快照已留存'
  return parts + (snap.capturedAt ? ' · 记录于 ' + formatDateTime(snap.capturedAt) : '')
})

/* ------------------------------------------------------------------ */
/* Permission / approval / rejection                                   */
/* ------------------------------------------------------------------ */

function canApproveProposal(p: Proposal | null | undefined): boolean {
  if (!p || p.status !== 'pending') return false
  if (isAdmin.value) return true
  if (typeof p.can_approve === 'boolean') return p.can_approve
  return isProjectOwner.value
}

const detailCanApprove = computed(() => canApproveProposal(detail.value))
const detailCanApproveNow = computed(() => detailCanApprove.value && !approvalDenied.value)

const isProposer = computed(() => {
  const p = detail.value
  const user: any = appStore.user
  if (!p || !user) return false
  if (p.can_reject === true) return true
  if (p.created_by !== undefined && p.created_by !== null && Number(p.created_by) === Number(user.id)) return true
  const name = String(p.created_by_name || '').trim()
  if (name && name === user.username) return true
  return false
})

const canRejectDetail = computed(() => {
  const p = detail.value
  if (!p || p.status !== 'pending') return false
  if (isProposer.value) return true
  return detailCanApprove.value && !approvalDenied.value
})

const approveDisabledReason = computed(() => {
  if (!detail.value || detail.value.status !== 'pending') return ''
  if (!detailCanApprove.value) return '仅管理员或项目负责人可审批'
  if (approvalDenied.value) return actionError.value || '后端已拒绝当前账号审批该提案'
  return ''
})

const approveVisible = ref(false)
const approveTarget = ref<Proposal | null>(null)
const approveNote = ref('')
const approveError = ref('')
const approving = ref(false)
const postApplyBusy = ref(false)
const navigating = ref(false)

const rejectVisible = ref(false)
const rejectTarget = ref<Proposal | null>(null)
const rejectReason = ref('')
const rejectError = ref('')
const rejecting = ref(false)

function openApprove() {
  const p = detail.value
  if (!p || p.status !== 'pending' || approving.value || rejecting.value || postApplyBusy.value) return
  if (!detailCanApproveNow.value) {
    ElMessage.warning(approveDisabledReason.value || '仅管理员或项目负责人可审批')
    return
  }
  approveTarget.value = p
  approveNote.value = ''
  approveError.value = ''
  approveVisible.value = true
}

function openReject() {
  const p = detail.value
  if (!p || p.status !== 'pending' || rejecting.value || approving.value || postApplyBusy.value) return
  if (!canRejectDetail.value) {
    ElMessage.warning('仅管理员或项目负责人可审批')
    return
  }
  rejectTarget.value = p
  rejectReason.value = ''
  rejectError.value = ''
  rejectVisible.value = true
}

function onApproveClosed() {
  approveTarget.value = null
  approveNote.value = ''
  approveError.value = ''
}

function onRejectClosed() {
  rejectTarget.value = null
  rejectReason.value = ''
  rejectError.value = ''
}

async function reloadWorkspaceAfterApply(projectId: number) {
  storeReloadError.value = ''
  if (v3Store.projectId !== projectId || !v3Store.workspace) return
  casesSeq++
  try {
    await v3Store.load(projectId, { force: true })
    if (pid.value === projectId) {
      casesLoaded.value = true
      casesError.value = ''
    }
  } catch (e: any) {
    storeReloadError.value = errorText(e, '编排工作区缓存刷新失败，进入编排页时会重新加载')
  }
}

function patchProposal(updated: Proposal) {
  const id = updated.id
  proposals.value = proposals.value.map((item) => {
    if (item.id !== id) return item
    return { ...item, ...updated }
  })
  if (detail.value && detail.value.id === id) detail.value = { ...detail.value, ...updated }
}

async function confirmApprove() {
  const projectId = pid.value
  const target = approveTarget.value
  if (!projectId || !target || approving.value) return
  if (!canApproveProposal(target)) {
    approveError.value = '仅管理员或项目负责人可审批'
    return
  }
  approving.value = true
  approveError.value = ''
  actionError.value = ''
  try {
    const note = approveNote.value.trim()
    const res = await api.approveV3AiProposal(projectId, target.id, note ? { note } : {})
    if (pid.value !== projectId) return
    const data: any = res?.data && typeof res.data === 'object' ? res.data : {}
    const propData: any = data.proposal && typeof data.proposal === 'object' ? data.proposal : data
    const caseObj: any = data.case && typeof data.case === 'object' ? data.case : null
    const appliedId = String(propData?.applied_case_id || data?.applied_case_id || caseObj?.id || '')
    const merged = normalizeProposal({
      ...(detail.value || {}),
      ...target,
      ...(propData && typeof propData === 'object' ? propData : {}),
      status: 'applied',
      applied_case_id: appliedId || propData?.applied_case_id || detail.value?.applied_case_id || target.applied_case_id || '',
    })
    postApplyBusy.value = true
    approveVisible.value = false
    approveTarget.value = null
    lastApplied.value = {
      proposalId: target.id,
      caseId: appliedId,
      title: merged.title || target.title || '提案 #' + target.id,
    }
    patchProposal(merged)
    ElMessage.success('已批准并应用：仅追加 1 条新用例，原有接口与用例均未改动')
    await Promise.all([loadProposals(), fetchDetail(target.id, projectId)])
    if (pid.value !== projectId) return
    const fetchedCaseId = String(detail.value?.applied_case_id || '')
    if (fetchedCaseId && lastApplied.value && lastApplied.value.proposalId === target.id) {
      lastApplied.value = { ...lastApplied.value, caseId: fetchedCaseId }
    }
    await reloadWorkspaceAfterApply(projectId)
  } catch (e: any) {
    const status = errorStatus(e)
    const msg = errorText(e, '批准并应用失败')
    if (status === 403) {
      approveError.value = '后端拒绝审批：' + msg
      approvalDenied.value = true
    } else if (status === 409) {
      approveError.value = '提案状态已变化：' + msg
      void loadProposals()
      if (detailId.value) void fetchDetail(detailId.value, projectId)
    } else {
      approveError.value = status ? '批准并应用失败（HTTP ' + status + '）：' + msg : msg
    }
    actionError.value = approveError.value
  } finally {
    approving.value = false
    postApplyBusy.value = false
  }
}

async function confirmReject() {
  const projectId = pid.value
  const target = rejectTarget.value
  if (!projectId || !target || rejecting.value) return
  rejecting.value = true
  rejectError.value = ''
  actionError.value = ''
  try {
    const reason = rejectReason.value.trim()
    const payload: any = {}
    if (reason) {
      payload.reason = reason
      payload.review_note = reason
    }
    const res = await api.rejectV3AiProposal(projectId, target.id, payload)
    if (pid.value !== projectId) return
    const data: any = res?.data && typeof res.data === 'object' ? res.data : {}
    const raw: any = data.proposal && typeof data.proposal === 'object' ? data.proposal : data
    const rejected = normalizeProposal({
      ...(detail.value || {}),
      ...target,
      ...(raw && typeof raw === 'object' && !Array.isArray(raw) ? raw : {}),
      status: 'rejected',
    })
    rejectVisible.value = false
    rejectTarget.value = null
    patchProposal(rejected)
    ElMessage.success('已驳回该提案，工作区未做任何改动')
    await Promise.all([loadProposals(), fetchDetail(target.id, projectId)])
  } catch (e: any) {
    const status = errorStatus(e)
    const msg = errorText(e, '驳回提案失败')
    if (status === 403) rejectError.value = '后端拒绝驳回：' + msg
    else if (status === 409) {
      rejectError.value = '提案状态已变化：' + msg
      void loadProposals()
      if (detailId.value) void fetchDetail(detailId.value, projectId)
    } else rejectError.value = status ? '驳回提案失败（HTTP ' + status + '）：' + msg : msg
    actionError.value = rejectError.value
  } finally {
    rejecting.value = false
  }
}

async function openOrchestration(caseId?: string | null) {
  const id = String(caseId || '')
  if (!id) {
    ElMessage.warning('未获取到新用例 ID，请刷新提案详情后重试')
    return
  }
  if (navigating.value) return
  navigating.value = true
  const projectId = pid.value
  try {
    // If the shared store is already loaded but does not contain the new case yet (e.g. quick click
    // right after approval), refresh it once before navigating so the workbench opens it directly.
    if (projectId && v3Store.projectId === projectId && v3Store.workspace && !v3Store.cases.some((c: any) => c.id === id)) {
      try {
        await v3Store.load(projectId, { force: true })
      } catch {
        /* workbench will surface any workspace load error */
      }
    }
    detailVisible.value = false
    approveVisible.value = false
    rejectVisible.value = false
    await router.push({ path: '/orchestration', query: { caseId: id } })
  } finally {
    navigating.value = false
  }
}

/* ------------------------------------------------------------------ */
/* Manifest / MCP-card derived values                                  */
/* ------------------------------------------------------------------ */

const serverScript = computed(() => String(manifest.value?.server_script || DEFAULT_SERVER_SCRIPT))
const commandApiBase = computed(() => {
  const raw = String(manifest.value?.api_base || '').trim()
  if (raw.startsWith('http://') || raw.startsWith('https://')) return raw.replace(/\/+$/, '')
  return DEFAULT_API_BASE
})
const commandProjectId = computed(() => String(pid.value || 1))
const startCommand = computed(
  () =>
    "$env:QA_API_BASE='" +
    commandApiBase.value +
    "'; $env:QA_TOKEN='<管理员或测试人员 JWT>'; $env:QA_PROJECT_ID='" +
    commandProjectId.value +
    "'; python " +
    serverScript.value,
)
const mcpConfigJson = computed(() =>
  JSON.stringify(
    {
      mcpServers: {
        'qa-v3': {
          command: 'python',
          args: [serverScript.value],
          env: {
            QA_API_BASE: commandApiBase.value,
            QA_TOKEN: '<管理员或测试人员 JWT>',
            QA_PROJECT_ID: commandProjectId.value,
          },
        },
      },
    },
    null,
    2,
  ),
)

const tools = computed<AiTool[]>(() => (Array.isArray(manifest.value?.tools) ? (manifest.value!.tools as AiTool[]) : []))
const readonlyToolCount = computed(() => tools.value.filter((t) => t.read_only === true).length)
const proposalToolCount = computed(() => tools.value.filter((t) => t.read_only !== true && t.destructive !== true).length)
const destructiveToolCount = computed(() => tools.value.filter((t) => t.destructive === true).length)
const toolsSummary = computed(() => {
  const parts = [readonlyToolCount.value + ' 个只读', proposalToolCount.value + ' 个提案']
  parts.push(destructiveToolCount.value ? destructiveToolCount.value + ' 个破坏性（应禁用）' : '0 个删除/破坏性')
  return parts.join(' · ')
})

function toolKind(t: AiTool): { label: string; tone: string } {
  if (t.destructive === true) return { label: '破坏性 · 应禁用', tone: 'danger' }
  if (t.read_only === true) return { label: '只读', tone: 'read' }
  return { label: '提交提案', tone: 'proposal' }
}

const safetyFlags = computed(() => {
  const s: any = manifest.value?.safety || {}
  const flags: Array<{ label: string; value: string; tone: string }> = []
  if (s.mode) flags.push({ label: '模式', value: String(s.mode), tone: 'plain' })
  if (typeof s.human_approval_required === 'boolean') {
    flags.push({ label: '人工审批', value: s.human_approval_required ? '必须' : '未强制', tone: s.human_approval_required ? 'ok' : 'warn' })
  }
  if (typeof s.allow_delete === 'boolean') {
    flags.push({ label: '删除能力', value: s.allow_delete ? '允许' : '禁用', tone: s.allow_delete ? 'warn' : 'ok' })
  }
  if (typeof s.preserve_existing === 'boolean') {
    flags.push({ label: '既有资产', value: s.preserve_existing ? '保留不改' : '未保证', tone: s.preserve_existing ? 'ok' : 'warn' })
  }
  return flags
})
const safetyApprovalText = computed(() => String(manifest.value?.safety?.approval || ''))
const manifestGuardrails = computed(() => textList(manifest.value?.guardrails))
const manifestSafetyNotes = computed(() => textList(manifest.value?.safety_notes))

const limitItems = computed(() => {
  const limits: any = manifest.value?.limits
  if (!limits || typeof limits !== 'object' || Array.isArray(limits)) return []
  return Object.keys(limits)
    .filter((k) => typeof limits[k] === 'number' || typeof limits[k] === 'string')
    .map((k) => ({ label: LIMIT_LABELS[k] || k, value: String(limits[k]) }))
})

/* ------------------------------------------------------------------ */
/* Project switching / lifecycle                                       */
/* ------------------------------------------------------------------ */

function resetProjectState() {
  listSeq++
  detailSeq++
  manifestSeq++
  casesSeq++
  listLoading.value = false
  listLoaded.value = false
  listError.value = ''
  proposals.value = []
  statusFilter.value = ''
  manifestLoading.value = false
  manifestLoaded.value = false
  manifestError.value = ''
  manifest.value = null
  configOpen.value = false
  casesLoading.value = false
  casesLoaded.value = false
  casesError.value = ''
  detailVisible.value = false
  detailLoading.value = false
  detail.value = null
  detailId.value = null
  detailError.value = ''
  actionError.value = ''
  approvalDenied.value = false
  approveVisible.value = false
  approveTarget.value = null
  approveNote.value = ''
  approveError.value = ''
  rejectVisible.value = false
  rejectTarget.value = null
  rejectReason.value = ''
  rejectError.value = ''
  lastApplied.value = null
  storeReloadError.value = ''
  demoError.value = ''
  demoBaseCaseId.value = ''
  demoSubmitting.value = false
  approving.value = false
  rejecting.value = false
  postApplyBusy.value = false
  navigating.value = false
  refreshing.value = false
}

watch(
  () => appStore.currentProjectId,
  (newPid, oldPid) => {
    if (oldPid !== undefined && oldPid !== newPid) resetProjectState()
    if (!newPid) return
    void loadManifest()
    void loadProposals()
    void loadBaseCases(false)
  },
  { immediate: true },
)

onBeforeUnmount(() => {
  listSeq++
  detailSeq++
  manifestSeq++
  casesSeq++
})
</script>

<style scoped>
/* ============================== Page shell ============================== */
.ai-mcp-page {
  max-width: 1420px;
  margin: 0 auto;
  padding-bottom: 36px;
  color: var(--qa-text);
  min-width: 0;
}

/* ============================== Hero ============================== */
.hero {
  position: relative;
  overflow: hidden;
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 20px;
  padding: 22px 24px;
  border-radius: 18px;
  border: 1px solid var(--qa-border);
  background:
    radial-gradient(120% 160% at 100% 0%, rgba(99, 102, 241, 0.15) 0%, rgba(99, 102, 241, 0) 56%),
    radial-gradient(110% 150% at 0% 100%, rgba(20, 184, 166, 0.1) 0%, rgba(20, 184, 166, 0) 55%),
    var(--qa-surface);
  box-shadow: var(--qa-shadow-sm);
  margin-bottom: 16px;
}
.hero-art {
  position: absolute;
  right: 225px;
  top: -96px;
  width: 210px;
  height: 210px;
  border-radius: 50%;
  border: 1px solid rgba(99, 102, 241, 0.16);
  box-shadow:
    0 0 0 28px rgba(99, 102, 241, 0.045),
    0 0 0 56px rgba(99, 102, 241, 0.03),
    0 0 0 84px rgba(99, 102, 241, 0.018);
  pointer-events: none;
}
.hero-main {
  flex: 1;
  min-width: 0;
  position: relative;
  z-index: 1;
}
.hero-kicker {
  display: inline-flex;
  align-items: center;
  gap: 8px;
  font-size: 12px;
  font-weight: 600;
  color: var(--qa-muted);
  letter-spacing: 0.01em;
  max-width: 100%;
}
.hero-kicker-icon {
  width: 24px;
  height: 24px;
  border-radius: 8px;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
  color: var(--el-color-primary);
  background: var(--el-color-primary-light-9);
  border: 1px solid var(--el-color-primary-light-8);
}
.kicker-sep { color: var(--qa-border); }
.kicker-project {
  color: var(--qa-text);
  font-weight: 600;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  max-width: 360px;
}
.hero-title-row {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 10px;
  margin-top: 10px;
}
.hero-title {
  margin: 0;
  font-size: 25px;
  font-weight: 800;
  letter-spacing: -0.02em;
  line-height: 1.25;
  color: var(--qa-text);
}
.hero-badges {
  display: flex;
  flex-wrap: wrap;
  gap: 7px;
  margin-top: 11px;
}
.hero-badge {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  padding: 3px 9px;
  border-radius: 999px;
  font-size: 11.5px;
  font-weight: 600;
  line-height: 18px;
  color: var(--qa-muted);
  background: var(--qa-surface);
  border: 1px solid var(--qa-border);
  white-space: nowrap;
}
.hero-badge .el-icon { flex-shrink: 0; }
.hero-badge.primary {
  color: #4338ca;
  background: linear-gradient(135deg, rgba(79, 70, 229, 0.1), rgba(14, 165, 233, 0.08));
  border-color: rgba(99, 102, 241, 0.3);
  font-weight: 700;
}
.hero-desc {
  margin: 10px 0 0;
  font-size: 13px;
  line-height: 1.75;
  color: var(--qa-muted);
  max-width: 820px;
}
.hero-summary {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 5px;
  margin-top: 12px;
  padding: 7px 11px;
  border-radius: 10px;
  background: var(--qa-surface-subtle);
  border: 1px solid var(--qa-border);
  font-size: 12px;
  line-height: 1.65;
  color: var(--qa-text);
  width: fit-content;
  max-width: 100%;
}
.hero-summary .hs-icon { color: var(--el-color-primary); font-size: 14px; margin-right: 2px; }
.hero-summary b { font-weight: 700; font-variant-numeric: tabular-nums; }
.hs-sep { color: var(--qa-muted); opacity: 0.6; }
.hs-pending b { color: #b45309; }
.hero-side {
  position: relative;
  z-index: 1;
  display: flex;
  flex-direction: column;
  align-items: flex-end;
  gap: 10px;
  flex-shrink: 0;
}
.hero-user {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 6px 11px 6px 7px;
  border-radius: 12px;
  border: 1px solid var(--qa-border);
  background: var(--qa-surface);
  box-shadow: var(--qa-shadow-sm);
  max-width: 280px;
}
.hero-avatar {
  width: 28px;
  height: 28px;
  border-radius: 9px;
  flex-shrink: 0;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  color: #fff;
  font-size: 12px;
  font-weight: 800;
  background: linear-gradient(135deg, #4f46e5, #0ea5e9);
}
.hero-user-text { min-width: 0; }
.hero-user-name {
  font-size: 12.5px;
  font-weight: 700;
  color: var(--qa-text);
  line-height: 1.35;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  max-width: 190px;
}
.hero-user-role {
  display: inline-flex;
  align-items: center;
  gap: 3px;
  margin-top: 1px;
  font-size: 10.5px;
  line-height: 1.45;
  color: var(--qa-muted);
  white-space: nowrap;
}
.hero-actions :deep(.el-button) { height: 34px; }

/* ============================== Section heading ============================== */
.guard-section { margin-bottom: 16px; }
.section-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  flex-wrap: wrap;
  margin: 0 2px 10px;
}
.section-head-main { display: flex; align-items: baseline; gap: 9px; flex-wrap: wrap; }
.section-kicker {
  font-size: 10px;
  font-weight: 800;
  letter-spacing: 0.11em;
  color: var(--el-color-primary);
  text-transform: uppercase;
}
.section-title { margin: 0; font-size: 15px; font-weight: 700; letter-spacing: -0.01em; color: var(--qa-text); }
.section-meta {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  font-size: 12px;
  color: var(--qa-muted);
}
.section-meta .el-icon { flex-shrink: 0; }
.guard-grid { display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: 12px; }
.guard-card {
  position: relative;
  overflow: hidden;
  display: flex;
  flex-direction: column;
  gap: 7px;
  padding: 13px 14px 12px;
  border: 1px solid var(--qa-border);
  border-radius: 14px;
  background: var(--qa-surface);
  box-shadow: var(--qa-shadow-sm);
  transition: border-color 0.16s ease, box-shadow 0.16s ease, transform 0.16s ease;
}
.guard-card:hover {
  border-color: rgba(99, 102, 241, 0.36);
  box-shadow: var(--qa-shadow-md);
  transform: translateY(-1px);
}
.guard-top { display: flex; align-items: center; justify-content: space-between; }
.guard-icon {
  width: 34px;
  height: 34px;
  border-radius: 10px;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
}
.guard-icon.tone-indigo { color: #4f46e5; background: rgba(79, 70, 229, 0.1); border: 1px solid rgba(79, 70, 229, 0.14); }
.guard-icon.tone-sky { color: #0369a1; background: rgba(2, 132, 199, 0.1); border: 1px solid rgba(2, 132, 199, 0.14); }
.guard-icon.tone-green { color: #15803d; background: rgba(22, 163, 74, 0.1); border: 1px solid rgba(22, 163, 74, 0.16); }
.guard-icon.tone-amber { color: #b45309; background: rgba(217, 119, 6, 0.11); border: 1px solid rgba(217, 119, 6, 0.16); }
.guard-index {
  font-family: 'JetBrains Mono', Consolas, monospace;
  font-size: 10.5px;
  font-weight: 700;
  color: var(--qa-muted);
  opacity: 0.55;
  letter-spacing: 0.08em;
}
.guard-title { font-size: 14px; font-weight: 700; color: var(--qa-text); line-height: 1.4; }
.guard-desc { margin: 0; font-size: 12.5px; line-height: 1.65; color: var(--qa-muted); flex: 1; }
.guard-tag {
  align-self: flex-start;
  margin-top: 1px;
  padding: 1px 8px;
  border-radius: 999px;
  font-size: 10.5px;
  font-weight: 600;
  line-height: 17px;
  color: var(--qa-muted);
  background: var(--qa-surface-subtle);
  border: 1px solid var(--qa-border);
}

/* ============================== Common states ============================== */
.state-card {
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  text-align: center;
  gap: 6px;
  padding: 46px 20px;
  border: 1px dashed var(--qa-border);
  border-radius: 14px;
  background: var(--qa-surface);
}
.state-card.compact { padding: 32px 18px; }
.no-project-state { padding: 54px 20px; }
.state-icon {
  width: 52px;
  height: 52px;
  border-radius: 15px;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  margin-bottom: 4px;
  flex-shrink: 0;
  color: var(--el-color-primary);
  background: var(--el-color-primary-light-9);
  border: 1px solid var(--el-color-primary-light-8);
}
.state-icon.error { color: #b91c1c; background: rgba(220, 38, 38, 0.08); border-color: rgba(220, 38, 38, 0.22); }
.state-title { margin: 0; font-size: 15px; font-weight: 700; color: var(--qa-text); }
.state-desc { margin: 0; max-width: 520px; font-size: 12.5px; line-height: 1.7; color: var(--qa-muted); }
.state-actions { display: flex; align-items: center; justify-content: center; gap: 9px; flex-wrap: wrap; margin-top: 8px; }

.inline-error {
  display: flex;
  align-items: flex-start;
  gap: 8px;
  padding: 9px 11px;
  border-radius: 10px;
  border: 1px solid rgba(220, 38, 38, 0.24);
  background: rgba(220, 38, 38, 0.06);
  color: #b91c1c;
  font-size: 12px;
  line-height: 1.6;
  word-break: break-word;
}
.inline-error > .el-icon { flex-shrink: 0; margin-top: 2px; font-size: 15px; }
.inline-error-body { flex: 1; min-width: 0; }
.inline-error-body > div { word-break: break-word; }
.inline-error-hint { margin-top: 2px; opacity: 0.82; font-size: 11.5px; }
.inline-error :deep(.el-button) { flex-shrink: 0; height: auto; padding: 2px 4px; }
.list-error { margin-bottom: 10px; }
.perm-note {
  display: flex;
  align-items: flex-start;
  gap: 6px;
  padding: 8px 10px;
  border-radius: 9px;
  border: 1px dashed var(--qa-border);
  background: var(--qa-surface-subtle);
  font-size: 12px;
  line-height: 1.6;
  color: var(--qa-muted);
}
.perm-note .el-icon { flex-shrink: 0; margin-top: 2px; }
.mcp-error { margin-bottom: 10px; }

/* ============================== Layout ============================== */
.main-grid {
  display: grid;
  grid-template-columns: minmax(0, 1fr);
  gap: 16px;
  align-items: start;
}
.main-col { display:grid; grid-template-columns:minmax(300px, 0.85fr) minmax(400px,1.35fr); gap:16px; align-items:stretch;min-width:0 }
.flow-lines{display:flex;gap:8px;flex-wrap:wrap;margin-top:10px}
.flow-lines span{color:var(--el-color-primary);background:#6366f114;border-radius:6px;padding:6px 9px;font-size:12px}
@media(max-width:1150px){.main-col{display:flex;flex-direction:column;align-items:stretch}}
.main-grid.main-grid{grid-template-columns:minmax(0,1fr)}
.side-col { min-width: 0; }

/* ============================== Panels ============================== */
.panel {
  border: 1px solid var(--qa-border);
  border-radius: 16px;
  background: var(--qa-surface);
  box-shadow: var(--qa-shadow-sm);
  padding: 18px 18px 16px;
  min-width: 0;
}
.panel-head {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 12px;
  flex-wrap: wrap;
  margin-bottom: 12px;
}
.panel-head-main { flex: 1; min-width: 0; }
.panel-title-row { display: flex; align-items: center; gap: 10px; min-width: 0; }
.panel-icon {
  width: 34px;
  height: 34px;
  border-radius: 10px;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
}
.panel-icon.indigo { color: var(--el-color-primary); background: var(--el-color-primary-light-9); border: 1px solid var(--el-color-primary-light-8); }
.panel-icon.amber { color: #b45309; background: rgba(217, 119, 6, 0.11); border: 1px solid rgba(217, 119, 6, 0.2); }
.panel-icon.sky { color: #0369a1; background: rgba(2, 132, 199, 0.1); border: 1px solid rgba(2, 132, 199, 0.2); }
.panel-kicker {
  font-size: 10px;
  font-weight: 800;
  letter-spacing: 0.1em;
  color: var(--qa-muted);
  text-transform: uppercase;
  line-height: 1.35;
}
.panel-title {
  margin: 1px 0 0;
  font-size: 15.5px;
  font-weight: 700;
  color: var(--qa-text);
  letter-spacing: -0.01em;
  line-height: 1.4;
  display: flex;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
}
.panel-desc { margin: 8px 0 0; font-size: 12.5px; line-height: 1.65; color: var(--qa-muted); }
.title-count {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  min-width: 22px;
  height: 20px;
  padding: 0 7px;
  border-radius: 999px;
  background: var(--qa-surface-subtle);
  border: 1px solid var(--qa-border);
  font-size: 11.5px;
  font-weight: 700;
  color: var(--qa-muted);
  line-height: 1;
  font-variant-numeric: tabular-nums;
}
.soft-pill {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  padding: 3px 9px;
  border-radius: 999px;
  font-size: 11.5px;
  font-weight: 600;
  line-height: 18px;
  color: var(--qa-muted);
  background: var(--qa-surface-subtle);
  border: 1px solid var(--qa-border);
  white-space: nowrap;
  flex-shrink: 0;
}

/* ============================== Demo card ============================== */
.demo-body { display: flex; flex-direction: column; gap: 11px; }
.field { min-width: 0; display: flex; flex-direction: column; gap: 6px; }
.field-head { display: flex; align-items: baseline; justify-content: space-between; gap: 8px; flex-wrap: wrap; }
.field-label { font-size: 12px; font-weight: 700; color: var(--qa-text); letter-spacing: 0.01em; }
.field-hint { font-size: 11.5px; color: var(--qa-muted); line-height: 1.5; }
.field-error {
  display: flex;
  align-items: center;
  gap: 5px;
  flex-wrap: wrap;
  font-size: 11.5px;
  color: #b91c1c;
  line-height: 1.5;
}
.field-error .el-icon { flex-shrink: 0; }
.field-error :deep(.el-button) { height: auto; padding: 0 2px; }
.demo-options { display: grid; grid-template-columns: minmax(0, 1.35fr) minmax(0, 1fr); gap: 10px; }
.demo-options :deep(.el-select) { width: 100%; }
.demo-body :deep(.el-textarea__inner) { font-size: 13px; line-height: 1.7; }
.demo-foot {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  flex-wrap: wrap;
  margin-top: 2px;
}
.demo-note {
  display: flex;
  align-items: flex-start;
  gap: 6px;
  flex: 1;
  min-width: 220px;
  font-size: 11.5px;
  line-height: 1.65;
  color: var(--qa-muted);
}
.demo-note .el-icon { flex-shrink: 0; margin-top: 2px; color: var(--el-color-primary); }
.demo-foot :deep(.el-button) { height: 36px; flex-shrink: 0; font-weight: 600; }
.demo-foot :deep(.el-button--primary) {
  border: none;
  background: linear-gradient(135deg, #4f46e5, #6366f1);
  box-shadow: 0 6px 16px -6px rgba(79, 70, 229, 0.55);
}
.demo-foot :deep(.el-button--primary:hover) { background: linear-gradient(135deg, #4338ca, #4f46e5); }

/* ============================== Applied banner (inbox) ============================== */
.applied-banner {
  display: flex;
  align-items: flex-start;
  gap: 10px;
  padding: 11px 12px;
  margin-bottom: 12px;
  border-radius: 12px;
  border: 1px solid rgba(22, 163, 74, 0.28);
  background: linear-gradient(90deg, rgba(22, 163, 74, 0.09), rgba(22, 163, 74, 0.02));
}
.applied-icon { color: #16a34a; flex-shrink: 0; margin-top: 1px; display: inline-flex; }
.applied-main { flex: 1; min-width: 0; }
.applied-title { font-size: 13px; font-weight: 700; color: #166534; line-height: 1.5; }
.applied-desc { margin-top: 2px; font-size: 12px; line-height: 1.65; color: #15803d; word-break: break-word; }
.applied-actions { display: flex; align-items: center; gap: 6px; flex-wrap: wrap; margin-top: 7px; }
.applied-busy { display: inline-flex; align-items: center; gap: 4px; font-size: 11.5px; color: #15803d; }
.applied-banner :deep(.el-button.is-text) { color: #15803d; }
.applied-banner > :deep(.el-button.is-circle) { color: #15803d; flex-shrink: 0; }

/* ============================== Inbox ============================== */
.inbox-toolbar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
  flex-wrap: wrap;
  padding: 0 0 12px;
  margin-bottom: 12px;
  border-bottom: 1px solid var(--qa-border);
}
.filter-tabs {
  display: inline-flex;
  align-items: center;
  gap: 3px;
  padding: 3px;
  border-radius: 10px;
  background: var(--qa-surface-subtle);
  border: 1px solid var(--qa-border);
  flex-wrap: wrap;
}
.filter-tab {
  appearance: none;
  -webkit-appearance: none;
  border: 1px solid transparent;
  background: transparent;
  padding: 5px 10px;
  border-radius: 7px;
  font-family: inherit;
  font-size: 12px;
  font-weight: 600;
  line-height: 1.4;
  color: var(--qa-muted);
  cursor: pointer;
  display: inline-flex;
  align-items: center;
  gap: 6px;
  transition: color 0.16s ease, background 0.16s ease, border-color 0.16s ease;
}
.filter-tab:hover { color: var(--qa-text); background: rgba(148, 163, 184, 0.12); }
.filter-tab.active {
  color: var(--el-color-primary);
  background: var(--qa-surface);
  border-color: var(--el-color-primary-light-8);
  box-shadow: var(--qa-shadow-sm);
}
.filter-tab:focus-visible { outline: 2px solid var(--el-color-primary-light-5); outline-offset: 1px; }
.tab-count {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  min-width: 18px;
  height: 17px;
  padding: 0 5px;
  border-radius: 999px;
  font-size: 10.5px;
  font-weight: 700;
  line-height: 1;
  color: var(--qa-muted);
  background: rgba(148, 163, 184, 0.18);
  font-variant-numeric: tabular-nums;
}
.filter-tab.active .tab-count { background: var(--el-color-primary-light-9); color: var(--el-color-primary); }
.tab-count.hot { background: #fef3c7; color: #b45309; }
.filter-tab.active .tab-count.hot { background: #fef3c7; color: #b45309; }
.toolbar-summary { font-size: 12px; color: var(--qa-muted); white-space: nowrap; }
.toolbar-summary b { color: var(--qa-text); font-weight: 700; font-variant-numeric: tabular-nums; }

.inbox-skeleton { display: flex; flex-direction: column; gap: 10px; }
.skeleton-row { border: 1px solid var(--qa-border); border-radius: 14px; padding: 14px 16px; background: var(--qa-surface); }

.proposal-list { display: flex; flex-direction: column; gap: 10px; }
.proposal-item {
  position: relative;
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 13px 14px 13px 17px;
  border: 1px solid var(--qa-border);
  border-radius: 14px;
  background: var(--qa-surface);
  cursor: pointer;
  transition: border-color 0.16s ease, box-shadow 0.16s ease, transform 0.16s ease, background 0.16s ease;
}
.proposal-item::before {
  content: '';
  position: absolute;
  left: 0;
  top: 13px;
  bottom: 13px;
  width: 3px;
  border-radius: 0 3px 3px 0;
  background: transparent;
}
.proposal-item.st-pending::before { background: #f59e0b; }
.proposal-item.st-applied::before { background: #22c55e; }
.proposal-item.st-rejected::before { background: #ef4444; }
.proposal-item:hover {
  border-color: rgba(99, 102, 241, 0.4);
  box-shadow: var(--qa-shadow-md);
  transform: translateY(-1px);
}
.proposal-item:focus-visible { outline: 2px solid var(--el-color-primary-light-5); outline-offset: 2px; }
.proposal-item.st-applied {
  background: linear-gradient(90deg, rgba(34, 197, 94, 0.05), transparent 42%), var(--qa-surface);
}
.pi-main { flex: 1; min-width: 0; }
.pi-top { display: flex; align-items: center; gap: 6px 7px; flex-wrap: wrap; }
.pi-id {
  font-family: 'JetBrains Mono', Consolas, monospace;
  font-size: 11.5px;
  font-weight: 700;
  letter-spacing: 0.02em;
  color: var(--qa-muted);
}
.source-chip {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  padding: 1px 7px;
  border-radius: 6px;
  font-size: 11px;
  font-weight: 600;
  line-height: 17px;
  white-space: nowrap;
  color: var(--qa-muted);
  background: var(--qa-surface-subtle);
  border: 1px solid var(--qa-border);
}
.source-chip.src-mcp { color: #0369a1; background: #e0f2fe; border-color: #bae6fd; }
.source-chip.src-demo { color: #6d28d9; background: #ede9fe; border-color: #ddd6fe; }
.source-chip.src-api { color: #0f766e; background: #ccfbf1; border-color: #99f6e4; }
.pi-time {
  margin-left: auto;
  display: inline-flex;
  align-items: center;
  gap: 4px;
  font-size: 11.5px;
  color: var(--qa-muted);
  white-space: nowrap;
  font-variant-numeric: tabular-nums;
}
.pi-time .el-icon { flex-shrink: 0; }
.pi-title { margin: 7px 0 0; font-size: 14.5px; font-weight: 700; line-height: 1.45; color: var(--qa-text); word-break: break-word; }
.pi-req {
  margin: 5px 0 0;
  font-size: 12.5px;
  line-height: 1.6;
  color: var(--qa-muted);
  display: -webkit-box;
  -webkit-line-clamp: 2;
  -webkit-box-orient: vertical;
  overflow: hidden;
  word-break: break-word;
}
.pi-meta { display: flex; align-items: center; gap: 5px 12px; flex-wrap: wrap; margin-top: 9px; font-size: 11.5px; color: var(--qa-muted); }
.pi-meta-item { display: inline-flex; align-items: center; gap: 4px; min-width: 0; line-height: 1.5; }
.pi-meta-item .el-icon { flex-shrink: 0; }
.pi-side { flex-shrink: 0; display: flex; align-items: center; }
.pi-view-link {
  display: inline-flex;
  align-items: center;
  gap: 3px;
  font-size: 12px;
  font-weight: 600;
  color: var(--el-color-primary);
  white-space: nowrap;
  padding: 5px 7px;
  border-radius: 8px;
  transition: background 0.16s ease;
}
.proposal-item:hover .pi-view-link { background: var(--el-color-primary-light-9); }

/* ============================== MCP access card ============================== */
.mcp-head { display: flex; align-items: flex-start; justify-content: space-between; gap: 8px; flex-wrap: wrap; }
.mcp-lead { margin: 9px 0 12px; font-size: 12.5px; line-height: 1.65; color: var(--qa-muted); }
.manifest-state {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  padding: 2px 8px;
  border-radius: 999px;
  border: 1px solid var(--qa-border);
  background: var(--qa-surface-subtle);
  font-size: 10.5px;
  font-weight: 600;
  line-height: 18px;
  color: var(--qa-muted);
  white-space: nowrap;
}
.manifest-state .state-dot { width: 6px; height: 6px; border-radius: 50%; background: #94a3b8; flex-shrink: 0; }
.manifest-state.ok { color: #15803d; background: #f0fdf4; border-color: #bbf7d0; }
.manifest-state.ok .state-dot { background: #22c55e; }
.manifest-state.err { color: #b45309; background: #fffbeb; border-color: #fde68a; }
.manifest-state.err .state-dot { background: #f59e0b; }
.manifest-state.loading .state-dot { background: var(--el-color-primary); animation: ai-mcp-pulse 1.1s ease-in-out infinite; }
@keyframes ai-mcp-pulse { 0%, 100% { opacity: 0.35; } 50% { opacity: 1; } }
.mcp-safety {
  padding: 11px 12px;
  border-radius: 12px;
  border: 1px solid rgba(22, 163, 74, 0.26);
  background: linear-gradient(135deg, rgba(22, 163, 74, 0.08), rgba(13, 148, 136, 0.04));
}
.ms-title { display: flex; align-items: center; gap: 5px; font-size: 12px; font-weight: 700; color: #166534; }
.ms-title .el-icon { flex-shrink: 0; }
.ms-text { margin: 4px 0 0; font-size: 12px; line-height: 1.65; color: #15803d; word-break: break-word; }
.safety-flags { display: flex; flex-wrap: wrap; gap: 5px; margin-top: 8px; }
.safety-flag {
  padding: 1px 7px;
  border-radius: 999px;
  font-size: 10.5px;
  font-weight: 600;
  line-height: 18px;
  color: var(--qa-muted);
  background: var(--qa-surface);
  border: 1px solid var(--qa-border);
  word-break: break-word;
}
.safety-flag.tone-ok { color: #15803d; border-color: #bbf7d0; background: #f0fdf4; }
.safety-flag.tone-warn { color: #b45309; border-color: #fde68a; background: #fffbeb; }
.ms-approval {
  display: flex;
  align-items: flex-start;
  gap: 5px;
  margin-top: 7px;
  padding-top: 7px;
  border-top: 1px dashed rgba(22, 163, 74, 0.24);
  font-size: 11.5px;
  line-height: 1.6;
  color: #166534;
}
.ms-approval .el-icon { flex-shrink: 0; margin-top: 2px; }
.mcp-block { padding-top: 12px; margin-top: 12px; border-top: 1px dashed var(--qa-border); }
.block-head { display: flex; align-items: center; justify-content: space-between; gap: 8px; flex-wrap: wrap; margin-bottom: 7px; }
.block-title { display: inline-flex; align-items: center; gap: 5px; font-size: 12px; font-weight: 700; color: var(--qa-text); }
.block-title .el-icon { color: var(--el-color-primary); font-size: 14px; flex-shrink: 0; }
.block-head :deep(.el-button) { height: auto; padding: 2px 4px; font-size: 11.5px; }
.mcp-command {
  margin: 0;
  padding: 11px 12px;
  white-space: pre-wrap;
  word-break: break-all;
  max-height: none;
  font-size: 11.5px;
  line-height: 1.68;
}
.env-table { display: flex; flex-direction: column; gap: 4px; margin-top: 8px; }
.env-row {
  display: flex;
  align-items: baseline;
  gap: 8px;
  min-width: 0;
  padding: 5px 8px;
  border-radius: 7px;
  background: var(--qa-surface-subtle);
  border: 1px solid var(--qa-border);
  font-size: 11.5px;
  line-height: 1.5;
}
.env-key { flex-shrink: 0; font-size: 11.5px; font-weight: 700; color: var(--qa-text); }
.env-val { min-width: 0; color: var(--qa-muted); word-break: break-all; font-family: 'JetBrains Mono', Consolas, monospace; font-size: 11px; }
.mcp-tip { display: flex; align-items: flex-start; gap: 5px; margin-top: 8px; font-size: 11.5px; line-height: 1.6; color: var(--qa-muted); }
.mcp-tip .el-icon { flex-shrink: 0; margin-top: 2px; color: var(--el-color-primary); }
.tools-summary { font-size: 11px; color: var(--qa-muted); }
.tool-list { list-style: none; margin: 0; padding: 0; display: flex; flex-direction: column; gap: 6px; }
.tool-item { padding: 8px 9px; border-radius: 10px; border: 1px solid var(--qa-border); background: var(--qa-surface-subtle); }
.tool-top { display: flex; align-items: center; justify-content: space-between; gap: 6px 8px; flex-wrap: wrap; }
.tool-name { font-size: 11.5px; font-weight: 700; color: var(--qa-text); word-break: break-all; }
.tool-kind {
  flex-shrink: 0;
  padding: 1px 6px;
  border-radius: 999px;
  border: 1px solid transparent;
  font-size: 10.5px;
  font-weight: 700;
  line-height: 16px;
  white-space: nowrap;
}
.tool-kind.kind-read { color: #15803d; background: #dcfce7; border-color: #bbf7d0; }
.tool-kind.kind-proposal { color: #4338ca; background: #e0e7ff; border-color: #c7d2fe; }
.tool-kind.kind-danger { color: #b91c1c; background: #fee2e2; border-color: #fecaca; }
.tool-desc { margin: 4px 0 0; font-size: 11.5px; line-height: 1.55; color: var(--qa-muted); word-break: break-word; }
.tool-empty {
  padding: 12px;
  text-align: center;
  border: 1px dashed var(--qa-border);
  border-radius: 10px;
  background: var(--qa-surface-subtle);
  font-size: 12px;
  line-height: 1.6;
  color: var(--qa-muted);
}
.limits-line { display: flex; align-items: center; flex-wrap: wrap; gap: 4px 5px; margin-top: 8px; }
.limits-k { font-size: 10.5px; font-weight: 700; color: var(--qa-muted); margin-right: 1px; }
.limit-chip {
  padding: 1px 6px;
  border-radius: 5px;
  border: 1px solid var(--qa-border);
  background: var(--qa-surface-subtle);
  font-size: 10.5px;
  line-height: 17px;
  color: var(--qa-muted);
  white-space: nowrap;
}
.toggle-icon { margin-right: 2px; transition: transform 0.16s ease; }
.toggle-icon.open { transform: rotate(90deg); }
.mcp-json { margin: 0; max-height: 300px; white-space: pre; font-size: 11.5px; line-height: 1.6; }
.config-actions { display: flex; align-items: center; gap: 8px; flex-wrap: wrap; margin-top: 8px; }
.config-actions :deep(.el-button) { height: 28px; }
.config-hint { font-size: 11px; line-height: 1.5; color: var(--qa-muted); }
.mcp-guardrails { margin-top: 12px; padding-top: 11px; border-top: 1px dashed var(--qa-border); }
.mg-title { display: flex; align-items: center; gap: 5px; font-size: 11.5px; font-weight: 700; color: var(--qa-muted); letter-spacing: 0.02em; }
.mg-title .el-icon { color: var(--el-color-primary); flex-shrink: 0; }
.mg-list { margin: 6px 0 0; padding-left: 16px; display: flex; flex-direction: column; gap: 4px; font-size: 11.5px; line-height: 1.62; color: var(--qa-muted); }
.mg-list li::marker { color: var(--el-color-primary); }

/* ============================== Drawer content ============================== */
.drawer-head { min-width: 0; width: 100%; }
.dh-top { display: flex; align-items: center; gap: 6px 7px; flex-wrap: wrap; }
.dh-id {
  font-family: 'JetBrains Mono', Consolas, monospace;
  font-size: 11.5px;
  font-weight: 700;
  color: var(--qa-muted);
  letter-spacing: 0.03em;
}
.dh-sync { display: inline-flex; align-items: center; gap: 4px; font-size: 11px; color: var(--qa-muted); }
.dh-title { margin-top: 6px; font-size: 17px; font-weight: 800; letter-spacing: -0.01em; line-height: 1.4; color: var(--qa-text); word-break: break-word; }
.drawer-body { display: flex; flex-direction: column; gap: 11px; min-width: 0; }
.drawer-loading { display: flex; flex-direction: column; gap: 11px; }
.d-section {
  border: 1px solid var(--qa-border);
  border-radius: 14px;
  background: var(--qa-surface);
  padding: 12px 14px;
  min-width: 0;
}
.d-section-head { display: flex; align-items: center; justify-content: space-between; gap: 6px 10px; flex-wrap: wrap; margin-bottom: 8px; }
.d-label { display: inline-flex; align-items: center; gap: 6px; font-size: 12px; font-weight: 700; color: var(--qa-text); }
.d-label::before { content: ''; width: 3px; height: 12px; border-radius: 2px; background: var(--el-color-primary); flex-shrink: 0; }
.d-hint { font-size: 11px; color: var(--qa-muted); line-height: 1.5; }
.req-quote {
  margin: 0;
  padding: 10px 12px;
  border-radius: 10px;
  border: 1px solid var(--qa-border);
  border-left: 3px solid var(--el-color-primary);
  background: var(--qa-surface-subtle);
  font-size: 13px;
  line-height: 1.75;
  color: var(--qa-text);
  white-space: pre-wrap;
  word-break: break-word;
}
.req-empty { margin: 0; font-size: 12.5px; line-height: 1.7; color: var(--qa-muted); }
.risk-section {
  border-color: rgba(217, 119, 6, 0.3);
  background: linear-gradient(135deg, rgba(254, 243, 199, 0.42), var(--qa-surface) 62%);
}
.risk-text { display: flex; align-items: flex-start; gap: 7px; font-size: 12.5px; line-height: 1.7; color: var(--qa-text); white-space: pre-wrap; word-break: break-word; }
.risk-text .el-icon { color: #d97706; flex-shrink: 0; margin-top: 3px; }
.risk-empty { margin: 0; font-size: 12.5px; line-height: 1.7; color: var(--qa-muted); }
.val-box {
  display: flex;
  align-items: flex-start;
  gap: 7px;
  padding: 8px 10px;
  border-radius: 9px;
  border: 1px solid transparent;
  font-size: 12px;
  line-height: 1.65;
  word-break: break-word;
}
.val-box + .val-box { margin-top: 6px; }
.val-box > .el-icon { flex-shrink: 0; margin-top: 2px; font-size: 14px; }
.val-box.ok { color: #15803d; background: rgba(22, 163, 74, 0.07); border-color: rgba(22, 163, 74, 0.2); }
.val-box.warn { color: #b45309; background: rgba(217, 119, 6, 0.08); border-color: rgba(217, 119, 6, 0.24); }
.val-box.error { color: #b91c1c; background: rgba(220, 38, 38, 0.07); border-color: rgba(220, 38, 38, 0.24); }
.val-box.info { color: #0369a1; background: rgba(2, 132, 199, 0.07); border-color: rgba(2, 132, 199, 0.22); }
.val-box-title { font-weight: 700; margin-bottom: 1px; }
.val-list { margin: 2px 0 0; padding-left: 16px; display: flex; flex-direction: column; gap: 2px; }
.append-note {
  display: flex;
  align-items: flex-start;
  gap: 9px;
  padding: 11px 13px;
  border-radius: 12px;
  border: 1px solid var(--el-color-primary-light-8);
  background: linear-gradient(135deg, var(--el-color-primary-light-9), var(--qa-surface) 72%);
}
.append-icon { color: var(--el-color-primary); flex-shrink: 0; margin-top: 1px; }
.append-body { min-width: 0; }
.append-title { font-size: 12.5px; font-weight: 700; color: var(--qa-text); line-height: 1.5; }
.append-text { margin: 3px 0 0; font-size: 12px; line-height: 1.72; color: var(--qa-muted); word-break: break-word; }
.append-text b { color: var(--qa-text); font-weight: 700; }
.append-list { margin: 6px 0 0; padding-left: 16px; display: flex; flex-direction: column; gap: 2px; font-size: 11.5px; line-height: 1.62; color: var(--qa-muted); }

.case-preview { border: 1px solid var(--qa-border); border-radius: 14px; background: var(--qa-surface); overflow: hidden; min-width: 0; }
.cp-head {
  padding: 12px 14px 11px;
  border-bottom: 1px solid var(--qa-border);
  background: linear-gradient(135deg, var(--qa-surface-subtle), var(--qa-surface) 75%);
}
.cp-kicker-row { display: flex; align-items: center; justify-content: space-between; gap: 6px 10px; flex-wrap: wrap; }
.cp-kicker { font-size: 10px; font-weight: 800; letter-spacing: 0.1em; color: var(--qa-muted); text-transform: uppercase; }
.cp-state {
  padding: 1px 8px;
  border-radius: 999px;
  border: 1px solid transparent;
  font-size: 10.5px;
  font-weight: 700;
  line-height: 18px;
  white-space: nowrap;
}
.cp-state.st-pending { color: #b45309; background: #fef3c7; border-color: #fde68a; }
.cp-state.st-applied { color: #15803d; background: #dcfce7; border-color: #bbf7d0; }
.cp-state.st-rejected { color: #b91c1c; background: #fee2e2; border-color: #fecaca; }
.cp-title { margin: 7px 0 0; font-size: 16px; font-weight: 800; line-height: 1.45; letter-spacing: -0.01em; color: var(--qa-text); word-break: break-word; }
.cp-tags { display: flex; align-items: center; gap: 5px 6px; flex-wrap: wrap; margin-top: 7px; }
.cp-tag { gap: 4px; }
.cp-desc { margin: 8px 0 0; font-size: 12.5px; line-height: 1.7; color: var(--qa-muted); white-space: pre-wrap; word-break: break-word; }
.cp-body { padding: 12px 14px 13px; display: flex; flex-direction: column; gap: 11px; min-width: 0; }
.cp-stats { display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: 7px; }
.cp-stat {
  padding: 7px 6px 6px;
  border-radius: 10px;
  border: 1px solid var(--qa-border);
  background: var(--qa-surface-subtle);
  text-align: center;
  min-width: 0;
}
.cp-stat-num { font-size: 18px; font-weight: 800; line-height: 1.2; color: var(--qa-text); font-variant-numeric: tabular-nums; }
.cp-stat-label { margin-top: 1px; font-size: 11px; color: var(--qa-muted); }
.preview-block { padding-top: 10px; border-top: 1px dashed var(--qa-border); min-width: 0; }
.preview-block-head { display: flex; align-items: center; justify-content: space-between; gap: 5px 8px; flex-wrap: wrap; margin-bottom: 7px; }
.pb-title { display: inline-flex; align-items: center; gap: 5px; font-size: 12px; font-weight: 700; color: var(--qa-text); }
.pb-title .el-icon { color: var(--el-color-primary); font-size: 14px; flex-shrink: 0; }
.pb-sub { font-size: 10.5px; line-height: 1.5; color: var(--qa-muted); }
.pb-empty {
  padding: 10px;
  border: 1px dashed var(--qa-border);
  border-radius: 9px;
  background: var(--qa-surface-subtle);
  font-size: 12px;
  line-height: 1.6;
  color: var(--qa-muted);
  text-align: center;
}
.node-list { display: flex; flex-direction: column; gap: 6px; }
.node-item {
  display: flex;
  align-items: flex-start;
  gap: 8px;
  padding: 8px 9px;
  border: 1px solid var(--qa-border);
  border-radius: 10px;
  background: var(--qa-surface-subtle);
  min-width: 0;
}
.node-item.is-missing { border-color: rgba(217, 119, 6, 0.42); }
.node-item.is-off { opacity: 0.62; }
.node-seq {
  flex-shrink: 0;
  width: 20px;
  height: 20px;
  margin-top: 1px;
  border-radius: 6px;
  border: 1px solid var(--el-color-primary-light-8);
  background: var(--el-color-primary-light-9);
  color: var(--el-color-primary);
  display: inline-flex;
  align-items: center;
  justify-content: center;
  font-size: 10.5px;
  font-weight: 800;
  line-height: 1;
  font-variant-numeric: tabular-nums;
}
.node-body { flex: 1; min-width: 0; }
.node-line { display: flex; align-items: center; gap: 5px 6px; flex-wrap: wrap; }
.node-alias { font-size: 12px; font-weight: 700; color: var(--qa-text); word-break: break-all; }
.node-arrow { color: var(--qa-muted); flex-shrink: 0; }
.node-op { font-size: 12.5px; font-weight: 600; color: var(--qa-text); word-break: break-all; }
.node-flags { display: flex; align-items: center; gap: 4px 5px; flex-wrap: wrap; margin-top: 5px; }
.flag {
  padding: 1px 6px;
  border-radius: 5px;
  border: 1px solid var(--qa-border);
  background: var(--qa-surface);
  font-size: 10.5px;
  font-weight: 600;
  line-height: 17px;
  color: var(--qa-muted);
  white-space: nowrap;
}
.flag.warn { color: #b45309; background: #fef3c7; border-color: #fde68a; }
.flag.override { white-space: normal; word-break: break-word; border-style: dashed; }
.mini-warn {
  padding: 0 5px;
  border-radius: 5px;
  border: 1px solid #fde68a;
  background: #fef3c7;
  color: #b45309;
  font-size: 10.5px;
  font-weight: 700;
  line-height: 17px;
  white-space: nowrap;
}
.mini-muted { font-size: 10.5px; color: var(--qa-muted); white-space: nowrap; }
.edge-list { display: flex; flex-wrap: wrap; gap: 5px 6px; }
.edge-item {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  padding: 4px 8px;
  border: 1px solid var(--qa-border);
  border-radius: 8px;
  background: var(--qa-surface-subtle);
  max-width: 100%;
  flex-wrap: wrap;
}
.edge-item.is-missing { border-color: rgba(217, 119, 6, 0.42); }
.edge-alias { font-size: 11.5px; font-weight: 600; color: var(--qa-text); word-break: break-all; }
.edge-arrow { color: var(--el-color-primary); flex-shrink: 0; }
.row-list { display: flex; flex-direction: column; gap: 6px; }
.data-row { padding: 8px 9px; border: 1px solid var(--qa-border); border-radius: 10px; background: var(--qa-surface-subtle); min-width: 0; }
.data-row.is-off { opacity: 0.65; }
.data-row-head { display: flex; align-items: center; gap: 6px; flex-wrap: wrap; }
.row-seq {
  width: 18px;
  height: 18px;
  border-radius: 5px;
  border: 1px solid var(--qa-border);
  background: var(--qa-surface);
  color: var(--qa-muted);
  font-size: 10px;
  font-weight: 700;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
  line-height: 1;
}
.row-label { font-size: 12px; font-weight: 700; color: var(--qa-text); word-break: break-word; min-width: 0; }
.row-state {
  margin-left: auto;
  padding: 0 6px;
  border-radius: 999px;
  border: 1px solid #bbf7d0;
  background: #dcfce7;
  color: #15803d;
  font-size: 10.5px;
  font-weight: 600;
  line-height: 17px;
  white-space: nowrap;
}
.row-state.off { color: var(--qa-muted); background: var(--qa-surface); border-color: var(--qa-border); }
.row-fields { display: flex; flex-wrap: wrap; gap: 4px 6px; margin-top: 6px; }
.row-field {
  display: inline-flex;
  align-items: center;
  max-width: 100%;
  border: 1px solid var(--qa-border);
  border-radius: 6px;
  overflow: hidden;
  background: var(--qa-surface);
  font-size: 11px;
  min-width: 0;
}
.rf-k {
  flex-shrink: 0;
  max-width: 130px;
  padding: 1px 5px;
  border-right: 1px solid var(--qa-border);
  background: var(--qa-surface-subtle);
  color: var(--qa-muted);
  font-weight: 600;
  font-size: 10.5px;
  line-height: 1.65;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}
.rf-v {
  max-width: 240px;
  padding: 1px 6px;
  color: var(--qa-text);
  line-height: 1.65;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}
.row-fields-empty { margin-top: 5px; font-size: 11.5px; color: var(--qa-muted); }

.audit-grid { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 7px 9px; }
.audit-cell {
  min-width: 0;
  padding: 8px 10px;
  border: 1px solid var(--qa-border);
  border-radius: 9px;
  background: var(--qa-surface-subtle);
}
.audit-cell.wide { grid-column: 1 / -1; }
.audit-k { margin-bottom: 3px; font-size: 10.5px; font-weight: 700; letter-spacing: 0.05em; color: var(--qa-muted); text-transform: uppercase; }
.audit-v { display: flex; align-items: center; gap: 6px; flex-wrap: wrap; font-size: 12.5px; line-height: 1.6; color: var(--qa-text); word-break: break-word; }
.mono-chip {
  display: inline-block;
  padding: 1px 6px;
  border-radius: 6px;
  border: 1px solid var(--el-color-primary-light-8);
  background: var(--el-color-primary-light-9);
  color: var(--el-color-primary);
  font-family: 'JetBrains Mono', Consolas, monospace;
  font-size: 11.5px;
  font-weight: 600;
  line-height: 1.6;
  word-break: break-all;
}

.applied-result {
  display: flex;
  align-items: flex-start;
  gap: 9px;
  padding: 12px 13px;
  border-radius: 12px;
  border: 1px solid rgba(22, 163, 74, 0.28);
  background: linear-gradient(135deg, rgba(22, 163, 74, 0.11), rgba(22, 163, 74, 0.03));
}
.ar-icon { color: #16a34a; flex-shrink: 0; margin-top: 1px; }
.ar-main { flex: 1; min-width: 0; }
.ar-title { font-size: 13.5px; font-weight: 700; line-height: 1.5; color: #166534; }
.ar-desc { margin-top: 3px; font-size: 12px; line-height: 1.65; color: #15803d; word-break: break-word; }
.ar-desc .mono-chip { color: #166534; background: rgba(255, 255, 255, 0.72); border-color: rgba(22, 163, 74, 0.26); }
.ar-actions { display: flex; align-items: center; gap: 7px 8px; flex-wrap: wrap; margin-top: 8px; }
.ar-busy { display: inline-flex; align-items: center; gap: 4px; font-size: 11.5px; color: #15803d; }
.ar-warn { font-size: 11.5px; color: #b45309; }

.drawer-footer { display: flex; align-items: center; justify-content: space-between; gap: 9px; flex-wrap: wrap; }
.df-hint { display: flex; align-items: flex-start; gap: 5px; flex: 1; min-width: 220px; font-size: 12px; line-height: 1.55; color: var(--qa-muted); }
.df-hint .el-icon { flex-shrink: 0; margin-top: 2px; }
.df-hint.warn { color: #b45309; }
.df-hint.ok { color: #15803d; }
.df-actions { display: flex; align-items: center; gap: 8px; flex-wrap: wrap; margin-left: auto; }
.btn-wrap { display: inline-flex; }

/* ============================== Dialog content ============================== */
.dg-head { display: flex; align-items: center; gap: 10px; min-width: 0; }
.dg-icon {
  width: 34px;
  height: 34px;
  border-radius: 10px;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
}
.dg-icon.approve { color: var(--el-color-primary); background: var(--el-color-primary-light-9); border: 1px solid var(--el-color-primary-light-8); }
.dg-icon.reject { color: #b91c1c; background: #fee2e2; border: 1px solid #fecaca; }
.dg-head-text { min-width: 0; }
.dg-title { font-size: 15px; font-weight: 700; line-height: 1.4; color: var(--qa-text); }
.dg-sub { margin-top: 2px; font-size: 11.5px; line-height: 1.5; color: var(--qa-muted); word-break: break-word; }
.dg-body { display: flex; flex-direction: column; gap: 11px; }
.confirm-note {
  display: flex;
  align-items: flex-start;
  gap: 9px;
  padding: 10px 11px;
  border-radius: 11px;
  border: 1px solid rgba(22, 163, 74, 0.26);
  background: rgba(22, 163, 74, 0.06);
}
.confirm-note.neutral { border-color: var(--qa-border); background: var(--qa-surface-subtle); }
.cn-icon { color: #15803d; flex-shrink: 0; margin-top: 1px; }
.confirm-note.neutral .cn-icon { color: var(--el-color-primary); }
.cn-title { font-size: 12.5px; font-weight: 700; line-height: 1.55; color: var(--qa-text); }
.cn-text { margin: 3px 0 0; font-size: 12px; line-height: 1.65; color: var(--qa-muted); word-break: break-word; }
.dg-summary {
  display: flex;
  flex-direction: column;
  gap: 4px;
  padding: 8px 10px;
  border: 1px solid var(--qa-border);
  border-radius: 10px;
  background: var(--qa-surface-subtle);
}
.sum-row { display: flex; align-items: flex-start; gap: 8px; font-size: 12px; line-height: 1.55; }
.sum-k { flex-shrink: 0; width: 72px; color: var(--qa-muted); }
.sum-v { flex: 1; min-width: 0; color: var(--qa-text); font-weight: 500; word-break: break-word; }
.dg-field { display: flex; flex-direction: column; gap: 6px; }
.dg-field :deep(.el-textarea__inner) { font-size: 13px; line-height: 1.65; }
.dialog-error { margin-top: 0; }
.dg-footer { display: flex; align-items: center; justify-content: flex-end; gap: 8px; flex-wrap: wrap; }

/* ============================== Dark mode ============================== */
html.dark .hero {
  background:
    radial-gradient(120% 160% at 100% 0%, rgba(99, 102, 241, 0.26) 0%, rgba(99, 102, 241, 0) 58%),
    radial-gradient(110% 150% at 0% 100%, rgba(20, 184, 166, 0.14) 0%, rgba(20, 184, 166, 0) 55%),
    var(--qa-surface);
}
html.dark .hero-art { border-color: rgba(129, 140, 248, 0.2); box-shadow: 0 0 0 28px rgba(99, 102, 241, 0.06), 0 0 0 56px rgba(99, 102, 241, 0.04), 0 0 0 84px rgba(99, 102, 241, 0.022); }
html.dark .hero-badge.primary { color: #c7d2fe; background: linear-gradient(135deg, rgba(99, 102, 241, 0.22), rgba(14, 165, 233, 0.12)); border-color: rgba(129, 140, 248, 0.36); }
html.dark .hs-pending b { color: #fcd34d; }
html.dark .guard-icon.tone-indigo { color: #a5b4fc; background: rgba(99, 102, 241, 0.18); border-color: rgba(129, 140, 248, 0.28); }
html.dark .guard-icon.tone-sky { color: #7dd3fc; background: rgba(3, 105, 161, 0.24); border-color: rgba(56, 189, 248, 0.28); }
html.dark .guard-icon.tone-green { color: #86efac; background: rgba(22, 163, 74, 0.16); border-color: rgba(74, 222, 128, 0.3); }
html.dark .guard-icon.tone-amber { color: #fcd34d; background: rgba(180, 83, 9, 0.2); border-color: rgba(251, 191, 36, 0.32); }
html.dark .state-icon.error { color: #fca5a5; background: rgba(185, 28, 28, 0.16); border-color: rgba(248, 113, 113, 0.34); }
html.dark .inline-error { color: #fca5a5; background: rgba(185, 28, 28, 0.14); border-color: rgba(248, 113, 113, 0.3); }
html.dark .field-error { color: #fca5a5; }
html.dark .panel-icon.amber { color: #fcd34d; background: rgba(180, 83, 9, 0.2); border-color: rgba(251, 191, 36, 0.32); }
html.dark .panel-icon.sky { color: #7dd3fc; background: rgba(3, 105, 161, 0.24); border-color: rgba(56, 189, 248, 0.28); }
html.dark .demo-foot :deep(.el-button--primary) { background: linear-gradient(135deg, #6366f1, #818cf8); box-shadow: 0 6px 18px -6px rgba(99, 102, 241, 0.65); }
html.dark .applied-banner { border-color: rgba(74, 222, 128, 0.3); background: linear-gradient(90deg, rgba(22, 163, 74, 0.16), rgba(22, 163, 74, 0.04)); }
html.dark .applied-icon { color: #86efac; }
html.dark .applied-title { color: #86efac; }
html.dark .applied-desc { color: #bbf7d0; }
html.dark .applied-busy { color: #86efac; }
html.dark .applied-banner :deep(.el-button.is-text) { color: #86efac; }
html.dark .applied-banner > :deep(.el-button.is-circle) { color: #86efac; }
html.dark .tab-count.hot,
html.dark .filter-tab.active .tab-count.hot { background: rgba(180, 83, 9, 0.28); color: #fcd34d; }
html.dark .proposal-item.st-applied { background: linear-gradient(90deg, rgba(34, 197, 94, 0.09), transparent 42%), var(--qa-surface); }
html.dark .source-chip.src-mcp { color: #7dd3fc; background: rgba(3, 105, 161, 0.24); border-color: rgba(56, 189, 248, 0.3); }
html.dark .source-chip.src-demo { color: #d8b4fe; background: rgba(126, 34, 206, 0.22); border-color: rgba(168, 85, 247, 0.34); }
html.dark .source-chip.src-api { color: #5eead4; background: rgba(13, 148, 136, 0.2); border-color: rgba(45, 212, 191, 0.3); }
html.dark .manifest-state.ok { color: #86efac; background: rgba(22, 163, 74, 0.16); border-color: rgba(74, 222, 128, 0.3); }
html.dark .manifest-state.err { color: #fcd34d; background: rgba(180, 83, 9, 0.2); border-color: rgba(251, 191, 36, 0.32); }
html.dark .mcp-safety { border-color: rgba(74, 222, 128, 0.28); background: linear-gradient(135deg, rgba(22, 163, 74, 0.14), rgba(13, 148, 136, 0.06)); }
html.dark .ms-title { color: #86efac; }
html.dark .ms-text { color: #bbf7d0; }
html.dark .ms-approval { color: #bbf7d0; border-top-color: rgba(74, 222, 128, 0.24); }
html.dark .safety-flag.tone-ok { color: #86efac; background: rgba(22, 163, 74, 0.16); border-color: rgba(74, 222, 128, 0.3); }
html.dark .safety-flag.tone-warn { color: #fcd34d; background: rgba(180, 83, 9, 0.2); border-color: rgba(251, 191, 36, 0.32); }
html.dark .tool-kind.kind-read { color: #86efac; background: rgba(22, 163, 74, 0.16); border-color: rgba(74, 222, 128, 0.3); }
html.dark .tool-kind.kind-proposal { color: #a5b4fc; background: rgba(79, 70, 229, 0.2); border-color: rgba(129, 140, 248, 0.32); }
html.dark .tool-kind.kind-danger { color: #fca5a5; background: rgba(185, 28, 28, 0.18); border-color: rgba(248, 113, 113, 0.34); }
html.dark .risk-section { border-color: rgba(251, 191, 36, 0.28); background: linear-gradient(135deg, rgba(180, 83, 9, 0.16), var(--qa-surface) 65%); }
html.dark .risk-text .el-icon { color: #fbbf24; }
html.dark .val-box.ok { color: #86efac; background: rgba(22, 163, 74, 0.14); border-color: rgba(74, 222, 128, 0.28); }
html.dark .val-box.warn { color: #fcd34d; background: rgba(180, 83, 9, 0.18); border-color: rgba(251, 191, 36, 0.3); }
html.dark .val-box.error { color: #fca5a5; background: rgba(185, 28, 28, 0.16); border-color: rgba(248, 113, 113, 0.32); }
html.dark .val-box.info { color: #7dd3fc; background: rgba(3, 105, 161, 0.18); border-color: rgba(56, 189, 248, 0.28); }
html.dark .cp-state.st-pending { color: #fcd34d; background: rgba(180, 83, 9, 0.24); border-color: rgba(251, 191, 36, 0.34); }
html.dark .cp-state.st-applied { color: #86efac; background: rgba(22, 163, 74, 0.16); border-color: rgba(74, 222, 128, 0.3); }
html.dark .cp-state.st-rejected { color: #fca5a5; background: rgba(185, 28, 28, 0.18); border-color: rgba(248, 113, 113, 0.34); }
html.dark .flag.warn,
html.dark .mini-warn { color: #fcd34d; background: rgba(180, 83, 9, 0.24); border-color: rgba(251, 191, 36, 0.34); }
html.dark .row-state { color: #86efac; background: rgba(22, 163, 74, 0.16); border-color: rgba(74, 222, 128, 0.3); }
html.dark .row-state.off { color: var(--qa-muted); background: var(--qa-surface); border-color: var(--qa-border); }
html.dark .applied-result { border-color: rgba(74, 222, 128, 0.3); background: linear-gradient(135deg, rgba(22, 163, 74, 0.16), rgba(22, 163, 74, 0.04)); }
html.dark .ar-icon { color: #86efac; }
html.dark .ar-title { color: #86efac; }
html.dark .ar-desc { color: #bbf7d0; }
html.dark .ar-desc .mono-chip { color: #bbf7d0; background: rgba(22, 163, 74, 0.16); border-color: rgba(74, 222, 128, 0.3); }
html.dark .ar-busy { color: #86efac; }
html.dark .ar-warn { color: #fcd34d; }
html.dark .df-hint.warn { color: #fcd34d; }
html.dark .df-hint.ok { color: #86efac; }
html.dark .dg-icon.reject { color: #fca5a5; background: rgba(185, 28, 28, 0.2); border-color: rgba(248, 113, 113, 0.32); }
html.dark .confirm-note { border-color: rgba(74, 222, 128, 0.28); background: rgba(22, 163, 74, 0.12); }
html.dark .confirm-note .cn-icon { color: #86efac; }
html.dark .confirm-note.neutral .cn-icon { color: var(--el-color-primary); }
html.dark .state-icon { background: rgba(99, 102, 241, 0.16); border-color: rgba(129, 140, 248, 0.28); }

/* ============================== Responsive ============================== */
@media (max-width: 1240px) {
  .main-grid { grid-template-columns: minmax(0, 1fr) 360px; }
  .guard-grid { grid-template-columns: repeat(2, minmax(0, 1fr)); }
  .hero-art { right: 190px; }
}
@media (max-width: 1080px) {
  .main-grid { grid-template-columns: minmax(0, 1fr); }
  .hero-art { display: none; }
}
@media (max-width: 760px) {
  .guard-grid { grid-template-columns: 1fr; }
  .demo-options { grid-template-columns: 1fr; }
  .hero { padding: 16px 15px; flex-direction: column; gap: 12px; }
  .hero-side { flex-direction: row; align-items: center; justify-content: space-between; width: 100%; }
  .hero-title { font-size: 21px; }
  .hero-summary { width: 100%; }
  .panel { padding: 14px 13px 13px; }
  .pi-time { margin-left: 0; }
  .cp-stats { grid-template-columns: repeat(2, minmax(0, 1fr)); }
  .audit-grid { grid-template-columns: 1fr; }
  .applied-banner { flex-wrap: wrap; }
  .mcp-command { font-size: 11px; }
  .drawer-footer { flex-direction: column; align-items: stretch; }
  .df-actions { margin-left: 0; justify-content: flex-end; }
  .df-hint { min-width: 0; }
  .rf-v { max-width: 170px; }
}
@media (max-width: 560px) {
  .hero-user { max-width: 100%; }
  .proposal-item { flex-wrap: wrap; align-items: flex-start; }
  .pi-side { width: 100%; justify-content: flex-end; margin-top: -4px; }
  .pi-view-link { padding: 2px 4px; }
  .inbox-toolbar { align-items: flex-start; }
  .toolbar-summary { padding-left: 2px; }
  .node-flags .flag { white-space: normal; }
  .demo-foot :deep(.el-button) { width: 100%; }
  .hero-user-role { white-space: normal; }
  .cp-head, .cp-body { padding-left: 11px; padding-right: 11px; }
  .d-section { padding: 11px; }
  .dg-footer :deep(.el-button) { flex: 1; }
  .dg-summary .sum-k { width: 62px; }
}
@media (prefers-reduced-motion: reduce) {
  .guard-card, .proposal-item { transition: none; }
  .guard-card:hover, .proposal-item:hover { transform: none; }
  .manifest-state.loading .state-dot { animation: none; }
}
</style>

<style>
/* Drawer shell only (Element Plus teleports the drawer outside this component's scope). */
.el-drawer.ai-mcp-detail-drawer { background: var(--qa-surface); }
.el-drawer.ai-mcp-detail-drawer .el-drawer__header {
  margin-bottom: 0;
  padding: 16px 22px 13px;
  align-items: flex-start;
  border-bottom: 1px solid var(--qa-border);
}
.el-drawer.ai-mcp-detail-drawer .el-drawer__close-btn { color: var(--qa-muted); margin-top: 2px; }
.el-drawer.ai-mcp-detail-drawer .el-drawer__close-btn:hover,
.el-drawer.ai-mcp-detail-drawer .el-drawer__close-btn:focus { color: var(--el-color-primary); }
.el-drawer.ai-mcp-detail-drawer .el-drawer__body { padding: 16px 22px 22px; background: var(--qa-bg); }
.el-drawer.ai-mcp-detail-drawer .el-drawer__footer {
  padding: 11px 22px;
  border-top: 1px solid var(--qa-border);
  background: var(--qa-surface);
  text-align: left;
}
html.dark .el-drawer.ai-mcp-detail-drawer .el-drawer__header { border-bottom-color: var(--qa-border); }
@media (max-width: 640px) {
  .el-drawer.ai-mcp-detail-drawer .el-drawer__header { padding: 13px 14px 11px; }
  .el-drawer.ai-mcp-detail-drawer .el-drawer__body { padding: 12px 12px 18px; }
  .el-drawer.ai-mcp-detail-drawer .el-drawer__footer { padding: 10px 14px; }
}
</style>
