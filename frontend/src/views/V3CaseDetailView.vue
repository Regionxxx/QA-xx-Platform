<template>
  <div class="v3-detail-page">
    <div class="detail-topbar">
      <div class="topbar-left">
        <el-button class="back-btn" text :icon="ArrowLeft" @click="goBack">返回用例库</el-button>
        <span class="crumb-sep">/</span>
        <span class="crumb-current">用例详情</span>
        <span v-if="caseItem" class="crumb-id">{{ caseItem.id }}</span>
      </div>
      <div class="topbar-right">
        <el-button
          :icon="Refresh"
          :loading="refreshing"
          :disabled="!appStore.currentProjectId"
          @click="refreshAll"
        >
          刷新
        </el-button>
      </div>
    </div>

    <div v-if="!appStore.currentProjectId" class="state-card">
      <div class="state-icon"><el-icon :size="28"><Folder /></el-icon></div>
      <h3 class="state-title">请先选择项目</h3>
      <p class="state-desc">测试用例按项目隔离。请在页面顶部的项目选择器中选择一个项目后再查看用例详情。</p>
    </div>

    <div v-else-if="pageLoading" class="skeleton-panel">
      <el-skeleton :rows="10" animated />
    </div>

    <div v-else-if="loadError" class="state-card">
      <div class="state-icon error"><el-icon :size="28"><Warning /></el-icon></div>
      <h3 class="state-title">用例详情加载失败</h3>
      <p class="state-desc">{{ loadError }}</p>
      <div class="state-actions">
        <el-button type="primary" :icon="Refresh" @click="loadCase('retry')">重新加载</el-button>
        <el-button @click="goBack">返回用例库</el-button>
      </div>
    </div>

    <div v-else-if="!caseItem" class="state-card">
      <div class="state-icon"><el-icon :size="28"><Document /></el-icon></div>
      <h3 class="state-title">未找到该用例</h3>
      <p class="state-desc">
        用例可能已被删除，或不属于当前项目。请返回用例库重新选择；如刚完成删除，可先刷新页面。
      </p>
      <div class="state-actions">
        <el-button type="primary" :icon="ArrowLeft" @click="goBack">返回用例库</el-button>
        <el-button :icon="Refresh" @click="refreshAll">刷新</el-button>
      </div>
    </div>

    <template v-else-if="caseItem">
      <SessionBook :key="appStore.currentProjectId+'-'+caseItem.id" :item="caseItem" @refresh="refreshAll"/>
      <section class="hero-card" :class="{ 'is-needs-retest': caseItem.needs_retest }">
        <div class="hero-main">
          <div class="hero-kicker">
            <span class="tc-id" :title="'用例编号：' + caseItem.id">{{ caseItem.id }}</span>
            <span class="v3-prio" :class="priorityClass(caseItem.priority)">{{ caseItem.priority }}</span>
            <span class="hero-module">
              <el-icon><Folder /></el-icon>{{ moduleLabel(store.modules, caseItem.module_id) }}
            </span>
            <span v-if="caseItem.created_by" class="hero-creator">
              <el-icon><User /></el-icon>创建人 {{ caseItem.created_by }}
            </span>
          </div>
          <h1 class="hero-title">{{ caseItem.title }}</h1>
          <div class="hero-meta">
            <span>用例负责人 · {{caseItem.owner||'未指定'}}</span>
            <el-button v-for="bug in related" :key="bug.id" text type="primary" @click="router.push({path:'/defects',query:{focusBugId:bug.id}})">{{bug.bugCode}} · {{bug.title}}</el-button>
          </div>
          <p v-if="runs[0]?.failure_analysis?.failures?.[0]?.reason" class="hero-meta">最近失败 · {{runs[0].failure_analysis.failures[0].reason}}</p>
          <div class="hero-meta">
            <span class="v3-status-pill" :class="statusClass(caseItem.status, caseItem.needs_retest)">
              {{ caseStatusText(caseItem) }}
            </span>
            <span v-if="heroSublabel" class="hero-sublabel">{{ heroSublabel }}</span>
            <span v-if="caseItem.tags && caseItem.tags.length" class="hero-tags">
              <span v-for="tag in caseItem.tags" :key="tag" class="v3-tag">{{ tag }}</span>
            </span>
            <span class="hero-updated">
              <el-icon><Clock /></el-icon>更新于 {{ formatDateTime(caseItem.updated_at) }}
            </span>
          </div>
        </div>
        <div class="hero-side">
          <div class="hero-actions">
            <el-button type="primary" :icon="Connection" @click="goOrchestration">去自动化编排</el-button>
            <template v-if="appStore.canWriteAsset">
              <el-button type="success" plain :icon="CircleCheck" @click="openMarkDialog('passed')">人工通过</el-button>
              <el-button type="danger" plain :icon="CircleClose" @click="openMarkDialog('failed')">人工失败</el-button>
              <el-button type="warning" plain :icon="Warning" @click="openMarkDialog('blocked')">人工阻塞</el-button>
            </template>
            <span v-else class="readonly-chip"><el-icon><Lock /></el-icon>只读角色 · 仅可查看</span>
          </div>
          <div v-if="appStore.canWriteAsset" class="hero-actions-hint">
            人工标记会二次确认，并记录操作人、时间与备注。
          </div>
        </div>
      </section>

      <div v-if="caseItem.needs_retest" class="retest-banner">
        <div class="retest-icon"><el-icon :size="18"><RefreshRight /></el-icon></div>
        <div class="retest-body">
          <div class="retest-title">需复测 <span class="retest-chip">叠加标记</span></div>
          <div class="retest-reason">
            {{ caseItem.needs_retest_reason || '接口定义、编排或数据发生可能影响结果的变更，当前通过结果可能已失效。' }}
          </div>
          <div class="retest-hint">请前往自动化编排重新运行全流程；运行通过后状态将自动更新，并解除需复测标记。</div>
        </div>
        <div class="retest-actions">
          <el-button type="warning" plain size="small" :icon="Connection" @click="goOrchestration">去重新运行</el-button>
        </div>
      </div>

      <section class="panel">
        <div class="panel-head">
          <div class="panel-title">
            <span class="panel-icon"><el-icon><Document /></el-icon></span>
            用例基本信息
            <span class="panel-count">描述与预期</span>
          </div>
          <div class="panel-head-right">
            <span class="panel-sub">完整描述 · 保留原始换行</span>
          </div>
        </div>
        <div class="panel-body">
          <div class="info-grid">
            <div class="info-block full">
              <div class="info-label">用例描述<span class="info-en">DESCRIPTION</span></div>
              <p class="info-text" :class="{ 'is-empty': !caseItem.description }">
                {{ caseItem.description || '未填写用例描述。' }}
              </p>
            </div>
            <div class="info-block full">
              <div class="info-label">前置条件<span class="info-en">PRECONDITION</span></div>
              <p class="info-text" :class="{ 'is-empty': !caseItem.precondition }">
                {{ caseItem.precondition || '未填写前置条件。' }}
              </p>
            </div>
            <div class="info-block">
              <div class="info-label">测试步骤<span class="info-en">STEPS</span></div>
              <p class="info-text" :class="{ 'is-empty': !caseItem.steps }">
                {{ caseItem.steps || '未填写测试步骤。' }}
              </p>
            </div>
            <div class="info-block">
              <div class="info-label">预期结果<span class="info-en">EXPECTED</span></div>
              <p class="info-text" :class="{ 'is-empty': !caseItem.expected }">
                {{ caseItem.expected || '未填写预期结果。' }}
              </p>
            </div>
          </div>
        </div>
      </section>

      <section class="panel">
        <div class="panel-head">
          <div class="panel-title">
            <span class="panel-icon"><el-icon><Connection /></el-icon></span>
            关联自动化编排
            <span class="panel-count">{{ nodes.length }} 节点 · {{ edges.length }} 连线</span>
          </div>
          <div class="panel-head-right">
            <span class="panel-sub">节点、接口与数据驱动配置摘要</span>
            <el-button plain size="small" :icon="Connection" @click="goOrchestration">
              {{ nodes.length ? '打开编排工作台' : '去配置编排' }}
            </el-button>
          </div>
        </div>
        <div class="panel-body">
          <div class="metric-grid">
            <div class="metric-tile">
              <div class="metric-label">节点数量</div>
              <div class="metric-value">{{ nodes.length }}<span class="unit">个</span></div>
              <div class="metric-sub">{{ nodeCountSub }}</div>
            </div>
            <div class="metric-tile">
              <div class="metric-label">连接边数量</div>
              <div class="metric-value">{{ edges.length }}<span class="unit">条</span></div>
              <div class="metric-sub">{{ edgeSub }}</div>
            </div>
            <div class="metric-tile">
              <div class="metric-label">数据模式</div>
              <div class="metric-value is-text">{{ isDynamic ? '运行时动态提取' : '静态数据' }}</div>
              <div class="metric-sub">来源：{{ sourceModeLabel(dataset.sourceMode) }}</div>
            </div>
            <div class="metric-tile">
              <div class="metric-label">数据行数</div>
              <template v-if="isDynamic">
                <div class="metric-value is-text">运行时取数</div>
                <div class="metric-sub">运行后固化当次数据快照</div>
              </template>
              <template v-else>
                <div class="metric-value">{{ enabledRowCount }}<span class="unit">行启用</span></div>
                <div class="metric-sub">
                  共 {{ dataset.rows.length }} 行{{ disabledRowCount ? ' · 禁用 ' + disabledRowCount + ' 行' : '' }}
                </div>
              </template>
            </div>
          </div>

          <div
            class="latest-run-strip"
            :class="{ ok: latestRunStrip.ok, bad: latestRunStrip.has && !latestRunStrip.ok }"
          >
            <div class="latest-run-main">
              <span class="latest-dot"></span>
              <span class="latest-label">最近运行</span>
              <span class="latest-title">{{ latestRunStrip.title }}</span>
              <span class="latest-meta">{{ latestRunStrip.meta }}</span>
            </div>
            <el-button v-if="latestRunStrip.has" link type="primary" size="small" @click="scrollToRuns">
              查看运行记录<el-icon class="el-icon--right"><ArrowDown /></el-icon>
            </el-button>
          </div>

          <div class="orch-grid">
            <div class="orch-col">
              <template v-if="nodes.length">
                <div class="sub-head">
                  <span>关联接口</span>
                  <span class="count-badge">{{ interfaceUsage.length }}</span>
                  <span class="sub-hint">按节点引用去重</span>
                </div>
                <div class="iface-list">
                  <div
                    v-for="item in interfaceUsage"
                    :key="item.id"
                    class="iface-row"
                    :class="{ 'is-missing': item.missing }"
                  >
                    <span class="v3-method" :class="methodClass(item.method)">{{ item.method }}</span>
                    <div class="iface-main">
                      <span class="iface-op" :title="item.opName">{{ item.opName }}</span>
                      <span class="iface-sum" :title="item.summary">{{ item.summary }}</span>
                    </div>
                    <span v-if="item.nodeCount > 1" class="mini-badge muted">×{{ item.nodeCount }}</span>
                    <span class="debug-pill" :class="item.debug.cls">{{ item.debug.label }}</span>
                  </div>
                </div>
                <div v-if="debugWarnings.length || missingInterfaces.length" class="orch-warn">
                  <el-icon><Warning /></el-icon>
                  <div class="orch-warn-body">
                    <div v-if="debugWarnings.length">
                      待调试接口：{{ debugWarnings.join('、') }}。运行前会给出软警告，确认后可继续运行。
                    </div>
                    <div v-if="missingInterfaces.length">
                      接口定义缺失：{{ missingInterfaceText }}。请前往编排工作台重新绑定接口。
                    </div>
                  </div>
                </div>
              </template>

              <div class="sub-head" :class="{ 'with-gap': nodes.length > 0 }">
                <span>数据与参数</span>
                <span class="sub-hint">{{ isDynamic ? '运行时动态提取' : '静态数据表' }}</span>
              </div>
              <div class="data-info-grid">
                <div class="data-info">
                  <span class="data-info-label">数据模式</span>
                  <span class="data-info-value">{{ isDynamic ? '运行时动态提取' : '静态数据' }}</span>
                </div>
                <div class="data-info">
                  <span class="data-info-label">数据来源</span>
                  <span class="data-info-value">{{ sourceModeLabel(dataset.sourceMode) }}</span>
                </div>
                <div class="data-info">
                  <span class="data-info-label">数据行数</span>
                  <span class="data-info-value">
                    {{ isDynamic ? '运行时取数' : enabledRowCount + ' 行启用 / 共 ' + dataset.rows.length + ' 行' }}
                  </span>
                </div>
                <div class="data-info">
                  <span class="data-info-label">参数占位字段</span>
                  <span class="data-info-value">{{ requiredDataFields.length ? requiredDataFields.length + ' 个' : '无' }}</span>
                </div>
              </div>
              <div v-if="requiredDataFields.length" class="field-chip-row">
                <span v-for="f in requiredDataFields" :key="f" class="data-chip">
                  <span class="data-key">data.{{ f }}</span>
                </span>
              </div>
              <div v-if="isDynamic" class="dyn-sql">
                <div class="json-caption">
                  运行时只读 SQL
                  <span v-if="fieldMapText" class="mask-note">字段映射：{{ fieldMapText }}</span>
                </div>
                <pre class="code-block sql-code">{{ clipText(dataset.sql || '尚未配置只读 SQL', 2400) }}</pre>
              </div>
            </div>

            <div class="orch-col">
              <div class="sub-head">
                <span>节点序列</span>
                <span class="count-badge">{{ nodes.length }}</span>
                <span class="sub-hint">同层节点可并行，层级按依赖关系推导</span>
              </div>
              <div v-if="!nodes.length" class="orch-empty">
                <div class="empty-icon sm"><el-icon :size="22"><Connection /></el-icon></div>
                <div class="orch-empty-text">
                  <div class="orch-empty-title">尚未配置自动化编排</div>
                  <div class="orch-empty-desc">
                    进入编排工作台，添加接口节点、连线并配置数据后，即可执行单数据或批量运行。
                  </div>
                </div>
                <el-button type="primary" plain size="small" :icon="Connection" @click="goOrchestration">
                  去配置编排
                </el-button>
              </div>
              <div v-else class="level-list">
                <div v-for="level in nodeLevels" :key="level.index" class="level-row">
                  <div class="level-rail">
                    <span class="level-dot">L{{ level.index + 1 }}</span>
                    <span class="level-line"></span>
                  </div>
                  <div class="level-nodes">
                    <div
                      v-for="n in level.nodes"
                      :key="n.id"
                      class="flow-node"
                      :class="{ 'is-disabled': n.disabled }"
                    >
                      <div class="flow-node-top">
                        <span class="v3-method" :class="methodClass(nodeMethod(n))">{{ nodeMethod(n) }}</span>
                        <span class="flow-op" :title="'节点别名：' + n.alias">{{ n.alias }}</span>
                        <span v-if="nodeOpName(n) !== n.alias" class="flow-alias">{{ nodeOpName(n) }}</span>
                      </div>
                      <div class="flow-node-sub" :title="nodeSummary(n)">{{ nodeSummary(n) }}</div>
                      <div class="flow-node-badges">
                        <span v-if="n.disabled" class="mini-badge muted">已禁用</span>
                        <span v-if="nodeIsExpected(n)" class="mini-badge expected">预期失败</span>
                        <span v-if="n.retry_count" class="mini-badge retry">断言重试 ×{{ n.retry_count }}</span>
                        <span v-if="n.delay_ms" class="mini-badge muted">前置延时 {{ n.delay_ms }}ms</span>
                        <span
                          v-if="debugMetaFor(ifaceFor(n)).key !== 'debugged'"
                          class="mini-badge"
                          :class="debugMetaFor(ifaceFor(n)).key === 'missing' ? 'debug-missing' : 'debug-warn'"
                        >
                          {{ debugMetaFor(ifaceFor(n)).label }}
                        </span>
                      </div>
                    </div>
                  </div>
                </div>
              </div>
            </div>
          </div>
        </div>
      </section>

      <section ref="runsSectionRef" class="panel runs-panel">
        <div class="panel-head">
          <div class="panel-title">
            <span class="panel-icon"><el-icon><DataLine /></el-icon></span>
            最近运行记录
            <span class="panel-count">{{ runs.length }} 次</span>
          </div>
          <div class="panel-head-right">
            <span class="panel-sub">点击记录展开逐行、逐节点证据</span>
            <el-button text size="small" :icon="Refresh" :loading="runsLoading" @click="loadRuns">刷新记录</el-button>
          </div>
        </div>
        <div class="panel-body">
          <div v-if="runsError" class="inline-error">
            <el-icon><Warning /></el-icon>
            <span>{{ runsError }}</span>
            <el-button link type="primary" size="small" @click="loadRuns">重新加载</el-button>
          </div>
          <div v-else-if="runsLoading && !runs.length" class="runs-skeleton">
            <el-skeleton :rows="4" animated />
          </div>
          <div v-else-if="!runs.length" class="empty-state compact">
            <div class="empty-icon sm"><el-icon :size="22"><DataLine /></el-icon></div>
            <div class="empty-text">
              <div class="empty-title">暂无运行记录</div>
              <div class="empty-desc">
                在自动化编排工作台执行单数据或批量运行后，模式、通过/失败行数、耗时、触发人与节点证据会展示在这里。
              </div>
            </div>
            <el-button type="primary" plain size="small" :icon="Connection" @click="goOrchestration">
              去自动化编排
            </el-button>
          </div>
          <div v-else class="run-list">
            <article
              v-for="run in runs"
              :key="run.id"
              class="run-card"
              :class="[runToneClass(run.status), { open: expandedRunId === run.id }]"
            >
              <button
                type="button"
                class="run-head"
                :aria-expanded="expandedRunId === run.id"
                @click="toggleRun(run)"
              >
                <span class="run-head-top">
                  <span class="run-status-pill" :class="runToneClass(run.status)">
                    <el-icon>
                      <CircleCheck v-if="run.status === 'passed'" />
                      <CircleClose v-else />
                    </el-icon>
                    {{ runStatusLabel(run.status) }}
                  </span>
                  <span class="run-mode-chip"><el-icon><Connection /></el-icon>{{ runModeLabel(run.mode) }}</span>
                  <span class="run-id">#{{ run.id }}</span>
                  <span class="run-time">
                    <el-icon><Clock /></el-icon>{{ formatDateTime(run.started_at || run.created_at) }}
                  </span>
                  <span class="run-head-spacer"></span>
                  <span class="run-expand-hint">{{ expandedRunId === run.id ? '收起明细' : '展开节点明细' }}</span>
                  <el-icon class="run-chevron" :class="{ rotated: expandedRunId === run.id }"><ArrowDown /></el-icon>
                </span>
                <span class="run-head-stats">
                  <span class="run-stat">
                    <span class="stat-label">行数</span>
                    <span class="stat-strong ok">通过 {{ run.passed_rows ?? 0 }}</span>
                    <span class="stat-sep">/</span>
                    <span class="stat-strong bad">失败 {{ run.failed_rows ?? 0 }}</span>
                    <span class="stat-sep">/</span>
                    <span>共 {{ run.total_rows ?? 0 }} 行</span>
                  </span>
                  <span v-if="plannedMoreThanRun(run)" class="run-stat">
                    <span class="stat-label">计划</span>
                    <span>{{ run.summary?.planned_rows }} 行</span>
                  </span>
                  <span class="run-stat">
                    <span class="stat-label">通过率</span>
                    <span class="stat-strong">{{ formatRate(run) }}</span>
                  </span>
                  <span class="run-stat">
                    <span class="stat-label">耗时</span>
                    <span class="stat-strong">{{ formatMs(run.duration_ms) }}</span>
                  </span>
                  <span class="run-stat">
                    <span class="stat-label">触发人</span>
                    <span class="stat-strong">{{ run.actor_name || '—' }}</span>
                  </span>
                  <span v-if="run.trigger_type" class="run-stat">
                    <span class="stat-label">触发方式</span>
                    <span>{{ triggerTypeLabel(run.trigger_type) }}</span>
                  </span>
                  <span v-if="run.env_name" class="run-stat">
                    <span class="stat-label">环境</span>
                    <span>{{ run.env_name }}</span>
                  </span>
                </span>
              </button>

              <div v-if="expandedRunId === run.id" class="run-body">
                <div v-if="runDetailLoading[run.id]" class="run-loading">
                  <el-skeleton :rows="4" animated />
                </div>
                <div v-else-if="runDetailError[run.id]" class="inline-error">
                  <el-icon><Warning /></el-icon>
                  <span>{{ runDetailError[run.id] }}</span>
                  <el-button link type="primary" size="small" @click="fetchRunDetail(run.id)">重试</el-button>
                </div>
                <template v-else-if="runDetails[run.id]">
                  <div v-if="runDetails[run.id].summary?.note" class="run-note">
                    <el-icon><InfoFilled /></el-icon><span>{{ runDetails[run.id].summary.note }}</span>
                  </div>
                  <div v-if="runDetails[run.id].summary?.stop_trial_failed" class="run-note warn">
                    <el-icon><WarningFilled /></el-icon>
                    <span>首行试跑失败，已停止执行其余数据行；修复问题后可重新运行。</span>
                  </div>
                  <div class="evidence-note">
                    <el-icon><InfoFilled /></el-icon>
                    <span>
                      证据展示：请求头与提取变量由服务端脱敏，响应体中的 Token / 密码等字段在展示层已掩码；超长内容会截断展示，避免大体积结果拖慢页面。
                    </span>
                  </div>

                  <div v-if="!(runDetails[run.id].results || []).length" class="no-detail">
                    <div class="empty-icon sm"><el-icon :size="20"><DataLine /></el-icon></div>
                    <div>
                      <div class="empty-title">该运行记录未包含逐行节点明细</div>
                      <div class="empty-desc">
                        这通常是演示种子生成的历史记录；重新在编排工作台运行本用例后，即可查看完整的请求、响应、断言与 SQL 证据。
                      </div>
                    </div>
                  </div>

                  <div v-else class="row-list">
                    <div
                      v-for="(row, rowIdx) in (runDetails[run.id].results || [])"
                      :key="row.row_id || rowIdx"
                      class="row-block"
                    >
                      <div class="row-head">
                        <div class="row-head-top">
                          <span class="row-index">R{{ row.row_index ?? rowIdx + 1 }}</span>
                          <span class="row-label">{{ row.row_label || '第 ' + (rowIdx + 1) + ' 组数据' }}</span>
                          <span class="run-status-pill small" :class="runToneClass(row.status)">
                            <el-icon>
                              <CircleCheck v-if="row.status === 'passed'" />
                              <CircleClose v-else />
                            </el-icon>
                            {{ runStatusLabel(row.status) }}
                          </span>
                          <span v-if="row.first_row_trial" class="mini-badge retry">首行试跑</span>
                          <span class="row-counts">
                            通过 {{ row.passed_nodes ?? 0 }} · 失败 {{ row.failed_nodes ?? 0 }} · 跳过 {{ row.skipped_nodes ?? 0 }} 个节点
                          </span>
                          <span class="row-duration">耗时 {{ formatMs(row.duration_ms) }}</span>
                        </div>
                        <div
                          v-if="row.resolved_data && Object.keys(row.resolved_data).length"
                          class="row-data"
                        >
                          <span class="row-data-label">当次数据</span>
                          <span
                            v-for="(val, key) in (row.resolved_data || {})"
                            :key="key"
                            class="data-chip"
                            :title="String(key) + ' = ' + formatInlineValue(val, 400)"
                          >
                            <span class="data-key">{{ key }}</span>
                            <span class="data-val">{{ formatInlineValue(val, 80) }}</span>
                          </span>
                        </div>
                      </div>

                      <div class="row-nodes">
                        <div
                          v-for="(node, nodeIdx) in (row.node_results || [])"
                          :key="node.node_id || nodeIdx"
                          class="node-card"
                          :class="['st-' + (node.status || 'skipped'), { open: isNodeOpen(run.id, rowIdx, nodeIdx) }]"
                        >
                          <button
                            type="button"
                            class="node-head"
                            :aria-expanded="isNodeOpen(run.id, rowIdx, nodeIdx)"
                            @click="toggleNode(run.id, rowIdx, nodeIdx)"
                          >
                            <span class="node-head-row">
                              <span class="node-status-ico" :class="runToneClass(node.status)">
                                <el-icon>
                                  <CircleCheck v-if="node.status === 'passed'" />
                                  <CircleClose v-else-if="node.status === 'failed'" />
                                  <Remove v-else />
                                </el-icon>
                              </span>
                              <span class="node-seq">{{ nodeIdx + 1 }}</span>
                              <span class="v3-method" :class="methodClass(node.request && node.request.method)">
                                {{ requestMethod(node) }}
                              </span>
                              <span class="node-alias">{{ node.alias || node.node_id }}</span>
                              <span v-if="node.op_name && node.op_name !== node.alias" class="node-op">{{ node.op_name }}</span>
                              <span v-if="node.expected_failure" class="mini-badge expected">预期失败</span>
                              <span class="node-meta">
                                <span class="node-state-text" :class="runToneClass(node.status)">{{ nodeStatusLabel(node.status) }}</span>
                                <span>耗时 {{ formatMs(node.duration_ms) }}</span>
                                <span>尝试 {{ node.attempt_count ?? 0 }} 次</span>
                              </span>
                              <el-icon class="node-chevron" :class="{ rotated: isNodeOpen(run.id, rowIdx, nodeIdx) }">
                                <ArrowDown />
                              </el-icon>
                            </span>
                            <span v-if="node.error || node.reason" class="node-error-line" :class="{ 'is-skip': !node.error }">
                              <el-icon><WarningFilled v-if="node.error" /><InfoFilled v-else /></el-icon>
                              <span>{{ node.error || ('跳过原因：' + node.reason) }}</span>
                            </span>
                          </button>

                          <div v-if="isNodeOpen(run.id, rowIdx, nodeIdx)" class="node-body">
                            <div class="evidence-block">
                              <div class="evidence-title">
                                断言结果 <span class="count-badge">{{ (node.assertions || []).length }}</span>
                              </div>
                              <div v-if="!(node.assertions || []).length" class="evidence-empty">
                                该节点没有断言记录（节点被跳过或执行前校验未通过）。
                              </div>
                              <ul v-else class="assert-list">
                                <li
                                  v-for="(a, ai) in (node.assertions || [])"
                                  :key="ai"
                                  class="assert-item"
                                  :class="{ fail: !a.passed }"
                                >
                                  <span class="assert-ico">
                                    <el-icon><CircleCheck v-if="a.passed" /><CircleClose v-else /></el-icon>
                                  </span>
                                  <div class="assert-main">
                                    <div class="assert-line">
                                      <span class="assert-type">{{ assertionTypeLabel(a.type) }}</span>
                                      <code v-if="a.expr" class="assert-expr">{{ a.expr }}</code>
                                      <code class="assert-op">{{ a.operator || 'eq' }}</code>
                                      <span class="assert-pair">期望 <code>{{ formatInlineValue(a.expected) }}</code></span>
                                      <span class="assert-pair">实际 <code>{{ formatInlineValue(a.actual) }}</code></span>
                                    </div>
                                    <div v-if="a.label || a.message" class="assert-msg">
                                      {{ a.label ? a.label + ' · ' : '' }}{{ a.message || '' }}
                                    </div>
                                  </div>
                                </li>
                              </ul>
                            </div>

                            <div class="evidence-block">
                              <div class="evidence-title">
                                SQL 落库证据 <span class="count-badge">{{ (node.sql_evidence || []).length }}</span>
                              </div>
                              <div v-if="!(node.sql_evidence || []).length" class="evidence-empty">
                                该节点未配置 SQL 落库校验。
                              </div>
                              <template v-else>
                                <div v-for="(sql, si) in (node.sql_evidence || [])" :key="si" class="sql-item">
                                  <div class="sql-head">
                                    <span class="run-status-pill small" :class="sql.passed ? 'ok' : 'bad'">
                                      <el-icon><CircleCheck v-if="sql.passed" /><CircleClose v-else /></el-icon>
                                      {{ sql.passed ? '通过' : '失败' }}
                                    </span>
                                    <span class="sql-label">{{ sql.label || 'SQL 落库校验' }}</span>
                                    <span v-if="sql.error" class="sql-error">{{ sql.error }}</span>
                                    <span v-else class="sql-count">{{ sql.row_count ?? (sql.rows || []).length }} 行结果</span>
                                  </div>
                                  <pre class="code-block sql-code">{{ clipText(sql.rendered_sql || '—', 2400) }}</pre>
                                  <div v-if="(sql.rows || []).length" class="sql-table-wrap">
                                    <table class="sql-table">
                                      <thead>
                                        <tr>
                                          <th v-for="col in sqlColumns(sql)" :key="col">{{ col }}</th>
                                        </tr>
                                      </thead>
                                      <tbody>
                                        <tr v-for="(r, ri) in (sql.rows || [])" :key="ri">
                                          <td v-for="col in sqlColumns(sql)" :key="col">{{ formatInlineValue(r[col]) }}</td>
                                        </tr>
                                      </tbody>
                                    </table>
                                  </div>
                                </div>
                              </template>
                            </div>

                            <div class="evidence-block">
                              <div class="evidence-title">请求快照 <span class="mask-note">敏感字段已脱敏</span></div>
                              <template v-if="hasRequest(node.request)">
                                <div class="http-line">
                                  <span class="v3-method" :class="methodClass(node.request.method)">
                                    {{ node.request.method || '—' }}
                                  </span>
                                  <code class="http-url">{{ node.request.url }}</code>
                                </div>
                                <template v-if="node.request.query && Object.keys(node.request.query).length">
                                  <div class="json-caption">Query 参数</div>
                                  <pre class="code-block json-block">{{ safePretty(node.request.query) }}</pre>
                                </template>
                                <template v-if="node.request.headers && Object.keys(node.request.headers).length">
                                  <div class="json-caption">Request Headers</div>
                                  <pre class="code-block json-block">{{ safePretty(node.request.headers) }}</pre>
                                </template>
                                <template
                                  v-if="
                                    node.request.body !== null &&
                                    node.request.body !== undefined &&
                                    node.request.body !== ''
                                  "
                                >
                                  <div class="json-caption">
                                    Request Body <span class="mask-note">{{ node.request.body_type || 'json' }}</span>
                                  </div>
                                  <pre class="code-block json-block">{{ safePretty(node.request.body) }}</pre>
                                </template>
                              </template>
                              <div v-else class="evidence-empty">
                                无请求快照（节点在执行前被跳过或前置校验未通过）。
                              </div>
                            </div>

                            <div class="evidence-block">
                              <div class="evidence-title">响应快照 <span class="mask-note">敏感字段已脱敏</span></div>
                              <template v-if="hasResponse(node.response)">
                                <div class="http-line">
                                  <span class="http-status" :class="httpStatusClass(node.response.status_code)">
                                    HTTP {{ node.response.status_code ?? '—' }}
                                  </span>
                                  <span
                                    v-if="node.response.duration_ms !== undefined && node.response.duration_ms !== null"
                                    class="http-time"
                                  >
                                    响应耗时 {{ formatMs(node.response.duration_ms) }}
                                  </span>
                                </div>
                                <template v-if="node.response.json !== null && node.response.json !== undefined">
                                  <div class="json-caption">Response Body (JSON)</div>
                                  <pre class="code-block json-block">{{ safePretty(node.response.json) }}</pre>
                                </template>
                                <template v-else-if="node.response.text">
                                  <div class="json-caption">Response Body (Text)</div>
                                  <pre class="code-block json-block">{{ clipText(String(node.response.text)) }}</pre>
                                </template>
                                <template v-if="node.response.headers && Object.keys(node.response.headers).length">
                                  <div class="json-caption">Response Headers</div>
                                  <pre class="code-block json-block">{{ safePretty(node.response.headers) }}</pre>
                                </template>
                              </template>
                              <div v-else class="evidence-empty">
                                无响应快照（请求未发出、网络异常或节点被跳过）。
                              </div>
                            </div>

                            <div
                              v-if="node.extracted_vars && Object.keys(node.extracted_vars).length"
                              class="evidence-block"
                            >
                              <div class="evidence-title">
                                提取变量 <span class="mask-note">敏感字段已脱敏</span>
                              </div>
                              <div class="kv-list">
                                <span v-for="(v, k) in (node.extracted_vars || {})" :key="k" class="kv-chip">
                                  <span class="kv-key">{{ k }}</span>
                                  <span class="kv-val">{{ formatInlineValue(v) }}</span>
                                </span>
                              </div>
                            </div>

                            <div v-if="(node.attempts || []).length > 0" class="evidence-block">
                              <div class="evidence-title">
                                尝试记录 <span class="count-badge">{{ (node.attempts || []).length }}</span>
                                <span class="sub-hint">含前置延时与断言重试</span>
                              </div>
                              <div class="attempt-list">
                                <div v-for="att in (node.attempts || [])" :key="att.attempt || 0" class="attempt-row">
                                  <span class="attempt-no">#{{ att.attempt }}</span>
                                  <span class="run-status-pill small" :class="att.status === 'passed' ? 'ok' : 'bad'">
                                    <el-icon><CircleCheck v-if="att.status === 'passed'" /><CircleClose v-else /></el-icon>
                                    {{ att.status === 'passed' ? '通过' : '失败' }}
                                  </span>
                                  <span class="attempt-meta">HTTP {{ attemptHttp(att) }}</span>
                                  <span class="attempt-meta">耗时 {{ formatMs(att.duration_ms) }}</span>
                                  <span v-if="att.error" class="attempt-err">{{ att.error }}</span>
                                </div>
                              </div>
                            </div>
                          </div>
                        </div>
                      </div>
                    </div>
                  </div>
                </template>
              </div>
            </article>
          </div>
        </div>
      </section>
    </template>

    <el-dialog
      v-model="markDialogVisible"
      width="min(520px, 94vw)"
      :close-on-click-modal="false"
      :close-on-press-escape="!markSubmitting"
      :show-close="!markSubmitting"
    >
      <template #header>
        <div class="dialog-head">
          <div class="dialog-head-icon">
            <el-icon :size="18">
              <CircleCheck v-if="mark === 'passed'" />
              <CircleClose v-else-if="mark === 'failed'" />
              <Warning v-else />
            </el-icon>
          </div>
          <div>
            <div class="dialog-title">{{ markDialogTitle }}</div>
            <div class="dialog-sub">人工标记会记录操作人、时间与备注，并同步到用例状态与测试日报</div>
          </div>
        </div>
      </template>

      <div class="mark-body">
        <div class="mark-target">
          <div class="mark-target-title">{{ caseItem?.title }}</div>
          <div class="mark-target-meta">
            <span class="tc-id">{{ caseItem?.id }}</span>
            <span v-if="caseItem" class="v3-prio" :class="priorityClass(caseItem.priority)">{{ caseItem.priority }}</span>
            <span
              v-if="caseItem"
              class="v3-status-pill"
              :class="statusClass(caseItem.status, caseItem.needs_retest)"
            >
              {{ caseStatusText(caseItem) }}
            </span>
          </div>
        </div>
        <div class="mark-grid">
          <div class="mark-cell">
            <span class="mark-cell-label">当前状态</span>
            <span class="mark-cell-value">{{ caseItem ? caseStatusText(caseItem) : '—' }}</span>
          </div>
          <div class="mark-cell">
            <span class="mark-cell-label">最近运行</span>
            <span class="mark-cell-value">{{ latestRunBrief }}</span>
          </div>
        </div>
        <div class="mark-impact">
          <el-icon><InfoFilled /></el-icon><span>{{ markImpactText }}</span>
        </div>
        <div class="mark-note">
          <label class="mark-label" for="v3-mark-note">
            {{ mark === 'blocked' ? '阻塞原因' : '备注' }}
            <span v-if="mark === 'blocked'" class="mark-required">必填</span>
            <span v-else class="mark-optional">选填</span>
          </label>
          <el-input
            id="v3-mark-note"
            v-model="markNote"
            type="textarea"
            :rows="3"
            maxlength="500"
            show-word-limit
            :placeholder="
              mark === 'blocked'
                ? '请填写阻塞原因，例如：测试环境发版中，暂停执行（必填）'
                : '可填写备注，例如：已人工复核关键步骤与结果（选填）'
            "
          />
          <div v-if="markNoteError" class="mark-error">{{ markNoteError }}</div>
        </div>
        <div v-if="markSubmitError" class="mark-submit-error">
          <el-icon><Warning /></el-icon><span>{{ markSubmitError }}</span>
        </div>
      </div>

      <template #footer>
        <div class="mark-footer">
          <el-button :disabled="markSubmitting" @click="markDialogVisible = false">取消</el-button>
          <el-button :type="markButtonType" :loading="markSubmitting" @click="submitMark">
            {{ markConfirmText }}
          </el-button>
        </div>
      </template>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
import SessionBook from '@/components/v3/SessionBook.vue'
import { computed, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import {
  ArrowDown,
  ArrowLeft,
  CircleCheck,
  CircleClose,
  Clock,
  Connection,
  DataLine,
  Document,
  Folder,
  InfoFilled,
  Lock,
  Refresh,
  RefreshRight,
  Remove,
  User,
  Warning,
  WarningFilled,
} from '@element-plus/icons-vue'
import { ElMessage } from 'element-plus'
import { api } from '@/api/client'
import { useAppStore } from '@/stores/app'
import {
  useV3WorkspaceStore,
  type V3Case,
  type V3Interface,
  type V3Node,
} from '@/stores/v3Workspace'
import {
  caseStatusText,
  collectCaseDataFields,
  effectiveNodeConfig,
  expectsFailure,
  formatDateTime,
  formatMs,
  formatShortDateTime,
  interfaceDebugWarnings,
  moduleLabel,
  statusClass,
  statusLabel,
} from '@/utils/v3'

type MarkKind = 'passed' | 'failed' | 'blocked'

interface AssertionItem {
  type?: string
  expr?: string
  operator?: string
  expected?: any
  actual?: any
  passed?: boolean
  message?: string
  label?: string | null
  [key: string]: any
}

interface SqlEvidence {
  rendered_sql?: string
  columns?: string[]
  rows?: Array<Record<string, any>>
  row_count?: number
  label?: string
  passed?: boolean
  error?: string
  [key: string]: any
}

interface AttemptItem {
  attempt?: number
  status?: string
  duration_ms?: number
  http_status?: number | null
  response_status?: number | null
  error?: string
  [key: string]: any
}

interface NodeResult {
  node_id?: string
  alias?: string
  interface_id?: string
  op_name?: string
  status?: string
  expected_failure?: boolean
  delay_ms?: number
  retry_count?: number
  attempt_count?: number
  duration_ms?: number
  request?: any
  response?: any
  assertions?: AssertionItem[]
  sql_evidence?: SqlEvidence[]
  extracted_vars?: Record<string, any>
  attempts?: AttemptItem[]
  error?: string | null
  reason?: string
  [key: string]: any
}

interface RunRow {
  row_index?: number
  row_id?: string
  row_label?: string
  resolved_data?: Record<string, any>
  source_values?: Record<string, any>
  status?: string
  passed_nodes?: number
  failed_nodes?: number
  skipped_nodes?: number
  node_results?: NodeResult[]
  duration_ms?: number
  first_row_trial?: boolean
  [key: string]: any
}

interface RunItem {
  id: number
  status: string
  mode: string
  env_name?: string | null
  trigger_type?: string | null
  total_rows?: number | null
  passed_rows?: number | null
  failed_rows?: number | null
  pass_rate?: number | null
  duration_ms?: number | null
  actor_name?: string | null
  started_at?: string | null
  finished_at?: string | null
  created_at?: string | null
  first_row_trial?: boolean
  write_back?: boolean
  summary?: any
  [key: string]: any
}

interface RunDetail extends RunItem {
  results?: RunRow[] | null
  dataset_snapshot?: Array<Record<string, any>> | null
}

interface DebugMeta {
  key: 'debugged' | 'needs_debug' | 'undebugged' | 'missing'
  label: string
  cls: string
}

interface InterfaceUsageItem {
  id: string
  method: string
  opName: string
  summary: string
  nodeCount: number
  missing: boolean
  debug: DebugMeta
}

interface NodeLevel {
  index: number
  nodes: V3Node[]
}

const route = useRoute()
const router = useRouter()
const appStore = useAppStore()
const store = useV3WorkspaceStore()

const caseId = computed<string>(() => String(route.params.id || ''))
const caseItem = computed<V3Case | null>(() => store.cases.find((c) => c.id === caseId.value) || null)

const pageLoading = ref(true)
const refreshing = ref(false)
const loadError = ref('')
let loadSeq = 0

const related=ref<{id:string;bugCode:string;title:string}[]>([])
const runs = ref<RunItem[]>([])
const runsLoading = ref(false)
const runsError = ref('')
const expandedRunId = ref<number | null>(null)
const runDetails = ref<Record<number, RunDetail>>({})
const runDetailLoading = ref<Record<number, boolean>>({})
const runDetailError = ref<Record<number, string>>({})
const nodeOpen = ref<Record<string, boolean>>({})
const runsSectionRef = ref<HTMLElement | null>(null)
let runsSeq = 0

const markDialogVisible = ref(false)
const mark = ref<MarkKind>('passed')
const markNote = ref('')
const markNoteError = ref('')
const markSubmitError = ref('')
const markSubmitting = ref(false)

const nodes = computed<V3Node[]>(() => caseItem.value?.orchestration?.nodes?.filter(n=>!n.part) || [])
const edges = computed(() => caseItem.value?.orchestration?.edges?.filter(e=>nodes.value.some(n=>n.id===e.source)&&nodes.value.some(n=>n.id===e.target)) || [])
const debugWarnings = computed<string[]>(() => interfaceDebugWarnings(caseItem.value, store.interfacesById))
const requiredDataFields = computed<string[]>(() => collectCaseDataFields(caseItem.value, store.interfacesById))

const dataset = computed(() => {
  const ds = caseItem.value?.dataset
  const mode = ds?.mode || 'static'
  return {
    mode,
    sourceMode: ds?.source_mode || (mode === 'dynamic' ? 'db_dynamic' : 'manual'),
    rows: ds?.rows || [],
    sql: ds?.extraction?.sql || '',
    fieldMap: ds?.extraction?.field_map || {},
  }
})

const isDynamic = computed<boolean>(() => dataset.value.mode === 'dynamic')
const enabledRowCount = computed<number>(() => dataset.value.rows.filter((r) => r.enabled).length)
const disabledRowCount = computed<number>(() => dataset.value.rows.filter((r) => !r.enabled).length)
const fieldMapText = computed<string>(() => {
  const map = dataset.value.fieldMap || {}
  return Object.keys(map)
    .map((k) => k + ' ← ' + map[k])
    .join('，')
})

const heroSublabel = computed<string>(() => {
  const c = caseItem.value
  if (!c) return ''
  if (c.pass_sublabel) return c.pass_sublabel
  return c.needs_retest ? statusLabel(c.status) : ''
})

const interfaceUsage = computed<InterfaceUsageItem[]>(() => {
  const map = new Map<string, InterfaceUsageItem>()
  nodes.value.forEach((n) => {
    const existing = map.get(n.interface_id)
    if (existing) {
      existing.nodeCount += 1
      return
    }
    const iface = ifaceFor(n)
    map.set(n.interface_id, {
      id: n.interface_id,
      method: iface ? String(iface.method || 'GET').toUpperCase() : '—',
      opName: iface?.op_name || n.interface_id || '未绑定接口',
      summary: iface ? iface.summary || '未填写中文摘要' : '接口定义缺失，请前往编排重新绑定',
      nodeCount: 1,
      missing: !iface,
      debug: debugMetaFor(iface),
    })
  })
  return Array.from(map.values())
})

const missingInterfaces = computed<InterfaceUsageItem[]>(() => interfaceUsage.value.filter((i) => i.missing))
const missingInterfaceText = computed<string>(() => missingInterfaces.value.map((i) => i.id).join('、'))

const nodeCountSub = computed<string>(() => {
  const total = nodes.value.length
  if (!total) return '尚未添加节点'
  const disabled = nodes.value.filter((n) => n.disabled).length
  return disabled ? '启用 ' + (total - disabled) + ' · 禁用 ' + disabled : '全部启用'
})

const edgeSub = computed<string>(() =>
  edges.value.length ? 'DAG 依赖关系，决定执行层级' : '尚未连接节点',
)

const nodeLevels = computed<NodeLevel[]>(() => {
  const all = nodes.value
  const allEdges = edges.value
  if (!all.length) return []
  const byId = new Map<string, V3Node>()
  all.forEach((n) => byId.set(n.id, n))
  const indeg = new Map<string, number>()
  const adj = new Map<string, string[]>()
  all.forEach((n) => {
    indeg.set(n.id, 0)
    adj.set(n.id, [])
  })
  allEdges.forEach((e) => {
    if (!byId.has(e.source) || !byId.has(e.target) || e.source === e.target) return
    adj.get(e.source)?.push(e.target)
    indeg.set(e.target, (indeg.get(e.target) || 0) + 1)
  })
  const levels: V3Node[][] = []
  const placed = new Set<string>()
  let current: V3Node[] = all.filter((n) => (indeg.get(n.id) || 0) === 0)
  let guard = 0
  while (current.length && guard < all.length + 2) {
    guard += 1
    levels.push(current)
    current.forEach((n) => placed.add(n.id))
    const nextIds: string[] = []
    current.forEach((n) => {
      ;(adj.get(n.id) || []).forEach((targetId) => {
        const nextDeg = (indeg.get(targetId) || 0) - 1
        indeg.set(targetId, nextDeg)
        if (nextDeg === 0 && !placed.has(targetId) && nextIds.indexOf(targetId) === -1) {
          nextIds.push(targetId)
        }
      })
    })
    current = nextIds
      .map((id) => byId.get(id))
      .filter((n): n is V3Node => Boolean(n))
      .sort((a, b) => all.indexOf(a) - all.indexOf(b))
  }
  const remaining = all.filter((n) => !placed.has(n.id))
  if (remaining.length) levels.push(remaining)
  return levels.map((levelNodes, index) => ({ index, nodes: levelNodes }))
})

const latestRunStrip = computed<{ has: boolean; ok: boolean; title: string; meta: string }>(() => {
  const r = runs.value[0]
  const c = caseItem.value
  if (r) {
    const ok = r.status === 'passed'
    const parts: string[] = [
      runModeLabel(r.mode),
      '通过 ' + (r.passed_rows ?? 0) + '/' + (r.total_rows ?? 0) + ' 行',
    ]
    if ((r.failed_rows ?? 0) > 0) parts.push('失败 ' + (r.failed_rows ?? 0) + ' 行')
    parts.push(formatShortDateTime(r.started_at || r.created_at))
    if (r.actor_name) parts.push('触发人 ' + r.actor_name)
    return { has: true, ok, title: ok ? '运行通过' : '运行失败', meta: parts.join(' · ') }
  }
  if (c && (c.last_run_at || c.last_run_status)) {
    const ok = c.last_run_status === 'passed'
    const mode = c.last_run_mode === 'single' ? '单数据' : c.last_run_mode === 'batch' ? '数据驱动' : '自动化'
    const title =
      c.last_run_status === 'passed'
        ? '运行通过'
        : c.last_run_status === 'failed'
          ? '运行失败'
          : '已执行'
    return {
      has: true,
      ok,
      title,
      meta: mode + ' · ' + formatShortDateTime(c.last_run_at),
    }
  }
  return { has: false, ok: false, title: '尚未运行', meta: '配置完成后，在自动化编排工作台执行首次运行' }
})

const latestRunBrief = computed<string>(() => {
  const r = runs.value[0]
  if (r) {
    return (
      runModeLabel(r.mode) +
      ' · ' +
      runStatusLabel(r.status) +
      '（通过 ' +
      (r.passed_rows ?? 0) +
      ' / 失败 ' +
      (r.failed_rows ?? 0) +
      ' 行）· ' +
      formatShortDateTime(r.started_at || r.created_at)
    )
  }
  const c = caseItem.value
  if (c && (c.last_run_at || c.last_run_status)) {
    const mode = c.last_run_mode === 'single' ? '单数据' : c.last_run_mode === 'batch' ? '数据驱动' : '自动化'
    const status = c.last_run_status === 'passed' ? '运行通过' : c.last_run_status === 'failed' ? '运行失败' : '已执行'
    return mode + ' · ' + status + ' · ' + formatShortDateTime(c.last_run_at)
  }
  return '暂无自动化运行记录'
})

const markDialogTitle = computed<string>(() =>
  mark.value === 'passed' ? '标记为人工通过' : mark.value === 'failed' ? '标记为人工失败' : '标记为人工阻塞',
)
const markConfirmText = computed<string>(() =>
  mark.value === 'passed' ? '确认标记通过' : mark.value === 'failed' ? '确认标记失败' : '确认标记阻塞',
)
const markButtonType = computed<'success' | 'danger' | 'warning'>(() =>
  mark.value === 'passed' ? 'success' : mark.value === 'failed' ? 'danger' : 'warning',
)
const markSuccessMessage = computed<string>(() =>
  mark.value === 'passed' ? '已标记为人工通过' : mark.value === 'failed' ? '已标记为人工失败' : '已标记为人工阻塞',
)
const markImpactText = computed<string>(() => {
  if (mark.value === 'passed') {
    return '确认后用例状态将更新为「人工通过」，记录操作人、时间与备注，并同步计入测试日报；若存在需复测叠加标记，将一并解除。'
  }
  if (mark.value === 'failed') {
    return '确认后用例状态将更新为「失败」，记录操作人、时间与备注，并同步反映到测试日报；之后重新运行通过可恢复为自动化通过。'
  }
  return '确认后用例状态将更新为「人工阻塞」，并保留阻塞原因用于审计与日报统计；阻塞原因必填。'
})

watch(
  [() => appStore.currentProjectId, caseId],
  () => {
    resetRunState(true)
    void loadCase('initial')
  },
  { immediate: true },
)

watch(markNote, () => {
  if (markNoteError.value) markNoteError.value = ''
  if (markSubmitError.value) markSubmitError.value = ''
})

function extractError(e: any, fallback: string): string {
  const detail = e?.response?.data?.detail
  if (typeof detail === 'string' && detail.trim()) return detail
  if (e?.message) return String(e.message)
  return fallback
}

function resetRunState(clearRuns = false) {
  runsSeq += 1
  expandedRunId.value = null
  runDetails.value = {}
  runDetailLoading.value = {}
  runDetailError.value = {}
  nodeOpen.value = {}
  runsError.value = ''
  runsLoading.value = false
  if (clearRuns) runs.value = []
}

async function loadCase(mode: 'initial' | 'refresh' | 'retry' = 'initial') {
  const pid = appStore.currentProjectId
  const cid = caseId.value
  if (!pid) {
    pageLoading.value = false
    return
  }
  const seq = ++loadSeq
  loadError.value = ''
  const alreadyLoaded = mode === 'initial' && store.projectId === pid && Boolean(store.workspace)
  if (mode !== 'refresh') pageLoading.value = !alreadyLoaded
  try {
    const opts: { caseId?: string; force?: boolean } = { caseId: cid || undefined }
    if (mode !== 'initial') opts.force = true
    await store.load(pid, opts)
    if (seq !== loadSeq) return
    if (store.cases.some((c) => c.id === cid)) {
      resetRunState()
      await loadRuns()
    } else {
      resetRunState(true)
    }
  } catch (e: any) {
    if (seq === loadSeq) loadError.value = extractError(e, '加载用例详情失败，请稍后重试')
  } finally {
    if (seq === loadSeq) pageLoading.value = false
  }
}

async function refreshAll() {
  if (!appStore.currentProjectId || refreshing.value) return
  refreshing.value = true
  try {
    await loadCase('refresh')
    if (!loadError.value) ElMessage.success('已刷新用例与运行记录')
  } finally {
    refreshing.value = false
  }
}

async function loadRuns() {
  const pid = appStore.currentProjectId
  const cid = caseId.value
  if (!pid || !cid) {
    runs.value = []
    return
  }
  const seq = ++runsSeq
  runsLoading.value = true
  runsError.value = ''
  try {
    related.value=[]
    void api.getV2Workspace(pid).then(r=>{
      if(seq===runsSeq&&r.data?.project_id===pid)related.value=(r.data.payload?.defects||[]).filter((b:any)=>b.evidence?.v3CaseId===cid||b.impacts?.some((i:any)=>i.cid===cid))
    }).catch(()=>{})
    const res = await api.listV3CaseRuns(pid, cid, 10)
    if (seq !== runsSeq) return
    const list = res.data?.runs
    runs.value = Array.isArray(list) ? (list as RunItem[]) : []
    if (expandedRunId.value !== null && !runs.value.some((r) => r.id === expandedRunId.value)) {
      expandedRunId.value = null
    }
  } catch (e: any) {
    if (seq === runsSeq) runsError.value = extractError(e, '加载运行记录失败，请稍后重试')
  } finally {
    if (seq === runsSeq) runsLoading.value = false
  }
}

function nodeKey(runId: number, rowIdx: number, nodeIdx: number): string {
  return String(runId) + ':' + rowIdx + ':' + nodeIdx
}

function isNodeOpen(runId: number, rowIdx: number, nodeIdx: number): boolean {
  return Boolean(nodeOpen.value[nodeKey(runId, rowIdx, nodeIdx)])
}

function toggleNode(runId: number, rowIdx: number, nodeIdx: number) {
  const key = nodeKey(runId, rowIdx, nodeIdx)
  nodeOpen.value = { ...nodeOpen.value, [key]: !nodeOpen.value[key] }
}

async function toggleRun(run: RunItem) {
  if (expandedRunId.value === run.id) {
    expandedRunId.value = null
    return
  }
  expandedRunId.value = run.id
  if (!runDetails.value[run.id] && !runDetailLoading.value[run.id]) {
    await fetchRunDetail(run.id)
  }
}

async function fetchRunDetail(runId: number) {
  const pid = appStore.currentProjectId
  if (!pid || runDetailLoading.value[runId]) return
  runDetailLoading.value = { ...runDetailLoading.value, [runId]: true }
  runDetailError.value = { ...runDetailError.value, [runId]: '' }
  try {
    const res = await api.getV3Run(pid, runId)
    const detail = res.data?.run as RunDetail | undefined
    if (!detail) throw new Error('运行明细为空')
    runDetails.value = { ...runDetails.value, [runId]: detail }
    const openMap = { ...nodeOpen.value }
    let anyFailed = false
    ;(detail.results || []).forEach((row, rowIdx) => {
      ;(row.node_results || []).forEach((node, nodeIdx) => {
        if (node.status === 'failed') {
          openMap[nodeKey(runId, rowIdx, nodeIdx)] = true
          anyFailed = true
        }
      })
    })
    const firstRow = (detail.results || [])[0]
    if (!anyFailed && firstRow && (firstRow.node_results || []).length) {
      openMap[nodeKey(runId, 0, 0)] = true
    }
    nodeOpen.value = openMap
  } catch (e: any) {
    runDetailError.value = {
      ...runDetailError.value,
      [runId]: extractError(e, '加载运行明细失败，请稍后重试'),
    }
  } finally {
    runDetailLoading.value = { ...runDetailLoading.value, [runId]: false }
  }
}

function scrollToRuns() {
  runsSectionRef.value?.scrollIntoView({ behavior: 'smooth', block: 'start' })
}

function goBack() {
  void router.push('/test-cases')
}

function goOrchestration() {
  const c = caseItem.value
  if (!c) return
  void router.push({ path: '/orchestration', query: { caseId: c.id } })
}

function openMarkDialog(kind: MarkKind) {
  if (!appStore.canWriteAsset) return
  mark.value = kind
  markNote.value = ''
  markNoteError.value = ''
  markSubmitError.value = ''
  markDialogVisible.value = true
}

async function submitMark() {
  const c = caseItem.value
  if (!c || markSubmitting.value) return
  const note = markNote.value.trim()
  if (mark.value === 'blocked' && !note) {
    markNoteError.value = '人工阻塞必须填写阻塞原因'
    return
  }
  markNoteError.value = ''
  markSubmitError.value = ''
  markSubmitting.value = true
  try {
    if (store.dirty) await store.saveNow()
    await store.markCase(c.id, mark.value, note)
    const message = markSuccessMessage.value
    markDialogVisible.value = false
    ElMessage.success(message)
  } catch (e: any) {
    markSubmitError.value = extractError(e, '标记失败，请稍后重试')
  } finally {
    markSubmitting.value = false
  }
}

function ifaceFor(node: V3Node): V3Interface | null {
  return store.interfacesById[node.interface_id] || null
}

function debugMetaFor(iface: V3Interface | null | undefined): DebugMeta {
  if (!iface) return { key: 'missing', label: '接口缺失', cls: 'is-missing' }
  const status = iface.debug_status || 'undebugged'
  if (status === 'debugged') return { key: 'debugged', label: '已调试', cls: 'is-debugged' }
  if (status === 'needs_debug') return { key: 'needs_debug', label: '需重新调试', cls: 'is-needs-debug' }
  return { key: 'undebugged', label: '未调试', cls: 'is-undebugged' }
}

function nodeMethod(node: V3Node): string {
  const iface = ifaceFor(node)
  if (!iface) return '—'
  return effectiveNodeConfig(node, iface).method
}

function nodeOpName(node: V3Node): string {
  const iface = ifaceFor(node)
  return iface?.op_name || node.alias || '未绑定接口'
}

function nodeSummary(node: V3Node): string {
  const iface = ifaceFor(node)
  if (!iface) return '接口定义缺失，请前往编排工作台重新绑定'
  return iface.summary || '未填写中文摘要'
}

function nodeIsExpected(node: V3Node): boolean {
  return expectsFailure(node, ifaceFor(node))
}

function priorityClass(priority: string): string {
  if (priority === 'P0') return 'p0'
  if (priority === 'P1') return 'p1'
  return 'p2'
}

function methodClass(method: unknown): string {
  const m = String(method || '').toUpperCase()
  if (m === 'GET' || m === 'POST' || m === 'PUT' || m === 'PATCH' || m === 'DELETE') {
    return 'm-' + m.toLowerCase()
  }
  return 'm-other'
}

function sourceModeLabel(source?: string | null): string {
  const map: Record<string, string> = {
    manual: '手动维护',
    db_static: '数据库静态提取',
    db_dynamic: '运行时动态提取',
    csv: 'CSV 导入',
    json: 'JSON 导入',
    import: '文件导入',
  }
  if (!source) return '手动维护'
  return map[source] || source
}

function runModeLabel(mode?: string | null): string {
  if (mode === 'single') return '单数据'
  if (mode === 'batch') return '批量数据'
  return '自动化'
}

function triggerTypeLabel(type?: string | null): string {
  const map: Record<string, string> = {
    manual: '手动触发',
    schedule: '定时触发',
    ci: 'CI 触发',
    api: 'API 触发',
  }
  return map[type || ''] || type || '—'
}

function runStatusLabel(status?: string | null): string {
  if (status === 'passed') return '通过'
  if (status === 'failed') return '失败'
  if (status === 'skipped') return '跳过'
  if (status === 'blocked') return '阻塞'
  if (status === 'error') return '异常'
  return '未知'
}

function nodeStatusLabel(status?: string | null): string {
  if (status === 'passed') return '通过'
  if (status === 'failed') return '失败'
  if (status === 'skipped') return '跳过'
  if (status === 'running') return '运行中'
  if (status === 'idle') return '待运行'
  return status || '—'
}

function runToneClass(status?: string | null): string {
  if (status === 'passed') return 'ok'
  if (status === 'failed') return 'bad'
  if (status === 'skipped') return 'skip'
  return 'bad'
}

function assertionTypeLabel(type?: string | null): string {
  const map: Record<string, string> = {
    status_code: '状态码',
    jsonpath: 'JSONPath',
    body_contains: '响应包含',
    response_time: '响应耗时',
    sql: 'SQL 校验',
    header: '响应头',
  }
  return map[type || ''] || type || '断言'
}

function formatRate(run: { pass_rate?: number | null; passed_rows?: number | null; total_rows?: number | null }): string {
  const total = Number(run.total_rows || 0)
  const raw =
    typeof run.pass_rate === 'number' && Number.isFinite(run.pass_rate)
      ? run.pass_rate
      : total > 0
        ? (Number(run.passed_rows || 0) / total) * 100
        : 0
  if (!total && !raw) return '—'
  const rounded = Math.round(raw * 10) / 10
  return (Number.isInteger(rounded) ? String(rounded) : rounded.toFixed(1)) + '%'
}

function plannedMoreThanRun(run: RunItem): boolean {
  const planned = Number(run.summary?.planned_rows || 0)
  return planned > Number(run.total_rows || 0)
}

function requestMethod(node: NodeResult): string {
  if (node.request && node.request.method) return String(node.request.method).toUpperCase()
  return '—'
}

function hasRequest(req: any): boolean {
  return Boolean(req && (req.url || req.method))
}

function hasResponse(resp: any): boolean {
  if (!resp) return false
  if (resp.status_code !== undefined && resp.status_code !== null) return true
  if (resp.text) return true
  return resp.json !== null && resp.json !== undefined
}

function httpStatusClass(code: unknown): string {
  const n = Number(code)
  if (!Number.isFinite(n) || n <= 0) return 'bad'
  if (n >= 200 && n < 300) return 'ok'
  if (n >= 300 && n < 500) return 'warn'
  return 'bad'
}

function sqlColumns(sql: SqlEvidence): string[] {
  if (Array.isArray(sql.columns) && sql.columns.length) return sql.columns.map((c) => String(c))
  const rows = sql.rows || []
  if (rows.length && rows[0] && typeof rows[0] === 'object') return Object.keys(rows[0])
  return []
}

function attemptHttp(att: AttemptItem): string {
  const v = att.http_status ?? att.response_status
  if (v === undefined || v === null) return '—'
  return String(v)
}

const SENSITIVE_KEY_RE = /(token|secret|password|passwd|cookie|authorization|x-api-key|proxy-authorization)/i

function maskSensitive(value: unknown): unknown {
  if (Array.isArray(value)) return value.map((item) => maskSensitive(item))
  if (value && typeof value === 'object') {
    const src = value as Record<string, unknown>
    const out: Record<string, unknown> = {}
    Object.keys(src).forEach((key) => {
      out[key] = SENSITIVE_KEY_RE.test(key) ? '******' : maskSensitive(src[key])
    })
    return out
  }
  return value
}

function clipText(text: string, max = 6000): string {
  if (text.length <= max) return text
  return text.slice(0, max) + '…（内容较长，已截断展示；共 ' + text.length + ' 字符）'
}

function safePretty(value: unknown, max = 6000): string {
  let text = ''
  try {
    const masked = maskSensitive(value)
    const json = JSON.stringify(masked, null, 2)
    text = json === undefined ? 'null' : json
  } catch {
    text = String(value)
  }
  return clipText(text, max)
}

function formatInlineValue(value: unknown, max = 200): string {
  if (value === null) return 'null'
  if (value === undefined) return '—'
  if (typeof value === 'string') return value.length > max ? value.slice(0, max) + '…' : value
  if (typeof value === 'number' || typeof value === 'boolean') return String(value)
  try {
    const text = JSON.stringify(maskSensitive(value))
    if (text === undefined) return String(value)
    return text.length > max ? text.slice(0, max) + '…' : text
  } catch {
    return String(value)
  }
}
</script>

<style scoped>
.v3-detail-page {
  max-width: 1800px;
  margin: 0 auto;
  padding-bottom: 40px;
}

.detail-topbar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  flex-wrap: wrap;
  margin-bottom: 14px;
}

.topbar-left {
  display: flex;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
  min-width: 0;
}

.back-btn {
  padding: 4px 8px;
  margin-left: -8px;
  font-size: 13px;
  font-weight: 600;
  color: var(--qa-text);
}

.back-btn:hover {
  color: var(--el-color-primary);
}

.crumb-sep {
  color: var(--qa-muted);
  font-size: 12px;
  opacity: 0.6;
}

.crumb-current {
  font-size: 13px;
  color: var(--qa-muted);
}

.crumb-id {
  font-family: 'JetBrains Mono', Consolas, Monaco, monospace;
  font-size: 11px;
  font-weight: 700;
  padding: 2px 7px;
  border-radius: 6px;
  color: var(--el-color-primary);
  background: var(--el-color-primary-light-9);
  border: 1px solid var(--el-color-primary-light-8);
}

.topbar-right {
  display: flex;
  align-items: center;
  gap: 8px;
}

.skeleton-panel {
  padding: 26px;
  border: 1px solid var(--qa-border);
  border-radius: 16px;
  background: var(--qa-surface);
}

.state-card {
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  text-align: center;
  gap: 6px;
  padding: 60px 24px;
  border: 1px dashed var(--qa-border);
  border-radius: 16px;
  background: var(--qa-surface);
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
  max-width: 540px;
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

.hero-card {
  position: relative;
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 20px;
  flex-wrap: wrap;
  padding: 22px 24px;
  margin-bottom: 12px;
  border: 1px solid var(--qa-border);
  border-radius: 16px;
  background: var(--qa-surface);
  background-image: radial-gradient(560px 200px at 100% 0%, rgba(99, 102, 241, 0.12), transparent 72%);
  box-shadow: var(--qa-shadow-sm);
  overflow: hidden;
}

.hero-card.is-needs-retest {
  border-color: rgba(234, 88, 12, 0.34);
  background-image: radial-gradient(560px 200px at 100% 0%, rgba(234, 88, 12, 0.12), transparent 72%);
}

.hero-main {
  flex: 1 1 420px;
  min-width: 0;
}

.hero-kicker {
  display: flex;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
  margin-bottom: 9px;
}

.tc-id {
  display: inline-flex;
  align-items: center;
  padding: 2px 8px;
  border-radius: 6px;
  font-family: 'JetBrains Mono', Consolas, Monaco, monospace;
  font-size: 11.5px;
  font-weight: 700;
  color: var(--el-color-primary);
  background: var(--el-color-primary-light-9);
  border: 1px solid var(--el-color-primary-light-8);
  white-space: nowrap;
}

.hero-module,
.hero-creator {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  font-size: 12px;
  color: var(--qa-muted);
  line-height: 1.5;
}

.hero-module .el-icon,
.hero-creator .el-icon {
  font-size: 13px;
}

.hero-title {
  margin: 0;
  font-size: 24px;
  font-weight: 700;
  line-height: 1.35;
  letter-spacing: -0.02em;
  color: var(--qa-text);
  word-break: break-word;
}

.hero-meta {
  display: flex;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
  margin-top: 11px;
}

.hero-sublabel {
  font-size: 12px;
  color: var(--qa-muted);
}

.hero-tags {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  flex-wrap: wrap;
}

.hero-updated {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  font-size: 12px;
  color: var(--qa-muted);
}

.hero-updated .el-icon {
  font-size: 13px;
}

.hero-side {
  display: flex;
  flex-direction: column;
  align-items: flex-end;
  gap: 8px;
  flex: 0 1 auto;
}

.hero-actions {
  display: flex;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
  justify-content: flex-end;
}

.hero-actions :deep(.el-button) {
  height: 34px;
  padding: 0 13px;
}

.hero-actions-hint {
  font-size: 11.5px;
  color: var(--qa-muted);
  text-align: right;
}

.readonly-chip {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  padding: 5px 10px;
  border-radius: 999px;
  font-size: 11.5px;
  font-weight: 600;
  color: var(--qa-muted);
  background: var(--qa-surface-subtle);
  border: 1px solid var(--qa-border);
}

.retest-banner {
  display: flex;
  align-items: flex-start;
  gap: 11px;
  padding: 13px 16px;
  margin-bottom: 12px;
  border-radius: 14px;
  border: 1px solid rgba(234, 88, 12, 0.3);
  background: rgba(255, 247, 237, 0.9);
  flex-wrap: wrap;
}

.retest-icon {
  width: 32px;
  height: 32px;
  border-radius: 9px;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
  color: #c2410c;
  background: rgba(234, 88, 12, 0.12);
}

.retest-body {
  flex: 1 1 320px;
  min-width: 0;
}

.retest-title {
  display: flex;
  align-items: center;
  gap: 7px;
  font-size: 13.5px;
  font-weight: 700;
  color: #9a3412;
  line-height: 1.5;
}

.retest-chip {
  font-size: 10px;
  font-weight: 600;
  padding: 1px 6px;
  border-radius: 999px;
  color: #9a3412;
  background: rgba(234, 88, 12, 0.12);
  border: 1px solid rgba(234, 88, 12, 0.25);
}

.retest-reason {
  margin-top: 2px;
  font-size: 12.5px;
  line-height: 1.65;
  color: #7c2d12;
}

.retest-hint {
  margin-top: 2px;
  font-size: 11.5px;
  line-height: 1.6;
  color: #9a3412;
  opacity: 0.85;
}

.retest-actions {
  display: flex;
  align-items: center;
  gap: 8px;
  flex-shrink: 0;
}

.panel {
  border: 1px solid var(--qa-border);
  border-radius: 16px;
  background: var(--qa-surface);
  box-shadow: var(--qa-shadow-sm);
  overflow: hidden;
  margin-bottom: 12px;
}

.panel-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
  flex-wrap: wrap;
  padding: 14px 20px;
  border-bottom: 1px solid var(--qa-border);
}

.panel-title {
  display: flex;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
  font-size: 14.5px;
  font-weight: 700;
  color: var(--qa-text);
  line-height: 1.4;
}

.panel-icon {
  width: 28px;
  height: 28px;
  border-radius: 8px;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
  font-size: 15px;
  color: var(--el-color-primary);
  background: var(--el-color-primary-light-9);
  border: 1px solid var(--el-color-primary-light-8);
}

.panel-count {
  display: inline-flex;
  align-items: center;
  padding: 1px 8px;
  border-radius: 999px;
  font-size: 10.5px;
  font-weight: 600;
  color: var(--qa-muted);
  background: var(--qa-surface-subtle);
  border: 1px solid var(--qa-border);
  line-height: 18px;
}

.panel-head-right {
  display: flex;
  align-items: center;
  gap: 10px;
  flex-wrap: wrap;
}

.panel-sub {
  font-size: 12px;
  color: var(--qa-muted);
}

.panel-body {
  padding: 18px 20px;
}

.info-grid {
  display: grid;
  grid-template-columns: minmax(0, 1fr) minmax(0, 1fr);
  gap: 18px 26px;
}

.info-block {
  min-width: 0;
}

.info-block.full {
  grid-column: 1 / -1;
}

.info-label {
  display: flex;
  align-items: center;
  gap: 6px;
  margin-bottom: 6px;
  font-size: 11.5px;
  font-weight: 700;
  letter-spacing: 0.03em;
  color: var(--qa-muted);
  text-transform: uppercase;
  line-height: 1.5;
}

.info-label::before {
  content: '';
  width: 3px;
  height: 11px;
  border-radius: 2px;
  background: var(--el-color-primary);
  opacity: 0.85;
}

.info-en {
  font-size: 9.5px;
  font-weight: 600;
  letter-spacing: 0.08em;
  color: var(--qa-muted);
  opacity: 0.6;
}

.info-text {
  margin: 0;
  font-size: 13.5px;
  line-height: 1.85;
  color: var(--qa-text);
  white-space: pre-wrap;
  word-break: break-word;
  overflow-wrap: anywhere;
}

.info-text.is-empty {
  color: var(--qa-muted);
  font-size: 12.5px;
}

.metric-grid {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 10px;
  margin-bottom: 12px;
}

.metric-tile {
  padding: 12px 14px;
  border: 1px solid var(--qa-border);
  border-radius: 12px;
  background: var(--qa-surface-subtle);
  min-width: 0;
}

.metric-label {
  font-size: 11.5px;
  font-weight: 600;
  color: var(--qa-muted);
  line-height: 1.45;
}

.metric-value {
  display: flex;
  align-items: baseline;
  gap: 4px;
  margin-top: 4px;
  font-size: 23px;
  font-weight: 700;
  line-height: 1.2;
  letter-spacing: -0.02em;
  color: var(--qa-text);
}

.metric-value .unit {
  font-size: 11px;
  font-weight: 500;
  color: var(--qa-muted);
}

.metric-value.is-text {
  font-size: 15.5px;
  font-weight: 650;
  line-height: 28px;
  letter-spacing: 0;
}

.metric-sub {
  margin-top: 4px;
  font-size: 11px;
  color: var(--qa-muted);
  line-height: 1.5;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.latest-run-strip {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
  flex-wrap: wrap;
  padding: 9px 12px;
  margin-bottom: 14px;
  border: 1px dashed var(--qa-border);
  border-radius: 11px;
  background: var(--qa-surface-subtle);
}

.latest-run-main {
  display: flex;
  align-items: center;
  gap: 7px;
  flex-wrap: wrap;
  min-width: 0;
  font-size: 12.5px;
}

.latest-dot {
  width: 7px;
  height: 7px;
  border-radius: 50%;
  background: #94a3b8;
  flex-shrink: 0;
}

.latest-run-strip.ok .latest-dot {
  background: #16a34a;
}

.latest-run-strip.bad .latest-dot {
  background: #dc2626;
}

.latest-label {
  font-size: 11px;
  font-weight: 700;
  letter-spacing: 0.04em;
  color: var(--qa-muted);
}

.latest-title {
  font-weight: 650;
  color: var(--qa-text);
}

.latest-run-strip.ok .latest-title {
  color: #15803d;
}

.latest-run-strip.bad .latest-title {
  color: #b91c1c;
}

.latest-meta {
  font-size: 12px;
  color: var(--qa-muted);
  line-height: 1.6;
}

.orch-grid {
  display: grid;
  grid-template-columns: minmax(0, 1fr) minmax(0, 1.12fr);
  gap: 22px;
}

.orch-col {
  min-width: 0;
}

.sub-head {
  display: flex;
  align-items: center;
  gap: 7px;
  flex-wrap: wrap;
  margin-bottom: 9px;
  font-size: 12.5px;
  font-weight: 700;
  color: var(--qa-text);
  line-height: 1.5;
}

.sub-head.with-gap {
  margin-top: 16px;
}

.sub-hint {
  font-size: 11px;
  font-weight: 500;
  color: var(--qa-muted);
}

.count-badge {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  min-width: 18px;
  height: 18px;
  padding: 0 5px;
  border-radius: 999px;
  font-size: 10.5px;
  font-weight: 700;
  color: var(--qa-muted);
  background: var(--qa-surface-subtle);
  border: 1px solid var(--qa-border);
  line-height: 1;
}

.iface-list {
  display: flex;
  flex-direction: column;
  gap: 6px;
}

.iface-row {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 7px 10px;
  border: 1px solid var(--qa-border);
  border-radius: 10px;
  background: var(--qa-surface-subtle);
  min-width: 0;
}

.iface-row.is-missing {
  border-color: rgba(220, 38, 38, 0.35);
  background: rgba(220, 38, 38, 0.04);
}

.iface-main {
  flex: 1;
  min-width: 0;
  display: flex;
  flex-direction: column;
  gap: 1px;
}

.iface-op {
  font-family: 'JetBrains Mono', Consolas, Monaco, monospace;
  font-size: 12px;
  font-weight: 700;
  color: var(--qa-text);
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.iface-sum {
  font-size: 11.5px;
  color: var(--qa-muted);
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
  line-height: 1.5;
}

.debug-pill {
  flex-shrink: 0;
  font-size: 10.5px;
  font-weight: 600;
  padding: 1px 7px;
  border-radius: 999px;
  line-height: 17px;
  border: 1px solid transparent;
  white-space: nowrap;
}

.debug-pill.is-debugged {
  color: #15803d;
  background: #dcfce7;
  border-color: #bbf7d0;
}

.debug-pill.is-needs-debug {
  color: #b45309;
  background: #fef3c7;
  border-color: #fde68a;
}

.debug-pill.is-undebugged {
  color: #64748b;
  background: #f1f5f9;
  border-color: #e2e8f0;
}

.debug-pill.is-missing {
  color: #b91c1c;
  background: #fee2e2;
  border-color: #fecaca;
}

.orch-warn {
  display: flex;
  align-items: flex-start;
  gap: 7px;
  margin-top: 8px;
  padding: 8px 10px;
  border-radius: 10px;
  font-size: 11.5px;
  line-height: 1.65;
  color: #b45309;
  background: rgba(245, 158, 11, 0.09);
  border: 1px solid rgba(245, 158, 11, 0.28);
}

.orch-warn > .el-icon {
  margin-top: 2px;
  flex-shrink: 0;
  font-size: 13px;
}

.orch-warn-body {
  min-width: 0;
  display: flex;
  flex-direction: column;
  gap: 2px;
}

.data-info-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 7px 14px;
  padding: 10px 12px;
  border: 1px solid var(--qa-border);
  border-radius: 10px;
  background: var(--qa-surface-subtle);
}

.data-info {
  display: flex;
  flex-direction: column;
  gap: 1px;
  min-width: 0;
}

.data-info-label {
  font-size: 10.5px;
  font-weight: 600;
  color: var(--qa-muted);
  letter-spacing: 0.02em;
}

.data-info-value {
  font-size: 12px;
  font-weight: 600;
  color: var(--qa-text);
  line-height: 1.55;
  word-break: break-word;
}

.field-chip-row {
  display: flex;
  align-items: center;
  gap: 5px;
  flex-wrap: wrap;
  margin-top: 8px;
}

.data-chip {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  max-width: 100%;
  padding: 1px 7px;
  border-radius: 6px;
  border: 1px solid var(--qa-border);
  background: var(--qa-surface);
  font-size: 11px;
  line-height: 18px;
  min-width: 0;
}

.data-key {
  font-family: 'JetBrains Mono', Consolas, Monaco, monospace;
  font-weight: 600;
  color: var(--el-color-primary);
  white-space: nowrap;
}

.data-val {
  color: var(--qa-text);
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.dyn-sql {
  margin-top: 10px;
}

.json-caption {
  display: flex;
  align-items: center;
  gap: 6px;
  flex-wrap: wrap;
  margin: 8px 0 4px;
  font-size: 11px;
  font-weight: 600;
  color: var(--qa-muted);
  line-height: 1.5;
}

.json-caption:first-child {
  margin-top: 0;
}

.mask-note {
  display: inline-flex;
  align-items: center;
  padding: 0 5px;
  border-radius: 4px;
  font-size: 10px;
  font-weight: 500;
  color: var(--qa-muted);
  background: var(--qa-surface-subtle);
  border: 1px solid var(--qa-border);
  line-height: 16px;
}

.code-block {
  font-size: 11.5px;
  line-height: 1.6;
  max-height: 280px;
}

.sql-code {
  white-space: pre-wrap;
  word-break: break-word;
  max-height: 180px;
}

.code-block.json-block {
  max-height: 280px;
  font-size: 11.5px;
}

.orch-empty {
  display: flex;
  align-items: center;
  gap: 11px;
  flex-wrap: wrap;
  padding: 18px 16px;
  border: 1px dashed var(--qa-border);
  border-radius: 12px;
  background: var(--qa-surface-subtle);
}

.empty-icon {
  width: 40px;
  height: 40px;
  border-radius: 11px;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
  color: var(--el-color-primary);
  background: var(--el-color-primary-light-9);
  border: 1px solid var(--el-color-primary-light-8);
}

.empty-icon.sm {
  width: 34px;
  height: 34px;
  border-radius: 9px;
}

.orch-empty-text {
  flex: 1 1 200px;
  min-width: 0;
}

.orch-empty-title {
  font-size: 13px;
  font-weight: 700;
  color: var(--qa-text);
  line-height: 1.5;
}

.orch-empty-desc {
  margin-top: 2px;
  font-size: 12px;
  line-height: 1.65;
  color: var(--qa-muted);
}

.level-list {
  display: flex;
  flex-direction: column;
}

.level-row {
  display: flex;
  gap: 9px;
  min-width: 0;
}

.level-rail {
  display: flex;
  flex-direction: column;
  align-items: center;
  width: 28px;
  flex-shrink: 0;
}

.level-dot {
  width: 26px;
  height: 20px;
  border-radius: 6px;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  font-family: 'JetBrains Mono', Consolas, Monaco, monospace;
  font-size: 9.5px;
  font-weight: 700;
  color: var(--el-color-primary);
  background: var(--el-color-primary-light-9);
  border: 1px solid var(--el-color-primary-light-8);
  flex-shrink: 0;
}

.level-line {
  flex: 1;
  width: 1px;
  min-height: 12px;
  margin: 3px 0;
  background: var(--qa-border);
}

.level-row:last-child .level-line {
  display: none;
}

.level-nodes {
  flex: 1;
  min-width: 0;
  display: flex;
  flex-wrap: wrap;
  gap: 7px;
  padding-bottom: 9px;
}

.level-row:last-child .level-nodes {
  padding-bottom: 0;
}

.flow-node {
  flex: 1 1 190px;
  min-width: 0;
  max-width: 100%;
  padding: 7px 9px;
  border: 1px solid var(--qa-border);
  border-radius: 10px;
  background: var(--qa-surface-subtle);
  display: flex;
  flex-direction: column;
  gap: 3px;
  transition: border-color 0.16s ease, background-color 0.16s ease;
}

.flow-node:hover {
  border-color: rgba(99, 102, 241, 0.45);
}

.flow-node.is-disabled {
  opacity: 0.62;
}

.flow-node-top {
  display: flex;
  align-items: center;
  gap: 5px;
  flex-wrap: wrap;
  min-width: 0;
}

.flow-op {
  font-family: 'JetBrains Mono', Consolas, Monaco, monospace;
  font-size: 12px;
  font-weight: 700;
  color: var(--qa-text);
  line-height: 1.4;
}

.flow-alias {
  font-family: 'JetBrains Mono', Consolas, Monaco, monospace;
  font-size: 10.5px;
  color: var(--qa-muted);
}

.flow-node-sub {
  font-size: 11.5px;
  line-height: 1.55;
  color: var(--qa-muted);
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.flow-node-badges {
  display: flex;
  align-items: center;
  gap: 4px;
  flex-wrap: wrap;
  margin-top: 1px;
}

.mini-badge {
  display: inline-flex;
  align-items: center;
  padding: 1px 6px;
  border-radius: 5px;
  font-size: 10px;
  font-weight: 600;
  line-height: 16px;
  white-space: nowrap;
  color: var(--qa-muted);
  background: var(--qa-surface);
  border: 1px solid var(--qa-border);
}

.mini-badge.expected {
  color: #b45309;
  background: #fef3c7;
  border-color: #fde68a;
}

.mini-badge.retry {
  color: #4338ca;
  background: #e0e7ff;
  border-color: #c7d2fe;
}

.mini-badge.debug-warn {
  color: #b45309;
  background: #fef3c7;
  border-color: #fde68a;
}

.mini-badge.debug-missing {
  color: #b91c1c;
  background: #fee2e2;
  border-color: #fecaca;
}

.mini-badge.muted {
  color: var(--qa-muted);
  background: var(--qa-surface-subtle);
}

.runs-panel {
  margin-bottom: 0;
}

.inline-error {
  display: flex;
  align-items: center;
  gap: 7px;
  flex-wrap: wrap;
  padding: 9px 12px;
  border-radius: 10px;
  font-size: 12.5px;
  line-height: 1.6;
  color: #b91c1c;
  background: rgba(220, 38, 38, 0.06);
  border: 1px solid rgba(220, 38, 38, 0.22);
}

.runs-skeleton {
  padding: 6px 2px;
}

.empty-state {
  display: flex;
  align-items: center;
  gap: 12px;
  flex-wrap: wrap;
  padding: 22px 18px;
  border: 1px dashed var(--qa-border);
  border-radius: 12px;
  background: var(--qa-surface-subtle);
}

.empty-state.compact {
  padding: 18px 16px;
}

.empty-text {
  flex: 1 1 260px;
  min-width: 0;
}

.empty-title {
  font-size: 13px;
  font-weight: 700;
  color: var(--qa-text);
  line-height: 1.5;
}

.empty-desc {
  margin-top: 2px;
  font-size: 12px;
  line-height: 1.7;
  color: var(--qa-muted);
}

.run-list {
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.run-card {
  border: 1px solid var(--qa-border);
  border-radius: 12px;
  background: var(--qa-surface);
  overflow: hidden;
  transition: border-color 0.16s ease, box-shadow 0.16s ease;
}

.run-card.ok {
  border-left: 3px solid #16a34a;
}

.run-card.bad {
  border-left: 3px solid #dc2626;
}

.run-card.open {
  border-color: rgba(99, 102, 241, 0.5);
  box-shadow: 0 8px 22px -12px rgba(79, 70, 229, 0.35);
}

.run-head {
  width: 100%;
  display: flex;
  flex-direction: column;
  gap: 7px;
  padding: 11px 13px;
  border: none;
  background: transparent;
  color: inherit;
  font-family: inherit;
  text-align: left;
  cursor: pointer;
}

.run-head:hover {
  background: var(--qa-surface-subtle);
}

.run-head-top {
  display: flex;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
  width: 100%;
}

.run-status-pill {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  padding: 2px 8px;
  border-radius: 999px;
  font-size: 11px;
  font-weight: 700;
  line-height: 18px;
  border: 1px solid transparent;
  white-space: nowrap;
}

.run-status-pill .el-icon {
  font-size: 12px;
}

.run-status-pill.small {
  padding: 0 6px;
  font-size: 10px;
  line-height: 17px;
  gap: 3px;
}

.run-status-pill.small .el-icon {
  font-size: 11px;
}

.run-status-pill.ok {
  color: #15803d;
  background: #dcfce7;
  border-color: #bbf7d0;
}

.run-status-pill.bad {
  color: #b91c1c;
  background: #fee2e2;
  border-color: #fecaca;
}

.run-status-pill.skip {
  color: #64748b;
  background: #f1f5f9;
  border-color: #e2e8f0;
}

.run-mode-chip {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  padding: 1px 7px;
  border-radius: 6px;
  font-size: 11px;
  font-weight: 600;
  line-height: 18px;
  color: var(--qa-muted);
  background: var(--qa-surface-subtle);
  border: 1px solid var(--qa-border);
  white-space: nowrap;
}

.run-mode-chip .el-icon {
  font-size: 12px;
}

.run-id {
  font-family: 'JetBrains Mono', Consolas, Monaco, monospace;
  font-size: 11px;
  font-weight: 600;
  color: var(--qa-muted);
}

.run-time {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  font-size: 11.5px;
  color: var(--qa-muted);
  line-height: 1.5;
}

.run-time .el-icon {
  font-size: 12px;
}

.run-head-spacer {
  flex: 1;
}

.run-expand-hint {
  font-size: 11px;
  color: var(--qa-muted);
  white-space: nowrap;
}

.run-chevron,
.node-chevron {
  font-size: 13px;
  color: var(--qa-muted);
  transition: transform 0.18s ease;
  flex-shrink: 0;
}

.run-chevron.rotated,
.node-chevron.rotated {
  transform: rotate(180deg);
}

.run-head-stats {
  display: flex;
  align-items: center;
  gap: 4px 16px;
  flex-wrap: wrap;
  font-size: 11.5px;
  color: var(--qa-muted);
  line-height: 1.6;
}

.run-stat {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  white-space: nowrap;
}

.stat-label {
  font-size: 10.5px;
  font-weight: 600;
  color: var(--qa-muted);
  letter-spacing: 0.02em;
}

.stat-strong {
  font-weight: 700;
  color: var(--qa-text);
}

.stat-strong.ok {
  color: #15803d;
}

.stat-strong.bad {
  color: #b91c1c;
}

.stat-sep {
  color: var(--qa-muted);
  opacity: 0.55;
}

.run-body {
  padding: 12px 13px 14px;
  border-top: 1px solid var(--qa-border);
  background: var(--qa-surface-subtle);
  animation: v3-fade-in 0.18s ease;
}

@keyframes v3-fade-in {
  from {
    opacity: 0;
    transform: translateY(-3px);
  }
  to {
    opacity: 1;
    transform: translateY(0);
  }
}

.run-loading {
  padding: 4px 2px;
}

.run-note {
  display: flex;
  align-items: flex-start;
  gap: 7px;
  padding: 8px 10px;
  margin-bottom: 8px;
  border-radius: 9px;
  font-size: 12px;
  line-height: 1.65;
  color: #1d4ed8;
  background: rgba(59, 130, 246, 0.07);
  border: 1px solid rgba(59, 130, 246, 0.22);
}

.run-note.warn {
  color: #b45309;
  background: rgba(245, 158, 11, 0.09);
  border-color: rgba(245, 158, 11, 0.28);
}

.run-note > .el-icon {
  margin-top: 2px;
  flex-shrink: 0;
  font-size: 13px;
}

.evidence-note {
  display: flex;
  align-items: flex-start;
  gap: 7px;
  padding: 7px 10px;
  margin-bottom: 10px;
  border-radius: 9px;
  font-size: 11.5px;
  line-height: 1.65;
  color: var(--qa-muted);
  background: var(--qa-surface);
  border: 1px dashed var(--qa-border);
}

.evidence-note > .el-icon {
  margin-top: 2px;
  flex-shrink: 0;
  font-size: 13px;
  color: var(--el-color-primary);
}

.no-detail {
  display: flex;
  align-items: center;
  gap: 11px;
  flex-wrap: wrap;
  padding: 14px;
  border: 1px dashed var(--qa-border);
  border-radius: 11px;
  background: var(--qa-surface);
}

.row-list {
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.row-block {
  border: 1px solid var(--qa-border);
  border-radius: 11px;
  background: var(--qa-surface);
  overflow: hidden;
}

.row-head {
  display: flex;
  flex-direction: column;
  gap: 6px;
  padding: 9px 11px;
  border-bottom: 1px solid var(--qa-border);
  background: linear-gradient(180deg, rgba(99, 102, 241, 0.05), transparent);
}

.row-head-top {
  display: flex;
  align-items: center;
  gap: 6px 8px;
  flex-wrap: wrap;
  font-size: 11.5px;
  color: var(--qa-muted);
  line-height: 1.6;
}

.row-index {
  font-family: 'JetBrains Mono', Consolas, Monaco, monospace;
  font-size: 10px;
  font-weight: 700;
  padding: 1px 6px;
  border-radius: 5px;
  color: var(--el-color-primary);
  background: var(--el-color-primary-light-9);
  border: 1px solid var(--el-color-primary-light-8);
}

.row-label {
  font-size: 12.5px;
  font-weight: 700;
  color: var(--qa-text);
}

.row-counts {
  color: var(--qa-muted);
}

.row-duration {
  color: var(--qa-muted);
}

.row-data {
  display: flex;
  align-items: center;
  gap: 5px;
  flex-wrap: wrap;
  min-width: 0;
}

.row-data-label {
  font-size: 10.5px;
  font-weight: 700;
  letter-spacing: 0.03em;
  color: var(--qa-muted);
}

.row-nodes {
  display: flex;
  flex-direction: column;
  gap: 6px;
  padding: 7px;
}

.node-card {
  border: 1px solid var(--qa-border);
  border-radius: 9px;
  background: var(--qa-surface);
  overflow: hidden;
  transition: border-color 0.16s ease;
}

.node-card.st-failed {
  border-color: rgba(220, 38, 38, 0.35);
}

.node-card.open {
  border-color: rgba(99, 102, 241, 0.42);
}

.node-head {
  width: 100%;
  display: flex;
  flex-direction: column;
  gap: 4px;
  padding: 7px 9px;
  border: none;
  background: transparent;
  color: inherit;
  font-family: inherit;
  text-align: left;
  cursor: pointer;
}

.node-head:hover {
  background: var(--qa-surface-subtle);
}

.node-head-row {
  display: flex;
  align-items: center;
  gap: 6px;
  flex-wrap: wrap;
  width: 100%;
  min-width: 0;
}

.node-status-ico {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  font-size: 14px;
  flex-shrink: 0;
}

.node-status-ico.ok {
  color: #16a34a;
}

.node-status-ico.bad {
  color: #dc2626;
}

.node-status-ico.skip {
  color: #94a3b8;
}

.node-seq {
  font-family: 'JetBrains Mono', Consolas, Monaco, monospace;
  font-size: 10px;
  font-weight: 600;
  color: var(--qa-muted);
  opacity: 0.8;
  min-width: 12px;
}

.node-alias {
  font-family: 'JetBrains Mono', Consolas, Monaco, monospace;
  font-size: 12px;
  font-weight: 700;
  color: var(--qa-text);
  line-height: 1.4;
}

.node-op {
  font-family: 'JetBrains Mono', Consolas, Monaco, monospace;
  font-size: 10.5px;
  color: var(--qa-muted);
}

.node-meta {
  display: inline-flex;
  align-items: center;
  gap: 4px 10px;
  flex-wrap: wrap;
  margin-left: auto;
  font-size: 11px;
  color: var(--qa-muted);
  line-height: 1.5;
}

.node-state-text {
  font-weight: 700;
}

.node-state-text.ok {
  color: #15803d;
}

.node-state-text.bad {
  color: #b91c1c;
}

.node-state-text.skip {
  color: var(--qa-muted);
}

.node-error-line {
  display: flex;
  align-items: flex-start;
  gap: 5px;
  font-size: 11.5px;
  line-height: 1.6;
  color: #b91c1c;
  word-break: break-word;
}

.node-error-line.is-skip {
  color: var(--qa-muted);
}

.node-error-line .el-icon {
  margin-top: 2px;
  flex-shrink: 0;
  font-size: 12px;
}

.node-body {
  display: flex;
  flex-direction: column;
  gap: 9px;
  padding: 10px;
  border-top: 1px dashed var(--qa-border);
  background: var(--qa-surface-subtle);
  animation: v3-fade-in 0.18s ease;
}

.evidence-block {
  min-width: 0;
  padding: 9px 10px;
  border: 1px solid var(--qa-border);
  border-radius: 9px;
  background: var(--qa-surface);
}

.evidence-title {
  display: flex;
  align-items: center;
  gap: 6px;
  flex-wrap: wrap;
  margin-bottom: 7px;
  font-size: 12px;
  font-weight: 700;
  color: var(--qa-text);
  line-height: 1.5;
}

.evidence-title::before {
  content: '';
  width: 3px;
  height: 11px;
  border-radius: 2px;
  background: var(--el-color-primary);
  opacity: 0.85;
}

.evidence-empty {
  font-size: 11.5px;
  color: var(--qa-muted);
  line-height: 1.6;
  padding: 1px 0;
}

.assert-list {
  list-style: none;
  margin: 0;
  padding: 0;
  display: flex;
  flex-direction: column;
  gap: 5px;
}

.assert-item {
  display: flex;
  align-items: flex-start;
  gap: 7px;
  padding: 6px 8px;
  border: 1px solid var(--qa-border);
  border-radius: 8px;
  background: var(--qa-surface-subtle);
}

.assert-item.fail {
  border-color: rgba(220, 38, 38, 0.35);
  background: rgba(220, 38, 38, 0.05);
}

.assert-ico {
  display: inline-flex;
  margin-top: 1px;
  font-size: 13px;
  flex-shrink: 0;
  color: #16a34a;
}

.assert-item.fail .assert-ico {
  color: #dc2626;
}

.assert-main {
  min-width: 0;
  flex: 1;
}

.assert-line {
  display: flex;
  align-items: center;
  gap: 4px 6px;
  flex-wrap: wrap;
  font-size: 11.5px;
  line-height: 1.65;
  color: var(--qa-muted);
}

.assert-type {
  display: inline-flex;
  align-items: center;
  padding: 0 6px;
  border-radius: 5px;
  font-size: 10.5px;
  font-weight: 700;
  line-height: 17px;
  color: #4338ca;
  background: #e0e7ff;
  border: 1px solid #c7d2fe;
}

.assert-expr {
  font-family: 'JetBrains Mono', Consolas, Monaco, monospace;
  font-size: 11px;
  color: var(--qa-text);
  background: var(--qa-surface);
  border: 1px solid var(--qa-border);
  border-radius: 5px;
  padding: 0 5px;
  line-height: 17px;
}

.assert-op {
  font-family: 'JetBrains Mono', Consolas, Monaco, monospace;
  font-size: 10.5px;
  color: var(--qa-muted);
  background: var(--qa-surface);
  border: 1px solid var(--qa-border);
  border-radius: 5px;
  padding: 0 5px;
  line-height: 17px;
}

.assert-pair {
  display: inline-flex;
  align-items: center;
  gap: 3px;
  white-space: nowrap;
}

.assert-pair code,
.assert-msg code {
  font-family: 'JetBrains Mono', Consolas, Monaco, monospace;
  font-size: 11px;
  color: var(--qa-text);
  background: var(--qa-surface);
  border: 1px solid var(--qa-border);
  border-radius: 5px;
  padding: 0 5px;
  line-height: 17px;
  max-width: 260px;
  overflow: hidden;
  text-overflow: ellipsis;
  vertical-align: bottom;
}

.assert-item.fail .assert-pair code {
  border-color: rgba(220, 38, 38, 0.3);
}

.assert-msg {
  margin-top: 2px;
  font-size: 11px;
  line-height: 1.6;
  color: var(--qa-muted);
  word-break: break-word;
}

.assert-item.fail .assert-msg {
  color: #b91c1c;
}

.sql-item + .sql-item {
  margin-top: 9px;
  padding-top: 9px;
  border-top: 1px dashed var(--qa-border);
}

.sql-head {
  display: flex;
  align-items: center;
  gap: 6px;
  flex-wrap: wrap;
  margin-bottom: 5px;
  font-size: 11.5px;
  line-height: 1.6;
}

.sql-label {
  font-size: 12px;
  font-weight: 700;
  color: var(--qa-text);
}

.sql-count {
  font-size: 11px;
  color: var(--qa-muted);
  margin-left: auto;
}

.sql-error {
  font-size: 11.5px;
  color: #b91c1c;
  word-break: break-word;
}

.sql-table-wrap {
  margin-top: 6px;
  border: 1px solid var(--qa-border);
  border-radius: 8px;
  overflow-x: auto;
}

.sql-table {
  width: 100%;
  border-collapse: collapse;
  font-size: 11.5px;
  line-height: 1.6;
}

.sql-table th {
  padding: 5px 9px;
  text-align: left;
  font-weight: 600;
  font-size: 11px;
  color: var(--qa-muted);
  background: var(--qa-surface-subtle);
  border-bottom: 1px solid var(--qa-border);
  white-space: nowrap;
}

.sql-table td {
  padding: 5px 9px;
  color: var(--qa-text);
  border-bottom: 1px solid var(--qa-border);
  font-family: 'JetBrains Mono', Consolas, Monaco, monospace;
  font-size: 11px;
  word-break: break-word;
}

.sql-table tr:last-child td {
  border-bottom: none;
}

.http-line {
  display: flex;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
  margin-bottom: 6px;
}

.http-url {
  font-family: 'JetBrains Mono', Consolas, Monaco, monospace;
  font-size: 11.5px;
  color: var(--qa-text);
  background: var(--qa-surface-subtle);
  border: 1px solid var(--qa-border);
  border-radius: 6px;
  padding: 2px 7px;
  word-break: break-all;
  line-height: 1.6;
}

.http-status {
  display: inline-flex;
  align-items: center;
  padding: 1px 8px;
  border-radius: 999px;
  font-family: 'JetBrains Mono', Consolas, Monaco, monospace;
  font-size: 11px;
  font-weight: 700;
  line-height: 18px;
  border: 1px solid transparent;
}

.http-status.ok {
  color: #15803d;
  background: #dcfce7;
  border-color: #bbf7d0;
}

.http-status.warn {
  color: #b45309;
  background: #fef3c7;
  border-color: #fde68a;
}

.http-status.bad {
  color: #b91c1c;
  background: #fee2e2;
  border-color: #fecaca;
}

.http-time {
  font-size: 11px;
  color: var(--qa-muted);
}

.kv-list {
  display: flex;
  align-items: center;
  gap: 5px;
  flex-wrap: wrap;
}

.kv-chip {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  max-width: 100%;
  padding: 2px 8px;
  border-radius: 6px;
  background: var(--qa-surface-subtle);
  border: 1px solid var(--qa-border);
  font-size: 11px;
  line-height: 18px;
}

.kv-key {
  font-family: 'JetBrains Mono', Consolas, Monaco, monospace;
  font-weight: 600;
  color: var(--el-color-primary);
}

.kv-val {
  font-family: 'JetBrains Mono', Consolas, Monaco, monospace;
  color: var(--qa-text);
  word-break: break-all;
}

.attempt-list {
  display: flex;
  flex-direction: column;
  gap: 4px;
}

.attempt-row {
  display: flex;
  align-items: center;
  gap: 7px;
  flex-wrap: wrap;
  padding: 4px 8px;
  border: 1px solid var(--qa-border);
  border-radius: 7px;
  background: var(--qa-surface-subtle);
  font-size: 11px;
  line-height: 1.6;
  color: var(--qa-muted);
}

.attempt-no {
  font-family: 'JetBrains Mono', Consolas, Monaco, monospace;
  font-weight: 700;
  color: var(--qa-text);
}

.attempt-meta {
  color: var(--qa-muted);
  white-space: nowrap;
}

.attempt-err {
  color: #b91c1c;
  word-break: break-word;
}

.v3-method.m-other {
  color: var(--qa-muted);
  background: var(--qa-surface-subtle);
  border: 1px solid var(--qa-border);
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

.mark-body {
  display: flex;
  flex-direction: column;
  gap: 11px;
}

.mark-target {
  padding: 10px 12px;
  border: 1px solid var(--qa-border);
  border-radius: 11px;
  background: var(--qa-surface-subtle);
}

.mark-target-title {
  font-size: 14px;
  font-weight: 700;
  line-height: 1.5;
  color: var(--qa-text);
  word-break: break-word;
}

.mark-target-meta {
  display: flex;
  align-items: center;
  gap: 6px;
  flex-wrap: wrap;
  margin-top: 5px;
}

.mark-grid {
  display: grid;
  grid-template-columns: minmax(0, 0.8fr) minmax(0, 1.2fr);
  gap: 8px;
}

.mark-cell {
  display: flex;
  flex-direction: column;
  gap: 2px;
  padding: 8px 10px;
  border: 1px solid var(--qa-border);
  border-radius: 9px;
  background: var(--qa-surface);
  min-width: 0;
}

.mark-cell-label {
  font-size: 10.5px;
  font-weight: 700;
  letter-spacing: 0.03em;
  color: var(--qa-muted);
}

.mark-cell-value {
  font-size: 12px;
  font-weight: 600;
  line-height: 1.6;
  color: var(--qa-text);
  word-break: break-word;
}

.mark-impact {
  display: flex;
  align-items: flex-start;
  gap: 7px;
  padding: 8px 10px;
  border-radius: 9px;
  font-size: 12px;
  line-height: 1.65;
  color: #3730a3;
  background: rgba(79, 70, 229, 0.07);
  border: 1px solid rgba(79, 70, 229, 0.2);
}

.mark-impact > .el-icon {
  margin-top: 2px;
  flex-shrink: 0;
  font-size: 13px;
}

.mark-note {
  display: flex;
  flex-direction: column;
  gap: 5px;
}

.mark-label {
  display: flex;
  align-items: center;
  gap: 6px;
  font-size: 12.5px;
  font-weight: 600;
  color: var(--qa-text);
  line-height: 1.5;
}

.mark-required {
  font-size: 10.5px;
  font-weight: 600;
  padding: 0 6px;
  border-radius: 999px;
  line-height: 17px;
  color: #b91c1c;
  background: rgba(220, 38, 38, 0.09);
  border: 1px solid rgba(220, 38, 38, 0.24);
}

.mark-optional {
  font-size: 10.5px;
  font-weight: 500;
  color: var(--qa-muted);
}

.mark-note :deep(.el-textarea__inner) {
  border-radius: 9px;
  font-family: inherit;
  line-height: 1.7;
  padding: 8px 11px;
}

.mark-error {
  font-size: 11.5px;
  line-height: 1.5;
  color: #b91c1c;
}

.mark-submit-error {
  display: flex;
  align-items: flex-start;
  gap: 6px;
  padding: 7px 9px;
  border-radius: 8px;
  font-size: 12px;
  line-height: 1.55;
  color: #b91c1c;
  background: rgba(220, 38, 38, 0.06);
  border: 1px solid rgba(220, 38, 38, 0.22);
}

.mark-submit-error .el-icon {
  margin-top: 2px;
  flex-shrink: 0;
  font-size: 13px;
}

.mark-footer {
  display: flex;
  align-items: center;
  justify-content: flex-end;
  gap: 8px;
}

html.dark .eyebrow,
html.dark .crumb-id,
html.dark .tc-id {
  color: #c7d2fe;
}

html.dark .hero-card {
  background-image: radial-gradient(560px 200px at 100% 0%, rgba(99, 102, 241, 0.18), transparent 72%);
}

html.dark .hero-card.is-needs-retest {
  background-image: radial-gradient(560px 200px at 100% 0%, rgba(234, 88, 12, 0.16), transparent 72%);
}

html.dark .retest-banner {
  background: rgba(154, 52, 18, 0.18);
  border-color: rgba(251, 146, 60, 0.34);
}

html.dark .retest-title {
  color: #fdba74;
}

html.dark .retest-reason {
  color: #fed7aa;
}

html.dark .retest-hint {
  color: #fdba74;
}

html.dark .retest-icon {
  color: #fdba74;
  background: rgba(234, 88, 12, 0.22);
}

html.dark .retest-chip {
  color: #fdba74;
  border-color: rgba(251, 146, 60, 0.34);
}

html.dark .state-icon.error {
  color: #fca5a5;
  background: rgba(185, 28, 28, 0.18);
  border-color: rgba(248, 113, 113, 0.3);
}

html.dark .latest-run-strip.ok .latest-title {
  color: #86efac;
}

html.dark .latest-run-strip.bad .latest-title {
  color: #fca5a5;
}

html.dark .debug-pill.is-debugged {
  color: #86efac;
  background: rgba(22, 163, 74, 0.18);
  border-color: rgba(74, 222, 128, 0.3);
}

html.dark .debug-pill.is-needs-debug {
  color: #fcd34d;
  background: rgba(180, 83, 9, 0.22);
  border-color: rgba(251, 191, 36, 0.32);
}

html.dark .debug-pill.is-undebugged {
  color: #94a3b8;
  background: rgba(71, 85, 105, 0.28);
  border-color: rgba(100, 116, 139, 0.36);
}

html.dark .debug-pill.is-missing {
  color: #fca5a5;
  background: rgba(185, 28, 28, 0.2);
  border-color: rgba(248, 113, 113, 0.34);
}

html.dark .orch-warn {
  color: #fcd34d;
  background: rgba(180, 83, 9, 0.16);
  border-color: rgba(251, 191, 36, 0.28);
}

html.dark .mini-badge.expected,
html.dark .mini-badge.debug-warn {
  color: #fcd34d;
  background: rgba(180, 83, 9, 0.22);
  border-color: rgba(251, 191, 36, 0.32);
}

html.dark .mini-badge.retry {
  color: #a5b4fc;
  background: rgba(79, 70, 229, 0.22);
  border-color: rgba(129, 140, 248, 0.34);
}

html.dark .mini-badge.debug-missing {
  color: #fca5a5;
  background: rgba(185, 28, 28, 0.2);
  border-color: rgba(248, 113, 113, 0.34);
}

html.dark .mini-badge.muted {
  color: #94a3b8;
  background: rgba(71, 85, 105, 0.24);
  border-color: rgba(100, 116, 139, 0.34);
}

html.dark .run-status-pill.ok {
  color: #86efac;
  background: rgba(22, 163, 74, 0.18);
  border-color: rgba(74, 222, 128, 0.3);
}

html.dark .run-status-pill.bad {
  color: #fca5a5;
  background: rgba(185, 28, 28, 0.2);
  border-color: rgba(248, 113, 113, 0.34);
}

html.dark .run-status-pill.skip {
  color: #94a3b8;
  background: rgba(71, 85, 105, 0.28);
  border-color: rgba(100, 116, 139, 0.36);
}

html.dark .stat-strong.ok,
html.dark .node-state-text.ok,
html.dark .assert-ico {
  color: #86efac;
}

html.dark .stat-strong.bad,
html.dark .node-state-text.bad,
html.dark .assert-item.fail .assert-ico,
html.dark .node-error-line,
html.dark .sql-error,
html.dark .attempt-err,
html.dark .mark-error,
html.dark .mark-submit-error,
html.dark .inline-error {
  color: #fca5a5;
}

html.dark .node-status-ico.ok {
  color: #86efac;
}

html.dark .node-status-ico.bad {
  color: #fca5a5;
}

html.dark .run-card.ok {
  border-left-color: #22c55e;
}

html.dark .run-card.bad {
  border-left-color: #ef4444;
}

html.dark .run-note {
  color: #93c5fd;
  background: rgba(59, 130, 246, 0.14);
  border-color: rgba(96, 165, 250, 0.3);
}

html.dark .run-note.warn {
  color: #fcd34d;
  background: rgba(180, 83, 9, 0.16);
  border-color: rgba(251, 191, 36, 0.28);
}

html.dark .assert-type {
  color: #a5b4fc;
  background: rgba(79, 70, 229, 0.22);
  border-color: rgba(129, 140, 248, 0.34);
}

html.dark .http-status.ok {
  color: #86efac;
  background: rgba(22, 163, 74, 0.18);
  border-color: rgba(74, 222, 128, 0.3);
}

html.dark .http-status.warn {
  color: #fcd34d;
  background: rgba(180, 83, 9, 0.22);
  border-color: rgba(251, 191, 36, 0.32);
}

html.dark .http-status.bad {
  color: #fca5a5;
  background: rgba(185, 28, 28, 0.2);
  border-color: rgba(248, 113, 113, 0.34);
}

html.dark .mark-impact {
  color: #c7d2fe;
  background: rgba(79, 70, 229, 0.16);
  border-color: rgba(129, 140, 248, 0.3);
}

html.dark .mark-required {
  color: #fca5a5;
  background: rgba(185, 28, 28, 0.2);
  border-color: rgba(248, 113, 113, 0.34);
}

html.dark .inline-error,
html.dark .mark-submit-error {
  background: rgba(185, 28, 28, 0.14);
  border-color: rgba(248, 113, 113, 0.3);
}

html.dark .info-label::before,
html.dark .evidence-title::before {
  background: #a5b4fc;
}

html.dark .data-key,
html.dark .kv-key {
  color: #a5b4fc;
}

@media (max-width: 1180px) {
  .metric-grid {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }

  .orch-grid {
    grid-template-columns: minmax(0, 1fr);
    gap: 18px;
  }
}

@media (max-width: 760px) {
  .hero-card {
    padding: 18px 16px;
  }

  .hero-title {
    font-size: 20px;
  }

  .hero-side {
    align-items: flex-start;
    width: 100%;
  }

  .hero-actions {
    justify-content: flex-start;
  }

  .hero-actions-hint {
    text-align: left;
  }

  .panel-head {
    padding: 12px 14px;
  }

  .panel-body {
    padding: 14px;
  }

  .info-grid {
    grid-template-columns: minmax(0, 1fr);
    gap: 14px;
  }

  .metric-grid {
    grid-template-columns: minmax(0, 1fr);
  }

  .data-info-grid {
    grid-template-columns: minmax(0, 1fr);
  }

  .row-head {
    padding: 8px 9px;
  }

  .row-nodes {
    padding: 6px;
  }

  .node-meta {
    margin-left: 0;
    flex-basis: 100%;
    padding-left: 20px;
  }

  .node-chevron {
    margin-left: auto;
  }

  .run-head {
    padding: 10px;
  }

  .run-body {
    padding: 10px;
  }

  .mark-grid {
    grid-template-columns: minmax(0, 1fr);
  }

  .retest-actions {
    width: 100%;
  }
}
</style>
