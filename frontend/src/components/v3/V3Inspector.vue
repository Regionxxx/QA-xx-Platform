<template>
  <aside v-if="node" class="v3-inspector" :style="{'--ins-width':panelWidth+'px'}">
    <div class="resize-bar" title="拖动调整面板宽度" @pointerdown.prevent="beginResize" @pointermove="resize" @lostpointercapture="endResize"></div>
    <div class="insp-head">
      <div class="insp-title-row">
        <span class="insp-kicker">节点配置</span>
        <span class="v3-method" :class="'m-' + (cfg.method || 'GET').toLowerCase()">{{ cfg.method }}</span>
        <span class="insp-op">{{ iface?.op_name || '未绑定接口' }}</span>
        <span class="insp-alias">nodes.{{ node.alias }}</span>
        <span class="insp-head-grow"></span>
        <button type="button" class="insp-icon-btn" :class="{ active: store.inspectorPinned }" :title="store.inspectorPinned ? '取消固定（点击画布空白收起）' : '固定面板'" @click="store.togglePinInspector()">
          <el-icon><Lock /></el-icon>
        </button>
        <button type="button" class="insp-icon-btn" title="收起" @click="emit('close')">
          <el-icon><Close /></el-icon>
        </button>
      </div>
      <div class="insp-summary">
        <span>{{ iface?.summary || '未填写中文摘要' }}</span>
        <span class="insp-debug v3-status-pill" :class="debugPillClass"> {{ debugStatusLabel }} </span>
      </div>
      <div class="request-switch">
        <span>请求方式</span>
        <el-button size="small" :type="node.mock_id?'default':'primary'" :disabled="!!node.mock_id&&(!app.canWriteAsset||store.running)" @click="useReal">真实请求</el-button>
        <el-button size="small" :type="node.mock_id?'warning':'default'" @click="activeTab='mock'">Mock 响应</el-button>
        <small>{{node.mock_id?'当前 · 模拟':'当前 · 真实'}}</small>
      </div>
    </div>

    <el-tabs v-model="activeTab" class="insp-tabs">
      <el-tab-pane label="Mock" name="mock">
        <div class="insp-scroll" v-if="activeTab==='mock'">
          <MockScenes :key="node.id" :interface-id="node.interface_id" :node="node"/>
        </div>
      </el-tab-pane>
      <!-- 参数 -->
      <el-tab-pane label="参数" name="params">
        <div class="insp-scroll">
          <div class="var-bar">
            <div class="var-bar-title">
              <span class="v3-section-label">变量选择器</span>
              <span class="var-hint">点击插入到最近聚焦的输入框；未聚焦时复制</span>
            </div>
            <div class="var-chips">
              <button v-for="v in variableChips" :key="v.token" type="button" class="var-chip" :title="v.token" @click="insertVariable(v.token)">{{ v.label }}</button>
              <span v-if="!variableChips.length" class="var-empty">当前没有可用变量（可在数据行填写字段或使用动态函数）</span>
            </div>
          </div>

          <div class="field-block">
            <div class="field-label-row">
              <span class="field-label">节点别名</span>
              <span class="field-note">节点内唯一；下游用 nodes.别名.输出 引用</span>
            </div>
            <el-input v-model="aliasDraft" size="default" @focus="rememberFocus" @blur="applyAlias" @keyup.enter="applyAlias" />
          </div>

          <div class="field-block">
            <div class="field-label-row">
              <span class="field-label">请求路径</span>
              <span v-if="isOverridden('path')" class="override-chip">本节点覆盖</span>
              <span class="field-grow"></span>
              <button v-if="isOverridden('path')" type="button" class="link-btn" @click="resetOverride('path')">恢复继承</button>
            </div>
            <el-input v-model="pathValue" placeholder="/api/v1/..." @focus="rememberFocus" />
            <div class="field-note">继承自接口：<span class="v3-mono">{{ iface?.path }}</span></div>
          </div>

          <div class="field-block">
            <div class="field-label-row">
              <span class="field-label">Query 参数</span>
              <span v-if="isOverridden('query')" class="override-chip">本节点覆盖</span>
              <span class="field-grow"></span>
              <button type="button" class="link-btn" @click="addQueryRow">＋ 添加</button>
              <button v-if="isOverridden('query')" type="button" class="link-btn" @click="resetOverride('query')">恢复继承</button>
              <small v-if="node?.overrides?.remove_query?.length">已移除 {{ node.overrides.remove_query.join('、') }}</small>
            </div>
            <div v-for="(row, idx) in queryDraft" :key="'q' + idx" class="kv-line">
              <el-input v-model="row.key" placeholder="参数名" size="small" data-kv="query" @focus="rememberFocus" @change="applyQuery" />
              <el-input v-model="row.value" :placeholder="valuePlaceholder" size="small" data-kv="query" @focus="rememberFocus" @change="applyQuery" />
              <button type="button" class="row-del" title="删除" @click="removeQueryRow(idx)"><el-icon><Delete /></el-icon></button>
            </div>
            <div v-if="!queryDraft.length" class="field-note">未配置 Query 参数</div>
          </div>

          <div class="field-block">
            <div class="field-label-row">
              <span class="field-label">Headers</span>
              <span v-if="isOverridden('headers')" class="override-chip">本节点覆盖</span>
              <span class="field-grow"></span>
              <button type="button" class="link-btn" @click="addHeaderRow">＋ 添加</button>
              <button v-if="isOverridden('headers')" type="button" class="link-btn" @click="resetOverride('headers')">恢复继承</button>
              <small v-if="node?.overrides?.remove_headers?.length">已移除 {{ node.overrides.remove_headers.join('、') }}</small>
            </div>
            <div v-for="(row, idx) in headersDraft" :key="'h' + idx" class="kv-line">
              <el-input v-model="row.key" placeholder="Header 名" size="small" data-kv="headers" @focus="rememberFocus" @change="applyHeaders" />
              <el-input v-model="row.value" :placeholder="valuePlaceholder" size="small" data-kv="headers" @focus="rememberFocus" @change="applyHeaders" />
              <button type="button" class="row-del" title="删除" @click="removeHeaderRow(idx)"><el-icon><Delete /></el-icon></button>
            </div>
            <div v-if="!headersDraft.length" class="field-note">未配置 Headers</div>
            <div class="field-note">鉴权建议使用上游输出，例如 <span class="v3-mono">Bearer nodes.createUser.token</span>；多用户批量数据不要共用 env.token。</div>
          </div>

          <div class="field-block">
            <div class="field-label-row">
              <span class="field-label">请求体</span>
              <span v-if="isOverridden('body')" class="override-chip">本节点覆盖</span>
              <span class="body-type-tag">{{ cfg.body_type === 'json' ? 'JSON' : cfg.body_type === 'form' ? 'FORM' : cfg.body_type === 'raw' ? 'RAW' : cfg.body_type === 'multipart' ? '文件表单' : '无请求体' }}</span>
              <span class="field-grow"></span>
              <button v-if="isOverridden('body')" type="button" class="link-btn" @click="resetOverride('body')">恢复继承</button>
            </div>
            <pre v-if="cfg.body_type==='multipart'" class="code-block">{{ prettyJson(cfg.body) }}</pre>
            <V3BodyEditor
              v-else-if="cfg.body_type !== 'none'"
              :key="node.id"
              v-model="bodyDraft"
              :body-type="cfg.body_type"
              :rows="8"
              size="small"
              :placeholder="bodyPlaceholder"
              @focus="rememberFocus"
              @blur="applyBody"
            />
            <div v-else class="field-note">接口不发送请求体</div>
            <div v-if="cfg.body_type === 'json' || cfg.body_type === 'form'" class="field-note">请求体按 JSON 解析；支持变量与动态函数（如 {{ dynamicFnExample }}）。失焦时自动应用，合法后才写入草稿；可切换「表单键值 / JSON 源码」。</div>
          </div>

          <div class="reset-row">
            <el-button size="small" plain :disabled="!hasParamOverride" @click="resetAllOverrides"><el-icon><RefreshLeft /></el-icon> 恢复参数默认</el-button>
            <span class="field-note">节点参数覆盖不会修改接口库本身。</span>
          </div>
        </div>
      </el-tab-pane>

      <!-- 校验与执行 -->
      <el-tab-pane label="校验与执行" name="logic">
        <div class="insp-scroll">
          <div class="field-block">
            <div class="field-label-row"><span class="field-label">节点执行设置</span><span class="field-note">前置延时与查询重试</span></div>
            <div class="exec-grid">
              <div class="exec-item">
                <span>前置延时 (ms)</span>
                <el-input-number :model-value="Number(node.delay_ms || 0)" :min="0" :max="60000" :step="100" size="small" controls-position="right" style="width: 130px" @update:model-value="(v: any) => updateNodeField({ delay_ms: Number(v) || 0 })" />
              </div>
              <div class="exec-item">
                <span>最大重试次数</span>
                <el-input-number :disabled="!canRetry" :model-value="Number(node.retry_count || 0)" :min="0" :max="10" size="small" controls-position="right" style="width: 130px" @update:model-value="(v: any) => updateNodeField({ retry_count: Number(v) || 0 })" />
              </div>
              <div class="exec-item">
                <span>重试间隔 (ms)</span>
                <el-input-number :disabled="!canRetry" :model-value="Number(node.retry_interval_ms || 1000)" :min="100" :max="60000" :step="100" size="small" controls-position="right" style="width: 130px" @update:model-value="(v: any) => updateNodeField({ retry_interval_ms: Number(v) || 1000 })" />
              </div>
              <div class="exec-item">
                <span>预期失败节点</span>
                <el-switch :model-value="Boolean(node.expected_failure)" size="small" @update:model-value="(v: any) => updateNodeField({ expected_failure: Boolean(v) })" />
              </div>
            </div>
            <div class="warn-banner">
              <el-icon><Warning /></el-icon>
              <span v-if="iface?.transfer?.poll_path">使用接口状态轮询 · {{ iface.transfer.poll_path }} · 最多 {{ iface.transfer.attempts }} 次 · 总时限 {{ iface.transfer.deadline_ms }} ms</span>
              <span v-else-if="canRetry">每次重试都会重新发送查询，断言通过即停止。预期拒绝请显式断言状态码。</span>
              <span v-else>此方法仅发送一次。如需等待处理完成，请连接独立 GET 节点并配置状态轮询。</span>
            </div>
          </div>

          <div class="field-block">
            <div class="field-label-row">
              <span class="field-label">断言与 SQL 校验</span>
              <span v-if="hasAssertionOverride" class="override-chip">本节点覆盖</span>
              <span class="field-grow"></span>
              <button v-if="!editingAssertions" type="button" class="link-btn" @click="startEditAssertions">编辑节点断言</button>
              <button v-if="hasAssertionOverride" type="button" class="link-btn" @click="restoreInterfaceAssertions">恢复接口断言</button>
            </div>
            <div v-if="editingAssertions" class="assertion-editor">
              <el-input v-model="assertionsDraft" type="textarea" :rows="8" class="v3-mono-input" placeholder='[{"type":"status_code","operator":"eq","expected":200}]' />
              <div class="editor-actions">
                <el-button size="small" @click="editingAssertions = false">取消</el-button>
                <el-button size="small" type="primary" @click="applyAssertionsOverride">应用节点断言覆盖</el-button>
              </div>
              <div class="field-note">JSON 数组；支持 status_code / jsonpath / sql / body_contains / response_time。SQL 可引用本节点输出（先提取后校验）。</div>
            </div>
            <template v-else>
              <div v-for="(a, idx) in cfg.assertions" :key="'a' + idx" class="assertion-card">
                <div class="assertion-top">
                  <span class="assertion-type">{{ assertionTypeLabel(a.type) }}</span>
                  <span class="assertion-op">{{ a.operator || 'eq' }}</span>
                  <span class="assertion-expr v3-mono">{{ a.sql || a.expr || (a.type === 'status_code' ? 'HTTP 状态码' : a.type === 'response_time' ? '响应耗时(ms)' : '') }}</span>
                </div>
                <div class="assertion-expect">
                  期望：<span class="v3-mono">{{ displayExpected(a) }}</span>
                  <span v-if="a.label" class="assertion-label">{{ a.label }}</span>
                </div>
              </div>
              <div v-if="!cfg.assertions.length" class="field-note">未配置断言：运行时按 HTTP 2xx 判定成功；建议至少配置状态码断言。</div>
            </template>
          </div>

          <div class="field-block">
            <div class="field-label-row"><span class="field-label">输出变量提取器</span><span class="field-note">从接口定义继承</span></div>
            <div v-for="(ex, idx) in cfg.extractors" :key="'ex' + idx" class="extractor-line">
              <span class="ext-name">{{ ex.name }}</span>
              <span class="v3-mono">{{ ex.source || 'json' }} · {{ ex.expr }}</span>
            </div>
            <div v-if="!cfg.extractors.length" class="field-note">未配置提取器。</div>
          </div>

          <div class="debug-card">
            <div class="debug-card-text">
              <div class="debug-title">调试当前节点</div>
              <div class="field-note">使用当前数据面板选中行 + 本节点覆盖参数；不会运行整条流程。若本节点依赖上游节点输出，请使用整条流程运行。</div>
            </div>
            <el-button type="primary" :loading="store.debuggingNodeId === node.id" @click="doDebug">
              <el-icon v-if="store.debuggingNodeId !== node.id"><Aim /></el-icon>
              {{ store.debuggingNodeId === node.id ? '调试中…' : '调试接口' }}
            </el-button>
          </div>
        </div>
      </el-tab-pane>

      <!-- 接口文档 -->
      <el-tab-pane label="接口文档" name="doc">
        <div class="insp-scroll">
          <div class="doc-card">
            <div class="doc-card-head">
              <div>
                <span class="v3-method" :class="'m-' + (cfg.method || 'GET').toLowerCase()">{{ cfg.method }}</span>
                <span class="doc-path v3-mono">{{ cfg.path }}</span>
              </div>
              <el-button size="small" plain @click="iface && emit('edit-interface', iface.id)"><el-icon><Document /></el-icon> 编辑接口</el-button>
            </div>
            <h4>{{ iface?.op_name }} · {{ iface?.summary }}</h4>
            <pre class="doc-body">{{ iface?.doc || '暂无接口文档' }}</pre>
            <div class="doc-meta">
              <span>模块：{{ moduleLabel(store.modules, iface?.module_id) }}</span>
              <span>调试状态：{{ debugStatusLabel }}</span>
              <span v-if="iface?.last_debug?.at">最近调试：{{ formatDateTime(iface.last_debug.at) }}</span>
            </div>
            <div v-if="iface?.last_debug?.message" class="last-debug-note">最近调试信息：{{ iface.last_debug.message }}</div>
          </div>
          <div class="field-block">
            <div class="field-label-row"><span class="field-label">接口行为字段变更规则</span></div>
            <div class="field-note">修改请求方法/路径、请求头/参数/请求体、提取器、断言或 SQL 校验后，接口会变为「需重新调试」，引用它的已通过用例会标记「需复测」；仅修改摘要、文档、维护人等字段不影响调试状态。</div>
          </div>
        </div>
      </el-tab-pane>

      <!-- 本次结果 -->
      <el-tab-pane label="本次结果" name="result">
        <div class="insp-scroll">
          <el-radio-group v-model="source" size="small" @change="loadHistory">
            <el-radio-button value="debug">单次调试</el-radio-button>
            <el-radio-button value="run">整链运行</el-radio-button>
            <el-radio-button value="history">历史记录</el-radio-button>
          </el-radio-group>
          <template v-if="source==='history'">
            <el-select v-model="historyId" placeholder="选择历史运行" @change="openHistory">
              <el-option v-for="r in history" :key="r.id" :value="r.id" :label="'#'+r.id+' · '+r.started_at+' · '+r.status"/>
            </el-select>
            <el-select v-if="past" v-model="pastRow"><el-option v-for="(_,n) in past.results" :key="Number(n)" :label="'数据行 '+(Number(n)+1)" :value="Number(n)"/></el-select>
          </template>
          <div v-if="source==='debug' && store.debuggingNodeId===node?.id" class="field-note">正在调试…</div>
          <div v-else-if="!nodeResult" class="v3-empty">
            <el-icon :size="26"><Aim /></el-icon>
            <div>该节点还没有调试或运行结果</div>
            <div class="field-note">点击「调试接口」或运行当前用例后，可在此查看请求/响应/断言/SQL 证据。</div>
          </div>
          <template v-else>
            <div class="result-head">
              <span class="v3-status-pill" :class="nodeResult.status === 'passed' ? 'is-auto-passed' : nodeResult.status === 'failed' ? 'is-failed' : 'is-not-started'">
                {{ nodeResult.status === 'passed' ? '通过' : nodeResult.status === 'failed' ? '失败' : nodeResult.status === 'skipped' ? '跳过' : nodeResult.status }}
              </span>
              <span v-if="nodeResult.expected_failure" class="node-expected">预期失败</span>
              <span class="result-meta">耗时 {{ formatMs(nodeResult.duration_ms) }}</span>
              <span v-if="nodeResult.attempt_count" class="result-meta">尝试 {{ nodeResult.attempt_count }} 次</span>
              <span v-if="source==='debug'" class="result-meta">单接口调试 · {{ nodeResult.meta?.env }} · {{ nodeResult.meta?.at }} · {{ nodeResult.meta?.row || '默认行' }}</span>
              <span v-else class="result-meta">#{{ selectedRun?.id }} · {{ selectedRun?.env_name }} · {{ selectedRun?.started_at }}</span>
              <span v-if="nodeResult.response?.status_code" class="result-meta">HTTP {{ nodeResult.response.status_code }}</span>
              <span v-if="source!=='debug'" class="result-meta">运行行 {{ resultRowIndex + 1 }}</span>
            </div>
            <div v-if="nodeResult.reason" class="result-error">{{ nodeResult.reason }}</div>
            <div v-if="nodeResult.error" class="result-error">{{ nodeResult.error }}</div>
            <div v-if="nodeResult.attempts && nodeResult.attempts.length > 1" class="attempts-line">
              <span v-for="at in nodeResult.attempts" :key="at.attempt" class="attempt-pill" :class="at.status">{{ at.attempt }}</span>
              <span class="field-note">尝试序号（绿=通过，红=失败）</span>
            </div>

            <el-collapse v-model="resultSections" class="result-collapse">
              <el-collapse-item title="请求" name="request">
                <div v-if="nodeResult.request && nodeResult.request.url" class="evidence-block">
                  <div class="evidence-kv"><span>方法</span><b class="v3-mono">{{ nodeResult.request.method }}</b></div>
                  <div class="evidence-kv"><span>URL</span><code class="v3-mono">{{ nodeResult.request.url }}</code></div>
                  <div v-if="nodeResult.request.headers && Object.keys(nodeResult.request.headers).length" class="evidence-sub">Headers</div>
                  <pre class="code-block v3-evidence-pre">{{ prettyJson(nodeResult.request.headers) }}</pre>
                  <div v-if="nodeResult.request.query && Object.keys(nodeResult.request.query).length" class="evidence-sub">Query</div>
                  <pre v-if="nodeResult.request.query && Object.keys(nodeResult.request.query).length" class="code-block v3-evidence-pre">{{ prettyJson(nodeResult.request.query) }}</pre>
                  <div v-if="nodeResult.request.body !== null && nodeResult.request.body !== undefined" class="evidence-sub">Body</div>
                  <pre v-if="nodeResult.request.body !== null && nodeResult.request.body !== undefined" class="code-block v3-evidence-pre">{{ prettyJson(nodeResult.request.body) }}</pre>
                </div>
                <div v-else class="field-note">跳过节点或请求未发出，无请求证据。</div>
              </el-collapse-item>
              <el-collapse-item title="响应" name="response">
                <template v-if="nodeResult.response && nodeResult.response.status_code">
                  <template v-if="nodeResult.response.transfer">
                    <div v-if="nodeResult.response.transfer.protocol==='graphql'" class="evidence-kv">
                      <span>GraphQL 业务错误</span><b>{{ nodeResult.response.transfer.error_count }} 条</b>
                    </div>
                    <template v-if="nodeResult.response.transfer.event_count != null">
                      <div class="evidence-kv"><span>事件数</span><b>{{ nodeResult.response.transfer.event_count }} · {{ nodeResult.response.transfer.complete ? '已命中结束条件' : '未完成' }}</b></div>
                      <div class="evidence-kv"><span>首字节 / 首个事件</span><b>{{ formatMs(nodeResult.response.transfer.first_byte_ms) }} / {{ formatMs(nodeResult.response.transfer.first_event_ms) }}</b></div>
                      <div v-if="nodeResult.response.transfer.event_count > 50" class="field-note">预览前 50 条及最后一条，断言和提取使用完整事件集。</div>
                    </template>
                    <details><summary>传输详情 · {{ nodeResult.response.transfer.size ?? '—' }} 字节</summary>
                      <pre class="code-block v3-evidence-pre">{{ prettyJson(nodeResult.response.transfer) }}</pre>
                    </details>
                  </template>
                  <div class="evidence-kv"><span>状态码</span><b class="v3-mono">{{ nodeResult.response.status_code }}</b></div>
                  <div v-if="nodeResult.response.json !== null && nodeResult.response.json !== undefined" class="evidence-sub">响应 JSON</div>
                  <pre v-if="nodeResult.response.json !== null && nodeResult.response.json !== undefined" class="code-block v3-evidence-pre">{{ prettyJson(nodeResult.response.json) }}</pre>
                  <template v-else>
                    <div class="evidence-sub">响应文本</div>
                    <pre class="code-block v3-evidence-pre">{{ nodeResult.response.text }}</pre>
                  </template>
                </template>
                <div v-else class="field-note">没有响应证据（网络异常或节点未执行）。</div>
              </el-collapse-item>
              <el-collapse-item :title="'断言结果（' + (nodeResult.assertions || []).length + '）'" name="assertions">
                <div v-for="(a, idx) in nodeResult.assertions || []" :key="'ra' + idx" class="result-assertion" :class="{ pass: a.passed, fail: !a.passed }">
                  <div class="ra-head">
                    <span class="ra-icon">{{ a.passed ? '✓' : '✕' }}</span>
                    <span class="ra-type">{{ assertionTypeLabel(a.type) }}</span>
                    <span class="ra-expr v3-mono">{{ a.sql || a.expr || (a.type === 'status_code' ? 'HTTP 状态码' : '') }}</span>
                  </div>
                  <div class="ra-detail">期望 <span class="v3-mono">{{ displayExpected(a) }}</span> · 实际 <span class="v3-mono">{{ displayValue(a.actual) }}</span></div>
                  <div class="ra-msg">{{ a.message }}</div>
                </div>
                <div v-if="!(nodeResult.assertions || []).length" class="field-note">无断言记录（或请求尚未发出）。</div>
              </el-collapse-item>
              <el-collapse-item :title="'SQL 落库证据（' + (nodeResult.sql_evidence || []).length + '）'" name="sql">
                <div v-for="(sq, idx) in nodeResult.sql_evidence || []" :key="'sq' + idx" class="sql-card">
                  <div class="sql-title"><span class="v3-status-pill" :class="sq.passed ? 'is-auto-passed' : 'is-failed'">{{ sq.passed ? '通过' : '失败' }}</span> {{ sq.label || 'SQL 校验' }}</div>
                  <pre class="code-block v3-evidence-pre">{{ sq.rendered_sql || sq.sql || '（无 SQL）' }}</pre>
                  <div v-if="sq.error" class="result-error">{{ sq.error }}</div>
                  <template v-else>
                    <div class="field-note">返回 {{ sq.row_count ?? (sq.rows || []).length }} 行</div>
                    <pre class="code-block v3-evidence-pre">{{ prettyJson({ columns: sq.columns, rows: sq.rows }) }}</pre>
                  </template>
                </div>
                <div v-if="!(nodeResult.sql_evidence || []).length" class="field-note">本次执行未产生 SQL 证据。</div>
              </el-collapse-item>
              <el-collapse-item :title="'提取变量与尝试记录'" name="extra">
                <div class="evidence-sub">提取变量（Token 等敏感项已脱敏）</div>
                <pre class="code-block v3-evidence-pre">{{ prettyJson(nodeResult.extracted_vars || {}) }}</pre>
                <template v-if="(nodeResult.attempts || []).length">
                  <div class="evidence-sub">每次尝试</div>
                  <div v-for="at in nodeResult.attempts || []" :key="'at' + at.attempt" class="attempt-row">
                    <span class="attempt-pill" :class="at.status">{{ at.attempt }}</span>
                    <span>{{ at.status === 'passed' ? '通过' : at.status === 'pending' ? '处理中' : '失败' }} · {{ formatMs(at.duration_ms) }}</span>
                    <span v-if="at.state">{{ at.state }}</span>
                    <span v-if="at.error" class="v3-muted">{{ at.error }}</span>
                  </div>
                </template>
              </el-collapse-item>
            </el-collapse>
          </template>
        </div>
      </el-tab-pane>
    </el-tabs>
  </aside>
</template>

<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import {api} from '@/api/client'
import MockScenes from './MockScenes.vue'
import {useAppStore} from '@/stores/app'
const app=useAppStore()
import { Aim, Close, Delete, Document, Lock, RefreshLeft, Warning } from '@element-plus/icons-vue'
import { useV3WorkspaceStore } from '@/stores/v3Workspace'
import type { V3Interface, V3Node } from '@/stores/v3Workspace'
import {
  effectiveNodeConfig,
  expectsFailure,
  formatDateTime,
  formatMs,
  moduleLabel,
  nodeResultFromRun,
  prettyJson,
  safeParseJson,
} from '@/utils/v3'
import V3BodyEditor from './V3BodyEditor.vue'

const emit = defineEmits<{
  (e: 'close'): void
  (e: 'edit-interface', interfaceId: string): void
}>()

const store = useV3WorkspaceStore()
const panelWidth=ref(Number(localStorage.getItem('v3.inspector.width'))||396)
let startX=0,originalWidth=0
function beginResize(e:PointerEvent){
  const grip=e.currentTarget as HTMLElement
  grip.setPointerCapture(e.pointerId)
  startX=e.clientX
  originalWidth=grip.parentElement!.offsetWidth
}
function resize(e:PointerEvent){
  if((e.currentTarget as HTMLElement).hasPointerCapture(e.pointerId))
    panelWidth.value=Math.max(360,Math.min(680,originalWidth+startX-e.clientX))
}
function endResize(){localStorage.setItem('v3.inspector.width',String(panelWidth.value))}
const activeTab = ref('params')
const resultSections = ref<string[]>(['request', 'response', 'assertions'])
const editingAssertions = ref(false)
const assertionsDraft = ref('')

const node = computed<V3Node | null>(() => store.activeNode)
async function useReal(){
 const current=node.value
 if(!current?.mock_id){activeTab.value='params';return}
 const cid=store.activeCaseId
 try{await ElMessageBox.confirm('下次运行此节点将发送真实请求。保留原场景及其他节点绑定。','切回真实请求',{confirmButtonText:'解绑并切回真实'})}catch{return}
 if(node.value?.id!==current.id||store.activeCaseId!==cid)return
 try{
  await store.saveMockChange(w=>{
   const n=w.cases.find(c=>c.id===cid)?.orchestration.nodes.find(x=>x.id===current.id)
   if(!n||n.mock_id!==current.mock_id)throw Error('节点已变化')
   n.mock_id=null
  })
  activeTab.value='params'
  ElMessage.success('已切回真实请求')
 }catch{ElMessage.error('解绑失败，原场景仍生效')}
}
const iface = computed<V3Interface | undefined>(() => (node.value ? store.interfacesById[node.value.interface_id] : undefined))
const cfg = computed(() => effectiveNodeConfig(node.value as V3Node, iface.value))
const canRetry = computed(() => ['GET','HEAD','OPTIONS'].includes(cfg.value.method) && !iface.value?.transfer?.poll_path)
const debugStatusLabel = computed(() => {
  const st = iface.value?.debug_status || 'undebugged'
  return st === 'debugged' ? '已调试' : st === 'needs_debug' ? '需重新调试' : '未调试'
})
const debugPillClass = computed(() => {
  const st = iface.value?.debug_status || 'undebugged'
  return st === 'debugged' ? 'is-auto-passed' : st === 'needs_debug' ? 'is-needs-retest' : 'is-not-started'
})

const aliasDraft = ref('')
const headersDraft = ref<Array<{ key: string; value: string | null }>>([])
const queryDraft = ref<Array<{ key: string; value: string | null }>>([])
const bodyDraft = ref('')
const lastFocusedEl = ref<HTMLElement | null>(null)
const valuePlaceholder = '值，支持变量'
const bodyPlaceholder = '{\n  "key": "value"\n}'
const dynamicFnExample = '{{$random_digits(8)}}'

let resetting = false

function rowsFrom(obj: any): Array<{ key: string; value: string | null }> {
  return Object.keys(obj || {}).flatMap(key => [obj[key]].flat().map(value => ({ key, value: value == null ? null : String(value) })))
}

function resetDrafts() {
  if (!node.value) return
  resetting = true
  aliasDraft.value = node.value.alias || ''
  headersDraft.value = rowsFrom(cfg.value.headers)
  queryDraft.value = rowsFrom(cfg.value.query)
  const bt = cfg.value.body_type
  bodyDraft.value = bt === 'json' || bt === 'form' ? prettyJson(cfg.value.body ?? null) : bt === 'raw' ? String(cfg.value.body ?? '') : ''
  editingAssertions.value = false
  setTimeout(() => {
    resetting = false
  }, 0)
}

watch(
  () => node.value?.id || '',
  () => {
    activeTab.value = 'params'
    resultSections.value = ['request', 'response', 'assertions']
    resetDrafts()
  },
  { immediate: true },
)

watch(
  () => store.inspectorRequestSeq,
  () => {
    if (store.inspectorRequestTab) activeTab.value = store.inspectorRequestTab
  },
  { immediate: true },
)

watch(
  () => JSON.stringify({
    p: iface.value?.path, h: iface.value?.headers, q: iface.value?.query, b: iface.value?.body,
    bt: iface.value?.body_type, a: iface.value?.assertions,
  }),
  () => {
    if (resetting || !node.value) return
    if (!node.value.overrides) resetDrafts()
    else {
      // Keep existing overrides, but refresh draft sections not overridden
      const o: any = node.value.overrides || {}
      if (!Object.prototype.hasOwnProperty.call(o, 'headers')) headersDraft.value = rowsFrom(cfg.value.headers)
      if (!Object.prototype.hasOwnProperty.call(o, 'query')) queryDraft.value = rowsFrom(cfg.value.query)
      if (!Object.prototype.hasOwnProperty.call(o, 'body')) {
        const bt = cfg.value.body_type
        bodyDraft.value = bt === 'json' || bt === 'form' ? prettyJson(cfg.value.body ?? null) : bt === 'raw' ? String(cfg.value.body ?? '') : ''
      }
    }
  },
)

function rememberFocus(event: FocusEvent) {
  const target = event.target as HTMLElement | null
  if (target && typeof (target as any).setRangeText === 'function') lastFocusedEl.value = target
}

function insertVariable(token: string) {
  const el = lastFocusedEl.value as any
  if (el && el.isConnected && typeof el.setRangeText === 'function') {
    const start = typeof el.selectionStart === 'number' ? el.selectionStart : el.value.length
    const end = typeof el.selectionEnd === 'number' ? el.selectionEnd : start
    el.focus()
    el.setRangeText(token, start, end, 'end')
    el.dispatchEvent(new Event('input', { bubbles: true }))
    const kv = el.dataset?.kv
    if (kv === 'headers') applyHeaders()
    else if (kv === 'query') applyQuery()
    return
  }
  if (navigator.clipboard?.writeText) {
    navigator.clipboard.writeText(token).then(() => ElMessage.success('变量已复制：' + token)).catch(() => ElMessage.info(token))
  } else {
    ElMessage.info(token)
  }
}

const variableChips = computed(() => {
  const chips: Array<{ token: string; label: string; group: string }> = []
  store.dataFields.forEach((f) => chips.push({ token: `{{data.${f}}}`, label: `data.${f}`, group: '数据' }))
  const env = store.envs.find((e) => e.id === store.envId)
  Object.keys(env?.variables || {}).forEach((k) => chips.push({ token: `{{env.${k}}}`, label: `env.${k}`, group: '环境' }))
  ;(store.activeCase?.orchestration?.nodes || []).forEach((n) => {
    if (!node.value || n.id === node.value.id) return
    if(n.part==='logRead'||n.part==='logClose')for(const field of ['count','closed','collection','receipt']){
      const label='nodes.'+n.alias+'.'+field
      chips.push({token:'{{'+label+'}}',label,group:'上游'})
    }
    const i = store.interfacesById[n.interface_id]
    ;(i?.extractors || []).forEach((ex: any) => {
      if (ex?.name) chips.push({ token: `{{nodes.${n.alias}.${ex.name}}}`, label: `nodes.${n.alias}.${ex.name}`, group: '上游' })
    })
  })
  return chips
})

function isOverridden(key: string): boolean {
  return Boolean(node.value && Object.prototype.hasOwnProperty.call(node.value.overrides || {}, key))
}

function setOverride(key: string, value: any) {
  if (!node.value) return
  const o = { ...(node.value.overrides || {}) }
  if (value === undefined) delete o['remove_'+key]
  if (value === undefined) delete o[key]
  else o[key] = value
  store.updateNode(node.value.id, { overrides: o })
}

function updateNodeField(patch: Partial<V3Node>) {
  if (!node.value) return
  store.updateNode(node.value.id, patch)
}

function resetOverride(key: string) {
  if (!node.value) return
  setOverride(key, undefined)
  resetDrafts()
}

function resetAllOverrides() {
  if (!node.value) return
  const o: any = node.value.overrides || {}
  const next: Record<string, any> = {}
  if (Object.prototype.hasOwnProperty.call(o, 'assertions')) next.assertions = o.assertions
  store.updateNode(node.value.id, { overrides: next })
  resetDrafts()
}

const hasParamOverride = computed(() => {
  const o: any = node.value?.overrides || {}
  return Object.keys(o).some((k) => k !== 'assertions')
})

const pathValue = computed({
  get: () => cfg.value.path,
  set: (val: string) => {
    if (!node.value) return
    const base = iface.value?.path || ''
    if (val === base) setOverride('path', undefined)
    else setOverride('path', val)
  },
})

function applyAlias() {
  if (!node.value) return
  const raw = (aliasDraft.value || '').trim()
  if (!raw) {
    ElMessage.warning('节点别名不能为空')
    aliasDraft.value = node.value.alias
    return
  }
  if (!/^[A-Za-z_][A-Za-z0-9_]*$/.test(raw)) {
    ElMessage.warning('节点别名需以字母或下划线开头，仅包含字母、数字、下划线')
    aliasDraft.value = node.value.alias
    return
  }
  if (raw === node.value.alias) return
  const dup = (store.activeCase?.orchestration?.nodes || []).some((n) => n.id !== node.value!.id && n.alias === raw)
  if (dup) {
    ElMessage.warning('节点别名在用例内必须唯一')
    aliasDraft.value = node.value.alias
    return
  }
  store.updateNode(node.value.id, { alias: raw })
  ElMessage.warning('节点别名已修改；下游节点的变量引用不会自动重命名，请检查 节点.输出 引用。')
}

function applyMap(key:'headers'|'query', map:Record<string,any>) {
  if (!node.value) return
  const base = iface.value?.[key] || {}
  const norm = (k:string)=>key==='headers'?k.toLowerCase():k
  const keys = new Set(Object.keys(map).map(norm))
  const removed = Object.keys(base).filter(k=>!keys.has(norm(k)))
  const o:any = {...node.value.overrides}
  if (removed.length) o['remove_'+key]=removed
  else delete o['remove_'+key]
  if (JSON.stringify(map)===JSON.stringify(base)) delete o[key]
  else o[key]=map
  store.updateNode(node.value.id,{overrides:o})
}

function applyHeaders() {
  if (!node.value || resetting) return
  const map: Record<string, string> = {}
  headersDraft.value.forEach((r) => {
    if (r.key.trim()) map[r.key.trim()] = r.value ?? ''
  })
  applyMap('headers', map)
}

function applyQuery() {
  if (!node.value || resetting) return
  const map: Record<string, any> = Object.create(null)
  queryDraft.value.forEach(({key, value}) => {
    const k = key.trim()
    if (k) map[k] = k in map ? [map[k], value].flat() : value
  })
  applyMap('query', map)
}

function addHeaderRow() {
  headersDraft.value.push({ key: '', value: '' })
}

function removeHeaderRow(idx: number) {
  headersDraft.value.splice(idx, 1)
  applyHeaders()
}

function addQueryRow() {
  queryDraft.value.push({ key: '', value: '' })
}

function removeQueryRow(idx: number) {
  queryDraft.value.splice(idx, 1)
  applyQuery()
}

function applyBody() {
  if (!node.value || resetting) return
  const bt = cfg.value.body_type
  if (bt === 'none') return
  if (bt === 'raw') {
    const base = iface.value?.body
    setOverride('body', bodyDraft.value === String(base ?? '') ? undefined : bodyDraft.value)
    return
  }
  if (!bodyDraft.value.trim()) {
    const base = iface.value?.body
    setOverride('body', base === null || base === undefined ? undefined : null)
    return
  }
  const parsed = safeParseJson(bodyDraft.value)
  if (!parsed.ok) {
    ElMessage.error('请求体 JSON 解析失败：' + parsed.error)
    return
  }
  const base = iface.value?.body
  setOverride('body', JSON.stringify(parsed.value) === JSON.stringify(base) ? undefined : parsed.value)
}

const hasAssertionOverride = computed(() => isOverridden('assertions'))

function startEditAssertions() {
  assertionsDraft.value = prettyJson(cfg.value.assertions || [])
  editingAssertions.value = true
}

function applyAssertionsOverride() {
  if (!node.value) return
  const parsed = safeParseJson(assertionsDraft.value)
  if (!parsed.ok || !Array.isArray(parsed.value)) {
    ElMessage.error('断言必须是合法 JSON 数组')
    return
  }
  setOverride('assertions', parsed.value)
  editingAssertions.value = false
  ElMessage.success('已应用节点断言覆盖')
}

function restoreInterfaceAssertions() {
  if (!node.value) return
  setOverride('assertions', undefined)
  editingAssertions.value = false
}

const source=ref('run'), history=ref<any[]>([]), past=ref<any>(), historyId=ref<number>(), pastRow=ref(0)
watch(()=>[store.projectId,store.activeCaseId,node.value?.id].join('/'),()=>{
  past.value=undefined
  historyId.value=undefined
  history.value=[]
  source.value=node.value && store.debugResults[node.value.id]?'debug':'run'
},{immediate:true})
watch(()=>store.running, running=>{if(running)source.value='run'})
async function loadHistory(){
  if(source.value!=='history'||!store.activeCaseId||!store.projectId)return
  const cid=store.activeCaseId,pid=store.projectId
  const res=await api.listV3CaseRuns(pid,cid,30)
  if(cid===store.activeCaseId&&pid===store.projectId) history.value=res.data?.runs||[]
}
async function openHistory(id:number){
  past.value=undefined
  pastRow.value=0
  const res=await api.getV3Run(store.projectId!,id)
  if(historyId.value===id)past.value=res.data?.run
}
const selectedRun=computed(()=>source.value==='history'?past.value:store.realLatestRun)
const resultRowIndex=computed(()=>source.value==='history'?pastRow.value:store.activeRunRowIndex)
const nodeResult=computed<any>(() => {
  if (!node.value) return null
  if(source.value==='debug')return store.debugResults[node.value.id]
  return selectedRun.value && nodeResultFromRun(selectedRun.value,resultRowIndex.value,node.value.id)
})

async function doDebug() {
  if(node.value?.mock_id)return ElMessage.warning('当前节点启用 Mock，请使用编排运行，单接口真实调试已阻止。')
  if(!node.value || store.debuggingNodeId || store.running)return
  if(!store.envId)return ElMessage.warning('请先配置测试环境')
  const id=node.value.id
  source.value='debug'
  activeTab.value='result'
  resultSections.value=['request','response','assertions','sql']
  try {
    const result=await store.debugNode(id)
    if(!result || node.value?.id!==id)return
    if(result.status==='passed')ElMessage.success('节点调试通过')
    else ElMessage.error('调试失败'+(result.response?.status_code?' · HTTP '+result.response.status_code:''))
  } catch (e:any) { ElMessage.error(e.message || '调试失败') }
}

function assertionTypeLabel(type: string): string {
  const map: Record<string, string> = {
    status_code: '状态码',
    jsonpath: 'JSONPath',
    sql: 'SQL 校验',
    body_contains: '文本包含',
    response_time: '响应耗时',
  }
  return map[type] || type || '断言'
}

function displayExpected(a: any): string {
  const val = a?.expected
  if (val === null || val === undefined) return a?.operator === 'exists' ? '存在' : a?.operator === 'not_null' ? '非空' : '—'
  return typeof val === 'object' ? JSON.stringify(val) : String(val)
}

function displayValue(val: any): string {
  if (val === null || val === undefined) return '—'
  if (typeof val === 'object') return JSON.stringify(val)
  return String(val)
}
</script>

<style scoped>
.resize-bar {position:absolute;inset:0 auto 0 0;width:6px;z-index:4;cursor:ew-resize;touch-action:none}
.resize-bar:hover {background:var(--el-color-primary-light-5)}
.v3-inspector {
  position: absolute;
  top: 12px;
  right: 14px;
  bottom: 12px;
  width: var(--ins-width);
  max-width: calc(100% - 28px);
  z-index: 35;
  display: flex;
  flex-direction: column;
  background: var(--qa-surface);
  border: 1px solid var(--qa-border);
  border-radius: 14px;
  box-shadow: 0 18px 42px rgba(15, 23, 42, 0.16);
  overflow: hidden;
}
html.dark .v3-inspector { box-shadow: 0 18px 42px rgba(0, 0, 0, 0.55); }
.insp-head { padding: 12px 14px 10px; border-bottom: 1px solid var(--qa-border); background: var(--qa-surface); flex-shrink: 0; }
.insp-title-row { display: flex; align-items: center; gap: 7px; min-width: 0; }
.insp-kicker { font-size: 11px; font-weight: 700; color: var(--qa-muted); letter-spacing: 0.04em; flex-shrink: 0; }
.insp-op { font-family: 'JetBrains Mono', Consolas, monospace; font-size: 12.5px; font-weight: 700; color: var(--qa-text); overflow: hidden; text-overflow: ellipsis; white-space: nowrap; max-width: 130px; }
.insp-alias { font-family: 'JetBrains Mono', Consolas, monospace; font-size: 10.5px; color: var(--qa-muted); overflow: hidden; text-overflow: ellipsis; white-space: nowrap; flex: 1; min-width: 0; }
.insp-head-grow { flex: 1; }
.insp-icon-btn { width: 26px; height: 26px; border: 1px solid transparent; border-radius: 7px; background: transparent; color: var(--qa-muted); display: inline-flex; align-items: center; justify-content: center; cursor: pointer; flex-shrink: 0; }
.insp-icon-btn:hover { background: var(--qa-surface-subtle); border-color: var(--qa-border); color: var(--qa-text); }
.insp-icon-btn.active { background: #eef2ff; border-color: #c7d2fe; color: #4f46e5; }
html.dark .insp-icon-btn.active { background: rgba(79, 70, 229, 0.22); border-color: rgba(129, 140, 248, 0.35); color: #a5b4fc; }
.insp-summary { display: flex; align-items: center; gap: 8px; margin-top: 7px; font-size: 12.5px; color: var(--qa-muted); }
.insp-summary > span:first-child { flex: 1; min-width: 0; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.insp-debug { font-size: 10.5px; padding: 0 7px; line-height: 18px; }
.pin-hint { font-size: 10.5px; color: var(--qa-muted); margin-top: 5px; opacity: 0.8; }
.insp-tabs { flex: 1; min-height: 0; display: flex; flex-direction: column; }
.insp-tabs :deep(.el-tabs__header) { margin: 0; padding: 0 12px; }
.insp-tabs :deep(.el-tabs__content) { flex: 1; overflow: hidden; }
.insp-tabs :deep(.el-tab-pane) { height: 100%; overflow: hidden; }
.insp-scroll { height: 100%; overflow-y: auto; padding: 12px 14px 18px; }
.var-bar { border: 1px solid var(--qa-border); background: var(--qa-surface-subtle); border-radius: 9px; padding: 8px 9px; margin-bottom: 12px; }
.var-bar-title { display: flex; align-items: center; gap: 8px; margin-bottom: 6px; }
.var-hint { font-size: 10.5px; color: var(--qa-muted); }
.var-chips { display: flex; flex-wrap: wrap; gap: 5px; max-height: 88px; overflow-y: auto; }
.var-chip { border: 1px solid var(--qa-border); background: var(--qa-surface); color: var(--qa-text); border-radius: 5px; padding: 1px 6px; font-family: 'JetBrains Mono', Consolas, monospace; font-size: 10.5px; line-height: 18px; cursor: pointer; }
.var-chip:hover { border-color: #818cf8; color: #4f46e5; background: #eef2ff; }
html.dark .var-chip:hover { background: rgba(79, 70, 229, 0.2); color: #c7d2fe; }
.var-empty { font-size: 11.5px; color: var(--qa-muted); }
.field-block { margin-bottom: 14px; }
.field-label-row { display: flex; align-items: center; gap: 6px; margin-bottom: 6px; flex-wrap: wrap; }
.field-label { font-size: 12px; font-weight: 650; color: var(--qa-text); }
.field-note { font-size: 11px; line-height: 1.5; color: var(--qa-muted); margin-top: 4px; word-break: break-word; }
.field-grow { flex: 1; }
.override-chip { font-size: 10px; font-weight: 600; color: #4338ca; background: #eef2ff; border: 1px solid #c7d2fe; border-radius: 4px; padding: 0 5px; line-height: 16px; }
html.dark .override-chip { color: #c7d2fe; background: rgba(79, 70, 229, 0.22); border-color: rgba(129, 140, 248, 0.35); }
.body-type-tag { font-size: 10px; font-weight: 700; color: var(--qa-muted); border: 1px solid var(--qa-border); border-radius: 4px; padding: 0 5px; line-height: 16px; }
.link-btn { border: 0; background: transparent; padding: 0 2px; color: #4f46e5; font-size: 11.5px; cursor: pointer; }
html.dark .link-btn { color: #a5b4fc; }
.link-btn:hover { text-decoration: underline; }
.link-btn:disabled { opacity: 0.4; cursor: not-allowed; }
.kv-line { display: flex; align-items: center; gap: 5px; margin-bottom: 5px; }
.kv-line .el-input { flex: 1; min-width: 0; }
.row-del { border: 0; background: transparent; color: var(--qa-muted); cursor: pointer; width: 22px; height: 24px; padding: 0; display: inline-flex; align-items: center; justify-content: center; border-radius: 5px; flex-shrink: 0; }
.row-del:hover { background: #fef2f2; color: #dc2626; }
html.dark .row-del:hover { background: rgba(185, 28, 28, 0.2); }
.reset-row { display: flex; align-items: center; gap: 8px; flex-wrap: wrap; padding-top: 4px; }
.exec-grid { display: grid; grid-template-columns: 1fr 1fr; gap: 8px 12px; margin-bottom: 8px; }
.exec-item { display: flex; flex-direction: column; gap: 4px; font-size: 11.5px; color: var(--qa-muted); }
.exec-item :deep(.el-input-number) { width: 100% !important; }
.warn-banner { display: flex; align-items: flex-start; gap: 6px; padding: 7px 9px; border-radius: 8px; background: #fffbeb; border: 1px solid #fde68a; color: #92400e; font-size: 11.5px; line-height: 1.5; margin-bottom: 5px; }
html.dark .warn-banner { background: rgba(180, 83, 9, 0.16); border-color: rgba(251, 191, 36, 0.3); color: #fcd34d; }
.warn-banner .el-icon { margin-top: 2px; flex-shrink: 0; }
.assertion-card { border: 1px solid var(--qa-border); border-radius: 8px; padding: 7px 9px; margin-bottom: 6px; background: var(--qa-surface-subtle); }
.assertion-top { display: flex; align-items: center; gap: 6px; flex-wrap: wrap; }
.assertion-type { font-size: 11px; font-weight: 700; color: var(--qa-text); }
.assertion-op { font-size: 10.5px; color: #4338ca; background: #eef2ff; border-radius: 4px; padding: 0 5px; }
html.dark .assertion-op { color: #c7d2fe; background: rgba(79, 70, 229, 0.24); }
.assertion-expr { font-size: 11px; color: var(--qa-muted); word-break: break-all; }
.assertion-expect { font-size: 11.5px; color: var(--qa-text); margin-top: 4px; }
.assertion-label { font-size: 10.5px; color: var(--qa-muted); margin-left: 7px; }
.assertion-editor { margin-bottom: 8px; }
.editor-actions { display: flex; gap: 6px; margin-top: 6px; }
.extractor-line { display: flex; gap: 8px; align-items: baseline; font-size: 11.5px; padding: 3px 0; flex-wrap: wrap; }
.ext-name { font-weight: 700; color: var(--qa-text); }
.extractor-line .v3-mono { color: var(--qa-muted); font-size: 11px; word-break: break-all; }
.debug-card { display: flex; align-items: center; gap: 10px; justify-content: space-between; border: 1px solid var(--qa-border); border-radius: 10px; padding: 10px 11px; background: var(--qa-surface-subtle); }
.debug-card-text { flex: 1; min-width: 0; }
.debug-title { font-size: 12.5px; font-weight: 700; color: var(--qa-text); }
.doc-card { border: 1px solid var(--qa-border); border-radius: 10px; padding: 12px; background: var(--qa-surface-subtle); margin-bottom: 12px; }
.doc-card-head { display: flex; align-items: center; justify-content: space-between; gap: 8px; margin-bottom: 8px; flex-wrap: wrap; }
.doc-path { color: var(--qa-text); word-break: break-all; font-size: 11.5px; }
.doc-card h4 { margin: 0 0 8px; font-size: 14px; color: var(--qa-text); }
.doc-body { margin: 0; white-space: pre-wrap; word-break: break-word; font-family: inherit; font-size: 12.5px; line-height: 1.65; color: var(--qa-text); }
.doc-meta { display: flex; flex-wrap: wrap; gap: 8px 14px; font-size: 11px; color: var(--qa-muted); margin-top: 10px; }
.last-debug-note { margin-top: 8px; padding: 6px 8px; border-radius: 6px; background: var(--qa-surface); border: 1px dashed var(--qa-border); font-size: 11.5px; color: var(--qa-muted); }
.result-head { display: flex; align-items: center; gap: 7px; flex-wrap: wrap; margin-bottom: 8px; }
.result-meta { font-size: 11.5px; color: var(--qa-muted); }
.result-error { background: #fef2f2; border: 1px solid #fecaca; color: #b91c1c; border-radius: 7px; padding: 7px 9px; font-size: 12px; line-height: 1.5; margin-bottom: 8px; word-break: break-word; }
html.dark .result-error { background: rgba(185, 28, 28, 0.16); border-color: rgba(248, 113, 113, 0.32); color: #fca5a5; }
.attempts-line { display: flex; align-items: center; gap: 5px; margin-bottom: 8px; flex-wrap: wrap; }
.attempt-pill { display: inline-flex; align-items: center; justify-content: center; min-width: 20px; height: 20px; border-radius: 5px; font-size: 10.5px; font-weight: 700; padding: 0 5px; }
.attempt-pill.passed { background: #dcfce7; color: #15803d; }
.attempt-pill.failed { background: #fee2e2; color: #b91c1c; }
html.dark .attempt-pill.passed { background: rgba(22, 163, 74, 0.2); color: #86efac; }
html.dark .attempt-pill.failed { background: rgba(185, 28, 28, 0.22); color: #fca5a5; }
.result-collapse { border-top: 0; border-bottom: 0; }
.result-collapse :deep(.el-collapse-item__header) { height: 34px; line-height: 34px; font-size: 12px; font-weight: 650; color: var(--qa-text); background: transparent; border-bottom-color: var(--qa-border); }
.result-collapse :deep(.el-collapse-item__wrap) { background: transparent; border-bottom-color: var(--qa-border); }
.result-collapse :deep(.el-collapse-item__content) { padding-bottom: 10px; color: var(--qa-text); }
.evidence-block { display: flex; flex-direction: column; gap: 5px; }
.evidence-kv { display: flex; gap: 8px; font-size: 11.5px; align-items: baseline; }
.evidence-kv > span { color: var(--qa-muted); min-width: 42px; flex-shrink: 0; }
.evidence-kv code { word-break: break-all; font-size: 11px; color: var(--qa-text); }
.evidence-sub { font-size: 11px; font-weight: 700; color: var(--qa-muted); margin-top: 7px; }
.v3-evidence-pre { max-height: 200px; font-size: 11px; padding: 8px 9px; margin-top: 3px; white-space: pre-wrap; word-break: break-word; }
.result-assertion { border: 1px solid var(--qa-border); border-radius: 8px; padding: 7px 9px; margin-bottom: 6px; }
.result-assertion.pass { border-left: 3px solid #16a34a; }
.result-assertion.fail { border-left: 3px solid #dc2626; background: #fff7f7; }
html.dark .result-assertion.fail { background: rgba(185, 28, 28, 0.08); }
.ra-head { display: flex; align-items: center; gap: 6px; flex-wrap: wrap; }
.ra-icon { font-weight: 800; }
.result-assertion.pass .ra-icon { color: #16a34a; }
.result-assertion.fail .ra-icon { color: #dc2626; }
.ra-type { font-size: 11px; font-weight: 700; }
.ra-expr { font-size: 10.5px; color: var(--qa-muted); word-break: break-all; }
.ra-detail { font-size: 11px; margin-top: 4px; word-break: break-word; }
.ra-msg { font-size: 10.5px; color: var(--qa-muted); margin-top: 2px; }
.sql-card { margin-bottom: 8px; }
.sql-title { display: flex; align-items: center; gap: 6px; font-size: 11.5px; font-weight: 600; }
.attempt-row { display: flex; align-items: center; gap: 7px; font-size: 11.5px; padding: 3px 0; flex-wrap: wrap; }
.v3-mono-input :deep(textarea) { font-family: 'JetBrains Mono', Consolas, Monaco, monospace; font-size: 11.5px; line-height: 1.55; }
.node-expected { font-size: 9.5px; font-weight: 700; color: #b45309; background: #fef3c7; border-radius: 4px; padding: 1px 5px; line-height: 16px; }
html.dark .node-expected { color: #fcd34d; background: rgba(180, 83, 9, 0.28); }
.request-switch{display:flex;align-items:center;gap:6px;margin-top:10px;font-size:12px}.request-switch .el-button{margin:0}.request-switch small{color:var(--qa-muted);margin-left:auto}
.insp-tabs :deep(.el-tabs__item){padding:0 8px;font-size:12px}
@media(min-width:1250px){.v3-inspector{position:relative;top:auto;right:auto;bottom:auto;flex:0 0 min(var(--ins-width),48%);border-radius:0;box-shadow:none}}
</style>
