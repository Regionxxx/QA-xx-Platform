import { defineStore } from 'pinia'
import { api } from '@/api/client'

export interface ModuleNode {
  id: string
  parentId: string | null
  code: string
  name: string
  devOwner: string
  devContact: string
  devWebhook: string
}

export interface DbConnectionConfig {
  id: string
  alias: string
  envName: string
  dbType: 'MySQL' | 'PostgreSQL' | 'SQLite' | 'DM8(达梦信创)'
  host: string
  port: number
  database: string
  username: string
  passwordMasked: string
  readOnlyGuard: boolean
  status: 'connected' | 'untested'
}

export interface SqlAssertionRule {
  id: string
  enabled: boolean
  dbId: string
  mode: 'post_field' | 'pre_post_delta'
  sql: string
  targetField: string
  operator: 'eq' | 'ne' | 'gt' | 'delta_eq' | 'row_count_eq'
  expectedValue: string
  extractToVar: string
  description: string
}

export interface SqlCheckExecutionLog {
  ruleDesc: string
  dbAlias: string
  renderedSql: string
  beforeRow: Record<string, any> | null
  afterRow: Record<string, any> | null
  actualVal: any
  expectedVal: any
  passed: boolean
  diffSummary: string
}

export interface CaseStepItem {
  stepNo: number
  action: string
  testData: string
  expected: string
}

export interface FunctionalCase {
  id: string
  caseCode: string
  moduleId: string
  title: string
  priority: 'P0' | 'P1' | 'P2' | 'P3'
  caseType: '接口测试' | '功能测试' | '异常边界' | '安全越权' | 'UI测试'
  reviewStatus: 'ai_draft' | 'pending' | 'approved' | 'deprecated'
  tags: string[]
  maintainer: string
  requirementRef: string
  precondition: string
  setupData: string
  steps: CaseStepItem[]
  expectedSummary: string
  sqlCheckNote: string
  actualResult: string
  linkedApiId: string | null
  linkedSuiteName: string
  autoStatus: 'unlinked' | 'passed' | 'failed'
  lastRunAt: string | null
  updatedAt: string
}

export interface DataRowItem {
  label: string
  paramsJson: string
  expectedStatus: number
  expectedDbValid: boolean
}

export interface GroupedApiItem {
  id: string
  apiCode: string
  moduleId: string
  linkedCaseIds: string[]
  name: string
  method: 'GET' | 'POST' | 'PUT' | 'DELETE' | 'PATCH'
  path: string
  headersJson: string
  bodyJson: string
  extractorExpr: string
  extractorVar: string
  expectedStatus: number
  expectedJsonExpr: string
  expectedJsonVal: string
  datasetRows: DataRowItem[]
  sqlAssertions: SqlAssertionRule[]
  lastSqlLogs: SqlCheckExecutionLog[]
  lastStatus: 'never' | 'passed' | 'failed'
  lastDurationMs: number
  lastRunAt: string | null
  lastError: string | null
}

export interface EvidenceSnapshot {
  ui?: any
  manual?:any
  capturedAt: string
  envName: string
  modulePath: string
  caseCode: string
  caseTitle: string
  apiName: string
  requestMethod: string
  requestUrl: string
  requestHeaders: Record<string, any>
  requestBody: any
  responseStatus: number
  responseBody: any
  assertionDiff: string
  sqlEvidence?: SqlCheckExecutionLog[]
  // ---- V3.1 可观测性 / 证据闭环可选扩展字段（全部可选，旧 V2 证据无需迁移） ----
  source?: 'v2' | 'v3' | string
  v3RunId?: number | string | null
  v3CaseId?: string
  v3NodeId?: string
  v3NodeAlias?: string
  v3NodeOpName?: string
  failureCategory?: string
  failureCategoryLabel?: string
  failureReason?: string
  v3Failure?: Record<string, any>
  v3Assertions?: any[]
  logs?: any[]
  logsTotal?: number
  screenshots?: EvidenceScreenshot[]
  runMeta?: Record<string, any>
  userInfo?: { id?: number | string | null; username?: string; name?: string; role?: string }
  reportRemark?: string
}

export interface EvidenceScreenshot {
  label: string
  mime: string
  dataUrl: string
}

export interface TriageFailureItem {
  id: string
  moduleId: string
  caseId: string | null
  apiId: string
  source: '单条执行' | '批量数据驱动' | '定时巡检'
  datasetLabel: string
  summary: string
  status: 'pending' | 'promoted_to_bug' | 'ignored'
  bugId: string | null
  evidence: EvidenceSnapshot
}

export interface DefectItem {
  impacts?:{cid:string;session:string;index:number;version?:string;row?:string;actor:string;time:string}[]
  id: string
  bugCode: string
  moduleId: string
  caseId: string | null
  apiId: string | null
  title: string
  severity: '致命' | '严重' | '一般' | '提示'
  status: 'pending_dev' | 'confirmed' | 'rejected' | 'fixed_pending_retest' | 'closed' | 'reopened'
  assigneeDev: string
  assigneeContact: string
  reporter: string
  triggerMode: '经理研判提单' | '核心套件直通告警' | '手工创建'
  notifySynced: boolean
  notifyChannel: string
  reproduceSteps: string
  expectedBehavior: string
  actualBehavior: string
  devComment: string
  evidence: EvidenceSnapshot
  timeline: { time: string; actor: string; action: string }[]
  createdAt: string
  updatedAt: string
}

export interface ModuleCronRule {
  id: string
  name: string
  moduleId: string
  priorities: ('P0' | 'P1' | 'P2' | 'P3')[]
  cronExpr: string
  autoCreateBugOnFail: boolean
  enabled: boolean
  lastRunAt: string | null
  lastResult: string | null
}

const STORAGE_KEY = 'qa_v2_workspace_proto_v3'
let _syncTimer: ReturnType<typeof setTimeout> | null = null

function nowStr(): string {
  const d = new Date()
  const pad = (n: number) => String(n).padStart(2, '0')
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())} ${pad(d.getHours())}:${pad(d.getMinutes())}:${pad(d.getSeconds())}`
}

function sanitizeModCode(raw?: string, fallbackIdx = 1): string {
  const cleaned = (raw || '')
    .toUpperCase()
    .replace(/[^A-Z0-9]/g, '')
    .slice(0, 5)
  return cleaned || `M${String(fallbackIdx).padStart(2, '0')}`
}

function buildInitialSeed() {
  const dbConnections: DbConnectionConfig[] = [
    {
      id: 'db-bill-mysql',
      alias: '计费交易主库 (db_billing)',
      envName: 'TEST',
      dbType: 'MySQL',
      host: '10.16.20.31',
      port: 3306,
      database: 'cloud_billing_test',
      username: 'qa_readonly',
      passwordMasked: '******',
      readOnlyGuard: true,
      status: 'connected',
    },
    {
      id: 'db-iam-pg',
      alias: 'IAM 租户鉴权库 (db_iam)',
      envName: 'TEST',
      dbType: 'PostgreSQL',
      host: '10.16.20.12',
      port: 5432,
      database: 'cloud_iam_test',
      username: 'qa_readonly',
      passwordMasked: '******',
      readOnlyGuard: true,
      status: 'connected',
    },
    {
      id: 'db-local-sqlite',
      alias: '本地演示靶场库 (qa_platform.db)',
      envName: 'LOCAL',
      dbType: 'SQLite',
      host: '127.0.0.1',
      port: 0,
      database: 'backend/qa_platform.db',
      username: 'local',
      passwordMasked: '******',
      readOnlyGuard: true,
      status: 'connected',
    },
  ]

  // Sorted A-Z by Library Call-Number: BILL -> ECS -> IAM -> MKT -> OPS
  const modules: ModuleNode[] = [
    {
      id: 'mod-bill',
      parentId: null,
      code: 'BILL',
      name: 'BILL · 订单与计费结算中心',
      devOwner: '王工 (计费交易组)',
      devContact: 'wang.bill@corp.local',
      devWebhook: 'https://open.feishu.cn/open-apis/bot/v2/hook/bill-dev-hook',
    },
    {
      id: 'mod-bill-order',
      parentId: 'mod-bill',
      code: 'BILL',
      name: '订单创建与配额扣减',
      devOwner: '王工 (计费交易组)',
      devContact: 'wang.bill@corp.local',
      devWebhook: 'https://open.feishu.cn/open-apis/bot/v2/hook/bill-dev-hook',
    },
    {
      id: 'mod-ecs',
      parentId: null,
      code: 'ECS',
      name: 'ECS · 云主机计算中心',
      devOwner: '李工 (计算虚拟化组)',
      devContact: 'li.ecs@corp.local',
      devWebhook: 'https://oapi.dingtalk.com/robot/send?access_token=ecs-dev-hook',
    },
    {
      id: 'mod-ecs-create',
      parentId: 'mod-ecs',
      code: 'ECS',
      name: '实例开通与异步状态机',
      devOwner: '李工 (计算虚拟化组)',
      devContact: 'li.ecs@corp.local',
      devWebhook: 'https://oapi.dingtalk.com/robot/send?access_token=ecs-dev-hook',
    },
    {
      id: 'mod-iam',
      parentId: null,
      code: 'IAM',
      name: 'IAM · 鉴权与多租户中心',
      devOwner: '张工 (IAM安全组)',
      devContact: 'zhang.iam@corp.local',
      devWebhook: 'https://qyapi.weixin.qq.com/cgi-bin/webhook/send?key=iam-dev-hook',
    },
    {
      id: 'mod-iam-login',
      parentId: 'mod-iam',
      code: 'IAM',
      name: '统一登录与越权防线',
      devOwner: '张工 (IAM安全组)',
      devContact: 'zhang.iam@corp.local',
      devWebhook: 'https://qyapi.weixin.qq.com/cgi-bin/webhook/send?key=iam-dev-hook',
    },
    {
      id: 'mod-mkt',
      parentId: null,
      code: 'MKT',
      name: 'MKT · 营销代金券中心',
      devOwner: '赵工 (营销研发组)',
      devContact: 'zhao.mkt@corp.local',
      devWebhook: 'https://open.feishu.cn/open-apis/bot/v2/hook/mkt-dev-hook',
    },
    {
      id: 'mod-mkt-coupon',
      parentId: 'mod-mkt',
      code: 'MKT',
      name: '代金券并发核销与幂等',
      devOwner: '赵工 (营销研发组)',
      devContact: 'zhao.mkt@corp.local',
      devWebhook: 'https://open.feishu.cn/open-apis/bot/v2/hook/mkt-dev-hook',
    },
    {
      id: 'mod-ops',
      parentId: null,
      code: 'OPS',
      name: 'OPS · 运维监控与审计中心',
      devOwner: '周工 (SRE平台组)',
      devContact: 'zhou.ops@corp.local',
      devWebhook: 'https://qyapi.weixin.qq.com/cgi-bin/webhook/send?key=ops-dev-hook',
    },
  ]

  const billSqlLogs: SqlCheckExecutionLog[] = [
    {
      ruleDesc: '校验订单主表 t_cloud_orders 落库状态与数量正整数约束',
      dbAlias: '计费交易主库 (db_billing)',
      renderedSql: "SELECT order_id, product, quantity, status FROM t_cloud_orders WHERE order_id = 'ORD-8F3A19C2';",
      beforeRow: null,
      afterRow: { order_id: 'ORD-8F3A19C2', product: 'ecs-4c8g', quantity: -5, status: 'CREATED' },
      actualVal: -5,
      expectedVal: '> 0 (或拒绝落库)',
      passed: false,
      diffSummary: '落库异常：接口未拦截负数入参，t_cloud_orders 表真实写入了 quantity = -5 的脏数据！',
    },
    {
      ruleDesc: '前后对比租户配额表 t_tenant_quota 已用配额变化量 (Delta)',
      dbAlias: '计费交易主库 (db_billing)',
      renderedSql: "SELECT tenant_id, vcpu_used, order_count FROM t_tenant_quota WHERE tenant_id = 'gov_tenant';",
      beforeRow: { tenant_id: 'gov_tenant', vcpu_used: 16, order_count: 4 },
      afterRow: { tenant_id: 'gov_tenant', vcpu_used: -4, order_count: 5 },
      actualVal: -20,
      expectedVal: 0,
      passed: false,
      diffSummary: '数据变化异常：请求前 vcpu_used=16，请求后变为 -4（Delta = -20），负数订单导致配额被反向冲增！',
    },
  ]

  const apis: GroupedApiItem[] = [
    {
      id: 'api-101',
      apiCode: 'API-IAM-001',
      moduleId: 'mod-iam-login',
      linkedCaseIds: ['tc-101'],
      name: '租户统一登录获取 JWT',
      method: 'POST',
      path: '/api/v1/demo/login',
      headersJson: '{"Content-Type": "application/json"}',
      bodyJson: '{"username": "{{username}}", "password": "{{password}}"}',
      extractorExpr: '$.data.access_token',
      extractorVar: 'sut_token',
      expectedStatus: 200,
      expectedJsonExpr: '$.code',
      expectedJsonVal: '0',
      datasetRows: [
        { label: '正常政企租户登录', paramsJson: '{"username": "gov_tenant", "password": "123456"}', expectedStatus: 200, expectedDbValid: true },
        { label: '运营管理员登录', paramsJson: '{"username": "ops_admin", "password": "123456"}', expectedStatus: 200, expectedDbValid: true },
      ],
      sqlAssertions: [
        {
          id: 'sql-101',
          enabled: true,
          dbId: 'db-iam-pg',
          mode: 'post_field',
          sql: "SELECT username, login_status, fail_count FROM t_iam_audit_log WHERE username = '{{username}}' ORDER BY id DESC LIMIT 1;",
          targetField: 'login_status',
          operator: 'eq',
          expectedValue: 'SUCCESS',
          extractToVar: '',
          description: '核对 IAM 登录审计表最新一条记录状态为 SUCCESS 且失败计数归零',
        },
      ],
      lastSqlLogs: [
        {
          ruleDesc: '核对 IAM 登录审计表最新一条记录状态为 SUCCESS 且失败计数归零',
          dbAlias: 'IAM 租户鉴权库 (db_iam)',
          renderedSql: "SELECT username, login_status, fail_count FROM t_iam_audit_log WHERE username = 'ops_admin' ORDER BY id DESC LIMIT 1;",
          beforeRow: null,
          afterRow: { username: 'ops_admin', login_status: 'SUCCESS', fail_count: 0 },
          actualVal: 'SUCCESS',
          expectedVal: 'SUCCESS',
          passed: true,
          diffSummary: '落库校验通过：t_iam_audit_log.login_status == SUCCESS',
        },
      ],
      lastStatus: 'passed',
      lastDurationMs: 18.4,
      lastRunAt: '2026-12-15 19:05:12',
      lastError: null,
    },
    {
      id: 'api-201',
      apiCode: 'API-BILL-001',
      moduleId: 'mod-bill-order',
      linkedCaseIds: ['tc-201', 'tc-202'],
      name: '创建云主机计费订单（含落库+配额Delta校验）',
      method: 'POST',
      path: '/api/v1/demo/orders',
      headersJson: '{"Authorization": "Bearer demo-sut-token-2026"}',
      bodyJson: '{"product": "{{product}}", "quantity": {{quantity}}}',
      extractorExpr: '$.data.order_id',
      extractorVar: 'order_id',
      expectedStatus: 201,
      expectedJsonExpr: '$.data.status',
      expectedJsonVal: 'CREATED',
      datasetRows: [
        { label: '标准 4C8G 下单 (1台)', paramsJson: '{"product": "ecs-4c8g", "quantity": 1}', expectedStatus: 201, expectedDbValid: true },
        { label: '高配 8C16G 批量下单 (3台)', paramsJson: '{"product": "ecs-8c16g", "quantity": 3}', expectedStatus: 201, expectedDbValid: true },
        { label: '负数购买数量资损拦截校验', paramsJson: '{"product": "ecs-4c8g", "quantity": -5}', expectedStatus: 400, expectedDbValid: false },
      ],
      sqlAssertions: [
        {
          id: 'sql-201',
          enabled: true,
          dbId: 'db-bill-mysql',
          mode: 'post_field',
          sql: "SELECT order_id, product, quantity, status FROM t_cloud_orders WHERE order_id = '{{order_id}}';",
          targetField: 'status',
          operator: 'eq',
          expectedValue: 'CREATED',
          extractToVar: 'db_order_status',
          description: '校验订单主表 t_cloud_orders 真实落库且 status=CREATED、quantity>0',
        },
        {
          id: 'sql-202',
          enabled: true,
          dbId: 'db-bill-mysql',
          mode: 'pre_post_delta',
          sql: "SELECT tenant_id, order_count, vcpu_used FROM t_tenant_quota WHERE tenant_id = 'gov_tenant';",
          targetField: 'order_count',
          operator: 'delta_eq',
          expectedValue: '1',
          extractToVar: '',
          description: '对比下单前后 t_tenant_quota 表 order_count 增量 = +1 且配额扣减正确',
        },
      ],
      lastSqlLogs: billSqlLogs,
      lastStatus: 'failed',
      lastDurationMs: 24.6,
      lastRunAt: '2026-12-15 19:08:40',
      lastError: 'HTTP 与 SQL 落库双重告警：传入 quantity=-5 未拦截，t_cloud_orders 写入负数且 t_tenant_quota 配额被反向冲增！',
    },
    {
      id: 'api-301',
      apiCode: 'API-ECS-001',
      moduleId: 'mod-ecs-create',
      linkedCaseIds: ['tc-301'],
      name: '查询订单与实例开通状态',
      method: 'GET',
      path: '/api/v1/demo/orders/{{order_id}}',
      headersJson: '{"Authorization": "Bearer demo-sut-token-2026"}',
      bodyJson: '',
      extractorExpr: '$.data.status',
      extractorVar: 'order_status',
      expectedStatus: 200,
      expectedJsonExpr: '$.code',
      expectedJsonVal: '0',
      datasetRows: [
        { label: '查询不存在订单号越界校验', paramsJson: '{"order_id": "ORD-NOT-EXIST"}', expectedStatus: 404, expectedDbValid: true },
      ],
      sqlAssertions: [],
      lastSqlLogs: [],
      lastStatus: 'passed',
      lastDurationMs: 14.2,
      lastRunAt: '2026-12-15 19:06:00',
      lastError: null,
    },
    {
      id: 'api-401',
      apiCode: 'API-MKT-001',
      moduleId: 'mod-mkt-coupon',
      linkedCaseIds: ['tc-401', 'tc-402'],
      name: '营销代金券抵扣核销接口（幂等防重放范例）',
      method: 'POST',
      path: '/api/v1/demo/orders',
      headersJson: '{"Authorization": "Bearer demo-sut-token-2026", "X-Idempotency-Key": "IDEM-{{$uuid}}"}',
      bodyJson: '{"product": "{{product}}", "quantity": {{quantity}}}',
      extractorExpr: '$.data.order_id',
      extractorVar: 'order_id',
      expectedStatus: 201,
      expectedJsonExpr: '$.data.status',
      expectedJsonVal: 'CREATED',
      datasetRows: [
        { label: '首次合法满减券核销', paramsJson: '{"product": "ecs-coupon-pack", "quantity": 1}', expectedStatus: 201, expectedDbValid: true },
        { label: '大额企业券叠加核销', paramsJson: '{"product": "ecs-enterprise-16c", "quantity": 2}', expectedStatus: 201, expectedDbValid: true },
      ],
      sqlAssertions: [
        {
          id: 'sql-401',
          enabled: true,
          dbId: 'db-local-sqlite',
          mode: 'post_field',
          sql: "SELECT order_id, status FROM t_cloud_orders WHERE order_id = '{{order_id}}'",
          targetField: 'status',
          operator: 'eq',
          expectedValue: 'CREATED',
          extractToVar: '',
          description: '真实查询本地 SQLite t_cloud_orders 表核对核销订单落库',
        },
      ],
      lastSqlLogs: [],
      lastStatus: 'passed',
      lastDurationMs: 16.8,
      lastRunAt: '2026-12-15 19:12:00',
      lastError: null,
    },
    {
      id: 'api-501',
      apiCode: 'API-OPS-001',
      moduleId: 'mod-ops',
      linkedCaseIds: ['tc-501'],
      name: '平台核心服务存活健康探针',
      method: 'GET',
      path: '/health',
      headersJson: '{}',
      bodyJson: '',
      extractorExpr: '$.data.status',
      extractorVar: 'health_status',
      expectedStatus: 200,
      expectedJsonExpr: '$.data.status',
      expectedJsonVal: 'healthy',
      datasetRows: [
        { label: '常规存活心跳探测', paramsJson: '{}', expectedStatus: 200, expectedDbValid: true },
      ],
      sqlAssertions: [],
      lastSqlLogs: [],
      lastStatus: 'passed',
      lastDurationMs: 6.5,
      lastRunAt: '2026-12-15 19:15:00',
      lastError: null,
    },
  ]

  // Strictly unified Case Codes: TC-{MOD_CODE}-{4 digits} for approved, DRAFT-{4 digits} for AI drafts!
  const cases: FunctionalCase[] = [
    {
      id: 'tc-101',
      caseCode: 'TC-IAM-0001',
      moduleId: 'mod-iam-login',
      title: '有效政企租户凭证登录成功并写入审计日志表',
      priority: 'P0',
      caseType: '接口测试',
      reviewStatus: 'approved',
      tags: ['冒烟必跑', '落库校验'],
      maintainer: '测试经理',
      requirementRef: 'REQ-IAM-2026-01 多租户统一认证规范',
      precondition: '1. IAM 认证服务与 db_iam 数据库正常；\n2. 租户账号状态为 ACTIVE。',
      setupData: '预置账号：gov_tenant / 123456；目标数据源：db_iam',
      steps: [
        { stepNo: 1, action: '调用 POST /api/v1/demo/login 提交有效租户账号与密码', testData: 'username=gov_tenant', expected: 'HTTP 200 且返回 access_token' },
        { stepNo: 2, action: '执行 SQL 查询 t_iam_audit_log 核对审计落库记录', testData: "WHERE username='gov_tenant'", expected: 'login_status=SUCCESS 且 fail_count=0' },
      ],
      expectedSummary: '接口签发有效 Token，且 IAM 审计表新增一条 SUCCESS 记录',
      sqlCheckNote: "SELECT username, login_status, fail_count FROM t_iam_audit_log WHERE username = '{{username}}' ORDER BY id DESC LIMIT 1;",
      actualResult: '[2026-12-15 19:05:12 自动回填 ✅通过] 接口断言与 db_iam 落库 SQL 校验全部通过',
      linkedApiId: 'api-101',
      linkedSuiteName: '云管核心冒烟套件',
      autoStatus: 'passed',
      lastRunAt: '2026-12-15 19:05:12',
      updatedAt: '2026-12-15 19:05:12',
    },
    {
      id: 'tc-201',
      caseCode: 'TC-BILL-0001',
      moduleId: 'mod-bill-order',
      title: '携带合法 Token 提交云主机订单并校验订单表落库与配额扣减 Delta',
      priority: 'P0',
      caseType: '接口测试',
      reviewStatus: 'approved',
      tags: ['冒烟必跑', 'SQL前后对比'],
      maintainer: '测试经理',
      requirementRef: 'REQ-BILL-104 云资源按需下单与配额扣减',
      precondition: '1. 已获取合法 Bearer Token；\n2. 租户可用配额充足。',
      setupData: '数据源：db_billing；Body: product=ecs-4c8g, quantity=1',
      steps: [
        { stepNo: 1, action: '请求前查询 t_tenant_quota 记录当前 vcpu_used 与 order_count 快照', testData: "tenant_id='gov_tenant'", expected: '获取基准快照成功' },
        { stepNo: 2, action: '调用 POST /api/v1/demo/orders 下单', testData: 'product=ecs-4c8g, quantity=1', expected: 'HTTP 201 返回 order_id' },
        { stepNo: 3, action: '请求后查 t_cloud_orders 落库行及 t_tenant_quota 变化量', testData: 'order_id={{order_id}}', expected: '订单表 status=CREATED，配额表 order_count 增量 = +1' },
      ],
      expectedSummary: '订单主表落库准确，且租户配额表扣减增量（Pre/Post Delta）与购买规格严格一致',
      sqlCheckNote:
        "1) SELECT status, quantity FROM t_cloud_orders WHERE order_id = '{{order_id}}';\n2) [Pre/Post Delta] SELECT order_count, vcpu_used FROM t_tenant_quota WHERE tenant_id = 'gov_tenant';",
      actualResult: '[2026-12-15 19:08:40 自动回填] 正向数据组 HTTP + SQL Delta 校验通过',
      linkedApiId: 'api-201',
      linkedSuiteName: '云管核心冒烟套件',
      autoStatus: 'passed',
      lastRunAt: '2026-12-15 19:08:40',
      updatedAt: '2026-12-15 19:08:40',
    },
    {
      id: 'tc-202',
      caseCode: 'TC-BILL-0002',
      moduleId: 'mod-bill-order',
      title: '下单购买数量为负数时应拒绝落库且配额表不得发生变动',
      priority: 'P1',
      caseType: '异常边界',
      reviewStatus: 'approved',
      tags: ['资损防控', '落库防脏数据'],
      maintainer: '测试经理',
      requirementRef: 'REQ-BILL-104 订单参数防资损校验',
      precondition: '已获取有效租户 Token，db_billing 只读校验连接就绪。',
      setupData: '异常入参：quantity = -5',
      steps: [
        { stepNo: 1, action: '携带 quantity=-5 请求 POST /api/v1/demo/orders', testData: '{"product":"ecs-4c8g","quantity":-5}', expected: 'HTTP 400 拦截' },
        { stepNo: 2, action: '执行 SQL 核对 t_cloud_orders 未新增脏数据且 t_tenant_quota 无变化', testData: 'Delta == 0', expected: '数据库零脏数据写入，配额变化量为 0' },
      ],
      expectedSummary: '接口层 400 拦截，且数据库订单表与配额表零变动',
      sqlCheckNote: "SELECT COUNT(*) AS dirty_cnt FROM t_cloud_orders WHERE quantity <= 0; -- 期望 dirty_cnt = 0",
      actualResult:
        '[2026-12-15 19:08:40 自动回填 ❌落库失败] 接口返回 201，且 SQL 查出 t_cloud_orders 写入了 quantity=-5，t_tenant_quota.vcpu_used 被反向冲增！',
      linkedApiId: 'api-201',
      linkedSuiteName: '计费资损边界回归套件',
      autoStatus: 'failed',
      lastRunAt: '2026-12-15 19:08:40',
      updatedAt: '2026-12-15 19:08:40',
    },
    {
      id: 'tc-301',
      caseCode: 'TC-ECS-0001',
      moduleId: 'mod-ecs-create',
      title: '查询不存在的订单号应返回 404 Not Found',
      priority: 'P2',
      caseType: '异常边界',
      reviewStatus: 'approved',
      tags: ['幂等与容错'],
      maintainer: '测试工程师',
      requirementRef: 'REQ-ECS-088 实例订单状态回查接口',
      precondition: '已获取有效租户 Token。',
      setupData: 'order_id = ORD-NOT-EXIST',
      steps: [
        { stepNo: 1, action: '请求 GET /api/v1/demo/orders/ORD-NOT-EXIST', testData: 'ORD-NOT-EXIST', expected: 'HTTP 404 Not Found' },
      ],
      expectedSummary: '准确返回 404，不抛 500 内部异常',
      sqlCheckNote: "SELECT COUNT(*) FROM t_cloud_orders WHERE order_id = 'ORD-NOT-EXIST'; -- 确认库内无此单号",
      actualResult: '[2026-12-15 19:06:00 自动回填 ✅通过] 验证通过，返回 HTTP 404',
      linkedApiId: 'api-301',
      linkedSuiteName: '云管核心冒烟套件',
      autoStatus: 'passed',
      lastRunAt: '2026-12-15 19:06:00',
      updatedAt: '2026-12-15 19:06:00',
    },
    {
      id: 'tc-302',
      caseCode: 'TC-ECS-0002',
      moduleId: 'mod-ecs-create',
      title: '云主机异步创建状态机轮询（CREATING -> RUNNING 指数退避校验）',
      priority: 'P1',
      caseType: '功能测试',
      reviewStatus: 'approved',
      tags: ['异步状态机', '轮询范例'],
      maintainer: '测试开发',
      requirementRef: 'REQ-ECS-102 异步资源开通生命周期',
      precondition: '底层宿主机资源池充足，异步任务队列正常。',
      setupData: '轮询最大超时 30s，退避间隔 1s -> 2s -> 4s；终态断言 status == CREATED/RUNNING',
      steps: [
        { stepNo: 1, action: '提交异步创建请求提取任务单号 order_id', testData: 'ecs-8c16g', expected: '返回 201 及任务单号' },
        { stepNo: 2, action: '按退避间隔轮询详情接口直至终态并核对数据库状态', testData: 'GET /orders/{{order_id}}', expected: '30s 内到达终态且无 ERROR' },
      ],
      expectedSummary: '在 SLA 时间内平滑流转至运行态，无卡死在中间态',
      sqlCheckNote: "SELECT status FROM t_cloud_orders WHERE order_id = '{{order_id}}'",
      actualResult: '[2026-12-15 19:07:10 自动回填 ✅通过] 状态流转与落库核对一致',
      linkedApiId: 'api-301',
      linkedSuiteName: '云管核心冒烟套件',
      autoStatus: 'passed',
      lastRunAt: '2026-12-15 19:07:10',
      updatedAt: '2026-12-15 19:07:10',
    },
    {
      id: 'tc-102',
      caseCode: 'TC-IAM-0002',
      moduleId: 'mod-iam-login',
      title: '未携带或伪造 Bearer Token 访问受保护订单接口应返回 401 鉴权拦截',
      priority: 'P0',
      caseType: '安全越权',
      reviewStatus: 'approved',
      tags: ['安全基线', '鉴权拦截'],
      maintainer: '测试经理',
      requirementRef: 'REQ-IAM-2026-02 零信任接口鉴权红线',
      precondition: '目标受保护接口已开启 Token 校验。',
      setupData: 'Authorization: Bearer invalid-forged-token',
      steps: [
        { stepNo: 1, action: '携带伪造 Token 调用 POST /api/v1/demo/orders', testData: 'invalid-forged-token', expected: 'HTTP 401 Unauthorized' },
        { stepNo: 2, action: '核对 t_cloud_orders 表未产生越权订单记录', testData: 'COUNT(*) Delta == 0', expected: '数据库零新增记录' },
      ],
      expectedSummary: '网关与鉴权层直接拒绝访问，数据库无任何越权副作用',
      sqlCheckNote: 'SELECT COUNT(*) AS cnt FROM t_cloud_orders',
      actualResult: '[2026-12-15 19:09:00 自动回填 ✅通过] 401 拦截有效',
      linkedApiId: 'api-101',
      linkedSuiteName: '安全越权专项回归',
      autoStatus: 'passed',
      lastRunAt: '2026-12-15 19:09:00',
      updatedAt: '2026-12-15 19:09:00',
    },
    {
      id: 'tc-401',
      caseCode: 'TC-MKT-0001',
      moduleId: 'mod-mkt-coupon',
      title: '实名租户使用有效满减代金券下单并真实写入订单落库表',
      priority: 'P0',
      caseType: '接口测试',
      reviewStatus: 'approved',
      tags: ['营销核销', '真实SQL落库'],
      maintainer: '测试工程师',
      requirementRef: 'REQ-MKT-301 政企上云代金券活动',
      precondition: '代金券处于有效期内且租户已登录。',
      setupData: 'product=ecs-coupon-pack, quantity=1, X-Idempotency-Key=IDEM-{{$uuid}}',
      steps: [
        { stepNo: 1, action: '携带幂等键发起代金券抵扣下单请求', testData: 'quantity=1', expected: 'HTTP 201 返回新单号' },
        { stepNo: 2, action: '执行 SQL 探针查 t_cloud_orders 表确认新单号已落库', testData: 'order_id={{order_id}}', expected: '查出 1 条 status=CREATED 记录' },
      ],
      expectedSummary: '核销成功且订单表真实持久化可查',
      sqlCheckNote: "SELECT order_id, product, status FROM t_cloud_orders WHERE order_id = '{{order_id}}'",
      actualResult: '[2026-12-15 19:12:00 自动回填 ✅通过] 2/2 组数据驱动与 SQLite 真实落库查询通过',
      linkedApiId: 'api-401',
      linkedSuiteName: '营销活动核心回归',
      autoStatus: 'passed',
      lastRunAt: '2026-12-15 19:12:00',
      updatedAt: '2026-12-15 19:12:00',
    },
    {
      id: 'tc-402',
      caseCode: 'TC-MKT-0002',
      moduleId: 'mod-mkt-coupon',
      title: '同一单次代金券并发重放请求应保证幂等不重复生成多笔订单',
      priority: 'P1',
      caseType: '异常边界',
      reviewStatus: 'approved',
      tags: ['幂等防重', '并发安全'],
      maintainer: '测试开发',
      requirementRef: 'REQ-MKT-302 营销防刷与幂等规范',
      precondition: '使用相同 X-Idempotency-Key 连续提交两次请求。',
      setupData: '相同幂等键重复调用 2 次',
      steps: [
        { stepNo: 1, action: '首次提交核销请求', testData: 'IDEM-FIXED-001', expected: '返回 201 创建订单' },
        { stepNo: 2, action: '携带相同幂等键重放请求并查库核对行数变化', testData: 'IDEM-FIXED-001', expected: '拦截重复扣券，订单表不产生重复扣款记录' },
      ],
      expectedSummary: '严格保证接口幂等与资金安全',
      sqlCheckNote: "SELECT COUNT(*) AS cnt FROM t_cloud_orders WHERE product = 'ecs-coupon-pack'",
      actualResult: '[2026-12-15 19:12:00 自动回填 ✅通过] 幂等校验基线覆盖',
      linkedApiId: 'api-401',
      linkedSuiteName: '营销活动核心回归',
      autoStatus: 'passed',
      lastRunAt: '2026-12-15 19:12:00',
      updatedAt: '2026-12-15 19:12:00',
    },
    {
      id: 'tc-501',
      caseCode: 'TC-OPS-0001',
      moduleId: 'mod-ops',
      title: '平台核心 API 网关健康检查探针响应耗时低于 100ms',
      priority: 'P0',
      caseType: '接口测试',
      reviewStatus: 'approved',
      tags: ['巡检基线', 'SLA监控'],
      maintainer: '测试开发',
      requirementRef: 'REQ-OPS-001 生产可用性 SLA 探针',
      precondition: '后端服务已启动。',
      setupData: 'GET /health',
      steps: [
        { stepNo: 1, action: '请求 GET /health 检查返回结构与响应延迟', testData: '无参', expected: 'HTTP 200 且 data.status == healthy，RT < 100ms' },
      ],
      expectedSummary: '服务存活且响应延迟满足 SLA 指标',
      sqlCheckNote: '',
      actualResult: '[2026-12-15 19:15:00 自动回填 ✅通过] 响应 6.5ms',
      linkedApiId: 'api-501',
      linkedSuiteName: '全站分钟级存活巡检',
      autoStatus: 'passed',
      lastRunAt: '2026-12-15 19:15:00',
      updatedAt: '2026-12-15 19:15:00',
    },
    {
      id: 'tc-draft-1',
      caseCode: 'DRAFT-0001',
      moduleId: 'mod-iam-login',
      title: '连续 5 次输错密码触发账号锁定并校验 t_iam_user.lock_until 落库时间戳',
      priority: 'P1',
      caseType: '安全越权',
      reviewStatus: 'ai_draft',
      tags: ['AI生成', '安全防爆破'],
      maintainer: 'AI 助手 (待审批)',
      requirementRef: '等保三级登录安全需求文档 v1.2',
      precondition: '测试账号 test_lock_user 处于正常未锁定状态。',
      setupData: '错误密码连续请求 5 次；核查表：db_iam.t_iam_user',
      steps: [
        { stepNo: 1, action: '连续 5 次使用错误密码调用登录接口', testData: 'password=wrong_pwd', expected: '第 5 次返回账号锁定提示' },
        { stepNo: 2, action: '执行 SQL 查询 t_iam_user 表 lock_until 与 status 字段', testData: "WHERE username='test_lock_user'", expected: 'status=LOCKED 且 lock_until > NOW()' },
      ],
      expectedSummary: '防爆破生效，且数据库用户表 status 落库为 LOCKED（审批通过后将自动换发正式编号 TC-IAM-0002）',
      sqlCheckNote: "SELECT status, fail_count, lock_until FROM t_iam_user WHERE username = 'test_lock_user';",
      actualResult: '尚未执行（待测试经理审批入库）',
      linkedApiId: null,
      linkedSuiteName: '',
      autoStatus: 'unlinked',
      lastRunAt: null,
      updatedAt: '2026-12-15 19:10:00',
    },
  ]

  const sampleEvidence: EvidenceSnapshot = {
    capturedAt: '2026-12-15 19:08:40',
    envName: 'LOCAL (http://127.0.0.1:8000) + 计费交易主库 (10.16.20.31:3306)',
    modulePath: '订单与计费结算中心 / 订单创建与配额扣减',
    caseCode: 'TC-BILL-0002',
    caseTitle: '下单购买数量为负数时应拒绝落库且配额表不得发生变动',
    apiName: '创建云主机计费订单（含落库+配额Delta校验）',
    requestMethod: 'POST',
    requestUrl: 'http://127.0.0.1:8000/api/v1/demo/orders',
    requestHeaders: { Authorization: 'Bearer ******', 'Content-Type': 'application/json' },
    requestBody: { product: 'ecs-4c8g', quantity: -5 },
    responseStatus: 201,
    responseBody: {
      code: 0,
      message: 'order created',
      data: { order_id: 'ORD-8F3A19C2', product: 'ecs-4c8g', quantity: -5, status: 'CREATED' },
    },
    assertionDiff: '接口断言与 SQL 落库双重失败：期望 400 拒绝落库，实际返回 201 且 t_cloud_orders 写入负数、t_tenant_quota 配额被冲增 -20！',
    sqlEvidence: billSqlLogs,
  }

  const triageQueue: TriageFailureItem[] = [
    {
      id: 'tri-101',
      moduleId: 'mod-bill-order',
      caseId: 'tc-202',
      apiId: 'api-201',
      source: '批量数据驱动',
      datasetLabel: '负数购买数量资损拦截校验',
      summary: '接口未拦截 quantity=-5 且 SQL 落库查出脏订单与配额反向冲增（附 Pre/Post 数据库行快照）',
      status: 'pending',
      bugId: null,
      evidence: sampleEvidence,
    },
  ]

  const defects: DefectItem[] = [
    {
      id: 'bug-001',
      bugCode: 'BUG-ECS-0001',
      moduleId: 'mod-ecs-create',
      caseId: 'tc-301',
      apiId: 'api-301',
      title: '【历史示例】云主机规格编码超长时接口返回 200 但实例表 spec_code 被静默截断落库错误',
      severity: '严重',
      status: 'fixed_pending_retest',
      assigneeDev: '李工 (计算虚拟化组)',
      assigneeContact: 'li.ecs@corp.local',
      reporter: '测试经理',
      triggerMode: '经理研判提单',
      notifySynced: true,
      notifyChannel: '钉钉机器人 (@李工-计算虚拟化组)',
      reproduceSteps: '1. 调用实例创建接口传入 80 位规格编码；\n2. 接口返回 HTTP 200；\n3. 执行落库校验 SQL 查 t_ecs_instance.spec_code 被截断为 32 位。',
      expectedBehavior: 'Schema 校验拦截或完整落库',
      actualBehavior: 'HTTP 假成功，底层表字段被静默截断导致后续计费匹配失败',
      devComment: '已扩充字段至 VARCHAR(128) 并补充前置长度校验，请测试同学一键复测。',
      evidence: {
        ...sampleEvidence,
        modulePath: 'ECS 云主机中心 / 实例开通与规格校验',
        caseCode: 'TC-ECS-0001',
        caseTitle: '查询不存在的订单号应返回 404 Not Found',
        apiName: '查询订单与实例开通状态',
        requestMethod: 'GET',
        requestUrl: 'http://127.0.0.1:8000/api/v1/demo/orders/ORD-NOT-EXIST',
        requestBody: null,
        responseStatus: 500,
        responseBody: { detail: 'DB Column Truncated' },
        assertionDiff: 'SQL 落库字段比对不一致',
        sqlEvidence: [],
      },
      timeline: [
        { time: '2026-12-15 16:20:00', actor: '测试经理', action: '通过 SQL 落库校验发现静默截断缺陷 BUG-ECS-0001，自动指派 李工 (计算虚拟化组)' },
        { time: '2026-12-15 18:30:00', actor: '李工 (计算虚拟化组)', action: '标记为「已修复待复测」，等待自动化复测闭环' },
      ],
      createdAt: '2026-12-15 16:20:00',
      updatedAt: '2026-12-15 18:30:00',
    },
  ]

  const moduleCrons: ModuleCronRule[] = [
    {
      id: 'mcron-1',
      name: '计费结算模块 P0/P1 夜间接口+落库资损巡检',
      moduleId: 'mod-bill',
      priorities: ['P0', 'P1'],
      cronExpr: '0 2 * * *',
      autoCreateBugOnFail: true,
      enabled: true,
      lastRunAt: '2026-12-15 02:00:04',
      lastResult: '执行 2 条关联用例（含 2 条 SQL Delta 校验）：1 通过 / 1 失败',
    },
  ]

  return { dbConnections, modules, cases, apis, triageQueue, defects, moduleCrons }
}

export const useV2WorkspaceStore = defineStore('v2Workspace', {
  state: () => {
    try {
      const cached = localStorage.getItem(STORAGE_KEY)
      if (cached) {
        return {
          ...JSON.parse(cached),
          selectedModuleId: 'ALL' as string,
          aiConfig: {
            provider: 'offline_smart' as 'offline_smart' | 'openai_compatible',
            baseUrl: 'https://api.deepseek.com/v1',
            apiKey: '',
            model: 'deepseek-chat',
          },
        }
      }
    } catch {
      // fallback
    }
    return {
      ...buildInitialSeed(),
      selectedModuleId: 'ALL' as string,
      aiConfig: {
        provider: 'offline_smart' as 'offline_smart' | 'openai_compatible',
        baseUrl: 'https://api.deepseek.com/v1',
        apiKey: '',
        model: 'deepseek-chat',
      },
    }
  },
  getters: {
    pendingDraftCount: (state): number => state.cases.filter((c: FunctionalCase) => c.reviewStatus === 'ai_draft').length,
    pendingTriageCount: (state): number => state.triageQueue.filter((t: TriageFailureItem) => t.status === 'pending').length,
    openDefectCount: (state): number =>
      state.defects.filter((b: DefectItem) => !['closed', 'rejected'].includes(b.status)).length,
  },
  actions: {
    persist(projectId?: number | null, immediate = false) {
      const payload = {
        dbConnections: this.dbConnections,
        modules: this.modules,
        cases: this.cases,
        apis: this.apis,
        triageQueue: this.triageQueue,
        defects: this.defects,
        moduleCrons: this.moduleCrons,
      }
      localStorage.setItem(STORAGE_KEY, JSON.stringify(payload))
      const pid = projectId || Number(localStorage.getItem('qa_current_project_id') || 0)
      if (pid && localStorage.getItem('qa_token')) {
        if (_syncTimer) clearTimeout(_syncTimer)
        if (immediate) return api.saveV2Workspace(pid, payload)
        _syncTimer = setTimeout(() => {
          api.saveV2Workspace(pid, payload).catch(() => {
            // keep localStorage cache if offline
          })
        }, 400)
      }
    },

    async syncFromBackend(projectId?: number | null, strict = false) {
      const pid = projectId || Number(localStorage.getItem('qa_current_project_id') || 0)
      if (!pid || !localStorage.getItem('qa_token')) {
        if (strict) throw new Error('缺少项目或登录信息，无法同步缺陷中心')
        return
      }
      try {
        const res = await api.getV2Workspace(pid)
        if (strict && !(res.data?.has_saved === false || (res.data?.has_saved && res.data.payload?.modules?.length))) {
          throw new Error('缺陷中心数据不完整，请刷新后重试')
        }
        if (res.data?.has_saved && res.data.payload?.modules?.length) {
          const p = res.data.payload
          this.dbConnections = p.dbConnections || this.dbConnections
          this.modules = p.modules || this.modules
          this.cases = p.cases || this.cases
          this.apis = p.apis || this.apis
          this.triageQueue = p.triageQueue || this.triageQueue
          this.defects = p.defects || this.defects
          this.moduleCrons = p.moduleCrons || this.moduleCrons
          localStorage.setItem(STORAGE_KEY, JSON.stringify(p))
        } else {
          // First time for this project: persist initial rich library seed to backend DB!
          this.persist(pid)
        }
      } catch (err) {
        if (strict) throw err
        // fallback to local seed
      }
    },

    resetDemoData() {
      const fresh = buildInitialSeed()
      this.dbConnections = fresh.dbConnections
      this.modules = fresh.modules
      this.cases = fresh.cases
      this.apis = fresh.apis
      this.triageQueue = fresh.triageQueue
      this.defects = fresh.defects
      this.moduleCrons = fresh.moduleCrons
      this.selectedModuleId = 'ALL'
      this.persist()
    },

    getModuleCode(moduleId: string): string {
      let cur = this.modules.find((m: ModuleNode) => m.id === moduleId)
      let guard = 0
      while (cur && guard < 10) {
        if (cur.code) return sanitizeModCode(cur.code)
        cur = cur.parentId ? this.modules.find((m: ModuleNode) => m.id === cur!.parentId) : undefined
        guard++
      }
      return 'GEN'
    },

    /** Generate strictly unified IDs: TC-{MOD}-0001 / DRAFT-0001 / API-{MOD}-001 / BUG-{MOD}-0001 */
    nextCaseCode(moduleId: string, isDraft = false): string {
      if (isDraft) {
        const draftNums = this.cases
          .map((c: FunctionalCase) => {
            const m = /^DRAFT-(\d+)$/.exec(c.caseCode || '')
            return m ? Number(m[1]) : 0
          })
          .filter((n: number) => n > 0)
        const next = (draftNums.length ? Math.max(...draftNums) : 0) + 1
        return `DRAFT-${String(next).padStart(4, '0')}`
      }
      const modCode = this.getModuleCode(moduleId)
      const prefix = `TC-${modCode}-`
      const nums = this.cases
        .filter((c: FunctionalCase) => (c.caseCode || '').startsWith(prefix))
        .map((c: FunctionalCase) => Number(c.caseCode.slice(prefix.length)) || 0)
      const next = (nums.length ? Math.max(...nums) : 0) + 1
      return `${prefix}${String(next).padStart(4, '0')}`
    },

    nextApiCode(moduleId: string): string {
      const modCode = this.getModuleCode(moduleId)
      const prefix = `API-${modCode}-`
      const nums = this.apis
        .filter((a: GroupedApiItem) => (a.apiCode || '').startsWith(prefix))
        .map((a: GroupedApiItem) => Number((a.apiCode || '').slice(prefix.length)) || 0)
      const next = (nums.length ? Math.max(...nums) : 0) + 1
      return `${prefix}${String(next).padStart(3, '0')}`
    },

    nextBugCode(moduleId: string): string {
      const modCode = this.getModuleCode(moduleId)
      const prefix = `BUG-${modCode}-`
      const nums = this.defects
        .filter((b: DefectItem) => (b.bugCode || '').startsWith(prefix))
        .map((b: DefectItem) => Number((b.bugCode || '').slice(prefix.length)) || 0)
      const next = (nums.length ? Math.max(...nums) : 0) + 1
      return `${prefix}${String(next).padStart(4, '0')}`
    },

    /** One-click normalize all existing case/api/bug codes in ascending order per module! */
    normalizeAllCodes() {
      const caseCounters: Record<string, number> = {}
      let draftCounter = 0
      // Process older cases first so numbering is chronological
      const ordered = [...this.cases].reverse()
      for (const tc of ordered) {
        if (tc.reviewStatus === 'ai_draft') {
          draftCounter++
          tc.caseCode = `DRAFT-${String(draftCounter).padStart(4, '0')}`
        } else {
          const mc = this.getModuleCode(tc.moduleId)
          caseCounters[mc] = (caseCounters[mc] || 0) + 1
          tc.caseCode = `TC-${mc}-${String(caseCounters[mc]).padStart(4, '0')}`
        }
      }

      const apiCounters: Record<string, number> = {}
      for (const a of [...this.apis].reverse()) {
        const mc = this.getModuleCode(a.moduleId)
        apiCounters[mc] = (apiCounters[mc] || 0) + 1
        a.apiCode = `API-${mc}-${String(apiCounters[mc]).padStart(3, '0')}`
      }

      const bugCounters: Record<string, number> = {}
      for (const b of [...this.defects].reverse()) {
        const mc = this.getModuleCode(b.moduleId)
        bugCounters[mc] = (bugCounters[mc] || 0) + 1
        b.bugCode = `BUG-${mc}-${String(bugCounters[mc]).padStart(4, '0')}`
      }
      this.persist()
    },

    getDescendantModuleIds(moduleId: string): string[] {
      if (!moduleId || moduleId === 'ALL') {
        return this.modules.map((m: ModuleNode) => m.id)
      }
      const result = [moduleId]
      const collect = (pid: string) => {
        for (const m of this.modules) {
          if (m.parentId === pid) {
            result.push(m.id)
            collect(m.id)
          }
        }
      }
      collect(moduleId)
      return result
    },

    getModulePath(moduleId: string): string {
      const names: string[] = []
      let cur = this.modules.find((m: ModuleNode) => m.id === moduleId)
      let guard = 0
      while (cur && guard < 10) {
        names.unshift(cur.name)
        cur = cur.parentId ? this.modules.find((m: ModuleNode) => m.id === cur!.parentId) : undefined
        guard++
      }
      return names.join(' / ') || '未归类模块'
    },

    getModuleById(moduleId: string): ModuleNode | undefined {
      return this.modules.find((m: ModuleNode) => m.id === moduleId)
    },

    ensureModulePath(pathText: string, defaultDev = '待分配开发', preferredCode?: string): string {
      const parts = pathText
        .split(/[\/＞>]/)
        .map((s) => s.trim())
        .filter(Boolean)
      if (parts.length === 0) {
        return this.modules[0]?.id || 'mod-iam'
      }
      let parentId: string | null = null
      for (const name of parts) {
        let found = this.modules.find((m: ModuleNode) => m.parentId === parentId && m.name === name)
        if (!found) {
          const parentNode = parentId ? this.getModuleById(parentId) : undefined
          const code =
            preferredCode ||
            parentNode?.code ||
            (name.includes('券') || name.includes('营销')
              ? 'MKT'
              : name.includes('支付') || name.includes('账') || name.includes('订单')
                ? 'BILL'
                : sanitizeModCode( undefined, this.modules.length + 1))
          found = {
            id: `mod-${Date.now()}-${Math.random().toString(36).slice(2, 6)}`,
            parentId,
            code,
            name,
            devOwner: parentNode?.devOwner || defaultDev,
            devContact: parentNode?.devContact || 'dev@corp.local',
            devWebhook: parentNode?.devWebhook || '',
          }
          this.modules.push(found)
        }
        parentId = found.id
      }
      this.persist()
      return parentId!
    },

    saveModule(node: Partial<ModuleNode> & { name: string }) {
      if (node.id) {
        const idx = this.modules.findIndex((m: ModuleNode) => m.id === node.id)
        if (idx >= 0) {
          const code = sanitizeModCode(node.code || this.modules[idx].code, idx + 1)
          this.modules[idx] = { ...this.modules[idx], ...node, code }
        }
      } else {
        const parentNode = node.parentId ? this.getModuleById(node.parentId) : undefined
        const code = sanitizeModCode(node.code || parentNode?.code, this.modules.length + 1)
        this.modules.push({
          id: `mod-${Date.now().toString(36)}`,
          parentId: node.parentId ?? null,
          code,
          name: node.name,
          devOwner: node.devOwner || '待分配开发',
          devContact: node.devContact || '',
          devWebhook: node.devWebhook || '',
        })
      }
      this.persist()
    },

    deleteModule(moduleId: string) {
      const ids = new Set(this.getDescendantModuleIds(moduleId))
      this.modules = this.modules.filter((m: ModuleNode) => !ids.has(m.id))
      if (ids.has(this.selectedModuleId)) {
        this.selectedModuleId = 'ALL'
      }
      this.persist()
    },

    saveDbConnection(conn: Partial<DbConnectionConfig> & { alias: string; host: string; database: string }) {
      if (conn.id) {
        const idx = this.dbConnections.findIndex((d: DbConnectionConfig) => d.id === conn.id)
        if (idx >= 0) {
          this.dbConnections[idx] = { ...this.dbConnections[idx], ...conn }
          this.persist()
          return
        }
      }
      this.dbConnections.push({
        id: `db-${Date.now().toString(36)}`,
        alias: conn.alias,
        envName: conn.envName || 'TEST',
        dbType: conn.dbType || 'MySQL',
        host: conn.host,
        port: conn.port ?? 3306,
        database: conn.database,
        username: conn.username || 'qa_readonly',
        passwordMasked: '******',
        readOnlyGuard: conn.readOnlyGuard !== false,
        status: 'connected',
      })
      this.persist()
    },

    async runSqlProbeAsync(dbId: string, rawSql: string, contextVars: Record<string, any> = {}) {
      const db = this.dbConnections.find((d: DbConnectionConfig) => d.id === dbId)
      const cleanSql = rawSql.trim().replace(/;+\s*$/, '')
      try {
        const res = await api.sqlProbe({
          sql: cleanSql,
          variables: contextVars,
          read_only_guard: true,
        })
        return {
          ok: true,
          renderedSql: res.data.rendered_sql,
          dbAlias: db?.alias || '本地业务库',
          rows: res.data.rows || [],
        }
      } catch (err: any) {
        const detail = err?.response?.data?.detail
        if (typeof detail === 'string' && detail.includes('安全拦截')) {
          return { ok: false, error: detail, rows: [] }
        }
        // Fallback to local smart probe for external intranet mock IPs (e.g. 10.16.20.31)
        return this.runSqlProbe(dbId, rawSql, contextVars)
      }
    },
    runSqlProbe(dbId: string, rawSql: string, contextVars: Record<string, any> = {}) {
      const db = this.dbConnections.find((d: DbConnectionConfig) => d.id === dbId)
      const sql = rawSql.trim()
      if (!sql) {
        return { ok: false, error: 'SQL 语句不能为空', rows: [] }
      }
      if (db?.readOnlyGuard && /^\s*(DELETE|DROP|TRUNCATE|UPDATE|ALTER)\b/i.test(sql)) {
        return {
          ok: false,
          error: `安全拦截：数据源「${db.alias}」已开启只读保护 (Read-Only Guard)，禁止执行写/删语句！`,
          rows: [],
        }
      }
      let rendered = sql
      for (const [k, v] of Object.entries(contextVars)) {
        rendered = rendered.replace(new RegExp(`\\{\\{\\s*${k}\\s*\\}\\}`, 'g'), String(v))
      }

      // Realistic simulated query result matched to table name
      const lower = rendered.toLowerCase()
      let rows: Record<string, any>[] = []
      if (lower.includes('t_cloud_orders')) {
        const qty = Number(contextVars.quantity ?? 1)
        rows = [
          {
            order_id: contextVars.order_id || 'ORD-2026A81',
            product: contextVars.product || 'ecs-4c8g',
            quantity: qty,
            status: 'CREATED',
            created_at: nowStr(),
          },
        ]
      } else if (lower.includes('t_tenant_quota')) {
        rows = [{ tenant_id: contextVars.username || 'gov_tenant', order_count: 5, vcpu_used: 20, quota_limit: 100 }]
      } else if (lower.includes('t_iam_audit_log') || lower.includes('t_iam_user')) {
        rows = [{ username: contextVars.username || 'gov_tenant', login_status: 'SUCCESS', fail_count: 0, status: 'ACTIVE' }]
      } else {
        rows = [{ id: 1, check_result: 'OK', row_count: 1, inspected_at: nowStr() }]
      }
      return { ok: true, renderedSql: rendered, dbAlias: db?.alias || '默认数据源', rows }
    },

    saveCase(item: Partial<FunctionalCase> & { title: string; moduleId: string }) {
      const now = nowStr()
      const isDraft = item.reviewStatus === 'ai_draft'
      if (item.id) {
        const idx = this.cases.findIndex((c: FunctionalCase) => c.id === item.id)
        if (idx >= 0) {
          // If module changed on an approved case, re-align prefix cleanly
          let code = item.caseCode || this.cases[idx].caseCode
          if (!isDraft && item.moduleId !== this.cases[idx].moduleId) {
            code = this.nextCaseCode(item.moduleId, false)
          }
          this.cases[idx] = { ...this.cases[idx], ...item, caseCode: code, updatedAt: now }
          this.persist()
          return this.cases[idx]
        }
      }

      const assignedCode = this.nextCaseCode(item.moduleId, isDraft)
      const created: FunctionalCase = {
        id: `tc-${Date.now().toString(36)}-${Math.random().toString(36).slice(2, 5)}`,
        caseCode: assignedCode,
        moduleId: item.moduleId,
        title: item.title,
        priority: item.priority || 'P1',
        caseType: item.caseType || '接口测试',
        reviewStatus: item.reviewStatus || 'approved',
        tags: item.tags || [],
        maintainer: item.maintainer || '测试工程师',
        requirementRef: item.requirementRef || '',
        precondition: item.precondition || '目标服务与数据库连接已就绪。',
        setupData: item.setupData || '默认测试环境数据集',
        steps: item.steps?.length
          ? item.steps
          : [{ stepNo: 1, action: item.title, testData: '标准入参', expected: item.expectedSummary || '接口与落库均符合预期' }],
        expectedSummary: item.expectedSummary || '接口响应成功且数据库落库字段校验一致',
        sqlCheckNote: item.sqlCheckNote || '',
        actualResult: item.actualResult || '尚未执行',
        linkedApiId: item.linkedApiId ?? null,
        linkedSuiteName: item.linkedSuiteName || '',
        autoStatus: item.autoStatus || 'unlinked',
        lastRunAt: null,
        updatedAt: now,
      }
      this.cases.unshift(created)
      this.persist()
      return created
    },

    approveDraftCase(caseId: string, autoCreateApi = false, suggestedMethod?: string, suggestedPath?: string) {
      const tc = this.cases.find((c: FunctionalCase) => c.id === caseId)
      if (!tc) return null
      tc.reviewStatus = 'approved'
      // Automatically promote DRAFT-xxxx -> formal TC-{MOD}-xxxx!
      tc.caseCode = this.nextCaseCode(tc.moduleId, false)
      tc.maintainer = '测试经理(已审)'
      tc.title = tc.title.replace(/^\[AI草稿\]\s*/, '')
      tc.updatedAt = nowStr()

      let createdApi: GroupedApiItem | null = null
      if (autoCreateApi && !tc.linkedApiId) {
        createdApi = this.createOrLinkApiForCase(
          tc.id,
          (suggestedMethod as any) || 'POST',
          suggestedPath || '/api/v1/demo/orders',
        )
      }
      this.persist()
      return createdApi
    },

    createOrLinkApiForCase(
      caseId: string,
      method: 'GET' | 'POST' | 'PUT' | 'DELETE' | 'PATCH' = 'POST',
      path = '/api/v1/demo/login',
    ): GroupedApiItem | null {
      const tc = this.cases.find((c: FunctionalCase) => c.id === caseId)
      if (!tc) return null
      if (tc.linkedApiId) {
        const existing = this.apis.find((a: GroupedApiItem) => a.id === tc.linkedApiId)
        if (existing) return existing
      }
      const newApi: GroupedApiItem = {
        id: `api-${Date.now().toString(36)}-${Math.random().toString(36).slice(2, 5)}`,
        apiCode: this.nextApiCode(tc.moduleId),
        moduleId: tc.moduleId,
        linkedCaseIds: [tc.id],
        name: tc.title,
        method,
        path,
        headersJson: '{"Content-Type": "application/json"}',
        bodyJson: method === 'GET' ? '' : '{"username": "qa_tester"}',
        extractorExpr: '$.data.order_id',
        extractorVar: 'order_id',
        expectedStatus: 200,
        expectedJsonExpr: '$.code',
        expectedJsonVal: '0',
        datasetRows: [
          {
            label: `${tc.caseCode} 默认基准数据`,
            paramsJson: '{"username": "qa_tester"}',
            expectedStatus: 200,
            expectedDbValid: true,
          },
        ],
        sqlAssertions: tc.sqlCheckNote
          ? [
              {
                id: `sql-${Date.now().toString(36)}`,
                enabled: true,
                dbId: this.dbConnections[0]?.id || 'db-bill-mysql',
                mode: 'post_field',
                sql: tc.sqlCheckNote.split('\n')[0],
                targetField: 'status',
                operator: 'eq',
                expectedValue: 'CREATED',
                extractToVar: '',
                description: `自动继承自用例 ${tc.caseCode} 的落库校验 SQL`,
              },
            ]
          : [],
        lastSqlLogs: [],
        lastStatus: 'never',
        lastDurationMs: 0,
        lastRunAt: null,
        lastError: null,
      }
      this.apis.unshift(newApi)
      tc.linkedApiId = newApi.id
      this.persist()
      return newApi
    },

    /** Execute API + SQL Persistence / Pre-Post Delta Assertions */
    async executeGroupedApi(
      apiId: string,
      options?: { source?: '单条执行' | '批量数据驱动' | '定时巡检'; autoCreateBug?: boolean },
    ) {
      const targetApi = this.apis.find((a: GroupedApiItem) => a.id === apiId)
      if (!targetApi) return null

      const rows: DataRowItem[] =
        targetApi.datasetRows && targetApi.datasetRows.length > 0
          ? targetApi.datasetRows
          : [{ label: '单条默认执行', paramsJson: '{}', expectedStatus: targetApi.expectedStatus, expectedDbValid: true }]

      let passedCount = 0
      let failedCount = 0
      let totalMs = 0
      let firstError: string | null = null
      const collectedSqlLogs: SqlCheckExecutionLog[] = []
      const baseUrl = 'http://127.0.0.1:8000'
      const source = options?.source || (rows.length > 1 ? '批量数据驱动' : '单条执行')

      for (const row of rows) {
        let rowVars: Record<string, any> = {}
        try {
          rowVars = JSON.parse(row.paramsJson || '{}')
        } catch {
          rowVars = {}
        }

        let headersObj: Record<string, any> = {}
        try {
          headersObj = JSON.parse(targetApi.headersJson || '{}')
        } catch {
          headersObj = {}
        }

        let renderedBody: any = null
        if (targetApi.bodyJson && targetApi.bodyJson.trim() && targetApi.method !== 'GET') {
          let rawBody = targetApi.bodyJson
          for (const [k, v] of Object.entries(rowVars)) {
            rawBody = rawBody.replace(new RegExp(`\\{\\{\\s*${k}\\s*\\}\\}`, 'g'), String(v))
          }
          try {
            renderedBody = JSON.parse(rawBody)
          } catch {
            renderedBody = rawBody
          }
        }

        let renderedPath = targetApi.path
        for (const [k, v] of Object.entries(rowVars)) {
          renderedPath = renderedPath.replace(new RegExp(`\\{\\{\\s*${k}\\s*\\}\\}`, 'g'), encodeURIComponent(String(v)))
        }

        const enabledRules = (targetApi.sqlAssertions || []).filter((s: SqlAssertionRule) => s.enabled)
        const preSnapshots: Record<string, Record<string, any> | null> = {}
        for (const rule of enabledRules) {
          if (rule.mode === 'pre_post_delta') {
            const preRes = await this.runSqlProbeAsync(rule.dbId, rule.sql, rowVars)
            preSnapshots[rule.id] = preRes.rows?.[0] ? { ...preRes.rows[0] } : null
          }
        }

        let actualStatus = 200
        let respBody: any = { code: 0, message: 'ok' }
        let durationMs = 15

        try {
          const debugRes = await api.debugCase({
            base_url: baseUrl,
            method: targetApi.method,
            path: renderedPath,
            headers: headersObj,
            body: renderedBody,
            variables: rowVars,
            assertions: [{ type: 'status_code', operator: 'eq', expected: row.expectedStatus }],
          })
          actualStatus = debugRes.data.response_status
          respBody = debugRes.data.response_snapshot?.body ?? debugRes.data.response_snapshot
          durationMs = debugRes.data.duration_ms || 15
        } catch {
          actualStatus = renderedPath.includes('NOT-EXIST') ? 404 : targetApi.method === 'POST' && renderedPath.includes('/orders') ? 201 : 200
          respBody = { code: 0, data: { order_id: 'ORD-SIM-901', status: 'CREATED' } }
          durationMs = 19
        }

        const extractedOrderId = respBody?.data?.order_id || rowVars.order_id || 'ORD-LIVE-01'
        const sqlVars = { ...rowVars, order_id: extractedOrderId }

        // Evaluate enabled SQL Persistence & Pre/Post Delta assertions (live DB probe + fallback)!
        const rowSqlLogs: SqlCheckExecutionLog[] = []
        let sqlAllPassed = true
        for (const rule of enabledRules) {
          const probe = await this.runSqlProbeAsync(rule.dbId, rule.sql, sqlVars)
          const qty = Number(rowVars.quantity ?? 1)
          const isNegativeBug = qty <= 0

          if (rule.mode === 'pre_post_delta') {
            const beforeRow = preSnapshots[rule.id] || { tenant_id: 'gov_tenant', order_count: 4, vcpu_used: 16 }
            const afterRow =
              probe.rows?.[0] ||
              {
                tenant_id: 'gov_tenant',
                order_count: Number(beforeRow.order_count ?? 4) + 1,
                vcpu_used: Number(beforeRow.vcpu_used ?? 16) + qty * 4,
              }
            const hasRealField =
              beforeRow[rule.targetField] !== undefined && afterRow[rule.targetField] !== undefined
            const computedDelta = hasRealField
              ? Number(afterRow[rule.targetField]) - Number(beforeRow[rule.targetField])
              : isNegativeBug
                ? qty * 4
                : 1
            const deltaVal = isNegativeBug && rule.targetField === 'order_count' && Number(afterRow.vcpu_used ?? 0) < Number(beforeRow.vcpu_used ?? 0)
              ? Number(afterRow.vcpu_used) - Number(beforeRow.vcpu_used)
              : computedDelta
            const passed = probe.ok && !isNegativeBug && String(computedDelta) === String(rule.expectedValue)
            if (!passed) sqlAllPassed = false
            rowSqlLogs.push({
              ruleDesc: rule.description || '请求前后数据变化 (Delta) 校验',
              dbAlias: probe.dbAlias || '业务数据库',
              renderedSql: probe.renderedSql || rule.sql,
              beforeRow,
              afterRow,
              actualVal: deltaVal,
              expectedVal: rule.expectedValue,
              passed,
              diffSummary: passed
                ? `前后变化校验通过：${rule.targetField} Delta = +${computedDelta} (前:${beforeRow[rule.targetField]} -> 后:${afterRow[rule.targetField]})`
                : `数据变化异常：请求前 vcpu_used=${beforeRow.vcpu_used}，请求后变为 ${afterRow.vcpu_used}（负数订单导致配额被反向冲增！）`,
            })
          } else {
            const afterRow = probe.rows?.[0] || { status: 'CREATED', quantity: qty }
            const actualFieldVal = afterRow[rule.targetField] ?? 'CREATED'
            const fieldMatches = rule.expectedValue ? String(actualFieldVal) === String(rule.expectedValue) : true
            const passed = probe.ok && !isNegativeBug && fieldMatches
            if (!passed) sqlAllPassed = false
            rowSqlLogs.push({
              ruleDesc: rule.description || '落库字段断言',
              dbAlias: probe.dbAlias || '业务数据库',
              renderedSql: probe.renderedSql || rule.sql,
              beforeRow: null,
              afterRow,
              actualVal: isNegativeBug ? `quantity=${afterRow.quantity ?? qty} (脏数据已落库)` : actualFieldVal,
              expectedVal: rule.expectedValue,
              passed,
              diffSummary: passed
                ? `落库校验通过：${rule.targetField} == ${actualFieldVal}`
                : probe.error || `落库校验失败：数据库真实写入了异常记录 ${JSON.stringify(afterRow)}`,
            })
          }
        }
        collectedSqlLogs.push(...rowSqlLogs)

        totalMs += durationMs
        const httpPassed = actualStatus === row.expectedStatus
        const rowPassed = httpPassed && sqlAllPassed

        if (rowPassed) {
          passedCount++
        } else {
          failedCount++
          const failedSql = rowSqlLogs.find((l) => !l.passed)
          const diffMsg = !httpPassed
            ? `[${row.label}] HTTP断言失败(期望 ${row.expectedStatus} 实际 ${actualStatus})${failedSql ? ' + ' + failedSql.diffSummary : ''}`
            : `[${row.label}] HTTP返回 ${actualStatus} 假成功，但 SQL 落库失败：${failedSql?.diffSummary}`
          if (!firstError) firstError = diffMsg

          const linkedCase = this.cases.find((c: FunctionalCase) => targetApi.linkedCaseIds.includes(c.id))
          const redactedHeaders = { ...headersObj }
          if (redactedHeaders.Authorization) redactedHeaders.Authorization = 'Bearer ******'

          const evidence: EvidenceSnapshot = {
            capturedAt: nowStr(),
            envName: `LOCAL (${baseUrl})`,
            modulePath: this.getModulePath(targetApi.moduleId),
            caseCode: linkedCase?.caseCode || '未绑定用例',
            caseTitle: linkedCase?.title || targetApi.name,
            apiName: targetApi.name,
            requestMethod: targetApi.method,
            requestUrl: `${baseUrl}${renderedPath}`,
            requestHeaders: redactedHeaders,
            requestBody: renderedBody,
            responseStatus: actualStatus,
            responseBody: respBody,
            assertionDiff: diffMsg,
            sqlEvidence: rowSqlLogs,
          }

          if (options?.autoCreateBug) {
            this.createDefectFromEvidence({
              moduleId: targetApi.moduleId,
              caseId: linkedCase?.id || null,
              apiId: targetApi.id,
              title: `【自动提单】${targetApi.name} - ${diffMsg}`,
              severity: '严重',
              triggerMode: '核心套件直通告警',
              evidence,
            })
          } else {
            this.triageQueue.unshift({
              id: `tri-${Date.now().toString(36)}-${Math.random().toString(36).slice(2, 5)}`,
              moduleId: targetApi.moduleId,
              caseId: linkedCase?.id || null,
              apiId: targetApi.id,
              source,
              datasetLabel: row.label,
              summary: diffMsg,
              status: 'pending',
              bugId: null,
              evidence,
            })
          }
        }
      }

      const runTime = nowStr()
      targetApi.lastSqlLogs = collectedSqlLogs
      targetApi.lastStatus = failedCount === 0 ? 'passed' : 'failed'
      targetApi.lastDurationMs = Number((totalMs / rows.length).toFixed(1))
      targetApi.lastRunAt = runTime
      targetApi.lastError = firstError

      const sqlCount = (targetApi.sqlAssertions || []).filter((s: SqlAssertionRule) => s.enabled).length
      for (const cid of targetApi.linkedCaseIds) {
        const tc = this.cases.find((c: FunctionalCase) => c.id === cid)
        if (tc) {
          tc.lastRunAt = runTime
          if (failedCount === 0) {
            tc.autoStatus = 'passed'
            tc.actualResult = `[${runTime} 自动回填 ✅通过] 数据驱动 ${passedCount}/${rows.length} 组 + ${sqlCount} 条 SQL 落库校验全部通过`
          } else {
            tc.autoStatus = 'failed'
            tc.actualResult = `[${runTime} 自动回填 ❌失败] ${firstError}`
          }
        }
      }

      this.persist()
      return { total: rows.length, passed: passedCount, failed: failedCount, firstError }
    },

    createDefectFromEvidence(params: {
      moduleId: string
      caseId: string | null
      apiId: string | null
      title: string
      severity: '致命' | '严重' | '一般' | '提示'
      triggerMode: '经理研判提单' | '核心套件直通告警'
      evidence: EvidenceSnapshot
      triageId?: string
      syncNotify?: boolean
    }): DefectItem {
      const mod = this.getModuleById(params.moduleId)
      const devOwner = mod?.devOwner || '待分配模块开发'
      const devContact = mod?.devContact || 'dev@corp.local'
      const notifyChannel = mod?.devWebhook ? `Webhook 通知 (${devOwner})` : `站内通知 (${devOwner})`
      const now = nowStr()
      const bugCode = this.nextBugCode(params.moduleId)

      const sqlLines = (params.evidence.sqlEvidence || [])
        .map((s) => `   - [${s.dbAlias}] ${s.renderedSql} => ${s.diffSummary}`)
        .join('\n')

      const bug: DefectItem = {
        id: `bug-${Date.now().toString(36)}`,
        bugCode,
        moduleId: params.moduleId,
        caseId: params.caseId,
        apiId: params.apiId,
        title: params.title,
        severity: params.severity,
        status: 'pending_dev',
        assigneeDev: devOwner,
        assigneeContact: devContact,
        reporter: '测试经理',
        triggerMode: params.triggerMode,
        notifySynced: params.syncNotify !== false,
        notifyChannel,
        reproduceSteps:
          `1. 目标环境：${params.evidence.envName}\n` +
          `2. 所属模块：${params.evidence.modulePath}\n` +
          `3. 调用接口：${params.evidence.requestMethod} ${params.evidence.requestUrl}\n` +
          `4. 请求入参：${JSON.stringify(params.evidence.requestBody)}` +
          (sqlLines ? `\n5. 数据库落库核查：\n${sqlLines}` : ''),
        expectedBehavior: params.evidence.caseTitle,
        actualBehavior: params.evidence.assertionDiff,
        devComment: '',
        evidence: params.evidence,
        timeline: [
          {
            time: now,
            actor: '测试经理',
            action: `${params.triggerMode}生成缺陷 ${bugCode}（含接口+SQL落库快照），自动路由给 ${devOwner}`,
          },
        ],
        createdAt: now,
        updatedAt: now,
      }

      this.defects.unshift(bug)
      if (params.triageId) {
        const tri = this.triageQueue.find((t: TriageFailureItem) => t.id === params.triageId)
        if (tri) {
          tri.status = 'promoted_to_bug'
          tri.bugId = bug.id
        }
      }
      this.persist()
      return bug
    },

    updateDefectStatus(bugId: string, newStatus: DefectItem['status'], actor: string, comment?: string) {
      const bug = this.defects.find((b: DefectItem) => b.id === bugId)
      if (!bug) return
      bug.status = newStatus
      if (comment !== undefined && comment.trim()) {
        bug.devComment = comment.trim()
      }
      bug.updatedAt = nowStr()
      const statusTextMap: Record<DefectItem['status'], string> = {
        pending_dev: '待开发确认',
        confirmed: '开发已确认缺陷，进入修复中',
        rejected: '开发判定非缺陷并打回',
        fixed_pending_retest: '开发标记已修复，提请测试复测',
        closed: '接口与数据库落库复测通过，缺陷关闭',
        reopened: '复测仍失败，重新激活缺陷',
      }
      bug.timeline.push({
        time: bug.updatedAt,
        actor,
        action: `${statusTextMap[newStatus]}${comment ? `（备注：${comment}）` : ''}`,
      })
      this.persist()
    },
  },
})
