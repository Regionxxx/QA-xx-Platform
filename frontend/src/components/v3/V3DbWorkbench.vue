<template>
  <section class="v3-db" aria-label="数据库只读组件">
    <div class="db-head">
      <div class="db-head-main">
        <div class="db-kicker">
          <span class="db-ready-pill">READY</span>
          <code class="db-key">db_readonly</code>
          <span class="db-kicker-dot">·</span>
          <span>只读 SELECT / WITH</span>
        </div>
        <h3 class="db-title">
          数据库只读组件
          <span class="db-title-sub">查询 · 提取 · 使用</span>
        </h3>
        <p class="db-desc">
          复用 <code>POST /v3/db/preview</code> 服务端只读守卫：先查询，再把结果列映射为当前用例的 data 字段，或将结果用于 SQL 断言模板、数据行 JSON。
        </p>
      </div>
      <div class="db-guard-chip"><el-icon><Lock /></el-icon>服务端只读守卫 · 前端不可绕过</div>
    </div>

    <div v-if="!canWrite" class="db-banner warn">
      <el-icon><Lock /></el-icon>
      <div>当前账号为只读角色：可查看与复制，但不能执行数据库只读查询或写回数据（需要 tester 及以上角色）。</div>
    </div>

    <div class="db-target" :class="{ empty: !activeCase }">
      <template v-if="activeCase">
        <span class="db-target-label">当前用例</span>
        <span class="db-target-id">{{ activeCase.id }}</span>
        <span class="db-target-title" :title="activeCase.title">{{ activeCase.title }}</span>
        <span class="db-target-tag">数据模式：{{ datasetModeLabel }}</span>
        <span class="db-target-tag">静态数据 {{ existingRowCount }} 行</span>
        <span class="db-target-tag">data 字段 {{ dataFields.length }} 个</span>
        <span class="db-target-grow"></span>
        <el-button size="small" text @click="goWorkbench">去工作台 →</el-button>
      </template>
      <template v-else>
        <el-icon><InfoFilled /></el-icon>
        <span class="db-target-empty-text">当前没有打开的用例：查询与复制仍可用；提取映射与写回需先在工作台打开一个用例。</span>
        <span class="db-target-grow"></span>
        <el-button size="small" type="primary" plain @click="goWorkbench">去工作台打开用例</el-button>
      </template>
    </div>

    <div class="db-modes" role="tablist" aria-label="数据库只读组件模式">
      <button
        v-for="m in MODES"
        :key="m.key"
        type="button"
        role="tab"
        class="db-mode-btn"
        :class="{ active: mode === m.key }"
        :aria-selected="mode === m.key"
        @click="mode = m.key"
      >
        <span class="db-mode-no">{{ m.no }}</span>
        <span class="db-mode-text">
          <span class="db-mode-name">{{ m.name }}</span>
          <span class="db-mode-hint">{{ m.hint }}</span>
        </span>
      </button>
    </div>

    <div v-if="feedback" class="db-feedback" :class="feedback.kind">
      <el-icon><CircleCheck v-if="feedback.kind === 'ok'" /><Warning v-else /></el-icon>
      <div class="db-feedback-body">
        <div class="db-feedback-title">{{ feedback.title }}</div>
        <div class="db-feedback-text">{{ feedback.message }}</div>
      </div>
      <el-button size="small" type="primary" plain @click="goWorkbench">去工作台复跑 →</el-button>
    </div>

    <div v-if="manualCopy" class="db-manual-copy">
      <div class="db-manual-head">
        <span><el-icon><Warning /></el-icon>浏览器未允许写入剪贴板，请手动复制「{{ manualCopy.label }}」</span>
        <el-button link size="small" @click="manualCopy = null">关闭</el-button>
      </div>
      <textarea ref="manualCopyRef" class="db-manual-text" readonly rows="5" :value="manualCopy.text" @focus="selectAllText"></textarea>
    </div>

    <!-- 查询模式 -->
    <div v-if="mode === 'query'" class="db-panel" role="tabpanel" aria-label="查询模式">
      <div class="db-preset-row">
        <span class="db-label">示例 SQL</span>
        <div class="db-preset-chips">
          <button
            v-for="p in PRESETS"
            :key="p.key"
            type="button"
            class="db-chip"
            :class="{ active: activePreset === p.key }"
            :title="p.desc"
            @click="applyPreset(p)"
          >
            {{ p.label }}
          </button>
        </div>
      </div>
      <div class="db-preset-desc">
        <el-icon><InfoFilled /></el-icon>
        <span>{{ activePresetObj ? activePresetObj.desc : '可直接编辑 SQL；仅支持单条只读 SELECT / WITH。' }}</span>
      </div>
      <div class="db-sql-wrap">
        <div class="db-sql-head">
          <span class="db-label">只读 SQL</span>
          <span class="db-sql-table-hint">演示表：v3_demo_seed_users · v3_demo_members · v3_demo_subscriptions · v3_demo_orders · v3_demo_coupons</span>
        </div>
        <textarea
          v-model="sql"
          class="db-sql-input"
          rows="7"
          spellcheck="false"
          autocomplete="off"
          aria-label="只读 SQL"
          placeholder="SELECT ... FROM ... LIMIT 20"
          @input="onSqlInput"
          @keydown.ctrl.enter.prevent="runQuery"
          @keydown.meta.enter.prevent="runQuery"
        ></textarea>
        <div class="db-sql-foot">
          <span class="db-guard-note"><el-icon><Lock /></el-icon>服务端只读守卫：仅允许单条 SELECT / WITH；拦截 DML / DDL / 多语句，前端不可关闭。</span>
          <span class="db-shortcut">Ctrl / Cmd + Enter 执行</span>
        </div>
      </div>
      <div class="db-run-row">
        <el-button type="primary" :icon="Search" :loading="loading" :disabled="!canWrite || !projectId" @click="runQuery">执行只读查询</el-button>
        <span v-if="loading" class="db-run-hint">正在通过只读守卫查询…</span>
        <span v-else-if="!canWrite" class="db-run-hint">只读角色不可执行查询</span>
        <span v-else class="db-run-hint">单次上限 {{ QUERY_LIMIT }} 行 · 只读查询不会改动数据库</span>
        <span class="db-run-grow"></span>
        <template v-if="result">
          <el-button :icon="CopyDocument" @click="copyRowsJson">复制 JSON</el-button>
          <el-button :icon="CopyDocument" @click="copyRowsCsv">复制 CSV</el-button>
          <el-button :icon="CopyDocument" @click="copyCurrentSql">复制 SQL</el-button>
        </template>
      </div>

      <div v-if="error" class="db-error" role="alert">
        <el-icon><Warning /></el-icon>
        <div class="db-error-body">
          <div class="db-error-title">
            <span>查询被拒绝或执行失败</span>
            <span v-if="errorStatus" class="db-error-code">HTTP {{ errorStatus }}</span>
          </div>
          <div class="db-error-detail">{{ error }}</div>
          <div class="db-error-hint">只读守卫由后端强制执行：仅允许单条 SELECT / WITH，DML / DDL / 多语句都会被拦截，前端无法绕过或关闭。</div>
        </div>
      </div>

      <div v-if="result" class="db-result">
        <div class="db-result-head">
          <div class="db-result-meta">
            <span class="db-result-title">查询结果</span>
            <span class="db-stat"><b>{{ rowCount }}</b> 行</span>
            <span class="db-stat"><b>{{ result.columns.length }}</b> 列</span>
            <span v-if="stale" class="db-stale-chip"><el-icon><Warning /></el-icon>SQL 已修改，结果来自上次执行</span>
          </div>
          <span class="db-result-note">只读查询 · 未改动数据库</span>
        </div>
        <div v-if="truncated" class="db-truncated">
          <el-icon><Warning /></el-icon>
          <span>结果可能已被截断：本次最多返回 {{ result.limit || QUERY_LIMIT }} 行（后端只读接口单次上限 500 行）。请加 WHERE 收窄或调整 LIMIT 后再查询。</span>
        </div>
        <div v-if="stale" class="db-stale-note">
          <el-icon><InfoFilled /></el-icon>
          <span>当前 SQL 与结果不对应。要写入或复制断言模板，请先重新执行查询。</span>
        </div>
        <div class="db-table-wrap">
          <table class="db-table">
            <thead>
              <tr>
                <th class="db-idx">#</th>
                <th v-for="(c, ci) in result.columns" :key="ci + ':' + c"><span class="db-col-name">{{ c }}</span></th>
              </tr>
            </thead>
            <tbody v-if="dataRows.length">
              <tr v-for="(r, ri) in dataRows" :key="ri">
                <td class="db-idx">{{ ri + 1 }}</td>
                <td
                  v-for="(c, ci) in result.columns"
                  :key="ci + ':' + c"
                  :class="{ null: r[c] === null || r[c] === undefined }"
                  :title="cellText(r[c])"
                >{{ cellText(r[c]) }}</td>
              </tr>
            </tbody>
          </table>
          <div v-if="!dataRows.length" class="db-empty-result">
            <el-icon :size="22"><Document /></el-icon>
            <div>查询成功，但没有返回数据行</div>
            <span>列：{{ result.columns.join('、') || '—' }}。可调整 WHERE 条件后重新查询。</span>
          </div>
        </div>
        <div class="db-result-foot">
          <span>点击「提取」把查询列映射为当前用例的 data 字段；点击「使用」生成 SQL 断言模板或数据行 JSON。</span>
          <div class="db-result-actions">
            <el-button size="small" :disabled="!activeCase" @click="mode = 'extract'">提取为数据 →</el-button>
            <el-button size="small" type="primary" plain @click="mode = 'use'">使用查询结果 →</el-button>
          </div>
        </div>
      </div>
    </div>

    <!-- 提取模式 -->
    <div v-else-if="mode === 'extract'" class="db-panel" role="tabpanel" aria-label="提取模式">
      <div v-if="!result" class="db-need-query">
        <el-icon :size="26"><DataAnalysis /></el-icon>
        <div>
          <div class="db-need-title">还没有可提取的查询结果</div>
          <p>请先在「查询」执行只读 SQL；成功后可在这里把结果列映射为当前用例的数据字段，并写入静态数据或设为动态提取。</p>
        </div>
        <el-button type="primary" plain @click="mode = 'query'">去查询</el-button>
      </div>
      <template v-else>
        <div class="db-extract-grid">
          <div class="db-extract-main">
            <div class="db-block-head">
              <div>
                <div class="db-block-title">字段映射 <span>{{ mappedFieldCount }} / {{ dataFields.length }} 已映射</span></div>
                <p class="db-block-desc">把查询结果的列映射到当前用例的 data 字段；可改下拉选择。未映射字段：静态写入会补空值，动态提取时没有取值来源。</p>
              </div>
              <div class="db-block-actions">
                <el-button size="small" :disabled="!result.columns.length || !dataFields.length" @click="autoMap(true)">按列名自动映射</el-button>
                <el-button size="small" :disabled="!result.columns.length || !dataFields.length" @click="clearMapping">清空映射</el-button>
              </div>
            </div>
            <div v-if="!activeCase" class="db-inline-warn">
              <el-icon><Warning /></el-icon>
              <div>当前没有打开的用例。请先到工作台打开一个用例（可在用例库点击「编排」进入），再回来选择要写入的数据字段。 <el-button link type="primary" size="small" @click="goWorkbench">去工作台打开用例 →</el-button></div>
            </div>
            <div v-else-if="!dataFields.length" class="db-inline-warn">
              <el-icon><InfoFilled /></el-icon>
              <div>当前用例没有可映射的 <code>data.*</code> 字段。请先在工作台为节点参数 / 请求头 / 请求体 / 断言引用 <code>data.xxx</code> 后再回来提取；或直接使用「查询 / 使用」模式。</div>
            </div>
            <div v-else-if="!result.columns.length" class="db-inline-warn">
              <el-icon><Warning /></el-icon>
              <div>查询结果没有返回列，无法映射到数据字段。</div>
            </div>
            <div v-else class="db-map-list">
              <div v-for="f in dataFields" :key="f" class="db-map-row">
                <div class="db-map-target">
                  <span class="db-map-field">{{ f }}</span>
                  <span class="db-map-mustache">{{ mustacheOf('data.' + f) }}</span>
                </div>
                <span class="db-map-arrow">←</span>
                <el-select v-model="mapping[f]" size="small" clearable filterable placeholder="选择查询列" class="db-map-select" :aria-label="'字段 ' + f + ' 映射的查询列'">
                  <el-option v-for="c in result.columns" :key="c" :label="c" :value="c" />
                </el-select>
                <span class="db-map-state" :class="{ on: Boolean(mapping[f]) && result.columns.includes(mapping[f]) }">{{ mapping[f] && result.columns.includes(mapping[f]) ? '已映射' : '未映射' }}</span>
              </div>
            </div>
            <div v-if="dataFields.length && unmappedFields.length" class="db-map-warn">
              <el-icon><Warning /></el-icon>
              <span>未映射字段：{{ unmappedFields.join('、') }}。静态写入会补空串；动态提取不会生成这些字段，运行时可能因缺值报错。</span>
            </div>
            <div v-if="stale" class="db-inline-warn">
              <el-icon><Warning /></el-icon>
              <div>SQL 已修改，当前结果已过期：请回到「查询」重新执行后再写入或设为动态提取。</div>
            </div>
          </div>

          <aside class="db-extract-side">
            <div class="db-side-card">
              <div class="db-side-title">写入当前用例静态数据</div>
              <p class="db-side-desc">把查询结果 {{ dataRows.length }} 行按上表映射写入 <b>{{ activeCase ? activeCase.id : '当前用例' }}</b> 的静态数据（dataset.rows），数据模式会切换为 static。</p>
              <el-radio-group v-model="writeMode" class="db-write-mode">
                <el-radio value="replace" border size="small">替换现有 {{ existingRowCount }} 行</el-radio>
                <el-radio value="append" border size="small">追加到现有 {{ existingRowCount }} 行</el-radio>
              </el-radio-group>
              <div class="db-side-actions">
                <el-button type="primary" :icon="EditPen" :loading="writing === 'static'" :disabled="!canStaticWrite" @click="writeStatic">写入静态数据</el-button>
              </div>
              <p v-if="staticBlockedReason" class="db-block-reason">{{ staticBlockedReason }}</p>
              <p class="db-side-hint">替换 / 追加都会二次确认；只作用于当前用例，不改其他用例。写入后立即调用 store 保存，由后端归一化：若用例此前已通过会自动标记「需复测」，请回工作台复跑验证。</p>
            </div>
            <div class="db-side-card">
              <div class="db-side-title">设为当前用例动态提取</div>
              <p class="db-side-desc">保存只读 SQL + 字段映射到 <b>{{ activeCase ? activeCase.id : '当前用例' }}</b> 的 dataset.extraction；每次批量运行时实时取数并固化到 Run 快照。</p>
              <ul class="db-side-list">
                <li>数据模式切换为 dynamic，原有静态数据行保留但不再生效</li>
                <li>要求 SQL 为只读 SELECT / WITH；运行时仍走服务端只读守卫</li>
              </ul>
              <div class="db-side-actions">
                <el-button type="primary" plain :icon="Connection" :loading="writing === 'dynamic'" :disabled="!canDynamicWrite" @click="writeDynamic">设为动态提取</el-button>
              </div>
              <p v-if="dynamicBlockedReason" class="db-block-reason">{{ dynamicBlockedReason }}</p>
            </div>
          </aside>
        </div>
      </template>
    </div>

    <!-- 使用模式 -->
    <div v-else class="db-panel" role="tabpanel" aria-label="使用模式">
      <div v-if="!result" class="db-need-query">
        <el-icon :size="26"><DataAnalysis /></el-icon>
        <div>
          <div class="db-need-title">还没有可用于生成产物的查询结果</div>
          <p>请先在「查询」执行只读 SQL；成功后可复制 SQL 断言模板、数据行 JSON，或把结果写回当前用例。</p>
        </div>
        <el-button type="primary" plain @click="mode = 'query'">去查询</el-button>
      </div>
      <template v-else>
        <div v-if="stale" class="db-inline-warn">
          <el-icon><Warning /></el-icon>
          <div>SQL 已修改，当前结果已过期：请回到「查询」重新执行后再复制 SQL 断言模板或写回。</div>
        </div>
        <div class="db-use-grid">
          <div class="db-use-card">
            <div class="db-block-head">
              <div>
                <div class="db-block-title">SQL 断言模板</div>
                <p class="db-block-desc">根据结果列与首行示例生成只读 <code>SELECT COUNT(*)</code> 断言 SQL。将示例值替换为运行期节点变量后，可在工作台节点断言的 SQL 类型中使用（operator=eq，expected 填期望条数，column=cnt）。</p>
              </div>
              <el-button type="primary" plain :icon="CopyDocument" :disabled="stale" @click="copyAssertionSql">复制 SQL 断言模板</el-button>
            </div>
            <pre class="db-code">{{ assertionSql }}</pre>
            <div class="db-code-foot">
              <span v-if="dataRows.length">示例值来自当前结果第 1 行；替换为运行期变量（如 <code>{{ mustacheOf('nodes.alias.field') }}</code>）后可做落库 / 结果断言。断言 SQL 仍由服务端只读守卫执行。</span>
              <span v-else>结果为空：已生成集合计数模板，expected 可填 0 表示断言当前无匹配记录。</span>
            </div>
          </div>
          <div class="db-use-card">
            <div class="db-block-head">
              <div>
                <div class="db-block-title">数据行 JSON</div>
                <p class="db-block-desc">{{ rowJsonDesc }}</p>
              </div>
              <el-button type="primary" plain :icon="CopyDocument" @click="copyDataRowJson">复制为数据行 JSON</el-button>
            </div>
            <pre class="db-code">{{ rowJsonPreview }}</pre>
            <div class="db-code-foot">预览最多显示前 {{ PREVIEW_ROWS }} 行，复制包含全部 {{ dataRowJsonData.length }} 行。可粘贴到工作台「数据驱动 → 导入 CSV/JSON/粘贴」，或用于接口自动化数据。</div>
          </div>
        </div>

        <div class="db-use-apply">
          <div class="db-use-apply-head">
            <div>
              <div class="db-block-title">回写到当前用例</div>
              <p class="db-block-desc">
                <template v-if="activeCase">目标用例：<b>{{ activeCase.id }}</b> · {{ activeCase.title }}；{{ dataFields.length }} 个 data 字段，已映射 {{ mappedFieldCount }} 个。</template>
                <template v-else>当前没有打开的用例：请先在工作台打开用例，再写回静态数据或动态提取。</template>
              </p>
            </div>
            <el-button v-if="activeCase" size="small" text @click="mode = 'extract'">调整字段映射 →</el-button>
          </div>
          <div class="db-use-apply-row">
            <el-radio-group v-model="writeMode" class="db-write-mode">
              <el-radio value="replace" border size="small">静态写入：替换现有 {{ existingRowCount }} 行</el-radio>
              <el-radio value="append" border size="small">静态写入：追加</el-radio>
            </el-radio-group>
            <div class="db-use-apply-actions">
              <el-button type="primary" :icon="EditPen" :loading="writing === 'static'" :disabled="!canStaticWrite" @click="writeStatic">写入静态数据</el-button>
              <el-button type="primary" plain :icon="Connection" :loading="writing === 'dynamic'" :disabled="!canDynamicWrite" @click="writeDynamic">设为动态提取</el-button>
            </div>
          </div>
          <p v-if="staticBlockedReason || dynamicBlockedReason" class="db-block-reason">{{ staticBlockedReason || dynamicBlockedReason }}</p>
          <p class="db-side-hint">写入前会二次确认；store 保存后由后端归一化（已通过用例自动标记「需复测」）。回到工作台底部「数据驱动」面板查看结果，并重新运行验证；执行日志用于确认本次运行过程。</p>
          <div class="db-use-links">
            <el-button size="small" text :icon="Monitor" @click="goWorkbench">去工作台查看数据面板与执行日志 →</el-button>
          </div>
        </div>
      </template>
    </div>
  </section>
</template>

<script setup lang="ts">
import { computed, h, nextTick, ref, watch } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import {
  CircleCheck,
  Connection,
  CopyDocument,
  DataAnalysis,
  Document,
  EditPen,
  InfoFilled,
  Lock,
  Monitor,
  Search,
  Warning,
} from '@element-plus/icons-vue'
import { api } from '@/api/client'
import { useV3WorkspaceStore } from '@/stores/v3Workspace'

interface DbPreset {
  key: string
  label: string
  desc: string
  sql: string
}

interface DbResult {
  columns: string[]
  rows: Record<string, any>[]
  row_count: number
  truncated: boolean
  limit: number
  rendered_sql: string
}

type DbMode = 'query' | 'extract' | 'use'

interface CopyFallback {
  label: string
  text: string
}

interface Feedback {
  kind: 'ok' | 'warn'
  title: string
  message: string
}

const QUERY_LIMIT = 200
const PREVIEW_ROWS = 20

const MODES: Array<{ key: DbMode; no: string; name: string; hint: string }> = [
  { key: 'query', no: '01', name: '查询', hint: '只读 SQL → 结果表' },
  { key: 'extract', no: '02', name: '提取', hint: '列映射 → 当前用例数据' },
  { key: 'use', no: '03', name: '使用', hint: '断言模板 / 数据行 JSON / 写回' },
]

const PRESETS: DbPreset[] = [
  {
    key: 'unregistered',
    label: '预置未注册用户',
    desc: '从 v3_demo_seed_users 取 READY 用户，LEFT JOIN v3_demo_members 排除已注册手机号；返回 phone / idNo / name，可直接映射当前用例的 data.* 字段。',
    sql: `SELECT s.id, s.phone AS phone, s.id_no AS idNo, s.name AS name
FROM v3_demo_seed_users s
LEFT JOIN v3_demo_members m ON m.phone = s.phone
WHERE s.status = 'READY' AND m.id IS NULL
ORDER BY s.id
LIMIT 5`,
  },
  {
    key: 'members',
    label: '会员列表',
    desc: '查看 v3_demo_members 最近会员：手机号、姓名、实名状态与注册时间。',
    sql: `SELECT m.id, m.phone, m.name,
       CASE WHEN m.real_name = 1 THEN '已实名' ELSE '未实名' END AS real_name,
       m.created_at
FROM v3_demo_members m
ORDER BY m.id DESC
LIMIT 10`,
  },
  {
    key: 'orders',
    label: '订单列表',
    desc: '查看 v3_demo_orders 最近订单：订单号、会员、套餐、金额、状态与支付时间。',
    sql: `SELECT o.id, o.order_id, o.member_id, o.plan, o.amount, o.status, o.created_at, o.paid_at
FROM v3_demo_orders o
ORDER BY o.id DESC
LIMIT 10`,
  },
  {
    key: 'subscriptions',
    label: '订阅列表',
    desc: '查看 v3_demo_subscriptions 最近订阅：订阅号、会员、套餐、状态、关联订单与到期时间。',
    sql: `SELECT sub.subs_id, sub.member_id, sub.plan, sub.status, sub.order_id, sub.expires_at
FROM v3_demo_subscriptions sub
ORDER BY sub.id DESC
LIMIT 10`,
  },
  {
    key: 'coupons',
    label: '优惠券列表',
    desc: '查看 v3_demo_coupons 最近优惠券：券号、会员、关联订阅与使用状态（当前演示库可能为 0 行）。',
    sql: `SELECT c.coupon_id, c.member_id, c.subs_id, c.status, c.created_at
FROM v3_demo_coupons c
ORDER BY c.id DESC
LIMIT 10`,
  },
]

const props = defineProps<{
  projectId: number | null
  canWrite: boolean
}>()

const emit = defineEmits<{
  (e: 'go-workbench', payload: { caseId?: string }): void
}>()

const store = useV3WorkspaceStore()

const mode = ref<DbMode>('query')
const sql = ref(PRESETS[0].sql)
const executedSql = ref('')
const loading = ref(false)
const error = ref('')
const errorStatus = ref<number | null>(null)
const result = ref<DbResult | null>(null)
const mapping = ref<Record<string, string>>({})
const writeMode = ref<'replace' | 'append'>('replace')
const writing = ref<'' | 'static' | 'dynamic'>('')
const feedback = ref<Feedback | null>(null)
const manualCopy = ref<CopyFallback | null>(null)
const manualCopyRef = ref<HTMLTextAreaElement | null>(null)

const activeCase = computed(() => store.activeCase)
const dataFields = computed(() => store.dataFields)
const existingRowCount = computed(() => store.activeCase?.dataset?.rows?.length || 0)
const datasetModeLabel = computed(() => (store.activeCase?.dataset?.mode === 'dynamic' ? '运行时动态提取' : '静态数据'))
const activePreset = computed(() => PRESETS.find((p) => p.sql === sql.value)?.key || '')
const activePresetObj = computed(() => PRESETS.find((p) => p.key === activePreset.value) || null)

const dataRows = computed<Record<string, any>[]>(() => result.value?.rows || [])
const rowCount = computed(() => result.value?.row_count ?? dataRows.value.length)
const truncated = computed(() => {
  if (!result.value) return false
  if (result.value.truncated) return true
  const limit = result.value.limit || QUERY_LIMIT
  return rowCount.value >= limit || dataRows.value.length >= limit
})
const stale = computed(() => Boolean(result.value) && sql.value.trim() !== executedSql.value.trim())

const mappedFields = computed(() => {
  const cols = result.value?.columns || []
  return dataFields.value.filter((f) => Boolean(mapping.value[f]) && cols.includes(mapping.value[f]))
})
const unmappedFields = computed(() => dataFields.value.filter((f) => !mappedFields.value.includes(f)))
const mappedFieldCount = computed(() => mappedFields.value.length)
const fieldMap = computed<Record<string, string>>(() => {
  const out: Record<string, string> = {}
  mappedFields.value.forEach((f) => {
    out[f] = mapping.value[f]
  })
  return out
})
const mappedRows = computed<Record<string, any>[]>(() => {
  const cols = result.value?.columns || []
  return dataRows.value.map((r) => {
    const out: Record<string, any> = {}
    dataFields.value.forEach((f) => {
      const col = mapping.value[f]
      out[f] = col && cols.includes(col) ? (r[col] ?? '') : ''
    })
    return out
  })
})

const dataRowJsonData = computed<Record<string, any>[]>(() => {
  if (activeCase.value && dataFields.value.length && mappedFieldCount.value > 0) return mappedRows.value
  return dataRows.value
})
const rowJsonFull = computed(() => JSON.stringify(dataRowJsonData.value, null, 2))
const rowJsonPreview = computed(() => {
  const all = dataRowJsonData.value
  if (all.length <= PREVIEW_ROWS) return rowJsonFull.value
  return JSON.stringify(all.slice(0, PREVIEW_ROWS), null, 2) + '\n\n… 仅预览前 ' + PREVIEW_ROWS + ' 行，复制包含全部 ' + all.length + ' 行'
})
const rowJsonDesc = computed(() => {
  if (activeCase.value && dataFields.value.length && mappedFieldCount.value > 0) {
    return '已按当前用例 data 字段映射输出 ' + dataRowJsonData.value.length + ' 行：[{ ' + dataFields.value.join(', ') + ' }]；未映射字段为空串。'
  }
  if (activeCase.value && dataFields.value.length) {
    return '尚未配置字段映射，暂按查询结果原始列输出；在「提取」完成映射后会按 data 字段输出。'
  }
  return '按查询结果原始列输出（当前没有可用的 data 字段映射）。'
})

function sqlIdent(name: string): string {
  return /^[A-Za-z_][A-Za-z0-9_$]*$/.test(name) ? name : '"' + name.replace(/"/g, '""') + '"'
}

function sqlLiteral(value: any): string {
  if (typeof value === 'number' && Number.isFinite(value)) return String(value)
  if (typeof value === 'boolean') return value ? '1' : '0'
  return "'" + String(value).replace(/'/g, "''") + "'"
}

function sqlPredicate(column: string, value: any): string {
  const ident = sqlIdent(column)
  if (value === null || value === undefined) return ident + ' IS NULL'
  return ident + ' = ' + sqlLiteral(value)
}

const assertionSql = computed(() => {
  if (!result.value) return ''
  const base = executedSql.value.trim().replace(/;\s*$/, '')
  const indented = base.split('\n').map((line) => '  ' + line)
  const out: string[] = [
    '-- SQL 断言模板（只读）· 由公共组件页「数据库只读组件」生成',
    '-- 用法：工作台节点断言选 SQL 类型，operator=eq，expected 填期望条数，column 填 cnt。',
  ]
  if (dataRows.value.length) {
    const first = dataRows.value[0] || {}
    const cols = (result.value.columns || []).filter((c) => Object.prototype.hasOwnProperty.call(first, c))
    out.push("-- 示例值来自当前结果第 1 行；放入断言后请将示例值替换为运行期节点变量，如 '{{nodes.alias.field}}'。")
    out.push('SELECT COUNT(*) AS cnt')
    out.push('FROM (')
    out.push(...indented)
    out.push(') AS v3_assert')
    if (cols.length) {
      out.push('WHERE ' + cols.map((c) => sqlPredicate(c, first[c])).join('\n  AND ') + ';')
    } else {
      out[out.length - 1] = ') AS v3_assert;'
    }
  } else {
    out.push('-- 当前结果为空：按集合计数断言（期望 0 条则 expected=0）。')
    out.push('SELECT COUNT(*) AS cnt')
    out.push('FROM (')
    out.push(...indented)
    out.push(') AS v3_assert;')
  }
  return out.join('\n')
})

const staticBlockedReason = computed(() => {
  if (!props.canWrite) return '当前角色只读，不能写入当前用例。'
  if (!activeCase.value) return '当前没有打开的用例，请先在工作台打开用例。'
  if (!result.value) return '请先在「查询」执行只读 SQL。'
  if (stale.value) return 'SQL 已修改，当前结果已过期；请先重新执行查询。'
  if (!dataFields.value.length) return '当前用例没有 data.* 字段可映射；请先在工作台为节点引用 data 字段。'
  if (!mappedFieldCount.value) return '请先在「提取」模式至少映射一个数据字段。'
  if (!dataRows.value.length) return '查询结果为空，没有可写入的数据行。'
  return ''
})

const dynamicBlockedReason = computed(() => {
  if (!props.canWrite) return '当前角色只读，不能写入当前用例。'
  if (!activeCase.value) return '当前没有打开的用例，请先在工作台打开用例。'
  if (!result.value) return '请先在「查询」执行只读 SQL。'
  if (stale.value) return 'SQL 已修改，当前结果已过期；请先重新执行查询。'
  if (!dataFields.value.length) return '当前用例没有 data.* 字段可映射；请先在工作台为节点引用 data 字段。'
  if (!mappedFieldCount.value) return '请先在「提取」模式至少映射一个数据字段。'
  return ''
})

const canStaticWrite = computed(() => !staticBlockedReason.value && !writing.value)
const canDynamicWrite = computed(() => !dynamicBlockedReason.value && !writing.value)

function normKey(value: string): string {
  return value.replace(/[_\-\s]/g, '').toLowerCase()
}

function normalizeResult(raw: any, fallbackSql: string, limit: number): DbResult {
  const payload = raw && typeof raw === 'object' && (Array.isArray(raw.rows) || Array.isArray(raw.columns))
    ? raw
    : (raw && typeof raw === 'object' && raw.data && typeof raw.data === 'object' && (Array.isArray(raw.data.rows) || Array.isArray(raw.data.columns)) ? raw.data : (raw || {}))
  const rows: Record<string, any>[] = Array.isArray(payload.rows)
    ? payload.rows.filter((r: any) => r && typeof r === 'object' && !Array.isArray(r))
    : []
  let columns: string[] = Array.isArray(payload.columns) ? payload.columns.map((c: any) => String(c)) : []
  if (!columns.length) {
    const keys = new Set<string>()
    rows.forEach((r) => Object.keys(r).forEach((k) => keys.add(k)))
    columns = Array.from(keys)
  }
  const rowCount = typeof payload.row_count === 'number' ? payload.row_count : rows.length
  return {
    columns,
    rows,
    row_count: rowCount,
    truncated: Boolean(payload.truncated),
    limit,
    rendered_sql: String(payload.rendered_sql || fallbackSql),
  }
}

function extractError(e: any): string {
  const detail = e?.response?.data?.detail
  if (typeof detail === 'string' && detail) return detail
  if (Array.isArray(detail)) return detail.map((x: any) => x?.msg || String(x)).join('；')
  if (detail && typeof detail === 'object' && (detail as any).message) return (detail as any).message
  return e?.message || '操作失败，请稍后重试'
}

function autoMap(force = false) {
  const cols = result.value?.columns || []
  const next: Record<string, string> = {}
  dataFields.value.forEach((f) => {
    const prev = mapping.value[f]
    if (!force && prev && cols.includes(prev)) {
      next[f] = prev
      return
    }
    const exact = cols.find((c) => c === f)
    const lower = cols.find((c) => c.toLowerCase() === f.toLowerCase())
    const norm = cols.find((c) => normKey(c) === normKey(f))
    next[f] = exact || lower || norm || ''
  })
  mapping.value = next
}

function clearMapping() {
  mapping.value = {}
}

function cellText(value: any): string {
  if (value === null || value === undefined) return 'NULL'
  if (typeof value === 'object') {
    try {
      return JSON.stringify(value)
    } catch {
      return String(value)
    }
  }
  return String(value)
}

function csvCell(value: any): string {
  if (value === null || value === undefined) return ''
  const text = typeof value === 'object' ? JSON.stringify(value) : String(value)
  return /[",\r\n]/.test(text) ? '"' + text.replace(/"/g, '""') + '"' : text
}

const rowsCsv = computed(() => {
  const cols = result.value?.columns || []
  const header = cols.map((c) => csvCell(c)).join(',')
  const body = dataRows.value.map((r) => cols.map((c) => csvCell(r[c])).join(','))
  return [header, ...body].join('\r\n')
})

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
  manualCopy.value = null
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
  manualCopy.value = { label, text }
  ElMessage.warning(`浏览器未允许写入剪贴板，请在页面中手动复制${label}`)
  await nextTick()
  manualCopyRef.value?.focus()
  manualCopyRef.value?.select()
}

function selectAllText(e: Event) {
  const el = e.target as HTMLTextAreaElement | null
  el?.select()
}

function mustacheOf(name: string): string {
  return '{{' + name + '}}'
}

function copyRowsJson() {
  void copyText(JSON.stringify(dataRows.value, null, 2), '结果 JSON')
}
function copyRowsCsv() {
  void copyText(rowsCsv.value, '结果 CSV')
}
function copyCurrentSql() {
  void copyText(sql.value.trim(), 'SQL')
}
function copyAssertionSql() {
  if (stale.value) { ElMessage.warning('SQL 已修改，请先重新执行查询'); return }
  void copyText(assertionSql.value, 'SQL 断言模板')
}
function copyDataRowJson() {
  void copyText(rowJsonFull.value, '数据行 JSON')
}

function applyPreset(preset: DbPreset) {
  sql.value = preset.sql
  error.value = ''
  errorStatus.value = null
  result.value = null
  executedSql.value = ''
  feedback.value = null
  manualCopy.value = null
}

function onSqlInput() {
  if (error.value) {
    error.value = ''
    errorStatus.value = null
  }
}

async function runQuery() {
  if (loading.value) return
  if (!props.projectId) { error.value = '请先选择项目'; return }
  if (!props.canWrite) { error.value = '当前账号为只读角色，不能执行数据库只读查询（需要 tester 及以上角色）。'; errorStatus.value = null; return }
  const text = sql.value.trim()
  if (!text) { error.value = '请填写只读 SQL'; errorStatus.value = null; return }
  if (text.length > 4000) { error.value = 'SQL 过长：后端仅允许最多 4000 字符。'; errorStatus.value = null; return }
  loading.value = true
  error.value = ''
  errorStatus.value = null
  feedback.value = null
  manualCopy.value = null
  try {
    const res = await api.previewV3Db(props.projectId, { sql: text, limit: QUERY_LIMIT })
    const normalized = normalizeResult(res?.data, text, QUERY_LIMIT)
    result.value = normalized
    executedSql.value = text
    autoMap(true)
    ElMessage.success(`只读查询成功：${normalized.row_count} 行 · ${normalized.columns.length} 列`)
  } catch (e: any) {
    result.value = null
    executedSql.value = ''
    error.value = extractError(e)
    errorStatus.value = e?.response?.status ?? null
  } finally {
    loading.value = false
  }
}

function goWorkbench() {
  emit('go-workbench', activeCase.value ? { caseId: activeCase.value.id } : {})
}

function confirmLines(lines: string[]) {
  return h('div', { style: 'display:flex;flex-direction:column;gap:6px;font-size:13px;line-height:1.65;max-height:56vh;overflow:auto;' }, lines.map((line) => h('p', { style: 'margin:0;' }, line)))
}

async function writeStatic() {
  if (staticBlockedReason.value || writing.value) {
    if (staticBlockedReason.value) ElMessage.warning(staticBlockedReason.value)
    return
  }
  const target = activeCase.value
  if (!target) return
  const targetId = target.id
  const replace = writeMode.value === 'replace'
  const addCount = mappedRows.value.length
  const existing = existingRowCount.value
  const rowsAfter = replace ? addCount : existing + addCount
  const mapText = dataFields.value.map((f) => (mapping.value[f] ? `${f} ← ${mapping.value[f]}` : `${f}（未映射）`)).join('、')
  const lines: string[] = [
    `目标用例：${targetId} · ${target.title}`,
    replace ? `写入方式：替换现有 ${existing} 行 → 写入本次查询结果 ${addCount} 行。` : `写入方式：追加到现有 ${existing} 行 → 追加 ${addCount} 行，完成后共 ${rowsAfter} 行。`,
    `字段映射：${mapText || '—'}`,
    '将调用 store 写入当前用例 dataset.rows（source_mode=db_static，mode=static）并立即保存；仅修改当前用例，不改动其他用例。',
  ]
  if (target.dataset?.mode === 'dynamic') lines.push('当前为「运行时动态提取」，写入后数据模式会切换为「静态数据」；原动态提取配置保留在 extraction 中。')
  if (unmappedFields.value.length) lines.push(`未映射字段（${unmappedFields.value.join('、')}）会补为空字符串，运行时可能缺少取值。`)
  if (replace && existing > 0) lines.push(`替换会移除当前用例原有的 ${existing} 行静态数据，请确认已不再需要或已做好备份。`)
  lines.push('若该用例此前已通过，后端保存归一化会自动标记「需复测」，请回工作台重新运行验证。')
  try {
    await ElMessageBox.confirm(confirmLines(lines), replace ? '确认替换静态数据' : '确认追加静态数据', {
      confirmButtonText: replace ? '确认替换并保存' : '确认追加并保存',
      cancelButtonText: '取消',
      type: replace ? 'warning' : 'info',
    })
  } catch {
    return
  }
  if (store.activeCaseId !== targetId) {
    ElMessage.warning('当前用例已切换，已取消写入，请重新确认目标用例。')
    return
  }
  writing.value = 'static'
  feedback.value = null
  manualCopy.value = null
  try {
    const added = store.applyExtractedRows(mappedRows.value, replace, 'db_static')
    if (!replace && added) {
      const rows = store.activeCase?.dataset?.rows || []
      const start = Math.max(rows.length - added, 0)
      for (let i = start; i < rows.length; i += 1) {
        store.updateRow(rows[i].id, { label: `第 ${i + 1} 组` }, false)
      }
    }
    store.updateDataset({ extraction: { sql: executedSql.value.trim(), field_map: { ...fieldMap.value } } })
    await store.saveNow()
    const c = store.activeCase
    const retest = Boolean(c?.needs_retest)
    const after = c?.dataset?.rows?.length ?? rowsAfter
    const title = replace ? '已替换当前用例静态数据' : '已追加当前用例静态数据'
    const message = `写入 ${added} 行，当前共 ${after} 行；数据模式为静态数据${retest ? '；后端已标记「需复测」' : ''}。已调用 store 保存并同步后端归一化结果。`
    feedback.value = { kind: 'ok', title, message }
    ElMessage.success(`${title}：${added} 行${retest ? '；已标记需复测' : ''}`)
  } catch (e: any) {
    const detail = extractError(e)
    feedback.value = { kind: 'warn', title: '已写入本地草稿，但保存失败', message: `${detail}。改动仍保留在当前页面内存中；请勿刷新，稍后重试或到工作台手动保存。` }
    ElMessage.error('写入本地草稿成功，但保存失败：' + detail)
  } finally {
    writing.value = ''
  }
}

async function writeDynamic() {
  if (dynamicBlockedReason.value || writing.value) {
    if (dynamicBlockedReason.value) ElMessage.warning(dynamicBlockedReason.value)
    return
  }
  const target = activeCase.value
  if (!target) return
  const targetId = target.id
  const map = fieldMap.value
  const mappedCount = Object.keys(map).length
  const mapText = Object.entries(map).map(([f, c]) => `${f} ← ${c}`).join('、')
  const lines: string[] = [
    `目标用例：${targetId} · ${target.title}`,
    `写入方式：设为「运行时动态提取」（dataset.mode=dynamic、source_mode=db_dynamic），保存只读 SQL 与 ${mappedCount} 个字段映射。`,
    `字段映射：${mapText || '—'}`,
    '将调用 store.setDynamicExtraction 并立即保存；只修改当前用例。每次批量运行时重新执行只读 SQL 取数，并把当次结果固化到 Run 快照。',
  ]
  if (target.dataset?.mode === 'dynamic') lines.push('当前已是动态提取模式：本次会覆盖原有提取 SQL 与字段映射。')
  if (target.dataset?.mode !== 'dynamic' && existingRowCount.value > 0) lines.push(`当前静态数据行（${existingRowCount.value} 行）会保留，但切换为动态提取后不再生效。`)
  if (unmappedFields.value.length) lines.push(`未映射字段（${unmappedFields.value.join('、')}）不会写入 field_map，运行时可能因缺少 data.* 变量而失败。`)
  lines.push('若该用例此前已通过，后端保存归一化会自动标记「需复测」，请回工作台批量运行验证。')
  try {
    await ElMessageBox.confirm(confirmLines(lines), '确认设为运行时动态提取', {
      confirmButtonText: '确认保存动态提取',
      cancelButtonText: '取消',
      type: 'info',
    })
  } catch {
    return
  }
  if (store.activeCaseId !== targetId) {
    ElMessage.warning('当前用例已切换，已取消写入，请重新确认目标用例。')
    return
  }
  writing.value = 'dynamic'
  feedback.value = null
  manualCopy.value = null
  try {
    store.setDynamicExtraction(executedSql.value.trim(), { ...map })
    await store.saveNow()
    const c = store.activeCase
    const retest = Boolean(c?.needs_retest)
    const message = `模式 dynamic；已保存只读 SQL（${executedSql.value.trim().length} 字符）与 ${mappedCount} 个字段映射；原静态数据 ${c?.dataset?.rows?.length || 0} 行保留${retest ? '；后端已标记「需复测」' : ''}。每次批量运行将实时取数。`
    feedback.value = { kind: 'ok', title: '已设为运行时动态提取', message }
    ElMessage.success(`已设为动态提取：${mappedCount} 个字段映射${retest ? '；已标记需复测' : ''}`)
  } catch (e: any) {
    const detail = extractError(e)
    feedback.value = { kind: 'warn', title: '动态提取配置已写入本地草稿，但保存失败', message: `${detail}。改动仍保留在当前页面内存中；请勿刷新，稍后重试或到工作台手动保存。` }
    ElMessage.error('写入本地草稿成功，但保存失败：' + detail)
  } finally {
    writing.value = ''
  }
}

watch(
  () => store.activeCaseId,
  (cid, prev) => {
    if (cid === prev) return
    feedback.value = null
    manualCopy.value = null
    if (result.value) autoMap(true)
    else mapping.value = {}
  },
)
watch(
  () => dataFields.value.join('\u0001'),
  () => {
    if (result.value) autoMap(false)
    else mapping.value = {}
  },
)
</script>

<style scoped>
.v3-db {
  --db-mono: 'JetBrains Mono', Consolas, Monaco, monospace;
  border: 1px solid var(--qa-border);
  border-radius: 16px;
  background: var(--qa-surface);
  box-shadow: var(--qa-shadow-sm);
  padding: 20px 22px 22px;
}

.db-head {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 14px;
  flex-wrap: wrap;
  margin-bottom: 12px;
}
.db-head-main { flex: 1 1 520px; min-width: 0; }
.db-kicker {
  display: flex;
  align-items: center;
  gap: 7px;
  flex-wrap: wrap;
  font-size: 11px;
  color: var(--qa-muted);
  letter-spacing: 0.04em;
  margin-bottom: 6px;
}
.db-ready-pill {
  color: #047857;
  background: rgba(16, 185, 129, 0.12);
  border: 1px solid rgba(16, 185, 129, 0.28);
  padding: 1px 7px;
  border-radius: 999px;
  font-size: 10px;
  font-weight: 800;
  letter-spacing: 0.08em;
}
.db-key {
  color: var(--el-color-primary);
  background: var(--el-color-primary-light-9);
  border: 1px solid var(--el-color-primary-light-8);
  padding: 1px 6px;
  border-radius: 5px;
  font-family: var(--db-mono);
  font-size: 11px;
}
.db-title {
  margin: 0;
  display: flex;
  align-items: baseline;
  gap: 8px;
  flex-wrap: wrap;
  font-size: 17px;
  font-weight: 700;
  letter-spacing: -0.01em;
  color: var(--qa-text);
}
.db-title-sub {
  font-size: 12px;
  font-weight: 600;
  color: var(--qa-muted);
  letter-spacing: 0.02em;
}
.db-desc {
  margin: 5px 0 0;
  max-width: 800px;
  font-size: 12.5px;
  line-height: 1.7;
  color: var(--qa-muted);
}
.db-desc code,
.db-inline-warn code,
.db-block-desc code,
.db-code-foot code {
  font-family: var(--db-mono);
  font-size: 11px;
  color: var(--qa-text);
  background: var(--qa-surface-subtle);
  border: 1px solid var(--qa-border);
  border-radius: 4px;
  padding: 0 4px;
}
.db-guard-chip {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  padding: 5px 10px;
  border-radius: 999px;
  font-size: 11.5px;
  font-weight: 600;
  color: #047857;
  background: rgba(16, 185, 129, 0.08);
  border: 1px solid rgba(16, 185, 129, 0.22);
  white-space: nowrap;
}
.db-banner {
  display: flex;
  align-items: flex-start;
  gap: 8px;
  padding: 9px 12px;
  border-radius: 10px;
  font-size: 12px;
  line-height: 1.6;
  margin-bottom: 10px;
}
.db-banner.warn {
  background: rgba(245, 158, 11, 0.08);
  border: 1px solid rgba(245, 158, 11, 0.25);
  color: #92400e;
}
.db-banner .el-icon { margin-top: 2px; flex-shrink: 0; }

.db-target {
  display: flex;
  align-items: center;
  gap: 7px;
  flex-wrap: wrap;
  padding: 9px 11px;
  border-radius: 10px;
  background: var(--qa-surface-subtle);
  border: 1px solid var(--qa-border);
  font-size: 12px;
  color: var(--qa-text);
  margin-bottom: 12px;
}
.db-target.empty { color: var(--qa-muted); }
.db-target-label { font-size: 11px; font-weight: 700; color: var(--qa-muted); }
.db-target-id {
  font-family: var(--db-mono);
  font-size: 11.5px;
  font-weight: 700;
  color: var(--el-color-primary);
  background: var(--el-color-primary-light-9);
  padding: 1px 6px;
  border-radius: 5px;
}
.db-target-title {
  font-weight: 600;
  max-width: 340px;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}
.db-target-tag {
  font-size: 11px;
  color: var(--qa-muted);
  background: var(--qa-surface);
  border: 1px solid var(--qa-border);
  padding: 1px 7px;
  border-radius: 999px;
  white-space: nowrap;
}
.db-target-grow { flex: 1 1 auto; }
.db-target-empty-text { line-height: 1.6; }

.db-modes {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 8px;
  margin-bottom: 12px;
}
.db-mode-btn {
  display: flex;
  align-items: center;
  gap: 9px;
  text-align: left;
  padding: 9px 11px;
  border-radius: 11px;
  border: 1px solid var(--qa-border);
  background: var(--qa-surface);
  cursor: pointer;
  font-family: inherit;
  color: var(--qa-text);
  transition: border-color 0.15s ease, background 0.15s ease, box-shadow 0.15s ease;
}
.db-mode-btn:hover {
  border-color: rgba(99, 102, 241, 0.45);
  background: var(--qa-surface-subtle);
}
.db-mode-btn.active {
  border-color: rgba(99, 102, 241, 0.65);
  background: linear-gradient(135deg, rgba(99, 102, 241, 0.11), rgba(99, 102, 241, 0.03));
  box-shadow: 0 0 0 2px rgba(99, 102, 241, 0.1);
}
.db-mode-no {
  width: 26px;
  height: 26px;
  border-radius: 8px;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  font-size: 10.5px;
  font-weight: 800;
  color: var(--qa-muted);
  background: var(--qa-surface-subtle);
  border: 1px solid var(--qa-border);
  flex-shrink: 0;
  font-variant-numeric: tabular-nums;
}
.db-mode-btn.active .db-mode-no {
  background: #4f46e5;
  border-color: #4f46e5;
  color: #fff;
}
.db-mode-text { display: flex; flex-direction: column; gap: 1px; min-width: 0; }
.db-mode-name { font-size: 13px; font-weight: 700; }
.db-mode-hint {
  font-size: 11px;
  color: var(--qa-muted);
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.db-feedback {
  display: flex;
  align-items: flex-start;
  gap: 8px;
  flex-wrap: wrap;
  padding: 10px 12px;
  margin-bottom: 11px;
  border-radius: 11px;
  border: 1px solid rgba(16, 185, 129, 0.3);
  background: rgba(16, 185, 129, 0.07);
  color: #065f46;
}
.db-feedback.warn {
  border-color: rgba(245, 158, 11, 0.35);
  background: rgba(245, 158, 11, 0.08);
  color: #92400e;
}
.db-feedback > .el-icon { margin-top: 2px; font-size: 16px; flex-shrink: 0; }
.db-feedback-body { flex: 1 1 280px; min-width: 0; }
.db-feedback-title { font-size: 12.5px; font-weight: 700; }
.db-feedback-text { font-size: 11.5px; line-height: 1.65; margin-top: 2px; word-break: break-word; }

.db-manual-copy {
  margin-bottom: 11px;
  padding: 10px 12px;
  border-radius: 11px;
  border: 1px solid rgba(245, 158, 11, 0.35);
  background: rgba(245, 158, 11, 0.08);
}
.db-manual-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  flex-wrap: wrap;
  font-size: 12px;
  color: #92400e;
  margin-bottom: 6px;
}
.db-manual-head > span { display: inline-flex; align-items: center; gap: 5px; }
.db-manual-text {
  width: 100%;
  font-family: var(--db-mono);
  font-size: 11.5px;
  line-height: 1.55;
  border-radius: 8px;
  border: 1px solid var(--qa-border);
  background: var(--qa-surface);
  color: var(--qa-text);
  padding: 8px 9px;
  resize: vertical;
}

.db-label {
  font-size: 11px;
  font-weight: 700;
  letter-spacing: 0.06em;
  color: var(--qa-muted);
  text-transform: uppercase;
  white-space: nowrap;
}
.db-preset-row {
  display: flex;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
  margin-bottom: 7px;
}
.db-preset-chips { display: flex; gap: 6px; flex-wrap: wrap; }
.db-chip {
  border: 1px solid var(--qa-border);
  background: var(--qa-surface-subtle);
  color: var(--qa-text);
  border-radius: 999px;
  padding: 4px 11px;
  font-size: 12px;
  cursor: pointer;
  font-family: inherit;
  transition: all 0.15s ease;
}
.db-chip:hover { border-color: rgba(99, 102, 241, 0.5); color: var(--el-color-primary); }
.db-chip.active {
  background: var(--el-color-primary-light-9);
  border-color: var(--el-color-primary-light-5);
  color: var(--el-color-primary);
  font-weight: 600;
}
.db-preset-desc {
  display: flex;
  align-items: flex-start;
  gap: 5px;
  font-size: 12px;
  line-height: 1.6;
  color: var(--qa-muted);
  margin-bottom: 10px;
}
.db-preset-desc .el-icon { margin-top: 3px; flex-shrink: 0; }

.db-sql-wrap {
  border: 1px solid var(--qa-border);
  border-radius: 12px;
  background: var(--qa-surface-subtle);
  overflow: hidden;
  margin-bottom: 10px;
}
.db-sql-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  flex-wrap: wrap;
  padding: 8px 12px 0;
}
.db-sql-table-hint {
  font-size: 11px;
  color: var(--qa-muted);
  font-family: var(--db-mono);
  word-break: break-word;
}
.db-sql-input {
  display: block;
  width: 100%;
  border: 0;
  outline: none;
  resize: vertical;
  background: transparent;
  color: var(--qa-text);
  padding: 8px 12px 10px;
  font-family: var(--db-mono);
  font-size: 12.5px;
  line-height: 1.65;
  min-height: 132px;
  tab-size: 2;
}
.db-sql-input::placeholder { color: var(--qa-muted); opacity: 0.7; }
.db-sql-input:focus { box-shadow: inset 0 0 0 2px rgba(99, 102, 241, 0.18); }
.db-sql-foot {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  flex-wrap: wrap;
  padding: 7px 12px 8px;
  border-top: 1px dashed var(--qa-border);
  font-size: 11px;
  color: var(--qa-muted);
}
.db-guard-note { display: inline-flex; align-items: center; gap: 5px; }
.db-shortcut { font-family: var(--db-mono); font-size: 10.5px; opacity: 0.85; white-space: nowrap; }

.db-run-row { display: flex; align-items: center; gap: 8px; flex-wrap: wrap; margin-bottom: 10px; }
.db-run-hint { font-size: 11.5px; color: var(--qa-muted); }
.db-run-grow { flex: 1 1 auto; }
.v3-db :deep(.el-button + .el-button) { margin-left: 0; }

.db-error {
  display: flex;
  align-items: flex-start;
  gap: 9px;
  padding: 11px 13px;
  border-radius: 11px;
  background: rgba(220, 38, 38, 0.06);
  border: 1px solid rgba(220, 38, 38, 0.25);
  margin-bottom: 11px;
  color: #991b1b;
}
.db-error > .el-icon { margin-top: 2px; font-size: 16px; flex-shrink: 0; }
.db-error-body { min-width: 0; flex: 1; }
.db-error-title {
  display: flex;
  align-items: center;
  gap: 7px;
  flex-wrap: wrap;
  font-size: 12.5px;
  font-weight: 700;
}
.db-error-code {
  font-size: 10.5px;
  font-weight: 700;
  padding: 1px 6px;
  border-radius: 999px;
  background: rgba(220, 38, 38, 0.12);
  border: 1px solid rgba(220, 38, 38, 0.24);
}
.db-error-detail {
  margin-top: 4px;
  font-size: 12.5px;
  line-height: 1.65;
  white-space: pre-wrap;
  word-break: break-word;
}
.db-error-hint { margin-top: 4px; font-size: 11px; line-height: 1.6; opacity: 0.78; }

.db-result {
  border: 1px solid var(--qa-border);
  border-radius: 12px;
  overflow: hidden;
  background: var(--qa-surface);
}
.db-result-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  flex-wrap: wrap;
  padding: 9px 12px;
  border-bottom: 1px solid var(--qa-border);
  background: var(--qa-surface-subtle);
}
.db-result-meta { display: flex; align-items: center; gap: 7px; flex-wrap: wrap; }
.db-result-title { font-size: 12.5px; font-weight: 700; color: var(--qa-text); }
.db-stat { font-size: 11.5px; color: var(--qa-muted); }
.db-stat b { color: var(--qa-text); font-size: 12.5px; }
.db-stale-chip {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  font-size: 11px;
  color: #b45309;
  background: rgba(245, 158, 11, 0.1);
  border: 1px solid rgba(245, 158, 11, 0.28);
  padding: 1px 7px;
  border-radius: 999px;
}
.db-result-note { font-size: 11px; color: var(--qa-muted); }
.db-truncated {
  display: flex;
  align-items: flex-start;
  gap: 6px;
  padding: 7px 12px;
  font-size: 11.5px;
  line-height: 1.6;
  color: #92400e;
  background: rgba(245, 158, 11, 0.08);
  border-bottom: 1px solid rgba(245, 158, 11, 0.2);
}
.db-stale-note {
  display: flex;
  align-items: center;
  gap: 6px;
  padding: 7px 12px;
  font-size: 11.5px;
  line-height: 1.6;
  color: #92400e;
  background: rgba(245, 158, 11, 0.06);
  border-bottom: 1px solid rgba(245, 158, 11, 0.16);
}
.db-table-wrap { max-height: 330px; overflow: auto; }
.db-table { width: 100%; border-collapse: separate; border-spacing: 0; font-size: 12px; }
.db-table thead th {
  position: sticky;
  top: 0;
  z-index: 1;
  text-align: left;
  padding: 7px 10px;
  background: var(--qa-surface-subtle);
  color: var(--qa-muted);
  font-weight: 700;
  font-size: 11px;
  white-space: nowrap;
  border-bottom: 1px solid var(--qa-border);
}
.db-table td {
  padding: 6px 10px;
  border-bottom: 1px solid var(--qa-border);
  color: var(--qa-text);
  white-space: nowrap;
  max-width: 320px;
  overflow: hidden;
  text-overflow: ellipsis;
  vertical-align: top;
}
.db-table tbody tr:last-child td { border-bottom: 0; }
.db-table tbody tr:hover td { background: var(--qa-surface-subtle); }
.db-table td.null { color: var(--qa-muted); font-style: italic; }
.db-table td.db-idx,
.db-table th.db-idx {
  width: 38px;
  text-align: right;
  color: var(--qa-muted);
  font-variant-numeric: tabular-nums;
  font-size: 11px;
  padding-right: 6px;
}
.db-col-name { font-family: var(--db-mono); color: var(--qa-text); }
.db-empty-result {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 4px;
  padding: 22px 14px;
  color: var(--qa-muted);
  font-size: 12.5px;
  text-align: center;
}
.db-empty-result > div { font-weight: 600; color: var(--qa-text); }
.db-empty-result span { font-size: 11.5px; line-height: 1.6; }
.db-result-foot {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  flex-wrap: wrap;
  padding: 9px 12px;
  border-top: 1px dashed var(--qa-border);
  font-size: 11.5px;
  line-height: 1.6;
  color: var(--qa-muted);
}
.db-result-actions { display: flex; gap: 6px; flex-wrap: wrap; }

.db-need-query {
  display: flex;
  align-items: center;
  gap: 12px;
  flex-wrap: wrap;
  padding: 18px 16px;
  border: 1px dashed var(--qa-border);
  border-radius: 12px;
  background: var(--qa-surface-subtle);
  color: var(--qa-muted);
}
.db-need-query > .el-icon { flex-shrink: 0; }
.db-need-query > div { flex: 1 1 260px; min-width: 0; }
.db-need-title { font-size: 13px; font-weight: 700; color: var(--qa-text); margin-bottom: 2px; }
.db-need-query p { margin: 0; font-size: 12px; line-height: 1.65; }

.db-extract-grid {
  display: grid;
  grid-template-columns: minmax(0, 1.35fr) minmax(270px, 1fr);
  gap: 14px;
  align-items: start;
}
.db-extract-main { min-width: 0; }
.db-block-head {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 10px;
  flex-wrap: wrap;
  margin-bottom: 9px;
}
.db-block-title { font-size: 13.5px; font-weight: 700; color: var(--qa-text); }
.db-block-title span { margin-left: 6px; font-size: 11px; font-weight: 600; color: var(--qa-muted); }
.db-block-desc { margin: 4px 0 0; font-size: 12px; line-height: 1.65; color: var(--qa-muted); }
.db-block-actions { display: flex; gap: 6px; flex-wrap: wrap; }
.db-inline-warn {
  display: flex;
  align-items: flex-start;
  gap: 7px;
  padding: 9px 11px;
  border-radius: 10px;
  font-size: 12px;
  line-height: 1.65;
  margin-bottom: 9px;
  background: rgba(245, 158, 11, 0.07);
  border: 1px solid rgba(245, 158, 11, 0.25);
  color: #92400e;
}
.db-inline-warn > .el-icon { margin-top: 3px; flex-shrink: 0; }
.db-inline-warn > div { min-width: 0; }
.db-map-list { display: flex; flex-direction: column; gap: 6px; }
.db-map-row {
  display: flex;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
  padding: 7px 10px;
  border: 1px solid var(--qa-border);
  border-radius: 10px;
  background: var(--qa-surface-subtle);
}
.db-map-target { display: flex; align-items: center; gap: 6px; min-width: 170px; flex: 0 1 auto; }
.db-map-field {
  font-family: var(--db-mono);
  font-size: 12px;
  font-weight: 700;
  color: var(--qa-text);
  background: var(--qa-surface);
  border: 1px solid var(--qa-border);
  padding: 2px 7px;
  border-radius: 6px;
}
.db-map-mustache { font-family: var(--db-mono); font-size: 10.5px; color: var(--qa-muted); }
.db-map-arrow { color: var(--qa-muted); font-size: 12px; }
.db-map-select { width: 190px; flex: 0 1 190px; }
.db-map-state {
  font-size: 10.5px;
  font-weight: 600;
  color: var(--qa-muted);
  margin-left: auto;
  padding: 1px 7px;
  border-radius: 999px;
  background: var(--qa-surface);
  border: 1px solid var(--qa-border);
  white-space: nowrap;
}
.db-map-state.on { color: #047857; background: rgba(16, 185, 129, 0.1); border-color: rgba(16, 185, 129, 0.25); }
.db-map-warn {
  display: flex;
  align-items: flex-start;
  gap: 6px;
  margin-top: 7px;
  font-size: 11.5px;
  line-height: 1.65;
  color: #b45309;
}
.db-map-warn .el-icon { margin-top: 3px; flex-shrink: 0; }
.db-extract-side { display: flex; flex-direction: column; gap: 10px; min-width: 0; }
.db-side-card {
  border: 1px solid var(--qa-border);
  border-radius: 12px;
  background: var(--qa-surface-subtle);
  padding: 12px 13px;
}
.db-side-title { font-size: 13px; font-weight: 700; color: var(--qa-text); margin-bottom: 4px; }
.db-side-desc { margin: 0 0 8px; font-size: 12px; line-height: 1.65; color: var(--qa-muted); }
.db-side-desc b { color: var(--qa-text); }
.db-side-list { margin: 0 0 8px; padding-left: 16px; font-size: 11.5px; line-height: 1.75; color: var(--qa-muted); }
.db-write-mode { display: flex; flex-wrap: wrap; gap: 6px; margin-bottom: 9px; }
.db-write-mode :deep(.el-radio) { margin-right: 0; height: auto; padding: 5px 9px; }
.db-write-mode :deep(.el-radio__label) { font-size: 11.5px; white-space: normal; line-height: 1.5; }
.db-side-actions { display: flex; gap: 6px; flex-wrap: wrap; }
.db-block-reason { margin: 7px 0 0; font-size: 11.5px; line-height: 1.6; color: #b45309; }
.db-side-hint { margin: 8px 0 0; font-size: 11px; line-height: 1.65; color: var(--qa-muted); }

.db-use-grid { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 12px; margin-bottom: 12px; }
.db-use-card {
  border: 1px solid var(--qa-border);
  border-radius: 12px;
  background: var(--qa-surface-subtle);
  padding: 12px 13px;
  min-width: 0;
}
.db-code {
  margin: 0;
  padding: 10px 11px;
  border-radius: 9px;
  background: #0b1120;
  border: 1px solid #1e293b;
  color: #e2e8f0;
  font-family: var(--db-mono);
  font-size: 11.5px;
  line-height: 1.6;
  overflow: auto;
  max-height: 270px;
  white-space: pre;
  tab-size: 2;
}
.db-code-foot { margin-top: 6px; font-size: 11px; line-height: 1.65; color: var(--qa-muted); }
.db-use-apply {
  border: 1px solid var(--qa-border);
  border-radius: 12px;
  background: var(--qa-surface);
  padding: 12px 13px;
}
.db-use-apply-head {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 10px;
  flex-wrap: wrap;
  margin-bottom: 8px;
}
.db-use-apply-head > div { flex: 1 1 320px; min-width: 0; }
.db-use-apply-row {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
  flex-wrap: wrap;
  margin-bottom: 5px;
}
.db-use-apply-actions { display: flex; gap: 6px; flex-wrap: wrap; }
.db-use-links { margin-top: 7px; display: flex; justify-content: flex-end; }

/* dark mode */
html.dark .db-ready-pill,
html.dark .db-guard-chip {
  color: #6ee7b7;
  background: rgba(6, 95, 70, 0.24);
  border-color: rgba(52, 211, 153, 0.3);
}
html.dark .db-key,
html.dark .db-target-id {
  color: #c7d2fe;
  background: rgba(79, 70, 229, 0.24);
  border: 1px solid rgba(129, 140, 248, 0.32);
}
html.dark .db-banner.warn,
html.dark .db-inline-warn {
  color: #fcd34d;
  background: rgba(180, 83, 9, 0.15);
  border-color: rgba(251, 191, 36, 0.25);
}
html.dark .db-feedback {
  color: #6ee7b7;
  background: rgba(6, 95, 70, 0.24);
  border-color: rgba(52, 211, 153, 0.3);
}
html.dark .db-feedback.warn {
  color: #fcd34d;
  background: rgba(180, 83, 9, 0.17);
  border-color: rgba(251, 191, 36, 0.3);
}
html.dark .db-manual-head { color: #fcd34d; }
html.dark .db-chip.active {
  color: #c7d2fe;
  background: rgba(79, 70, 229, 0.22);
  border-color: rgba(129, 140, 248, 0.5);
}
html.dark .db-error {
  color: #fca5a5;
  background: rgba(185, 28, 28, 0.15);
  border-color: rgba(248, 113, 113, 0.32);
}
html.dark .db-stale-chip,
html.dark .db-truncated,
html.dark .db-stale-note,
html.dark .db-map-warn,
html.dark .db-block-reason { color: #fcd34d; }
html.dark .db-map-state.on { color: #6ee7b7; }
html.dark .db-mode-btn.active {
  border-color: rgba(129, 140, 248, 0.6);
  background: linear-gradient(135deg, rgba(99, 102, 241, 0.2), rgba(99, 102, 241, 0.05));
}
html.dark .db-code { border-color: #273449; }

@media (max-width: 980px) {
  .db-extract-grid { grid-template-columns: 1fr; }
  .db-use-grid { grid-template-columns: 1fr; }
}
@media (max-width: 640px) {
  .v3-db { padding: 14px 12px 16px; border-radius: 13px; }
  .db-head { flex-direction: column; }
  .db-guard-chip { white-space: normal; }
  .db-modes { grid-template-columns: 1fr; }
  .db-target-title { max-width: 100%; white-space: normal; }
  .db-map-target { min-width: 0; }
  .db-map-select { flex: 1 1 160px; width: auto; }
  .db-map-state { margin-left: 0; }
  .db-run-row :deep(.el-button) { flex: 1 1 auto; }
  .db-sql-table-hint { font-size: 10.5px; }
}
</style>
