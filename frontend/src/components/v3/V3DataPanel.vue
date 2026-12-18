<template>
  <section ref="panel" class="v3-data-panel" :class="'state-' + panelState" :style="panelState==='custom'?{height:custom+'px',transition:'none'}:{}">
    <div class="grip" role="separator" tabindex="0" aria-label="调整底部面板高度" title="上下拖动调整高度 · 双击半屏" @dblclick="setPanelState('half')" @keydown.up.prevent="resizeBy(20)" @keydown.down.prevent="resizeBy(-20)" @pointerdown.stop.prevent="startResize" @pointermove="dragResize" @lostpointercapture="origin=null"/>
    <div class="dp-head">
      <el-tag v-if="latestRun?.run_meta?.mock_scenes?.length" type="warning" size="small" :title="JSON.stringify(latestRun.run_meta.mock_scenes)">Mock · 不计真实通过</el-tag>
      <div class="dp-tabs">
        <button type="button" class="dp-tab" :class="{ active: activeTab === 'data' }" @click="activeTab = 'data'; ensureExpanded()">
          <el-icon><Tickets /></el-icon> 数据驱动
          <span v-if="dataFields.length" class="dp-count">{{ rowCountLabel }}</span>
          <span v-else class="dp-count muted">无 data 字段</span>
        </button>
        <button type="button" class="dp-tab" :class="{ active: activeTab === 'log' }" @click="activeTab = 'log'; ensureExpanded()">
          <el-icon><Document /></el-icon> 运行日志
          <span v-if="latestRun" class="dp-run-dot" :class="latestRun.status"></span>
        </button>
        <button type="button" class="dp-tab" :class="{ active: activeTab === 'exec' }" @click="activeTab = 'exec'; ensureExpanded()">
          <el-icon><List /></el-icon> 执行日志
          <span v-if="execLogs.length" class="dp-count" :class="{ danger: execErrorCount > 0 }">{{ execLogs.length }}</span>
          <span v-else-if="failureFailures.length" class="dp-count danger">{{ failureFailures.length }}</span>
          <span v-if="latestRun" class="dp-run-dot" :class="{ failed: latestRun.status === 'failed' }"></span>
        </button>
      </div>
      <div class="dp-head-mid">
        <span class="dp-status-text">{{ headSummary }}</span>
      </div>
      <div class="dp-head-right">
        <span class="dp-size-hint">底部面板</span>
        <button type="button" class="dp-size-btn" :class="{ active: panelState === 'collapsed' }" title="折叠" @click="setPanelState('collapsed')">折叠</button>
        <button type="button" class="dp-size-btn" :class="{ active: panelState === 'half' }" title="半屏" @click="setPanelState('half')">半屏</button>
        <button type="button" class="dp-size-btn" :class="{ active: panelState === 'full' }" title="接近全屏" @click="setPanelState('full')">近全屏</button>
        <button type="button" class="dp-collapse-btn" :title="panelState === 'collapsed' ? '展开数据面板' : '折叠数据面板'" @click="togglePanel">
          <el-icon><ArrowUp v-if="panelState === 'collapsed'" /><ArrowDown v-else /></el-icon>
        </button>
      </div>
    </div>

    <div v-show="panelState !== 'collapsed'" class="dp-body">
      <!-- DATA TAB -->
      <div v-if="activeTab === 'data'" class="dp-data">
        <div class="dp-toolbar">
          <div class="dp-mode-switch">
            <button type="button" :class="{ active: (!activeCase?.dataset?.mode || activeCase?.dataset?.mode === 'static') }" @click="switchMode('static')">静态数据</button>
            <button type="button" :class="{ active: activeCase?.dataset?.mode === 'dynamic' }" @click="switchMode('dynamic')">运行时动态提取</button>
          </div>
          <template v-if="isStatic">
            <el-button size="small" @click="addRow"><el-icon><Plus /></el-icon> 添加行</el-button>
            <el-button size="small" @click="openImportDialog"><el-icon><Upload /></el-icon> 导入 CSV/JSON/粘贴</el-button>
            <el-button size="small" @click="openDbDialog('static')"><el-icon><Connection /></el-icon> 从测试库提取快照</el-button>
            <span v-if="rowValidation.invalidRowIds.length" class="dp-validate-badge bad"><el-icon><Warning /></el-icon> {{ rowValidation.invalidRowIds.length }} 行校验未通过</span>
            <span v-else-if="rows.length" class="dp-validate-badge ok"><el-icon><CircleCheck /></el-icon> 数据校验通过</span>
          </template>
          <template v-else>
            <el-button size="small" @click="openDbDialog('dynamic')"><el-icon><Setting /></el-icon> 配置提取</el-button>
            <el-button size="small" :loading="dbPreviewLoading" @click="previewDynamicInline"><el-icon><View /></el-icon> 预览当次取数</el-button>
            <span class="dp-validate-badge ok"><el-icon><CircleCheck /></el-icon> 每次批量运行实时取数并固化到 Run 快照</span>
          </template>
          <span class="dp-toolbar-grow"></span>
          <template v-if="isStatic && rows.length && dataFields.length">
            <el-checkbox v-model="batchTrial" size="small">先试跑第 1 行，通过后继续</el-checkbox>
          </template>
        </div>

        <!-- Static dataset -->
        <template v-if="isStatic">
          <div v-if="!rows.length" class="dp-empty">
            <el-icon :size="28"><Tickets /></el-icon>
            <div>还没有数据行</div>
            <div class="dp-empty-sub">
              {{ dataFields.length ? '添加一行，或导入 CSV / JSON / 粘贴多行，或从测试库提取静态快照。' : '当前编排参数没有引用 data.* 字段；可以直接运行，也可以先添加数据行。' }}
            </div>
            <div class="dp-empty-actions">
              <el-button size="small" type="primary" plain @click="addRow"><el-icon><Plus /></el-icon> 添加第 1 行</el-button>
              <el-button size="small" @click="openImportDialog">导入数据</el-button>
              <el-button size="small" @click="openDbDialog('static')">从测试库提取</el-button>
            </div>
          </div>
          <div v-else-if="!dataFields.length" class="dp-nodata">
            <el-icon><InfoFilled /></el-icon>
            <span>当前编排参数没有引用 data.* 字段，数据行不会传入请求；若要使用数据驱动，请在节点参数路径/请求头/请求体/断言中加入 data 字段引用。</span>
          </div>
          <div v-else class="dp-table-wrap">
            <table class="dp-table">
              <thead>
                <tr>
                  <th class="col-pick">单跑</th>
                  <th class="col-enable">启用</th>
                  <th class="col-label">行</th>
                  <th v-for="f in dataFields" :key="f" class="col-field">
                    <div class="field-head">
                      <span class="field-name">{{ f }}</span>
                      <span class="field-mustache v3-mono">{{ mustache('data.' + f) }}</span>
                    </div>
                  </th>
                  <th class="col-ops">操作</th>
                </tr>
              </thead>
              <tbody>
                <tr
                  v-for="row in rows"
                  :key="row.id"
                  :data-row-id="row.id"
                  :class="{ 'row-invalid': rowValidation.missingByRow[row.id]?.length, 'row-disabled': !row.enabled, 'row-selected': store.selectedRowId === row.id }"
                >
                  <td class="col-pick">
                    <el-radio :model-value="store.selectedRowId" :label="row.id" size="small" @change="store.setSelectedRow(row.id)"><span></span></el-radio>
                  </td>
                  <td class="col-enable"><el-switch :model-value="row.enabled" size="small" @change="store.toggleRowEnabled(row.id)" /></td>
                  <td class="col-label">
                    <input class="dp-label-input" :value="row.label || ''" placeholder="数据行标签" @input="onRowLabelInput(row, $event)" />
                    <div v-if="rowValidation.missingByRow[row.id]?.length" class="row-err">缺少：{{ rowValidation.missingByRow[row.id].join('、') }}</div>
                  </td>
                  <td v-for="f in dataFields" :key="f" class="col-field">
                    <div class="cell-wrap" :class="{ bad: rowValidation.missingByRow[row.id]?.includes(f) }">
                      <input
                        class="dp-cell-input"
                        :value="row.values?.[f] ?? ''"
                        :placeholder="cellPlaceholder(f)"
                        @input="onCellInput(row, f, $event)"
                      />
                      <span v-if="hasDynamicFn(row.values?.[f])" class="fx-tag" title="包含动态函数，运行时按行实时生成">fx</span>
                    </div>
                  </td>
                  <td class="col-ops">
                    <button type="button" class="dp-icon-btn" title="复制数据行" @click="store.duplicateRow(row.id)"><el-icon><CopyDocument /></el-icon></button>
                    <button type="button" class="dp-icon-btn danger" title="删除数据行" @click="store.removeRow(row.id)"><el-icon><Delete /></el-icon></button>
                  </td>
                </tr>
              </tbody>
            </table>
            <div class="dp-table-foot">
              <span>共 {{ rows.length }} 行，{{ enabledCount }} 行启用；{{ dataFields.length }} 个数据字段由编排自动汇总。</span>
              <span class="dp-foot-hint">单元格支持固定文本 + 动态函数，例如 <span class="v3-mono">{{ mustache('$random_digits(8)') }}</span>；运行时按行生成并通过字段校验。</span>
            </div>
          </div>
        </template>

        <!-- Dynamic extraction -->
        <template v-else>
          <div class="dp-dynamic">
            <div class="dp-dynamic-info">
              <div class="dp-dynamic-head">
                <span class="dp-dyn-title"><el-icon><Connection /></el-icon> 运行时动态提取（Read-only SQL）</span>
                <span class="dp-dyn-badge">每次批量运行重新取数</span>
              </div>
              <pre class="dp-sql-preview">{{ dynamicSql || '尚未配置只读 SQL' }}</pre>
              <div class="dp-mapping-line">
                <span class="dp-mapping-title">字段映射</span>
                <template v-if="Object.keys(dynamicMapping).length">
                  <span v-for="(col, field) in dynamicMapping" :key="field" class="dp-map-chip"><b>{{ field }}</b> ← {{ col }}</span>
                </template>
                <span v-else class="v3-muted">查询列名与 data 字段同名直接映射（或点击「配置提取」设置映射）</span>
              </div>
              <div class="dp-dynamic-hint">
                <el-icon><InfoFilled /></el-icon>
                <span>预置演示 SQL 会查询尚未注册的测试用户并排除已注册手机号；当次取到的数据会固化到本次 Run 的 dataset 快照，便于事后追溯。只读查询限制单条 SELECT/WITH，默认最多返回 500 行。</span>
              </div>
              <div v-if="dynamicPreview" class="dp-dyn-preview">
                <div class="dp-dyn-preview-head">预览结果（不执行用例）：{{ dynamicPreview.row_count }} 行</div>
                <table class="dp-table mini">
                  <thead><tr><th v-for="c in dynamicPreview.columns" :key="c">{{ c }}</th></tr></thead>
                  <tbody><tr v-for="(r, i) in dynamicPreview.rows.slice(0, 5)" :key="i"><td v-for="c in dynamicPreview.columns" :key="c">{{ r[c] }}</td></tr></tbody>
                </table>
              </div>
            </div>
          </div>
        </template>
      </div>

      <!-- RUN LOG TAB -->
      <div v-else-if="activeTab === 'log'" class="dp-log">
        <template v-if="!latestRun">
          <div class="dp-empty">
            <el-icon :size="28"><Document /></el-icon>
            <div>还没有运行日志</div>
            <div class="dp-empty-sub">运行当前用例后，可在此按数据行查看节点结果、耗时与失败节点；点击节点可在右侧查看完整请求/响应/SQL 证据。</div>
            <div class="dp-empty-actions">
              <el-button size="small" type="primary" plain :disabled="store.running" @click="emitRun('single')"><el-icon><VideoPlay /></el-icon> 运行单数据</el-button>
              <el-button size="small" :disabled="store.running" @click="emitRun('batch')"><el-icon><VideoPlay /></el-icon> 批量运行</el-button>
              <el-button v-if="activeCase?.last_run_id" size="small" text @click="goCaseDetail">查看历史运行 →</el-button>
            </div>
          </div>
        </template>
        <template v-else>
          <div class="log-top">
            <div class="log-status-line">
              <span class="v3-status-pill" :class="latestRun.status === 'passed' ? 'is-auto-passed' : 'is-failed'">{{ latestRun.status === 'passed' ? '运行通过' : '运行失败' }}</span>
              <span class="log-mode">{{ latestRun.mode === 'single' ? '单数据运行' : '批量数据驱动' }}</span>
              <span class="log-meta">通过 {{ latestRun.passed_rows }}/{{ latestRun.total_rows }} 行</span>
              <span class="log-meta">耗时 {{ formatMs(latestRun.duration_ms) }}</span>
              <span class="log-meta">{{ latestRun.actor_name || '—' }} · {{ formatDateTime(latestRun.started_at) }}</span>
              <span class="log-grow"></span>
              <el-button size="small" text @click="goCaseDetail">用例详情 →</el-button>
            </div>
            <div v-if="latestRun.summary?.stop_trial_failed" class="log-banner warn">
              <el-icon><Warning /></el-icon>
              <span>首行试跑失败，已停止执行其余 {{ Math.max((latestRun.summary?.planned_rows || 0) - 1, 0) }} 行；修复后可重跑。</span>
            </div>
            <div v-else-if="latestRun.first_row_trial && latestRun.mode === 'batch'" class="log-banner info">
              <el-icon><InfoFilled /></el-icon>
              <span>本次批量运行启用了「先试跑第 1 行，通过后继续其余行」。</span>
            </div>
            <div v-if="latestRun.summary?.reverse_lit_interfaces?.length" class="log-banner ok">
              <el-icon><CircleCheck /></el-icon>
              <span>反向点亮接口：{{ latestRun.summary.reverse_lit_interfaces.join('、') }}</span>
            </div>
            <div class="log-row-tabs">
              <button
                v-for="(rr, idx) in latestRun.results || []"
                :key="rr.row_id || idx"
                type="button"
                class="log-row-tab"
                :class="{ active: store.activeRunRowIndex === idx, passed: rr.status === 'passed', failed: rr.status === 'failed' }"
                @click="store.setActiveRunRow(idx)"
              >
                <span class="tab-dot"></span>
                <span class="tab-label">第 {{ rr.row_index }} 行 · {{ rr.row_label }}</span>
                <span class="tab-status">{{ rr.status === 'passed' ? '通过' : '失败' }}</span>
              </button>
            </div>
          </div>
          <div v-if="activeRow" class="log-body">
            <div class="log-row-info">
              <div class="log-row-data">
                <span class="v3-section-label">本次数据快照</span>
                <span v-for="(v, k) in activeRow.resolved_data || {}" :key="k" class="log-data-chip"><b>{{ k }}</b>={{ v }}</span>
                <span v-if="!Object.keys(activeRow.resolved_data || {}).length" class="v3-muted">无 data 字段</span>
                <button v-if="activeRow.source_values && hasDynamicFn(activeRow.source_values)" type="button" class="link-btn" @click="showSourceData = !showSourceData">{{ showSourceData ? '隐藏原始模板' : '查看原始模板' }}</button>
              </div>
              <div v-if="showSourceData" class="source-data-line">
                <span v-for="(v, k) in activeRow.source_values || {}" :key="k" class="log-data-chip raw"><b>{{ k }}</b>原值={{ v }}</span>
              </div>
              <div class="log-row-meta">
                <span>节点通过 {{ activeRow.passed_nodes }} · 失败 {{ activeRow.failed_nodes }} · 跳过 {{ activeRow.skipped_nodes }}</span>
                <span>行耗时 {{ formatMs(activeRow.duration_ms) }}</span>
              </div>
            </div>
            <div class="log-nodes">
              <button
                v-for="nr in activeRow.node_results || []"
                :key="nr.node_id"
                type="button"
                class="log-node-card"
                :class="[nr.status, { selected: store.selectedNodeIds.includes(nr.node_id), expected: nr.expected_failure }]"
                @click="selectLogNode(nr.node_id)"
              >
                <div class="ln-head">
                  <span class="ln-dot"></span>
                  <span class="ln-alias">{{ nr.alias }}</span>
                  <span class="ln-op">{{ nr.op_name }}</span>
                  <span class="ln-status">{{ nr.status === 'passed' ? '通过' : nr.status === 'failed' ? '失败' : nr.status === 'skipped' ? '跳过' : nr.status }}</span>
                </div>
                <div class="ln-meta">
                  <span>尝试 {{ nr.attempt_count || 0 }} 次</span>
                  <span>{{ formatMs(nr.duration_ms) }}</span>
                  <span v-if="nr.expected_failure" class="expected-mini">预期失败</span>
                  <span v-if="nr.response?.status_code" class="http-mini">HTTP {{ nr.response.status_code }}</span>
                </div>
                <div v-if="nr.error" class="ln-err">{{ nr.error }}</div>
                <div v-else-if="nr.status === 'skipped'" class="ln-err muted">{{ nr.reason || '跳过' }}</div>
                <div v-else class="ln-evidence">
                  <span>{{ (nr.assertions || []).length }} 断言</span>
                  <span v-if="(nr.sql_evidence || []).length">{{ nr.sql_evidence.length }} SQL</span>
                  <span class="ln-more">查看证据 →</span>
                </div>
              </button>
            </div>
          </div>
        </template>
      </div>

      <!-- EXECUTION LOG TAB -->
      <div v-else class="dp-exec">
        <Journal v-if="latestRun" :key="latestRun.id" :run="latestRun"/>
        <template v-if="!latestRun">
          <div class="dp-empty">
            <el-icon :size="28"><List /></el-icon>
            <div>还没有执行日志</div>
            <div class="dp-empty-sub">执行日志记录运行过程中的阶段、请求、断言与 SQL 等真实过程，与「运行日志」的结果视图互补。先运行当前用例即可采集执行日志。</div>
            <div class="dp-empty-actions">
              <el-button size="small" type="primary" plain :disabled="store.running" @click="emitRun('single')"><el-icon><VideoPlay /></el-icon> 运行单数据</el-button>
              <el-button size="small" :disabled="store.running" @click="emitRun('batch')"><el-icon><VideoPlay /></el-icon> 批量运行</el-button>
              <el-button size="small" text @click="activeTab = 'data'; ensureExpanded()">去数据驱动 →</el-button>
            </div>
            <div class="exec-empty-hint">执行日志提取当前{{ store.logCaptureEnabled ? '已开启' : '已关闭' }}；可在运行前切换「开始提取日志 / 关闭提取日志」。</div>
          </div>
        </template>
        <template v-else>
          <div class="exec-top">
            <div class="exec-status-line">
              <span class="v3-status-pill" :class="latestRun.status === 'passed' ? 'is-auto-passed' : 'is-failed'">{{ latestRun.status === 'passed' ? '运行通过' : '运行失败' }}</span>
              <span class="exec-mode">{{ latestRun.mode === 'single' ? '单数据运行' : '批量数据驱动' }}</span>
              <span class="exec-chip exec-trace" :title="execTraceId ? 'Trace ID ' + execTraceId : '无 Trace ID（旧记录）'">
                <span class="exec-chip-label">Trace ID</span>
                <span class="v3-mono">{{ execTraceId || '—' }}</span>
                <button v-if="execTraceId" type="button" class="link-btn" title="复制 Trace ID" @click="copyTraceId">复制</button>
              </span>
              <span class="exec-meta">操作人 {{ execOperator }}</span>
              <span class="exec-meta">环境 {{ execEnvName }}</span>
              <span class="exec-meta">耗时 {{ formatMs(latestRun.duration_ms) }}</span>
              <span class="exec-meta">{{ formatDateTime(latestRun.started_at) }}</span>
              <span class="log-grow"></span>
              <V3LogCaptureSwitch :model-value="store.logCaptureEnabled" compact :disabled="store.running" @update:model-value="onLogCaptureChange" />
            </div>
            <div class="exec-progress-line">
              <span class="exec-progress-item"><em>行进度</em>通过 {{ execProgress.rowsPassed }}/{{ execProgress.rowsTotal }}<i v-if="execProgress.rowsFailed"> · 失败 {{ execProgress.rowsFailed }}</i></span>
              <span class="exec-progress-item"><em>节点进度</em>通过 {{ execProgress.nodesPassed }} · 失败 {{ execProgress.nodesFailed }} · 跳过 {{ execProgress.nodesSkipped }}</span>
              <span v-if="execProgress.nodesTotal" class="exec-progress-bar" title="节点通过 / 失败 / 跳过">
                <i class="ep-pass" :style="{ flexGrow: execProgress.nodesPassed }"></i>
                <i class="ep-fail" :style="{ flexGrow: execProgress.nodesFailed }"></i>
                <i class="ep-skip" :style="{ flexGrow: execProgress.nodesSkipped }"></i>
              </span>
              <span class="log-grow"></span>
              <span class="exec-mode-hint">{{ latestRun.mode === 'single' ? '单数据' : '批量' }} · Run #{{ latestRun.id ?? '—' }}</span>
            </div>
            <div v-if="execRunCaptureOff" class="log-banner warn">
              <el-icon><Warning /></el-icon>
              <span>本次运行未开启执行日志提取（capture_logs=false），没有采集过程日志与失败分析依据。点击「开始提取日志」后重新运行即可采集。</span>
            </div>
            <div v-else-if="execCaptureOffNow" class="log-banner warn">
              <el-icon><Warning /></el-icon>
              <span>执行日志提取当前已关闭：本次已采集的日志仍可查看，后续运行将不再采集。点击「开始提取日志」可恢复。</span>
            </div>
          </div>
          <div class="exec-scroll">
            <!-- 失败分析卡 -->
            <div v-if="failureAnalysis && failureFailures.length" class="fa-card" :class="'fa-tone-' + failureOverallKey">
              <div class="fa-head">
                <div class="fa-head-main">
                  <span class="fa-title">失败分析</span>
                  <span class="fa-overall" :class="'fa-cat-' + failureOverallKey">{{ failureOverallLabel }}</span>
                  <span v-if="failureFailures[0] && failureConfidenceText(failureFailures[0])" class="fa-conf">置信度 {{ failureConfidenceText(failureFailures[0]) }}</span>
                  <span class="fa-count">共 {{ failureFailures.length }} 个失败节点</span>
                </div>
                <div v-if="failureCountEntries.length" class="fa-count-chips">
                  <span v-for="c in failureCountEntries" :key="c.key" class="fa-count-chip" :class="'fa-cat-' + c.key">{{ c.label }} {{ c.count }}</span>
                </div>
              </div>
              <div class="fa-overall-desc">{{ failureOverallDesc }}</div>
              <div class="fa-hint">分类为确定性规则给出的辅助研判，可人工改判后转缺陷；不会自动创建缺陷。</div>
              <div class="fa-failures">
                <div v-for="(f, fi) in failureFailures" :key="faKey(f, fi)" class="fa-failure">
                  <div class="fa-f-head">
                    <span class="fa-index">{{ fi + 1 }}</span>
                    <span class="fa-alias v3-mono">{{ f.alias || f.node_id || '未知节点' }}</span>
                    <span v-if="f.op_name && f.op_name !== f.alias" class="fa-op">{{ f.op_name }}</span>
                    <span class="fa-cat-pill" :class="'fa-cat-' + categoryKeyOf(f)">{{ categoryLabelOf(f) }}</span>
                    <span v-if="failureConfidenceText(f)" class="fa-conf">置信度 {{ failureConfidenceText(f) }}</span>
                    <span v-if="f.http_status !== undefined && f.http_status !== null && f.http_status !== ''" class="fa-http">HTTP {{ f.http_status }}</span>
                    <span v-if="f.row_index !== undefined && f.row_index !== null" class="fa-row">第 {{ f.row_index }} 行{{ f.row_label ? ' · ' + f.row_label : '' }}</span>
                    <span class="log-grow"></span>
                    <span v-if="f.can_retry" class="fa-retry-hint">建议可重试</span>
                  </div>
                  <div v-if="f.title" class="fa-f-title">{{ f.title }}</div>
                  <div class="fa-f-reason"><span class="fa-field-label">依据</span><span>{{ f.reason || f.error || '未提供失败原因' }}</span></div>
                  <div v-if="f.error && f.reason && f.error !== f.reason" class="fa-f-error"><span class="fa-field-label">原始错误</span><span class="v3-mono">{{ f.error }}</span></div>
                  <div v-if="failureSuggestions(f).length" class="fa-f-sugg">
                    <span class="fa-field-label">建议</span>
                    <ul><li v-for="(s, si) in failureSuggestions(f)" :key="si">{{ s }}</li></ul>
                  </div>
                  <div v-if="failureExcerptsOf(f).length" class="fa-f-logs">
                    <div class="fa-f-logs-head">
                      <span class="fa-field-label">日志摘录（{{ failureExcerptsOf(f).length }}）</span>
                      <button v-if="failureExcerptsOf(f).length > 3" type="button" class="link-btn" @click="toggleFailureLogs(fi)">{{ expandedFailureLogs[fi] ? '收起' : '展开全部' }}</button>
                    </div>
                    <pre class="fa-log-excerpts">{{ visibleFailureExcerpts(f, fi).join('\n') }}</pre>
                  </div>
                  <div class="fa-actions">
                    <template v-if="categoryKeyOf(f) === 'data_error'">
                      <el-button size="small" type="primary" @click="goFixData(f)"><el-icon><EditPen /></el-icon>修正数据</el-button>
                      <el-button size="small" @click="openFailureReport(f)"><el-icon><Promotion /></el-icon>仍转缺陷</el-button>
                      <el-button size="small" text :disabled="store.running" @click="retryFailure(f)">重跑</el-button>
                      <el-button size="small" text @click="focusFailureNode(f)">查看失败节点</el-button>
                    </template>
                    <template v-else-if="categoryKeyOf(f) === 'configuration_error'">
                      <el-button size="small" type="primary" @click="focusFailureParams(f)"><el-icon><Setting /></el-icon>查看节点参数</el-button>
                      <el-button size="small" :disabled="store.running" @click="retryFailure(f)"><el-icon><Refresh /></el-icon>重新运行</el-button>
                      <el-button size="small" @click="openFailureReport(f)"><el-icon><Promotion /></el-icon>仍转缺陷</el-button>
                      <el-button size="small" text @click="focusFailureNode(f)">查看失败节点</el-button>
                    </template>
                    <template v-else-if="categoryKeyOf(f) === 'environment_error'">
                      <el-button size="small" type="primary" :disabled="store.running" @click="retryFailure(f)"><el-icon><Refresh /></el-icon>重新运行</el-button>
                      <el-button size="small" @click="openFailureReport(f)"><el-icon><Promotion /></el-icon>仍转缺陷</el-button>
                      <el-button size="small" text @click="focusFailureNode(f)">查看失败节点</el-button>
                      <el-button size="small" text @click="focusFailureParams(f)">查看节点参数</el-button>
                    </template>
                    <template v-else>
                      <el-button size="small" type="primary" @click="openFailureReport(f)"><el-icon><Promotion /></el-icon>{{ categoryKeyOf(f) === 'unknown' ? '转缺陷' : '转缺陷并通知开发' }}</el-button>
                      <el-button size="small" @click="focusFailureNode(f)"><el-icon><View /></el-icon>查看失败节点</el-button>
                      <el-button size="small" :disabled="store.running" @click="retryFailure(f)"><el-icon><Refresh /></el-icon>重跑</el-button>
                    </template>
                  </div>
                </div>
              </div>
            </div>
            <div v-else-if="failureAnalysis && !failureFailures.length" class="fa-compat">
              <el-icon><InfoFilled /></el-icon>
              <div>
                <div class="fa-compat-title">本次运行未生成可定位的失败节点分析</div>
                <div class="fa-compat-desc">已返回失败分类「{{ failureOverallLabel }}」，但缺少逐节点依据（可能失败发生在执行前，或记录来自旧版本）。可查看执行日志与运行日志，仍可人工转缺陷。</div>
                <div class="fa-compat-actions">
                  <el-button size="small" type="primary" @click="openFailureReport(null)"><el-icon><Promotion /></el-icon>仍转缺陷</el-button>
                  <el-button size="small" :disabled="store.running" @click="enableCaptureAndRetry(null)"><el-icon><Refresh /></el-icon>重新运行</el-button>
                  <el-button size="small" text @click="activeTab = 'log'">查看运行日志 →</el-button>
                </div>
              </div>
            </div>
            <div v-else-if="!failureAnalysis && (latestRun.status === 'failed' || !execLogs.length)" class="fa-compat">
              <el-icon><InfoFilled /></el-icon>
              <div>
                <div class="fa-compat-title">{{ latestRun.status === 'failed' ? '本次运行记录不包含失败分析（旧记录 / 演示种子）' : '本次运行记录不包含失败分析' }}</div>
                <div class="fa-compat-desc">
                  {{ latestRun.status === 'failed'
                    ? '旧版本运行或演示种子没有 failure_analysis 字段，无法自动给出失败分类与建议。可查看「运行日志」结果与右侧证据；重新运行（建议开启执行日志提取）可获得规则归因，也可以人工转缺陷。'
                    : '本次运行未返回 failure_analysis（旧记录、运行通过或本次未采集）。如有疑问可重新运行以生成执行日志与失败归因。' }}
                </div>
                <div class="fa-compat-actions">
                  <el-button v-if="latestRun.status === 'failed'" size="small" type="primary" @click="openFailureReport(null)"><el-icon><Promotion /></el-icon>仍可转缺陷</el-button>
                  <el-button size="small" :disabled="store.running" @click="enableCaptureAndRetry(null)"><el-icon><Refresh /></el-icon>开启提取并重新运行</el-button>
                  <el-button size="small" text @click="activeTab = 'log'">查看运行日志 →</el-button>
                </div>
              </div>
            </div>
            <div v-if="lastCreatedBug" class="exec-created-hint">
              <el-icon><CircleCheck /></el-icon>
              <span>已创建缺陷 <b class="v3-mono">{{ lastCreatedBug.bugCode }}</b>，已路由开发 {{ lastCreatedBug.assigneeDev }}。</span>
              <button type="button" class="link-btn" @click="goDefect(lastCreatedBug.id)">查看缺陷 →</button>
              <button type="button" class="link-btn" @click="lastCreatedBug = null">知道了</button>
            </div>

            <!-- 日志筛选 / 复制 / 下载 -->
            <div class="exec-toolbar">
              <div class="exec-level-filter" role="group" aria-label="日志级别筛选">
                <button
                  v-for="lv in logLevelOptions"
                  :key="lv.value"
                  type="button"
                  class="exec-level-btn"
                  :class="[{ active: logLevelFilter === lv.value }, 'lv-' + lv.value]"
                  @click="setLogLevelFilter(lv.value)"
                >
                  {{ lv.label }}<span class="lv-count">{{ lv.count }}</span>
                </button>
              </div>
              <el-select v-model="logNodeFilter" size="small" class="exec-node-select" placeholder="全部节点">
                <el-option label="全部节点" value="all" />
                <el-option v-for="a in logAliasOptions" :key="a" :label="a" :value="a" />
              </el-select>
              <el-input v-model="logKeyword" size="small" class="exec-search" placeholder="搜索消息 / 阶段 / 节点 / 详情" clearable>
                <template #prefix><el-icon><Search /></el-icon></template>
              </el-input>
              <span class="log-grow"></span>
              <el-button size="small" :disabled="!execLogs.length" @click="copyAllLogs"><el-icon><CopyDocument /></el-icon>复制全部</el-button>
              <el-button size="small" :disabled="!execLogs.length" @click="downloadLogs"><el-icon><Download /></el-icon>下载 .log</el-button>
            </div>

            <!-- 日志列表 -->
            <template v-if="execLogs.length">
              <template v-if="filteredExecLogs.length">
                <div class="exec-list-meta">
                  <span>显示 {{ visibleExecLogs.length }} / 筛选命中 {{ filteredExecLogs.length }} / 共 {{ execLogs.length }} 条</span>
                  <span v-if="logKeyword.trim() || logNodeFilter !== 'all' || logLevelFilter !== 'all'" class="exec-filter-on">
                    已应用筛选
                    <button type="button" class="link-btn" @click="clearLogFilters">清除筛选</button>
                  </span>
                </div>
                <div class="exec-log-list" role="list">
                  <div
                    v-for="entry in visibleExecLogs"
                    :key="entry.__key"
                    class="exec-log-row"
                    :class="['lv-' + logLevelOf(entry), { open: isLogExpanded(entry), 'has-detail': hasLogDetail(entry) }]"
                    role="listitem"
                  >
                    <div class="exec-log-main" :class="{ clickable: hasLogDetail(entry) }" @click="hasLogDetail(entry) && toggleLogDetail(entry)">
                      <span class="exec-log-time v3-mono" :title="entry.ts || ''">{{ logTimeLabel(entry) }}</span>
                      <span class="exec-log-level" :class="'lv-' + logLevelOf(entry)">{{ logLevelLabel(entry) }}</span>
                      <span v-if="entry.alias || entry.node_id" class="exec-log-alias v3-mono" :title="entry.node_id ? '节点 ' + entry.node_id : ''">{{ entry.alias || entry.node_id }}</span>
                      <span v-if="entry.phase" class="exec-log-phase" :title="'阶段 ' + entry.phase">{{ formatLogPhase(entry.phase) }}</span>
                      <span v-if="entry.attempt && Number(entry.attempt) > 1" class="exec-log-attempt">尝试 #{{ entry.attempt }}</span>
                      <span class="exec-log-msg">{{ entry.message || '（无消息）' }}</span>
                      <button v-if="hasLogDetail(entry)" type="button" class="exec-log-toggle" :aria-expanded="isLogExpanded(entry)" :title="isLogExpanded(entry) ? '收起详情' : '展开详情'" @click.stop="toggleLogDetail(entry)">
                        <el-icon><ArrowUp v-if="isLogExpanded(entry)" /><ArrowDown v-else /></el-icon>
                        <span>{{ isLogExpanded(entry) ? '收起' : '详情' }}</span>
                      </button>
                    </div>
                    <div v-if="isLogExpanded(entry) && hasLogDetail(entry)" class="exec-log-detail">
                      <pre>{{ formatLogDetail(entry.detail) }}</pre>
                    </div>
                  </div>
                </div>
                <div v-if="filteredExecLogs.length > visibleExecLogs.length" class="exec-more">
                  <el-button size="small" @click="showMoreLogs">加载更多（剩余 {{ filteredExecLogs.length - visibleExecLogs.length }} 条）</el-button>
                </div>
              </template>
              <div v-else class="exec-empty-filter">
                <el-icon :size="24"><Filter /></el-icon>
                <div>没有符合当前筛选条件的执行日志</div>
                <div class="dp-empty-sub">尝试放宽级别 / 节点筛选，或清空关键字。</div>
                <el-button size="small" @click="clearLogFilters">清除筛选</el-button>
              </div>
            </template>
            <template v-else>
              <div class="exec-empty-logs">
                <el-icon :size="26"><List /></el-icon>
                <template v-if="execRunCaptureOff">
                  <div>本次未开启提取，因此没有执行日志</div>
                  <div class="dp-empty-sub">运行前点击右上角「开始提取日志」，再重新运行，即可采集阶段、请求、断言、SQL 等执行日志。</div>
                  <div class="dp-empty-actions">
                    <el-button size="small" type="primary" plain :disabled="store.running || !execCaptureOffNow" @click="onLogCaptureChange(true)">开始提取日志</el-button>
                    <el-button size="small" :disabled="store.running" @click="retryFailure(null)"><el-icon><Refresh /></el-icon>重新运行</el-button>
                  </div>
                </template>
                <template v-else>
                  <div>还没有执行日志</div>
                  <div class="dp-empty-sub">本次运行没有返回执行日志（旧版本记录、演示种子或采集为空）。可以重新运行以采集执行日志，或查看「运行日志」中的节点结果。</div>
                  <div class="dp-empty-actions">
                    <el-button size="small" type="primary" plain :disabled="store.running" @click="retryFailure(null)"><el-icon><Refresh /></el-icon>重新运行</el-button>
                    <el-button size="small" @click="activeTab = 'log'">查看运行日志</el-button>
                  </div>
                </template>
              </div>
            </template>
          </div>
        </template>
      </div>
    </div>

    <!-- fixed bottom action bar when expanded on data tab -->
    <div v-if="panelState !== 'collapsed' && activeTab === 'data'" class="dp-actions">
      <div class="dp-actions-left">
        <span v-if="activeCase?.status" class="v3-status-pill" :class="statusClass(activeCase.status, Boolean(activeCase.needs_retest))">{{ activeCase?.needs_retest ? '需复测' : statusLabel(activeCase.status) }}</span>
        <span v-if="activeCase?.pass_sublabel" class="dp-sublabel">{{ activeCase.pass_sublabel }}</span>
        <span v-if="store.dirty || store.saving" class="dp-autosave">{{ store.saving ? '保存中…' : '正在自动保存…' }}</span>
      </div>
      <div class="dp-actions-right">
        <el-button size="default" :loading="store.running && store.runningMode === 'single'" :disabled="store.running || !canRunSingle" @click="emitRun('single')">
          <el-icon v-if="!(store.running && store.runningMode === 'single')"><VideoPlay /></el-icon>
          单数据运行
        </el-button>
        <el-tooltip :disabled="!runBatchDisabledReason" :content="runBatchDisabledReason" placement="top">
          <span>
            <el-button type="primary" :loading="store.running && store.runningMode === 'batch'" :disabled="store.running || !canRunBatch" @click="emitRun('batch')">
              <el-icon v-if="!(store.running && store.runningMode === 'batch')"><VideoPlay /></el-icon>
              批量运行
            </el-button>
          </span>
        </el-tooltip>
      </div>
    </div>

    <!-- Import Dialog -->
    <el-dialog v-model="importVisible" title="导入数据（CSV / JSON / 粘贴）" width="680px" append-to-body :close-on-click-modal="false">
      <div class="import-dialog">
        <div class="import-hint">
          支持 CSV（UTF-8/BOM/GBK 常见文本）、JSON 对象数组、直接粘贴多行表格/CSV。列名需覆盖当前数据字段：
          <span v-for="f in dataFields" :key="f" class="field-chip v3-mono">{{ f }}</span>
          <span v-if="!dataFields.length" class="err-text">当前编排未引用 data.* 字段，无法映射导入列；请先配置节点 data 变量。</span>
        </div>
        <div class="import-controls">
          <el-radio-group v-model="importFormat" size="small">
            <el-radio-button label="auto">自动识别</el-radio-button>
            <el-radio-button label="csv">CSV / 粘贴</el-radio-button>
            <el-radio-button label="json">JSON</el-radio-button>
          </el-radio-group>
          <label class="file-pick-btn">
            <el-icon><Upload /></el-icon> 选择文件
            <input type="file" accept=".csv,.json,.txt" @change="onImportFile" />
          </label>
          <span v-if="importFileName" class="file-name">{{ importFileName }}</span>
          <span class="dp-toolbar-grow"></span>
          <el-checkbox v-model="importReplace" size="small">替换现有数据行</el-checkbox>
        </div>
        <el-input v-model="importText" type="textarea" :rows="10" class="v3-mono-input" :placeholder="importPlaceholder" @input="tryParseImport" />
        <div class="import-preview">
          <div v-if="importError" class="import-error"><el-icon><Warning /></el-icon> {{ importError }}</div>
          <template v-else-if="importParsed">
            <div class="import-preview-head">解析预览：{{ importParsed.rows.length }} 行，{{ importParsed.headers.length }} 列</div>
            <table class="dp-table mini">
              <thead><tr><th v-for="h in importParsed.headers" :key="h">{{ h }}</th></tr></thead>
              <tbody><tr v-for="(r, i) in importParsed.rows.slice(0, 4)" :key="i"><td v-for="h in importParsed.headers" :key="h">{{ r[h] }}</td></tr></tbody>
            </table>
          </template>
        </div>
      </div>
      <template #footer>
        <el-button @click="importVisible = false">取消</el-button>
        <el-button type="primary" @click="doImport">解析并导入</el-button>
      </template>
    </el-dialog>

    <!-- DB Extract Dialog -->
    <el-dialog v-model="dbVisible" :title="dbMode === 'dynamic' ? '配置运行时动态提取' : '从测试库提取静态快照'" width="820px" append-to-body :close-on-click-modal="false">
      <div class="db-dialog">
        <div class="db-dialog-top">
          <div class="db-mode-switch">
            <button type="button" :class="{ active: dbMode === 'static' }" @click="dbMode = 'static'">静态快照</button>
            <button type="button" :class="{ active: dbMode === 'dynamic' }" @click="dbMode = 'dynamic'">运行时动态提取</button>
          </div>
          <el-button size="small" text @click="fillSampleSql">填入示例 SQL</el-button>
          <span class="dp-toolbar-grow"></span>
          <span class="db-readonly-tag"><el-icon><Lock /></el-icon> 只读查询 · SELECT/WITH · 默认最多 500 行</span>
        </div>
        <div class="db-hint">
          {{ dbMode === 'dynamic' ? '用例只保存只读 SQL 与字段映射；每次批量运行时重新查询最新数据，并把当次结果固化到 Run 快照，适合会被消耗的测试数据。' : '立即执行只读查询并把结果保存为固定数据表；适合幂等查询类数据，之后可重复使用或重新提取。' }}
        </div>
        <div class="db-sql-label"><span class="v3-section-label">只读 SQL</span><span class="db-sql-hint">使用 v3_demo_seed_users / v3_demo_members 等本地演示表；不要写 DML/DDL</span></div>
        <el-input v-model="dbSql" type="textarea" :rows="5" class="v3-mono-input" :placeholder="sampleSql" />
        <div class="db-preview-row">
          <el-button size="small" :loading="dbPreviewLoading" @click="previewDb"><el-icon><View /></el-icon> 预览查询结果（只读）</el-button>
          <span v-if="dbPreview" class="db-preview-meta">{{ dbPreview.row_count }} 行 · {{ dbPreview.columns.length }} 列 · 单次最多 500 行</span>
          <span v-else class="db-preview-meta">先预览，再把查询列映射到当前数据字段</span>
        </div>
        <div v-if="dbPreviewError" class="import-error"><el-icon><Warning /></el-icon> {{ dbPreviewError }}</div>
        <template v-if="dbPreview">
          <div class="db-mapping-title">
            <span class="v3-section-label">字段映射</span>
            <span class="db-sql-hint">查询列 → 当前数据字段（{{ dataFields.length }} 个）</span>
            <span class="dp-toolbar-grow"></span>
            <el-button size="small" text @click="autoMapDb">按列名自动映射</el-button>
          </div>
          <div v-if="!dataFields.length" class="db-nomap">当前编排没有 data.* 字段需要映射；提取结果不会注入节点参数。</div>
          <div v-else class="db-map-grid">
            <div v-for="f in dataFields" :key="f" class="db-map-item">
              <span class="db-map-field v3-mono">{{ f }}</span>
              <span class="db-map-arrow">←</span>
              <el-select v-model="dbMapping[f]" placeholder="选择查询列" size="small" clearable style="width: 190px">
                <el-option v-for="c in dbPreview.columns" :key="c" :label="c" :value="c" />
              </el-select>
            </div>
          </div>
          <div class="db-preview-table">
            <div class="import-preview-head">预览前 {{ Math.min(dbPreview.rows.length, 8) }} 行（共 {{ dbPreview.row_count }} 行）</div>
            <table class="dp-table mini">
              <thead><tr><th v-for="c in dbPreview.columns" :key="c">{{ c }}</th></tr></thead>
              <tbody><tr v-for="(r, i) in dbPreview.rows.slice(0, 8)" :key="i"><td v-for="c in dbPreview.columns" :key="c">{{ r[c] }}</td></tr></tbody>
            </table>
          </div>
        </template>
      </div>
      <template #footer>
        <el-button @click="dbVisible = false">取消</el-button>
        <el-button type="primary" @click="applyDbConfig">{{ dbMode === 'dynamic' ? '保存为运行时动态提取' : '写入静态数据表' }}</el-button>
      </template>
    </el-dialog>

    <!-- V3 failure report dialog (defect reporting) -->
    <V3FailureReportDialog
      v-model="reportVisible"
      :run="latestRun"
      :failure="reportFailure"
      :case-data="activeCase"
      :default-category="reportDefaultCategory"
      :v3-modules="store.modules"
      :user-info="panelUserInfo"
      :project-id="store.projectId"
      :project-name="panelProjectName"
      @created="onDefectCreated"
    />
  </section>
</template>

<script setup lang="ts">
import { computed, nextTick, ref, watch } from 'vue'
import { ElMessage } from 'element-plus'
import {
  ArrowDown, ArrowUp, CircleCheck, Connection, CopyDocument, Delete, Document, Download, EditPen,
  Filter, InfoFilled, List, Lock, Plus, Promotion, Refresh, Search, Setting, Tickets, Upload,
  VideoPlay, View, Warning,
} from '@element-plus/icons-vue'
import { useRouter } from 'vue-router'
import { useV3WorkspaceStore } from '@/stores/v3Workspace'
import { useAppStore } from '@/stores/app'
import {
  caseStatusText, formatDateTime, formatMs, statusClass, statusLabel,
} from '@/utils/v3'
import { api } from '@/api/client'
import Journal from './Journal.vue'
import V3LogCaptureSwitch from '@/components/v3/V3LogCaptureSwitch.vue'
import V3FailureReportDialog from '@/components/v3/V3FailureReportDialog.vue'
import type { DefectItem } from '@/stores/v2Workspace'
import {
  buildLogExportText, buildLogFileName, buildNodeAliasIndex, collectLogAliases, countLogsByLevel,
  extractExecutionLogs, extractFailureAnalysis, extractRunMeta, extractRunProgress,
  failureCategoryMeta, filterExecutionLogs, formatConfidence, formatLogDetail, formatLogOffset,
  formatLogPhase, logLevelMeta, normalizeFailureCategory, normalizeLogExcerpts, normalizeLogLevel,
  type V3FailureAnalysis, type V3FailureCategory, type V3FailureItem, type V3LogEntry,
} from '@/utils/v3Evidence'

const emit = defineEmits<{
  (e: 'run', payload: { mode: 'single' | 'batch'; firstRowTrial?: boolean; rowId?: string | null }): void
  (e: 'select-node', nodeId: string): void
}>()

const store = useV3WorkspaceStore()
const appStore = useAppStore()
const router = useRouter()

const panelState = ref<'collapsed' | 'half' | 'full'|'custom'>('collapsed')
const panel=ref<HTMLElement>()
const custom=ref(Number(localStorage.getItem('qa.panelHeight'))||0)
const origin=ref<{y:number,h:number}|null>(null)
function startResize(e:PointerEvent){
 if(e.button!==0)return
 const handle=e.currentTarget as HTMLElement
 handle.setPointerCapture(e.pointerId)
 origin.value={y:e.clientY,h:panel.value!.offsetHeight}
}
function size(h:number){
 custom.value=Math.max(110,Math.min(h,(panel.value?.parentElement?.clientHeight||innerHeight)-130))
 panelState.value='custom'
 localStorage.setItem('qa.panelHeight',String(custom.value))
}
function dragResize(e:PointerEvent){if(origin.value&&e.buttons)size(origin.value.h+origin.value.y-e.clientY)}
function resizeBy(n:number){size(panel.value!.offsetHeight+n)}
const activeTab = ref<'data' | 'log' | 'exec'>('data')
const batchTrial = ref(true)
const showSourceData = ref(false)

const activeCase = computed(() => store.activeCase)
const isStatic = computed(() => (store.activeCase?.dataset?.mode || 'static') !== 'dynamic')
const dataFields = computed(() => store.dataFields)
const rows = computed(() => store.activeCase?.dataset?.rows || [])
const enabledCount = computed(() => rows.value.filter((r: any) => r.enabled).length)
const rowValidation = computed(() => store.rowValidation)
const latestRun = computed(() => store.realLatestRun)
const activeRow = computed(() => {
  if (!latestRun.value) return null
  const list = latestRun.value.results || []
  return list[Math.min(Math.max(store.activeRunRowIndex, 0), Math.max(list.length - 1, 0))] || null
})
const dynamicSql = computed(() => store.activeCase?.dataset?.extraction?.sql || '')
const dynamicMapping = computed(() => store.activeCase?.dataset?.extraction?.field_map || {})
const dynamicPreview = ref<any | null>(null)
const dbPreviewLoading = ref(false)

// ---------------- V3.1 执行日志 / 失败分析 / 缺陷上报 ----------------
type LogLevelFilterValue = 'all' | 'info' | 'warn' | 'error'
type UiLogEntry = V3LogEntry & { __key: string; __idx: number }

const execLogs = computed<V3LogEntry[]>(() => extractExecutionLogs(latestRun.value))
const failureAnalysis = computed<V3FailureAnalysis | null>(() => extractFailureAnalysis(latestRun.value))
const failureFailures = computed<V3FailureItem[]>(() => failureAnalysis.value?.failures || [])
const execRunMeta = computed(() => extractRunMeta(latestRun.value))
const execProgress = computed(() => extractRunProgress(latestRun.value))
const execTraceId = computed(() => execRunMeta.value.trace_id || '')
const execOperator = computed(() => execRunMeta.value.actor_name || latestRun.value?.actor_name || '—')
const execEnvName = computed(() => execRunMeta.value.env_name || latestRun.value?.env_name || '—')
const execRunCaptureOff = computed(() => execRunMeta.value.capture_logs === false)
const execCaptureOffNow = computed(() => !store.logCaptureEnabled)
const execLevelCounts = computed(() => countLogsByLevel(execLogs.value))
const execErrorCount = computed(() => execLevelCounts.value.error)
const nodeAliasIndex = computed<Record<string, string>>(() => buildNodeAliasIndex(latestRun.value))
const logAliasOptions = computed<string[]>(() => collectLogAliases(latestRun.value, execLogs.value))
const logLevelOptions = computed<Array<{ value: LogLevelFilterValue; label: string; count: number }>>(() => [
  { value: 'all', label: '全部', count: execLevelCounts.value.all },
  { value: 'info', label: '信息', count: execLevelCounts.value.info },
  { value: 'warn', label: '警告', count: execLevelCounts.value.warn },
  { value: 'error', label: '错误', count: execLevelCounts.value.error },
])
const normalizedExecLogs = computed<UiLogEntry[]>(() =>
  execLogs.value.map((entry, idx) => ({
    ...entry,
    alias: entry.alias || (entry.node_id ? nodeAliasIndex.value[String(entry.node_id)] || '' : ''),
    __key: String(idx) + '-' + String(entry.offset_ms ?? '') + '-' + String(entry.ts ?? ''),
    __idx: idx,
  })),
)
const logLevelFilter = ref<LogLevelFilterValue>('all')
const logNodeFilter = ref('all')
const logKeyword = ref('')
const logRenderLimit = ref(80)
const expandedLogKeys = ref<Record<string, boolean>>({})
const filteredExecLogs = computed<UiLogEntry[]>(() =>
  filterExecutionLogs(normalizedExecLogs.value, {
    level: logLevelFilter.value,
    alias: logNodeFilter.value,
    keyword: logKeyword.value,
  }),
)
const visibleExecLogs = computed<UiLogEntry[]>(() => filteredExecLogs.value.slice(0, logRenderLimit.value))
watch([logLevelFilter, logNodeFilter, logKeyword], () => {
  logRenderLimit.value = 80
  expandedLogKeys.value = {}
})
watch(logAliasOptions, (aliases) => {
  if (logNodeFilter.value !== 'all' && !aliases.includes(logNodeFilter.value)) logNodeFilter.value = 'all'
})

const failureOverallKey = computed<V3FailureCategory>(() =>
  normalizeFailureCategory(failureAnalysis.value?.overall || failureFailures.value[0]?.category || 'unknown'),
)
const failureOverallLabel = computed(() =>
  failureCategoryMeta(failureAnalysis.value?.overall || failureFailures.value[0]?.category, failureFailures.value[0]?.category_label).label,
)
const failureOverallDesc = computed(() =>
  failureCategoryMeta(failureAnalysis.value?.overall || failureFailures.value[0]?.category).description,
)
const failureCountEntries = computed(() => {
  const counts = failureAnalysis.value?.counts || {}
  const out: Array<{ key: string; label: string; count: number }> = []
  for (const [k, v] of Object.entries(counts)) {
    const n = Number(v)
    if (!Number.isFinite(n) || n <= 0) continue
    out.push({ key: normalizeFailureCategory(k), label: failureCategoryMeta(k).shortLabel, count: n })
  }
  return out
})

const expandedFailureLogs = ref<Record<number, boolean>>({})
const reportVisible = ref(false)
const reportFailure = ref<V3FailureItem | null>(null)
const reportDefaultCategory = computed(() => (reportFailure.value ? null : failureAnalysis.value?.overall || 'unknown'))
const lastCreatedBug = ref<DefectItem | null>(null)
const panelUserInfo = computed(() => {
  const u = appStore.user
  if (!u) return null
  return { id: u.id, username: u.username, name: u.username, role: u.role }
})
const panelProjectName = computed(() => {
  const pid = store.projectId ?? appStore.currentProjectId
  const found = (appStore.projects || []).find((p: any) => Number(p.id) === Number(pid))
  return found?.name || ''
})

function resetExecUi() {
  logLevelFilter.value = 'all'
  logNodeFilter.value = 'all'
  logKeyword.value = ''
  logRenderLimit.value = 80
  expandedLogKeys.value = {}
  expandedFailureLogs.value = {}
  reportVisible.value = false
  reportFailure.value = null
  lastCreatedBug.value = null
}

watch(
  () => latestRun.value?.id,
  () => {
    resetExecUi()
  },
)

function onLogCaptureChange(value: boolean) {
  if (store.running) return
  store.setLogCapture(value)
  if (value) ElMessage.success('已开启执行日志提取：后续运行将采集执行日志')
  else ElMessage.warning('已关闭执行日志提取：后续运行不再采集执行日志')
}

async function copyToClipboard(text: string): Promise<boolean> {
  try {
    if (navigator.clipboard && navigator.clipboard.writeText) {
      await navigator.clipboard.writeText(text)
      return true
    }
  } catch {
    // 非安全上下文或权限拒绝时走 textarea 兜底
  }
  try {
    const ta = document.createElement('textarea')
    ta.value = text
    ta.style.position = 'fixed'
    ta.style.left = '-9999px'
    ta.style.top = '0'
    document.body.appendChild(ta)
    ta.focus()
    ta.select()
    const ok = document.execCommand('copy')
    document.body.removeChild(ta)
    return ok
  } catch {
    return false
  }
}
async function copyTraceId() {
  if (!execTraceId.value) return
  const ok = await copyToClipboard(execTraceId.value)
  if (ok) ElMessage.success('已复制 Trace ID')
  else ElMessage.error('复制失败，请手动选择 Trace ID')
}
async function copyAllLogs() {
  if (!execLogs.value.length) return
  const text = buildLogExportText({ run: latestRun.value, logs: execLogs.value, meta: execRunMeta.value, caseData: activeCase.value })
  const ok = await copyToClipboard(text)
  if (ok) ElMessage.success('已复制 ' + execLogs.value.length + ' 条执行日志（含 Trace ID 与运行上下文）')
  else ElMessage.error('复制失败，请使用「下载 .log」保存日志')
}
function downloadLogs() {
  if (!execLogs.value.length) return
  try {
    const text = buildLogExportText({ run: latestRun.value, logs: execLogs.value, meta: execRunMeta.value, caseData: activeCase.value })
    const blob = new Blob([text], { type: 'text/plain;charset=utf-8' })
    const url = URL.createObjectURL(blob)
    const a = document.createElement('a')
    a.href = url
    a.download = buildLogFileName(activeCase.value, latestRun.value)
    document.body.appendChild(a)
    a.click()
    document.body.removeChild(a)
    setTimeout(() => URL.revokeObjectURL(url), 1000)
    ElMessage.success('已下载执行日志（' + execLogs.value.length + ' 条）')
  } catch (e: any) {
    ElMessage.error('下载失败：' + (e?.message || '浏览器不支持'))
  }
}

function logLevelOf(entry: UiLogEntry): string {
  return normalizeLogLevel(entry?.level)
}
function logLevelLabel(entry: UiLogEntry): string {
  return logLevelMeta(entry?.level).label
}
function logTimeLabel(entry: UiLogEntry): string {
  return formatLogOffset(entry, entry.__idx)
}
function hasLogDetail(entry: UiLogEntry): boolean {
  const d = entry?.detail
  if (d === undefined || d === null || d === '') return false
  if (typeof d === 'object') {
    if (Array.isArray(d)) return d.length > 0
    return Object.keys(d).length > 0
  }
  return true
}
function isLogExpanded(entry: UiLogEntry): boolean {
  return Boolean(expandedLogKeys.value[entry.__key])
}
function toggleLogDetail(entry: UiLogEntry) {
  const next = { ...expandedLogKeys.value }
  if (next[entry.__key]) delete next[entry.__key]
  else next[entry.__key] = true
  expandedLogKeys.value = next
}
function setLogLevelFilter(value: string) {
  logLevelFilter.value = value as LogLevelFilterValue
}
function showMoreLogs() {
  logRenderLimit.value += 80
}
function clearLogFilters() {
  logLevelFilter.value = 'all'
  logNodeFilter.value = 'all'
  logKeyword.value = ''
}

function faKey(f: V3FailureItem, idx: number): string {
  return String(idx) + '-' + String(f?.node_id || f?.alias || '')
}
function failureConfidenceText(f: V3FailureItem | null | undefined): string {
  return formatConfidence(f?.confidence)
}
function categoryKeyOf(f: V3FailureItem): V3FailureCategory {
  return normalizeFailureCategory(f?.category)
}
function categoryLabelOf(f: V3FailureItem): string {
  return failureCategoryMeta(f?.category, f?.category_label).label
}
function failureSuggestions(f: V3FailureItem): string[] {
  const list = Array.isArray(f?.suggestions) ? f.suggestions.filter(Boolean).map((s) => String(s)) : []
  if (list.length) return list
  return [failureCategoryMeta(f?.category, f?.category_label).description]
}
function failureExcerptsOf(f: V3FailureItem): string[] {
  return normalizeLogExcerpts(f).map((item) => item.text)
}
function visibleFailureExcerpts(f: V3FailureItem, idx: number): string[] {
  const lines = failureExcerptsOf(f)
  return expandedFailureLogs.value[idx] ? lines : lines.slice(0, 3)
}
function toggleFailureLogs(idx: number) {
  expandedFailureLogs.value = { ...expandedFailureLogs.value, [idx]: !expandedFailureLogs.value[idx] }
}
function openFailureReport(f: V3FailureItem | null) {
  reportFailure.value = f
  reportVisible.value = true
}
function onDefectCreated(bug: DefectItem) {
  lastCreatedBug.value = bug
}
function goDefect(bugId: string) {
  router.push({ path: '/defects', query: { focusBugId: bugId } })
}
function failureRowIndex(f: V3FailureItem | null): number {
  const results: any[] = latestRun.value?.results || []
  if (!results.length) return -1
  if (f) {
    if (f.row_index !== undefined && f.row_index !== null) {
      const byIdx = results.findIndex((r: any) => Number(r.row_index) === Number(f.row_index))
      if (byIdx >= 0) return byIdx
    }
    const byNode = results.findIndex((r: any) =>
      (r.node_results || []).some((n: any) =>
        (f.node_id && n.node_id === f.node_id) || (f.alias && n.alias === f.alias) || (f.op_name && n.alias === f.op_name),
      ),
    )
    if (byNode >= 0) return byNode
  }
  const failedIdx = results.findIndex((r: any) => r.status === 'failed')
  if (failedIdx >= 0) return failedIdx
  return Math.min(Math.max(store.activeRunRowIndex, 0), results.length - 1)
}
function resolveFailureNodeId(f: V3FailureItem | null): string {
  if (f?.node_id) return String(f.node_id)
  const nodes = activeCase.value?.orchestration?.nodes || []
  const alias = f?.alias || ''
  const found = nodes.find((n: any) => (alias && n.alias === alias) || (f?.op_name && n.alias === f.op_name))
  return found?.id || ''
}
function focusFailureNode(f: V3FailureItem | null) {
  const idx = failureRowIndex(f)
  if (idx >= 0) store.setActiveRunRow(idx)
  const nodeId = resolveFailureNodeId(f)
  if (nodeId) {
    emit('select-node', nodeId)
    return
  }
  ElMessage.info('未定位到失败节点，请查看运行日志与右侧运行证据')
}
function focusFailureParams(f: V3FailureItem | null) {
  const idx = failureRowIndex(f)
  if (idx >= 0) store.setActiveRunRow(idx)
  const nodeId = resolveFailureNodeId(f)
  if (!nodeId) {
    ElMessage.info('未定位到失败节点，无法打开节点参数')
    return
  }
  store.selectedNodeIds = [nodeId]
  store.selectedEdgeId = null
  store.setInspectorOpen(true)
  store.requestInspectorTab('params')
}
async function goFixData(f: V3FailureItem) {
  activeTab.value = 'data'
  ensureExpanded()
  const results: any[] = latestRun.value?.results || []
  const idx = failureRowIndex(f)
  const rowResult = idx >= 0 ? results[idx] : null
  const rowId = rowResult?.row_id ? String(rowResult.row_id) : ''
  let target: any = rowId ? rows.value.find((r: any) => r.id === rowId) : null
  if (!target && f.row_index !== undefined && f.row_index !== null) {
    target = rows.value[Math.max(0, Number(f.row_index) - 1)] || null
  }
  if (!target && f.row_label) target = rows.value.find((r: any) => r.label === f.row_label) || null
  if (target && isStatic.value) {
    store.setSelectedRow(target.id)
    await nextTick()
    const targetId = target.id
    const el = Array.from(document.querySelectorAll<HTMLElement>('.v3-data-panel .dp-table tbody tr')).find(
      (tr) => tr.getAttribute('data-row-id') === targetId,
    )
    if (el && typeof el.scrollIntoView === 'function') {
      el.scrollIntoView({ block: 'center', behavior: 'smooth' })
    }
    const rowNo = f.row_index !== undefined && f.row_index !== null ? Number(f.row_index) : rows.value.indexOf(target) + 1
    ElMessage.info('已定位到数据第 ' + rowNo + ' 行，请修正数据后重新运行')
  } else if (!isStatic.value) {
    ElMessage.info('当前为运行时动态提取模式：请修正数据源或提取 SQL 中对应数据后重新运行')
  } else {
    ElMessage.info('已切换到数据 Tab；未找到失败行对应数据（可能已变更或来自动态提取），请检查数据后重新运行')
  }
}
function retryFailure(f: V3FailureItem | null) {
  if (store.running) return
  if (latestRun.value?.mode === 'single') {
    const idx = failureRowIndex(f)
    const rowResult = idx >= 0 ? (latestRun.value?.results || [])[idx] : null
    emit('run', { mode: 'single', rowId: rowResult?.row_id || store.selectedRowId || null })
  } else {
    emit('run', { mode: 'batch', firstRowTrial: batchTrial.value })
  }
}
function enableCaptureAndRetry(f: V3FailureItem | null) {
  if (!store.logCaptureEnabled) store.setLogCapture(true)
  retryFailure(f)
}

const preferExecOnOpen = computed(() =>
  latestRun.value?.status === 'failed' && (execLogs.value.length > 0 || failureFailures.value.length > 0),
)

const rowCountLabel = computed(() => {
  if (!isStatic.value) return '动态取数'
  return rows.value.length ? `${rows.value.length} 行` : '未建数据'
})

const headSummary = computed(() => {
  if (!activeCase.value) return '请选择一个用例'
  const parts: string[] = []
  if (activeCase.value.needs_retest) parts.push('需复测')
  else parts.push(statusLabel(activeCase.value.status))
  if (isStatic.value) {
    parts.push(`静态数据 ${rows.value.length} 行`)
    if (rowValidation.value.invalidRowIds.length) parts.push(`${rowValidation.value.invalidRowIds.length} 行待修正`)
  } else {
    parts.push('运行时动态提取')
  }
  if (latestRun.value) parts.push(`最近运行：${latestRun.value.status === 'passed' ? '通过' : '失败'}（${latestRun.value.passed_rows}/${latestRun.value.total_rows} 行）`)
  if (store.running) parts.push('正在执行…')
  return parts.join(' · ')
})

const runSingleDisabledReason = computed(() => {
  if (!activeCase.value) return '未打开用例'
  if (store.running) return '正在运行中'
  if (!isStatic.value) return dynamicSql.value.trim() ? '' : '请先配置运行时动态提取 SQL'
  if (!dataFields.value.length) return ''
  if (!rows.value.length) return '请先添加或导入数据行'
  const target = store.selectedRow || rows.value.find((r: any) => r.enabled)
  if (!target) return '没有可用的数据行'
  if (rowValidation.value.missingByRow[target.id]?.length) return '选中数据行未通过校验，请补全缺失字段'
  return ''
})
const runBatchDisabledReason = computed(() => {
  if (!activeCase.value) return '未打开用例'
  if (store.running) return '正在运行中'
  if (!isStatic.value) return dynamicSql.value.trim() ? '' : '请先配置运行时动态提取 SQL'
  if (!dataFields.value.length) return ''
  if (!rows.value.length) return '请先添加或导入数据行'
  if (!enabledCount.value) return '至少启用一行数据后才能批量运行'
  if (rowValidation.value.invalidRowIds.length) return '存在校验未通过的数据行：请补全字段或禁用/删除该行'
  return ''
})
const canRunSingle = computed(() => !runSingleDisabledReason.value)
const canRunBatch = computed(() => !runBatchDisabledReason.value)

const importVisible = ref(false)
const importText = ref('')
const importFormat = ref<'auto' | 'csv' | 'json'>('auto')
const importReplace = ref(false)
const importFileName = ref('')
const importError = ref('')
const importParsed = ref<{ headers: string[]; rows: Array<Record<string, string>> } | null>(null)

const dbVisible = ref(false)
const dbMode = ref<'static' | 'dynamic'>('static')
const dbSql = ref('')
const dbPreview = ref<any | null>(null)
const dbPreviewError = ref('')
const dbMapping = ref<Record<string, string>>({})
const sampleSql = "SELECT s.phone AS phone, s.id_no AS idNo, s.name AS name\nFROM v3_demo_seed_users s\nLEFT JOIN v3_demo_members m ON m.phone = s.phone\nWHERE s.status = 'READY' AND m.id IS NULL\nORDER BY s.id\nLIMIT 5"
const importPlaceholder = 'phone,idNo,name\n13800000001,110101199001010001,张三\n13800000002,110101199001010002,李四'
const cellPlaceholder = (field: string) => field === 'phone' ? '13800000001 或动态函数' : field === 'idNo' ? '证件号或动态函数' : '数据值或动态函数'

function mustache(name: string): string {
  return '{{' + name + '}}'
}

watch(
  () => store.activeCaseId,
  () => {
    activeTab.value = 'data'
    showSourceData.value = false
    dynamicPreview.value = null
    batchTrial.value = true
    resetExecUi()
  },
)
watch(
  () => activeCase.value?.dataset?.mode,
  () => {
    dynamicPreview.value = null
  },
)

function ensureExpanded() {
  if (panelState.value === 'collapsed') panelState.value = custom.value?'custom':'half'
}
function setPanelState(s: 'collapsed' | 'half' | 'full') {
  panelState.value = s
}
function togglePanel() {
  panelState.value = panelState.value === 'collapsed' ? (custom.value?'custom':'half') : 'collapsed'
}
function switchMode(mode: 'static' | 'dynamic') {
  if ((activeCase.value?.dataset?.mode || 'static') === mode) return
  if (mode === 'dynamic') {
    store.setDatasetMode('dynamic')
    if (!activeCase.value?.dataset?.extraction?.sql) {
      store.updateDataset({ extraction: { sql: '', field_map: {} } })
    }
    ElMessage.info('已切换为运行时动态提取；请配置只读 SQL 与字段映射')
    openDbDialog('dynamic')
  } else {
    store.setDatasetMode('static')
    ElMessage.info('已切换为静态数据，可填写、导入或从测试库提取固定数据行')
  }
}

function onRowLabelInput(row: any, event: Event) {
  store.updateRow(row.id, { label: (event.target as HTMLInputElement).value })
}
function onCellInput(row: any, field: string, event: Event) {
  store.updateRowField(row.id, field, (event.target as HTMLInputElement).value)
}
function hasDynamicFn(value: any): boolean {
  return typeof value === 'string' && /\{\{\s*\$/.test(value)
}
function addRow() {
  store.addRow()
}
function emitRun(mode: 'single' | 'batch') {
  if (mode === 'single') emit('run', { mode, rowId: store.selectedRowId })
  else emit('run', { mode, firstRowTrial: batchTrial.value })
}
function goCaseDetail() {
  if (activeCase.value) router.push(`/test-cases/${activeCase.value.id}`)
}
function selectLogNode(nodeId: string) {
  emit('select-node', nodeId)
}
function showLog() {
  // 失败且有执行日志/失败分析时优先打开「执行日志」；通过或旧 run 保持原「运行日志」行为
  activeTab.value = preferExecOnOpen.value ? 'exec' : 'log'
  if (panelState.value === 'collapsed') panelState.value = 'half'
}
function showExecLog() {
  activeTab.value = 'exec'
  if (panelState.value === 'collapsed') panelState.value = 'half'
}
function expand() {
  if (panelState.value === 'collapsed') panelState.value = 'half'
}
defineExpose({ showLog, showExecLog, expand })
function openDbDialog(mode: 'static' | 'dynamic') {
  dbMode.value = mode
  const ext = activeCase.value?.dataset?.extraction || {}
  dbSql.value = ext.sql || sampleSql
  dbMapping.value = { ...(ext.field_map || {}) }
  dbPreview.value = null
  dbPreviewError.value = ''
  dbVisible.value = true
}
function fillSampleSql() {
  dbSql.value = sampleSql
  dbPreview.value = null
  dbPreviewError.value = ''
}
function autoMapDb() {
  if (!dbPreview.value) return
  const cols: string[] = dbPreview.value.columns || []
  const map: Record<string, string> = {}
  dataFields.value.forEach((f) => {
    if (map[f]) return
    const exact = cols.find((c) => c === f)
    const norm = cols.find((c) => c.replace(/[_-]/g, '').toLowerCase() === f.replace(/[_-]/g, '').toLowerCase())
    if (exact) map[f] = exact
    else if (norm) map[f] = norm
  })
  dbMapping.value = map
}
async function previewDb() {
  if (!dbSql.value.trim()) {
    dbPreviewError.value = '请填写只读 SQL'
    return
  }
  dbPreviewError.value = ''
  dbPreviewLoading.value = true
  try {
    const res = await api.previewV3Db(store.projectId as number, { sql: dbSql.value.trim(), limit: 200 })
    dbPreview.value = res.data
    autoMapDb()
  } catch (e: any) {
    dbPreviewError.value = e?.response?.data?.detail || e?.message || '预览失败'
    dbPreview.value = null
  } finally {
    dbPreviewLoading.value = false
  }
}
async function previewDynamicInline() {
  if (!dynamicSql.value.trim()) {
    ElMessage.warning('请先配置运行时动态提取 SQL')
    return
  }
  dbPreviewLoading.value = true
  try {
    const res = await api.previewV3Db(store.projectId as number, { sql: dynamicSql.value.trim(), limit: 20 })
    dynamicPreview.value = res.data
    ElMessage.success(`预览成功：${res.data.row_count} 行`)
  } catch (e: any) {
    ElMessage.error(e?.response?.data?.detail || '预览失败')
  } finally {
    dbPreviewLoading.value = false
  }
}
function applyDbConfig() {
  if (!dbSql.value.trim()) {
    ElMessage.warning('请填写只读 SQL')
    return
  }
  if (dbMode.value === 'static') {
    if (!dbPreview.value) {
      ElMessage.warning('请先预览查询结果，再写入静态数据表')
      return
    }
    if (dataFields.value.length) {
      const unmapped = dataFields.value.filter((f) => !dbMapping.value[f])
      if (unmapped.length) {
        ElMessage.warning('以下数据字段尚未映射查询列：' + unmapped.join('、'))
        return
      }
    }
    const mappedRows = (dbPreview.value.rows || []).map((r: any) => {
      const out: Record<string, any> = {}
      dataFields.value.forEach((f) => {
        out[f] = r[dbMapping.value[f]] ?? ''
      })
      return out
    })
    if (!mappedRows.length) {
      ElMessage.warning('查询结果为空，没有可写入的数据行')
      return
    }
    const ds: any = store.activeCase?.dataset
    if (ds) {
      ds.rows = mappedRows.map((values: any, idx: number) => ({
        id: `row-${Date.now().toString(36)}-${idx}`,
        label: `第 ${idx + 1} 组`,
        enabled: true,
        values,
      }))
      ds.mode = 'static'
      ds.source_mode = 'db_static'
      ds.extraction = { sql: dbSql.value.trim(), field_map: { ...dbMapping.value } }
      store.selectedRowId = ds.rows[0]?.id || null
      store.touch()
    }
    dbVisible.value = false
    dynamicPreview.value = null
    ElMessage.success(`已写入 ${mappedRows.length} 行静态快照数据`)
    return
  }
  if (dataFields.value.length) {
    const unmapped = dataFields.value.filter((f) => !dbMapping.value[f])
    if (unmapped.length) {
      ElMessage.warning('请先预览并完成字段映射，未映射字段：' + unmapped.join('、'))
      return
    }
  }
  store.setDynamicExtraction(dbSql.value.trim(), { ...dbMapping.value })
  dbVisible.value = false
  dynamicPreview.value = null
  ElMessage.success('已保存运行时动态提取配置：每次批量运行实时取数并固化到 Run 快照')
}

// ---------------- Import ----------------
function openImportDialog() {
  if (!dataFields.value.length) {
    ElMessage.warning('请先在节点参数中引用 data.* 字段，再导入数据')
    return
  }
  importVisible.value = true
  importText.value = ''
  importError.value = ''
  importParsed.value = null
  importFileName.value = ''
  importFormat.value = 'auto'
  importReplace.value = false
}
function parseCsvText(text: string): { headers: string[]; rows: Array<Record<string, string>> } {
  const rows: string[][] = []
  let cur: string[] = []
  let cell = ''
  let inQuotes = false
  const src = text.replace(/^\ufeff/, '')
  for (let i = 0; i < src.length; i++) {
    const ch = src[i]
    if (inQuotes) {
      if (ch === '"') {
        if (src[i + 1] === '"') {
          cell += '"'
          i += 1
        } else inQuotes = false
      } else cell += ch
    } else if (ch === '"') {
      inQuotes = true
    } else if (ch === ',') {
      cur.push(cell)
      cell = ''
    } else if (ch === '\n') {
      cur.push(cell)
      rows.push(cur)
      cur = []
      cell = ''
    } else if (ch !== '\r') {
      cell += ch
    }
  }
  if (cell.length || cur.length) {
    cur.push(cell)
    rows.push(cur)
  }
  const nonEmpty = rows.filter((r) => r.some((c) => c.trim() !== ''))
  if (!nonEmpty.length) throw new Error('文件内容为空')
  const headers = nonEmpty[0].map((h) => h.trim())
  if (headers.some((h) => !h)) throw new Error('表头存在空列名')
  const outRows = nonEmpty.slice(1).map((r) => {
    const obj: Record<string, string> = {}
    headers.forEach((h, idx) => {
      obj[h] = (r[idx] ?? '').trim()
    })
    return obj
  })
  return { headers, rows: outRows }
}
function parseImportContent(text: string, format: 'auto' | 'csv' | 'json'): { headers: string[]; rows: Array<Record<string, string>> } {
  const raw = text.replace(/^\ufeff/, '').trim()
  if (!raw) throw new Error('请粘贴或上传数据内容')
  let useJson = format === 'json'
  if (format === 'auto') useJson = raw.startsWith('[') || raw.startsWith('{')
  if (useJson) {
    let parsed: any
    try {
      parsed = JSON.parse(raw)
    } catch (e: any) {
      throw new Error('JSON 解析失败：' + (e?.message || '格式错误'))
    }
    if (!Array.isArray(parsed)) throw new Error('JSON 根节点必须是对象数组 [...]')
    if (!parsed.length) throw new Error('JSON 数组为空')
    if (typeof parsed[0] !== 'object' || Array.isArray(parsed[0]) || parsed[0] === null) throw new Error('JSON 数组元素必须是对象')
    const headers = Array.from(new Set(parsed.flatMap((item: any) => Object.keys(item || {}))))
    const outRows = parsed.map((item: any) => {
      const obj: Record<string, string> = {}
      headers.forEach((h) => {
        const v = item?.[h]
        obj[h] = v === null || v === undefined ? '' : typeof v === 'object' ? JSON.stringify(v) : String(v)
      })
      return obj
    })
    return { headers, rows: outRows }
  }
  return parseCsvText(raw)
}
function onImportFile(event: Event) {
  const input = event.target as HTMLInputElement
  const file = input.files?.[0]
  if (!file) return
  importFileName.value = file.name
  const reader = new FileReader()
  reader.onload = () => {
    importText.value = String(reader.result || '')
    if (file.name.toLowerCase().endsWith('.json')) importFormat.value = 'json'
    else if (file.name.toLowerCase().endsWith('.csv')) importFormat.value = 'csv'
    tryParseImport()
  }
  reader.readAsText(file, 'utf-8')
}
function tryParseImport() {
  importError.value = ''
  importParsed.value = null
  if (!importText.value.trim()) return
  try {
    importParsed.value = parseImportContent(importText.value, importFormat.value)
  } catch (e: any) {
    importError.value = e?.message || '解析失败'
  }
}
function doImport() {
  if (!dataFields.value.length) {
    importError.value = '当前编排未引用 data.* 字段，无法映射数据'
    return
  }
  let parsed: { headers: string[]; rows: Array<Record<string, string>> }
  try {
    parsed = parseImportContent(importText.value, importFormat.value)
  } catch (e: any) {
    importError.value = e?.message || '解析失败'
    return
  }
  const missingCols = dataFields.value.filter((f) => !parsed.headers.includes(f))
  if (missingCols.length) {
    importError.value = `缺少必需列：${missingCols.join('、')}；现有列：${parsed.headers.join('、')}`
    return
  }
  if (!parsed.rows.length) {
    importError.value = '没有可导入的数据行'
    return
  }
  const newRows = parsed.rows.map((r) => {
    const values: Record<string, any> = {}
    dataFields.value.forEach((f) => {
      values[f] = r[f] ?? ''
    })
    return values
  })
  const ds: any = store.activeCase?.dataset
  if (!ds) return
  if (importReplace.value || !ds.rows?.length) {
    ds.rows = newRows.map((values, idx) => ({
      id: `row-${Date.now().toString(36)}-${idx}`,
      label: `第 ${idx + 1} 组`,
      enabled: true,
      values,
    }))
  } else {
    const base = ds.rows.length
    ds.rows.push(...newRows.map((values, idx) => ({
      id: `row-${Date.now().toString(36)}-${base + idx}`,
      label: `第 ${base + idx + 1} 组`,
      enabled: true,
      values,
    })))
  }
  ds.mode = 'static'
  ds.source_mode = importFormat.value === 'json' ? 'json' : 'csv'
  if (!store.selectedRowId && ds.rows.length) store.selectedRowId = ds.rows[0].id
  store.touch()
  importVisible.value = false
  ElMessage.success(`已导入 ${newRows.length} 行数据`)
}
</script>

<style scoped>
.v3-data-panel {
  position: relative;
  display: flex;
  flex-direction: column;
  flex-shrink: 0;
  background: var(--qa-surface);
  border-top: 1px solid var(--qa-border);
  transition: height 0.2s ease;
  min-height: 42px;
}
.v3-data-panel.state-collapsed { height: 42px; }
.v3-data-panel:not(.state-collapsed){max-height:calc(100% - 110px)}
.grip{position:absolute;z-index:4;top:-6px;left:0;right:0;height:12px;cursor:ns-resize;touch-action:none;display:grid;place-items:center}
.grip:before{content:"";width:68px;height:4px;border-radius:6px;background:var(--el-border-color-darker)}
.grip:hover:before,.grip:focus:before{background:var(--el-color-primary)}
.v3-data-panel.state-half { height: 318px; }
.v3-data-panel.state-full { height: 62vh; }
.dp-head {
  height: 42px;
  flex-shrink: 0;
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 0 12px;
  border-bottom: 1px solid var(--qa-border);
  background: var(--qa-surface);
}
.state-collapsed .dp-head { border-bottom-color: transparent; }
.dp-tabs { display: flex; align-items: center; gap: 4px; height: 100%; }
.dp-tab {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  height: 30px;
  padding: 0 9px;
  border: 0;
  border-radius: 7px;
  background: transparent;
  color: var(--qa-muted);
  font-size: 12.5px;
  font-weight: 600;
  cursor: pointer;
}
.dp-tab:hover { background: var(--qa-surface-subtle); color: var(--qa-text); }
.dp-tab.active { background: #eef2ff; color: #4338ca; }
html.dark .dp-tab.active { background: rgba(79, 70, 229, 0.25); color: #c7d2fe; }
.dp-count { font-size: 10px; font-weight: 600; padding: 1px 5px; border-radius: 4px; background: rgba(79, 70, 229, 0.1); color: #4338ca; }
.dp-count.muted { background: var(--qa-surface-subtle); color: var(--qa-muted); }
html.dark .dp-count { background: rgba(129, 140, 248, 0.18); color: #c7d2fe; }
.dp-run-dot { width: 7px; height: 7px; border-radius: 50%; background: #16a34a; }
.dp-run-dot.failed { background: #dc2626; }
.dp-head-mid { flex: 1; min-width: 0; overflow: hidden; }
.dp-status-text { display: block; font-size: 11.5px; color: var(--qa-muted); white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.dp-head-right { display: flex; align-items: center; gap: 3px; flex-shrink: 0; }
.dp-size-hint { font-size: 10.5px; color: var(--qa-muted); margin-right: 3px; }
.dp-size-btn { border: 0; background: transparent; color: var(--qa-muted); font-size: 11px; padding: 3px 6px; border-radius: 5px; cursor: pointer; }
.dp-size-btn:hover { background: var(--qa-surface-subtle); color: var(--qa-text); }
.dp-size-btn.active { background: #eef2ff; color: #4338ca; font-weight: 600; }
html.dark .dp-size-btn.active { background: rgba(79, 70, 229, 0.24); color: #c7d2fe; }
.dp-collapse-btn { width: 26px; height: 26px; border: 1px solid var(--qa-border); border-radius: 6px; background: var(--qa-surface-subtle); color: var(--qa-muted); display: inline-flex; align-items: center; justify-content: center; cursor: pointer; margin-left: 3px; }
.dp-collapse-btn:hover { color: var(--qa-text); border-color: #a5b4fc; }
.dp-body { flex: 1; min-height: 0; overflow: hidden; display: flex; flex-direction: column; }
.dp-data { flex: 1; min-height: 0; display: flex; flex-direction: column; overflow: hidden; }
.dp-toolbar { display: flex; align-items: center; gap: 7px; padding: 8px 12px; flex-wrap: wrap; flex-shrink: 0; border-bottom: 1px solid var(--qa-border); }
.dp-toolbar-grow { flex: 1; }
.dp-mode-switch { display: inline-flex; background: var(--qa-surface-subtle); border: 1px solid var(--qa-border); border-radius: 7px; padding: 2px; }
.dp-mode-switch button { border: 0; background: transparent; color: var(--qa-muted); font-size: 11.5px; padding: 3px 9px; border-radius: 5px; cursor: pointer; }
.dp-mode-switch button.active { background: var(--qa-surface); color: var(--qa-text); font-weight: 650; box-shadow: 0 1px 3px rgba(15, 23, 42, 0.1); }
html.dark .dp-mode-switch button.active { background: #1e293b; color: #f1f5f9; }
.dp-validate-badge { display: inline-flex; align-items: center; gap: 4px; font-size: 11px; padding: 2px 7px; border-radius: 5px; }
.dp-validate-badge.ok { color: #15803d; background: #f0fdf4; }
.dp-validate-badge.bad { color: #b91c1c; background: #fef2f2; }
html.dark .dp-validate-badge.ok { color: #86efac; background: rgba(22, 163, 74, 0.16); }
html.dark .dp-validate-badge.bad { color: #fca5a5; background: rgba(185, 28, 28, 0.16); }
.dp-empty { flex: 1; display: flex; flex-direction: column; align-items: center; justify-content: center; gap: 6px; color: var(--qa-muted); padding: 18px; font-size: 13px; text-align: center; }
.dp-empty-sub { font-size: 11.5px; line-height: 1.5; color: var(--qa-muted); max-width: 520px; }
.dp-empty-actions { display: flex; gap: 7px; margin-top: 5px; flex-wrap: wrap; justify-content: center; }
.dp-nodata { display: flex; align-items: flex-start; gap: 7px; margin: 12px; padding: 9px 11px; border-radius: 8px; background: #f8fafc; border: 1px dashed var(--qa-border); font-size: 12px; line-height: 1.55; color: var(--qa-muted); }
html.dark .dp-nodata { background: #0f172a; }
.dp-table-wrap { overflow: auto; flex: 1; min-height: 0; }
.dp-table { width: max-content; min-width: 100%; border-collapse: separate; border-spacing: 0; font-size: 12px; }
.dp-table th { position: sticky; top: 0; z-index: 2; background: var(--qa-surface-subtle); text-align: left; padding: 6px 8px; font-size: 11px; color: var(--qa-muted); font-weight: 600; border-bottom: 1px solid var(--qa-border); white-space: nowrap; }
.dp-table td { padding: 4px 8px; border-bottom: 1px solid var(--qa-border); vertical-align: middle; }
.dp-table tr.row-invalid td { background: #fff7f7; }
html.dark .dp-table tr.row-invalid td { background: rgba(185, 28, 28, 0.08); }
.dp-table tr.row-disabled td { opacity: 0.52; }
.dp-table tr.row-selected td { background: #f5f7ff; }
html.dark .dp-table tr.row-selected td { background: rgba(79, 70, 229, 0.12); }
.col-pick { width: 44px; }
.col-enable { width: 48px; }
.col-label { min-width: 120px; }
.col-field { min-width: 178px; }
.col-ops { width: 64px; white-space: nowrap; }
.field-head { display: flex; flex-direction: column; gap: 1px; }
.field-name { font-weight: 700; color: var(--qa-text); font-size: 11.5px; }
.field-mustache { font-size: 9.5px; color: #94a3b8; font-weight: 400; }
.dp-cell-input, .dp-label-input { width: 100%; height: 27px; border: 1px solid var(--qa-border); border-radius: 6px; background: var(--qa-surface); color: var(--qa-text); font-size: 11.5px; padding: 0 7px; outline: none; transition: border-color 0.14s; }
.dp-label-input { width: 118px; }
.dp-cell-input:focus, .dp-label-input:focus { border-color: #6366f1; box-shadow: 0 0 0 2px rgba(99, 102, 241, 0.12); }
.cell-wrap { position: relative; }
.cell-wrap.bad .dp-cell-input { border-color: #fca5a5; background: #fff7f7; }
html.dark .cell-wrap.bad .dp-cell-input { background: rgba(185, 28, 28, 0.12); }
.fx-tag { position: absolute; right: 4px; top: 5px; font-size: 9px; font-weight: 700; color: #7c3aed; background: #f3e8ff; border-radius: 3px; padding: 0 3px; line-height: 15px; pointer-events: none; }
html.dark .fx-tag { background: rgba(126, 34, 206, 0.3); color: #d8b4fe; }
.row-err { font-size: 10px; color: #dc2626; margin-top: 2px; max-width: 170px; }
.dp-icon-btn { border: 0; background: transparent; color: var(--qa-muted); cursor: pointer; width: 23px; height: 23px; border-radius: 5px; display: inline-flex; align-items: center; justify-content: center; font-size: 12px; }
.dp-icon-btn:hover { background: var(--qa-surface-subtle); color: var(--qa-text); }
.dp-icon-btn.danger:hover { background: #fef2f2; color: #dc2626; }
html.dark .dp-icon-btn.danger:hover { background: rgba(185, 28, 28, 0.2); }
.dp-table-foot { display: flex; flex-wrap: wrap; gap: 4px 14px; padding: 7px 12px; font-size: 11px; color: var(--qa-muted); background: var(--qa-surface); border-top: 1px solid var(--qa-border); }
.dp-foot-hint { color: var(--qa-muted); }
.dp-dynamic { padding: 12px; overflow-y: auto; flex: 1; }
.dp-dynamic-info { border: 1px solid var(--qa-border); border-radius: 10px; padding: 11px; background: var(--qa-surface-subtle); }
.dp-dynamic-head { display: flex; align-items: center; justify-content: space-between; gap: 8px; margin-bottom: 8px; flex-wrap: wrap; }
.dp-dyn-title { display: inline-flex; align-items: center; gap: 6px; font-size: 12.5px; font-weight: 700; color: var(--qa-text); }
.dp-dyn-badge { font-size: 10.5px; color: #0f766e; background: #ccfbf1; border-radius: 4px; padding: 1px 6px; }
html.dark .dp-dyn-badge { color: #5eead4; background: rgba(13, 148, 136, 0.24); }
.dp-sql-preview { margin: 0 0 8px; padding: 8px 9px; border-radius: 7px; background: #0b1120; color: #e2e8f0; font-family: 'JetBrains Mono', Consolas, monospace; font-size: 11px; line-height: 1.6; white-space: pre-wrap; word-break: break-word; max-height: 150px; overflow: auto; }
.dp-mapping-line { display: flex; align-items: center; gap: 6px; flex-wrap: wrap; margin-bottom: 8px; font-size: 11.5px; }
.dp-mapping-title { font-weight: 650; color: var(--qa-text); }
.dp-map-chip { background: var(--qa-surface); border: 1px solid var(--qa-border); border-radius: 5px; padding: 1px 6px; font-family: 'JetBrains Mono', Consolas, monospace; font-size: 10.5px; color: var(--qa-muted); }
.dp-map-chip b { color: var(--qa-text); }
.dp-dynamic-hint { display: flex; align-items: flex-start; gap: 6px; font-size: 11px; line-height: 1.55; color: var(--qa-muted); border-top: 1px dashed var(--qa-border); padding-top: 7px; }
.dp-dynamic-hint .el-icon { margin-top: 2px; flex-shrink: 0; }
.dp-dyn-preview { margin-top: 9px; border-top: 1px dashed var(--qa-border); padding-top: 8px; overflow-x: auto; }
.dp-dyn-preview-head { font-size: 11px; color: var(--qa-muted); margin-bottom: 4px; }
.dp-table.mini { width: auto; border: 1px solid var(--qa-border); border-radius: 7px; overflow: hidden; }
.dp-table.mini th, .dp-table.mini td { padding: 4px 8px; font-size: 11px; white-space: nowrap; }
.dp-actions { height: 48px; flex-shrink: 0; display: flex; align-items: center; justify-content: space-between; gap: 10px; padding: 0 12px; border-top: 1px solid var(--qa-border); background: var(--qa-surface); }
.dp-actions-left { display: flex; align-items: center; gap: 7px; min-width: 0; flex-wrap: wrap; overflow: hidden; }
.dp-sublabel { font-size: 11.5px; color: var(--qa-text); font-weight: 600; }
.dp-autosave { font-size: 10.5px; color: #b45309; }
.dp-actions-right { display: flex; gap: 7px; flex-shrink: 0; }
.dp-log { flex: 1; min-height: 0; display: flex; flex-direction: column; overflow: hidden; }
.log-top { padding: 8px 12px; border-bottom: 1px solid var(--qa-border); display: flex; flex-direction: column; gap: 6px; flex-shrink: 0; }
.log-status-line { display: flex; align-items: center; gap: 8px; flex-wrap: wrap; font-size: 11.5px; }
.log-mode { font-weight: 650; color: var(--qa-text); }
.log-meta { color: var(--qa-muted); }
.log-grow { flex: 1; }
.log-banner { display: flex; align-items: flex-start; gap: 6px; font-size: 11px; line-height: 1.5; padding: 5px 8px; border-radius: 6px; }
.log-banner.warn { background: #fffbeb; color: #92400e; border: 1px solid #fde68a; }
.log-banner.info { background: #eff6ff; color: #1d4ed8; border: 1px solid #bfdbfe; }
.log-banner.ok { background: #f0fdf4; color: #166534; border: 1px solid #bbf7d0; }
html.dark .log-banner.warn { background: rgba(180, 83, 9, 0.16); color: #fcd34d; border-color: rgba(251, 191, 36, 0.3); }
html.dark .log-banner.info { background: rgba(29, 78, 216, 0.18); color: #93c5fd; border-color: rgba(96, 165, 250, 0.3); }
html.dark .log-banner.ok { background: rgba(22, 163, 74, 0.14); color: #86efac; border-color: rgba(74, 222, 128, 0.26); }
.log-row-tabs { display: flex; gap: 5px; overflow-x: auto; padding-bottom: 1px; }
.log-row-tab { display: inline-flex; align-items: center; gap: 5px; border: 1px solid var(--qa-border); background: var(--qa-surface); border-radius: 7px; padding: 4px 8px; font-size: 11px; color: var(--qa-muted); cursor: pointer; white-space: nowrap; }
.log-row-tab .tab-dot { width: 6px; height: 6px; border-radius: 50%; background: #16a34a; }
.log-row-tab.failed .tab-dot { background: #dc2626; }
.log-row-tab.active { border-color: #818cf8; background: #eef2ff; color: #3730a3; }
html.dark .log-row-tab.active { background: rgba(79, 70, 229, 0.24); color: #c7d2fe; border-color: rgba(129, 140, 248, 0.45); }
.log-row-tab .tab-status { font-size: 10px; opacity: 0.75; }
.log-body { flex: 1; overflow-y: auto; padding: 9px 12px 12px; }
.log-row-info { display: flex; flex-direction: column; gap: 5px; margin-bottom: 8px; }
.log-row-data { display: flex; align-items: center; gap: 6px; flex-wrap: wrap; font-size: 11px; }
.log-data-chip { border: 1px solid var(--qa-border); background: var(--qa-surface-subtle); border-radius: 5px; padding: 1px 5px; font-family: 'JetBrains Mono', Consolas, monospace; font-size: 10px; color: var(--qa-muted); }
.log-data-chip b { color: var(--qa-text); }
.log-data-chip.raw { border-style: dashed; }
.source-data-line { display: flex; flex-wrap: wrap; gap: 5px; }
.log-row-meta { display: flex; gap: 12px; font-size: 11px; color: var(--qa-muted); }
.log-nodes { display: grid; grid-template-columns: repeat(auto-fill, minmax(244px, 1fr)); gap: 7px; }
.log-node-card { border: 1px solid var(--qa-border); border-radius: 9px; background: var(--qa-surface); padding: 8px 9px; text-align: left; cursor: pointer; display: flex; flex-direction: column; gap: 4px; transition: border-color 0.14s, box-shadow 0.14s; }
.log-node-card:hover { border-color: #a5b4fc; box-shadow: 0 4px 12px rgba(79, 70, 229, 0.09); }
.log-node-card.selected { border-color: #6366f1; box-shadow: 0 0 0 2px rgba(99, 102, 241, 0.16); }
.log-node-card.passed { border-left: 3px solid #16a34a; }
.log-node-card.failed { border-left: 3px solid #dc2626; }
.log-node-card.skipped { border-left: 3px solid #94a3b8; opacity: 0.8; }
.ln-head { display: flex; align-items: center; gap: 5px; min-width: 0; }
.ln-dot { width: 7px; height: 7px; border-radius: 50%; background: #94a3b8; flex-shrink: 0; }
.log-node-card.passed .ln-dot { background: #16a34a; }
.log-node-card.failed .ln-dot { background: #dc2626; }
.ln-alias { font-family: 'JetBrains Mono', Consolas, monospace; font-size: 11.5px; font-weight: 700; color: var(--qa-text); overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.ln-op { font-size: 10.5px; color: var(--qa-muted); overflow: hidden; text-overflow: ellipsis; white-space: nowrap; flex: 1; }
.ln-status { font-size: 10px; font-weight: 700; color: var(--qa-muted); flex-shrink: 0; }
.log-node-card.passed .ln-status { color: #16a34a; }
.log-node-card.failed .ln-status { color: #dc2626; }
.ln-meta { display: flex; gap: 7px; flex-wrap: wrap; font-size: 10px; color: var(--qa-muted); }
.expected-mini { color: #b45309; font-weight: 600; }
.http-mini { color: var(--qa-muted); font-family: 'JetBrains Mono', Consolas, monospace; }
.ln-err { font-size: 10.5px; color: #b91c1c; line-height: 1.45; display: -webkit-box; -webkit-line-clamp: 2; -webkit-box-orient: vertical; overflow: hidden; word-break: break-word; }
.ln-err.muted { color: var(--qa-muted); }
.ln-evidence { display: flex; gap: 7px; align-items: center; font-size: 10px; color: var(--qa-muted); }
.ln-more { margin-left: auto; color: #4f46e5; }
html.dark .ln-more { color: #a5b4fc; }
.link-btn { border: 0; background: transparent; padding: 0; color: #4f46e5; font-size: 11px; cursor: pointer; }
html.dark .link-btn { color: #a5b4fc; }
.import-dialog, .db-dialog { display: flex; flex-direction: column; gap: 9px; }
.import-hint, .db-hint { font-size: 12px; line-height: 1.6; color: var(--qa-muted); }
.field-chip { display: inline-block; background: var(--qa-surface-subtle); border: 1px solid var(--qa-border); border-radius: 4px; padding: 0 5px; margin: 2px 3px 2px 0; color: var(--qa-text); font-size: 11px; }
.err-text { color: #dc2626; }
.import-controls { display: flex; align-items: center; gap: 9px; flex-wrap: wrap; }
.file-pick-btn { display: inline-flex; align-items: center; gap: 4px; border: 1px solid var(--qa-border); background: var(--qa-surface-subtle); color: var(--qa-text); border-radius: 7px; padding: 5px 9px; font-size: 12px; cursor: pointer; }
.file-pick-btn input { display: none; }
.file-name { font-size: 11px; color: var(--qa-muted); }
.import-preview { min-height: 30px; }
.import-preview-head { font-size: 11px; color: var(--qa-muted); margin-bottom: 4px; }
.import-error { display: flex; align-items: flex-start; gap: 5px; background: #fef2f2; border: 1px solid #fecaca; color: #b91c1c; border-radius: 7px; padding: 7px 9px; font-size: 12px; line-height: 1.5; }
html.dark .import-error { background: rgba(185, 28, 28, 0.14); border-color: rgba(248, 113, 113, 0.32); color: #fca5a5; }
.db-dialog-top { display: flex; align-items: center; gap: 9px; flex-wrap: wrap; }
.db-mode-switch { display: inline-flex; background: var(--qa-surface-subtle); border: 1px solid var(--qa-border); border-radius: 7px; padding: 2px; }
.db-mode-switch button { border: 0; background: transparent; color: var(--qa-muted); font-size: 12px; padding: 4px 10px; border-radius: 5px; cursor: pointer; }
.db-mode-switch button.active { background: var(--qa-surface); color: var(--qa-text); font-weight: 650; box-shadow: 0 1px 3px rgba(15, 23, 42, 0.1); }
html.dark .db-mode-switch button.active { background: #1e293b; color: #f1f5f9; }
.db-readonly-tag { display: inline-flex; align-items: center; gap: 4px; font-size: 11px; color: #0f766e; background: #f0fdfa; border-radius: 5px; padding: 2px 7px; }
html.dark .db-readonly-tag { color: #5eead4; background: rgba(13, 148, 136, 0.18); }
.db-sql-label { display: flex; align-items: center; gap: 8px; margin-top: 2px; flex-wrap: wrap; }
.db-sql-hint { font-size: 11px; color: var(--qa-muted); }
.db-preview-row { display: flex; align-items: center; gap: 9px; flex-wrap: wrap; }
.db-preview-meta { font-size: 11px; color: var(--qa-muted); }
.db-mapping-title { display: flex; align-items: center; gap: 8px; flex-wrap: wrap; margin-top: 3px; }
.db-map-grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(280px, 1fr)); gap: 7px 12px; }
.db-map-item { display: flex; align-items: center; gap: 6px; }
.db-map-field { min-width: 66px; font-size: 11.5px; font-weight: 650; color: var(--qa-text); }
.db-map-arrow { color: var(--qa-muted); font-size: 11px; }
.db-nomap { font-size: 11.5px; color: var(--qa-muted); padding: 5px 0; }
.db-preview-table { max-height: 180px; overflow: auto; }

/* ================= V3.1 执行日志 / 失败分析 ================= */
.dp-tabs { flex-shrink: 0; max-width: 62%; overflow-x: auto; scrollbar-width: none; }
.dp-tabs::-webkit-scrollbar { display: none; }
.dp-tab { white-space: nowrap; flex-shrink: 0; }
.dp-count.danger { background: rgba(220, 38, 38, 0.12); color: #b91c1c; }
html.dark .dp-count.danger { background: rgba(248, 113, 113, 0.18); color: #fca5a5; }
.dp-exec { flex: 1; min-height: 0; display: flex; flex-direction: column; overflow: hidden; }
.exec-top { padding: 8px 12px 6px; border-bottom: 1px solid var(--qa-border); display: flex; flex-direction: column; gap: 6px; flex-shrink: 0; }
.exec-status-line { display: flex; align-items: center; gap: 7px; flex-wrap: wrap; font-size: 11.5px; }
.exec-mode { font-weight: 650; color: var(--qa-text); }
.exec-chip { display: inline-flex; align-items: center; gap: 4px; border: 1px solid var(--qa-border); border-radius: 5px; background: var(--qa-surface-subtle); padding: 1px 5px; max-width: 100%; }
.exec-chip-label { font-size: 9.5px; font-weight: 700; color: var(--qa-muted); letter-spacing: 0.04em; }
.exec-chip .v3-mono { font-size: 10.5px; color: var(--qa-text); line-height: 1.5; }
.exec-trace .v3-mono { max-width: 210px; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; display: inline-block; vertical-align: bottom; }
.exec-meta { color: var(--qa-muted); white-space: nowrap; }
.exec-progress-line { display: flex; align-items: center; gap: 10px; flex-wrap: wrap; font-size: 11px; color: var(--qa-muted); }
.exec-progress-item em { font-style: normal; font-weight: 700; color: var(--qa-text); margin-right: 4px; }
.exec-progress-item i { font-style: normal; color: #b91c1c; font-weight: 600; }
html.dark .exec-progress-item i { color: #fca5a5; }
.exec-progress-bar { display: inline-flex; width: 110px; height: 5px; border-radius: 999px; overflow: hidden; background: var(--qa-surface-subtle); border: 1px solid var(--qa-border); }
.exec-progress-bar i { flex-basis: 0; min-width: 0; height: 100%; display: block; }
.exec-progress-bar .ep-pass { background: #16a34a; }
.exec-progress-bar .ep-fail { background: #dc2626; }
.exec-progress-bar .ep-skip { background: #94a3b8; }
.exec-mode-hint { color: var(--qa-muted); font-size: 10.5px; }
.exec-scroll { flex: 1; min-height: 0; overflow-y: auto; padding: 9px 12px 14px; display: flex; flex-direction: column; gap: 8px; }

/* 失败分析卡 */
.fa-card { border: 1px solid var(--fa-border, var(--qa-border)); background: var(--fa-bg, var(--qa-surface-subtle)); border-radius: 10px; padding: 10px 11px; display: flex; flex-direction: column; gap: 7px; flex-shrink: 0; }
.fa-tone-functional_bug { --fa-border: #fecaca; --fa-bg: #fffafa; }
.fa-tone-data_error { --fa-border: #fde68a; --fa-bg: #fffdf5; }
.fa-tone-configuration_error { --fa-border: #ddd6fe; --fa-bg: #fbfaff; }
.fa-tone-environment_error { --fa-border: #bae6fd; --fa-bg: #f7fcff; }
.fa-tone-expected_failure_mismatch { --fa-border: #fed7aa; --fa-bg: #fffaf6; }
.fa-tone-unknown { --fa-border: var(--qa-border); --fa-bg: var(--qa-surface-subtle); }
html.dark .fa-tone-functional_bug { --fa-border: rgba(248, 113, 113, 0.35); --fa-bg: rgba(220, 38, 38, 0.08); }
html.dark .fa-tone-data_error { --fa-border: rgba(251, 191, 36, 0.32); --fa-bg: rgba(180, 83, 9, 0.09); }
html.dark .fa-tone-configuration_error { --fa-border: rgba(167, 139, 250, 0.32); --fa-bg: rgba(109, 40, 217, 0.09); }
html.dark .fa-tone-environment_error { --fa-border: rgba(56, 189, 248, 0.32); --fa-bg: rgba(3, 105, 161, 0.1); }
html.dark .fa-tone-expected_failure_mismatch { --fa-border: rgba(251, 146, 60, 0.32); --fa-bg: rgba(194, 65, 12, 0.09); }
html.dark .fa-tone-unknown { --fa-border: var(--qa-border); --fa-bg: var(--qa-surface-subtle); }
.fa-head { display: flex; align-items: center; justify-content: space-between; gap: 8px; flex-wrap: wrap; }
.fa-head-main { display: flex; align-items: center; gap: 6px; flex-wrap: wrap; }
.fa-title { font-size: 12.5px; font-weight: 700; color: var(--qa-text); }
.fa-overall, .fa-cat-pill, .fa-count-chip { display: inline-flex; align-items: center; border: 1px solid transparent; border-radius: 999px; padding: 1px 8px; font-size: 11px; font-weight: 700; line-height: 18px; white-space: nowrap; }
.fa-count-chip { font-size: 10px; line-height: 16px; padding: 0 6px; font-weight: 600; }
.fa-cat-functional_bug { color: #b91c1c; background: #fee2e2; border-color: #fecaca; }
.fa-cat-data_error { color: #b45309; background: #fef3c7; border-color: #fde68a; }
.fa-cat-configuration_error { color: #6d28d9; background: #ede9fe; border-color: #ddd6fe; }
.fa-cat-environment_error { color: #0369a1; background: #e0f2fe; border-color: #bae6fd; }
.fa-cat-expected_failure_mismatch { color: #c2410c; background: #ffedd5; border-color: #fed7aa; }
.fa-cat-unknown { color: #475569; background: #e2e8f0; border-color: #cbd5e1; }
html.dark .fa-cat-functional_bug { color: #fca5a5; background: rgba(220, 38, 38, 0.18); border-color: rgba(248, 113, 113, 0.35); }
html.dark .fa-cat-data_error { color: #fcd34d; background: rgba(180, 83, 9, 0.22); border-color: rgba(251, 191, 36, 0.35); }
html.dark .fa-cat-configuration_error { color: #c4b5fd; background: rgba(109, 40, 217, 0.22); border-color: rgba(167, 139, 250, 0.35); }
html.dark .fa-cat-environment_error { color: #7dd3fc; background: rgba(3, 105, 161, 0.22); border-color: rgba(56, 189, 248, 0.35); }
html.dark .fa-cat-expected_failure_mismatch { color: #fdba74; background: rgba(194, 65, 12, 0.22); border-color: rgba(251, 146, 60, 0.35); }
html.dark .fa-cat-unknown { color: #cbd5e1; background: rgba(71, 85, 105, 0.36); border-color: rgba(148, 163, 184, 0.35); }
.fa-conf { font-size: 10.5px; color: var(--qa-muted); white-space: nowrap; }
.fa-count { font-size: 11px; color: var(--qa-muted); }
.fa-count-chips { display: flex; align-items: center; gap: 4px; flex-wrap: wrap; }
.fa-overall-desc { font-size: 11.5px; color: var(--qa-text); line-height: 1.55; }
.fa-hint { font-size: 10.5px; color: var(--qa-muted); line-height: 1.5; }
.fa-failures { display: flex; flex-direction: column; gap: 6px; }
.fa-failure { border: 1px solid var(--qa-border); border-radius: 8px; background: var(--qa-surface); padding: 8px 9px; display: flex; flex-direction: column; gap: 5px; }
.fa-f-head { display: flex; align-items: center; gap: 5px; flex-wrap: wrap; }
.fa-index { width: 17px; height: 17px; border-radius: 50%; background: var(--qa-surface-subtle); border: 1px solid var(--qa-border); font-size: 10px; display: inline-flex; align-items: center; justify-content: center; color: var(--qa-muted); flex-shrink: 0; }
.fa-alias { font-weight: 700; color: var(--qa-text); font-size: 12px; }
.fa-op { font-size: 11px; color: var(--qa-muted); }
.fa-http { font-size: 10.5px; font-family: 'JetBrains Mono', Consolas, monospace; color: var(--qa-muted); }
.fa-row { font-size: 10.5px; color: var(--qa-muted); }
.fa-retry-hint { font-size: 10px; color: #0369a1; }
html.dark .fa-retry-hint { color: #7dd3fc; }
.fa-f-title { font-size: 12px; font-weight: 600; color: var(--qa-text); line-height: 1.5; word-break: break-word; }
.fa-f-reason, .fa-f-error, .fa-f-sugg { display: flex; align-items: flex-start; gap: 6px; font-size: 11.5px; line-height: 1.55; color: var(--qa-text); word-break: break-word; }
.fa-field-label { flex-shrink: 0; font-size: 10px; font-weight: 700; color: var(--qa-muted); padding: 1px 5px; border-radius: 4px; background: var(--qa-surface-subtle); border: 1px solid var(--qa-border); line-height: 15px; margin-top: 1px; white-space: nowrap; }
.fa-f-error > span:last-child { color: #b91c1c; font-size: 11px; word-break: break-all; }
html.dark .fa-f-error > span:last-child { color: #fca5a5; }
.fa-f-sugg ul { margin: 0; padding-left: 16px; display: flex; flex-direction: column; gap: 2px; }
.fa-f-logs { display: flex; flex-direction: column; gap: 3px; }
.fa-f-logs-head { display: flex; align-items: center; gap: 8px; }
.fa-log-excerpts { margin: 0; padding: 6px 8px; background: #0b1120; color: #cbd5e1; border-radius: 6px; font-family: 'JetBrains Mono', Consolas, monospace; font-size: 10.5px; line-height: 1.55; white-space: pre-wrap; word-break: break-word; max-height: 132px; overflow: auto; }
.fa-actions { display: flex; align-items: center; gap: 6px; flex-wrap: wrap; margin-top: 2px; }
:deep(.fa-actions .el-button + .el-button) { margin-left: 0; }

.fa-compat { display: flex; align-items: flex-start; gap: 7px; padding: 8px 10px; border-radius: 8px; background: #f8fafc; border: 1px dashed var(--qa-border); font-size: 11.5px; line-height: 1.55; color: var(--qa-muted); flex-shrink: 0; }
html.dark .fa-compat { background: #0f172a; }
.fa-compat > .el-icon { margin-top: 2px; flex-shrink: 0; }
.fa-compat > div { min-width: 0; }
.fa-compat-title { font-weight: 650; color: var(--qa-text); margin-bottom: 2px; }
.fa-compat-desc { word-break: break-word; }
.fa-compat-actions { display: flex; gap: 6px; flex-wrap: wrap; margin-top: 5px; }
:deep(.fa-compat-actions .el-button + .el-button) { margin-left: 0; }
.exec-created-hint { display: flex; align-items: center; gap: 6px; flex-wrap: wrap; font-size: 11.5px; padding: 6px 9px; border-radius: 7px; background: #f0fdf4; border: 1px solid #bbf7d0; color: #166534; flex-shrink: 0; }
html.dark .exec-created-hint { background: rgba(22, 163, 74, 0.14); border-color: rgba(74, 222, 128, 0.28); color: #86efac; }

/* 日志工具栏 */
.exec-toolbar { display: flex; align-items: center; gap: 6px; flex-wrap: wrap; padding: 6px 8px; border: 1px solid var(--qa-border); border-radius: 8px; background: var(--qa-surface-subtle); position: sticky; top: 0; z-index: 3; }
.exec-level-filter { display: inline-flex; background: var(--qa-surface); border: 1px solid var(--qa-border); border-radius: 6px; padding: 1px; }
.exec-level-btn { border: 0; background: transparent; color: var(--qa-muted); font-size: 11px; font-weight: 600; padding: 3px 7px; border-radius: 4px; cursor: pointer; display: inline-flex; align-items: center; gap: 4px; white-space: nowrap; }
.exec-level-btn:hover { color: var(--qa-text); }
.exec-level-btn.active { background: #eef2ff; color: #4338ca; }
.exec-level-btn.active.lv-warn { background: #fef3c7; color: #92400e; }
.exec-level-btn.active.lv-error { background: #fee2e2; color: #b91c1c; }
html.dark .exec-level-btn.active { background: rgba(79, 70, 229, 0.26); color: #c7d2fe; }
html.dark .exec-level-btn.active.lv-warn { background: rgba(180, 83, 9, 0.28); color: #fcd34d; }
html.dark .exec-level-btn.active.lv-error { background: rgba(185, 28, 28, 0.28); color: #fca5a5; }
.lv-count { font-size: 9.5px; opacity: 0.75; font-weight: 700; }
.exec-node-select { width: 132px; }
.exec-search { width: 218px; flex: 0 1 218px; }
.exec-list-meta { display: flex; justify-content: space-between; gap: 8px; flex-wrap: wrap; font-size: 10.5px; color: var(--qa-muted); padding: 0 2px; }
.exec-filter-on { display: inline-flex; align-items: center; gap: 4px; }
.exec-log-list { border: 1px solid var(--qa-border); border-radius: 8px; background: var(--qa-surface); overflow: hidden; }
.exec-log-row { border-bottom: 1px solid var(--qa-border); }
.exec-log-row:last-child { border-bottom: 0; }
.exec-log-main { display: flex; align-items: flex-start; gap: 6px; padding: 5px 8px; font-size: 11.5px; line-height: 1.55; }
.exec-log-main.clickable { cursor: pointer; }
.exec-log-main.clickable:hover { background: var(--qa-surface-subtle); }
.exec-log-time { flex-shrink: 0; width: 76px; text-align: right; font-size: 10px; color: var(--qa-muted); white-space: nowrap; padding-top: 1px; }
.exec-log-level { flex-shrink: 0; font-size: 9.5px; font-weight: 700; padding: 1px 5px; border-radius: 4px; border: 1px solid transparent; line-height: 15px; margin-top: 1px; white-space: nowrap; }
.exec-log-level.lv-error { color: #b91c1c; background: #fee2e2; border-color: #fecaca; }
.exec-log-level.lv-warn { color: #b45309; background: #fef3c7; border-color: #fde68a; }
.exec-log-level.lv-info { color: #475569; background: #f1f5f9; border-color: #e2e8f0; }
.exec-log-level.lv-debug { color: #64748b; background: var(--qa-surface-subtle); border-color: var(--qa-border); }
html.dark .exec-log-level.lv-error { color: #fca5a5; background: rgba(185, 28, 28, 0.22); border-color: rgba(248, 113, 113, 0.35); }
html.dark .exec-log-level.lv-warn { color: #fcd34d; background: rgba(180, 83, 9, 0.24); border-color: rgba(251, 191, 36, 0.35); }
html.dark .exec-log-level.lv-info { color: #cbd5e1; background: rgba(71, 85, 105, 0.32); border-color: rgba(100, 116, 139, 0.4); }
html.dark .exec-log-level.lv-debug { color: #94a3b8; background: rgba(51, 65, 85, 0.34); border-color: rgba(100, 116, 139, 0.4); }
.exec-log-alias { flex-shrink: 0; font-size: 10.5px; font-weight: 700; color: #4338ca; background: rgba(79, 70, 229, 0.08); border: 1px solid rgba(79, 70, 229, 0.14); border-radius: 4px; padding: 0 5px; margin-top: 1px; max-width: 130px; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
html.dark .exec-log-alias { color: #c7d2fe; background: rgba(79, 70, 229, 0.24); border-color: rgba(129, 140, 248, 0.32); }
.exec-log-phase { flex-shrink: 0; font-size: 10px; color: var(--qa-muted); background: var(--qa-surface-subtle); border: 1px solid var(--qa-border); border-radius: 4px; padding: 0 5px; margin-top: 1px; white-space: nowrap; }
.exec-log-attempt { flex-shrink: 0; font-size: 10px; font-weight: 600; color: #b45309; margin-top: 1px; white-space: nowrap; }
.exec-log-msg { flex: 1; min-width: 0; color: var(--qa-text); word-break: break-word; white-space: pre-wrap; }
.exec-log-row.lv-error .exec-log-msg { color: #b91c1c; }
.exec-log-row.lv-warn .exec-log-msg { color: #92400e; }
html.dark .exec-log-row.lv-error .exec-log-msg { color: #fca5a5; }
html.dark .exec-log-row.lv-warn .exec-log-msg { color: #fcd34d; }
.exec-log-toggle { flex-shrink: 0; border: 0; background: transparent; color: #4f46e5; font-size: 10px; display: inline-flex; align-items: center; gap: 2px; cursor: pointer; padding: 1px 4px; border-radius: 4px; white-space: nowrap; margin-top: 1px; }
.exec-log-toggle:hover { background: rgba(79, 70, 229, 0.08); }
html.dark .exec-log-toggle { color: #a5b4fc; }
html.dark .exec-log-toggle:hover { background: rgba(79, 70, 229, 0.22); }
.exec-log-detail { padding: 0 8px 8px 88px; }
.exec-log-detail pre { margin: 0; padding: 7px 9px; border-radius: 7px; background: #0b1120; color: #cbd5e1; font-family: 'JetBrains Mono', Consolas, monospace; font-size: 10.5px; line-height: 1.55; white-space: pre-wrap; word-break: break-word; max-height: 220px; overflow: auto; }
.exec-more { display: flex; justify-content: center; padding: 3px 0; }
.exec-empty-filter, .exec-empty-logs { display: flex; flex-direction: column; align-items: center; justify-content: center; gap: 6px; padding: 22px 14px; color: var(--qa-muted); font-size: 12.5px; text-align: center; border: 1px dashed var(--qa-border); border-radius: 8px; }
.exec-empty-logs .dp-empty-actions { margin-top: 3px; }
.exec-empty-hint { font-size: 10.5px; color: var(--qa-muted); }

@media (max-width: 820px) {
  .exec-search { flex: 1 1 150px; width: auto; }
  .exec-log-main { flex-wrap: wrap; }
  .exec-log-time { width: 60px; }
  .exec-log-msg { flex-basis: 100%; order: 9; padding-left: 2px; }
  .exec-log-toggle { margin-left: auto; }
  .exec-log-detail { padding-left: 10px; }
}

/* ================= V3.1 执行日志 / 失败分析（结束） ================= */
</style>
