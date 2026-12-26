<template>
  <el-dialog
    :model-value="modelValue"
    :title="isEdit ? '编辑接口' : '新建接口'"
    width="min(1120px, calc(100vw - 32px))"
    top="16px"
    :before-close="guardClose"
    :close-on-click-modal="false"
    destroy-on-close
    class="v3-iface-dialog"
    @update:model-value="(v: boolean) => emit('update:modelValue', v)"
    @open="resetForm"
  >
    <div class="iface-top">
      <div class="iface-top-left">
        <el-icon><Connection /></el-icon>
        <span>{{ isEdit ? '维护接口的文档、请求定义、断言与提取器；行为字段变更会使已有调试结论失效。' : '操作名使用 lowerCamelCase；中文摘要与接口文档为必填，便于项目内检索和复用。' }}</span>
      </div>
      <div class="iface-top-right">
        <el-select v-model="templateKey" placeholder="从模板填充" size="small" style="width: 152px" @change="applyTemplate">
          <el-option label="空白接口" value="blank" />
          <el-option label="注册用户（V3 演示）" value="register" />
          <el-option label="登录获取 Token" value="login" />
          <el-option label="创建订单" value="createOrder" />
          <el-option label="查询订单" value="queryOrder" />
        </el-select>
        <el-button size="small" @click="importVisible = true">
          <el-icon><Upload /></el-icon> 导入 JSON
        </el-button>
      </div>
    </div>

    <el-form label-width="92px" label-position="left" class="iface-form">
      <div class="form-grid">
        <el-form-item label="操作名" required>
          <el-input v-model="form.op_name" placeholder="如 createUser / payOrder" maxlength="64" />
          <div class="field-hint">动作型 lowerCamelCase，项目内唯一</div>
        </el-form-item>
        <el-form-item label="所属模块">
          <el-select v-model="form.module_id" placeholder="选择模块" clearable style="width: 100%">
            <el-option v-for="m in moduleOptions" :key="m.id" :label="m.label" :value="m.id" />
          </el-select>
        </el-form-item>
        <el-form-item label="请求方法" required>
          <el-select v-model="form.method" style="width: 100%">
            <el-option v-for="m in ['GET', 'POST', 'PUT', 'PATCH', 'DELETE', 'HEAD', 'OPTIONS']" :key="m" :label="m" :value="m" />
          </el-select>
        </el-form-item>
        <el-form-item label="请求路径" required>
          <el-input v-model="form.path" placeholder="/api/v1/demo/v3/register" />
          <div class="field-hint">相对路径将拼接测试环境 base_url；支持变量，如 /query-order/双花括号变量</div>
        </el-form-item>
        <el-form-item label="中文摘要" required class="span-2">
          <el-input v-model="form.summary" placeholder="一句话说明接口业务作用，如：注册测试用户账号" maxlength="120" />
        </el-form-item>
      </div>
      <el-tabs v-model="activeTab" class="iface-tabs">
        <el-tab-pane label="请求定义" name="request">
          <div class="form-section">
            <div class="section-head">
              <span class="v3-section-label">Headers</span>
              <el-button text size="small" @click="form.headers.push({ key: '', value: '' })"><el-icon><Plus /></el-icon> 添加 Header</el-button>
            </div>
            <div v-for="(row, idx) in form.headers" :key="'h' + idx" class="kv-row">
              <el-input v-model="row.key" placeholder="Key，如 Authorization" style="width: 210px" />
              <el-input v-model="row.value" :placeholder="headerValuePlaceholder" />
              <span style="flex:0 0 48px;text-align:center" class="field-hint">发送</span>
              <el-button text type="danger" @click="form.headers.splice(idx, 1)"><el-icon><Delete /></el-icon></el-button>
            </div>
            <div v-if="!form.headers.length" class="kv-empty">未配置请求头</div>
          </div>
          <div class="form-section">
            <div class="section-head">
              <span class="v3-section-label">Query 参数</span>
              <el-button text size="small" @click="form.query.push({ key: '', value: '' })"><el-icon><Plus /></el-icon> 添加参数</el-button>
            </div>
            <div v-for="(row, idx) in form.query" :key="'q' + idx" class="kv-row">
              <el-input v-model="row.key" placeholder="参数名" style="width: 210px" />
              <el-input v-model="row.value" placeholder="支持变量，同名可重复" :disabled="row.value===null" />
              <el-checkbox style="flex:0 0 48px" :model-value="row.value===null" @change="row.value=row.value===null?'':null">省略</el-checkbox>
              <el-button text type="danger" @click="form.query.splice(idx, 1)"><el-icon><Delete /></el-icon></el-button>
            </div>
            <div v-if="!form.query.length" class="kv-empty">未配置 Query 参数</div>
          </div>
          <div class="form-section">
            <div class="section-head">
              <span class="v3-section-label">请求体</span>
              <div class="body-type-line">
                <el-radio-group v-model="form.body_type" size="small" @change="onBodyTypeChange">
                  <el-radio-button label="json">JSON</el-radio-button>
                  <el-radio-button label="form">表单</el-radio-button>
                  <el-radio-button label="multipart">文件表单</el-radio-button>
                  <el-radio-button label="raw">Raw</el-radio-button>
                  <el-radio-button label="none">无请求体</el-radio-button>
                </el-radio-group>
              </div>
            </div>
            <div v-if="form.body_type === 'form'" class="kv-empty">数组按同名字段发送，空字符串保留，null 省略。</div>
            <HttpParts v-if="form.body_type === 'multipart'" :rows="form.parts" :pid="store.projectId" />
            <V3BodyEditor
              v-else-if="form.body_type !== 'none'"
              v-model="form.bodyText"
              :body-type="form.body_type"
              :rows="8"
              :placeholder="form.body_type === 'json' || form.body_type === 'form' ? bodyPlaceholder : '请求体内容'"
            />
            <div v-else class="kv-empty">当前接口不发送请求体</div>
          </div>
        </el-tab-pane>

        <el-tab-pane label="认证与会话" name="session">
          <el-form label-width="116px">
            <el-form-item label="自动 Cookie">
              <el-switch v-model="cookieEnabled" @change="(enabled:any) => form.transfer.cookie_group=enabled?'default':''" />
              <span class="field-hint">　仅在本次运行的同一数据行、来源、认证配置和会话组内共享。</span>
            </el-form-item>
            <el-form-item v-if="cookieEnabled" label="会话组">
              <el-button v-if="!form.transfer.cookie_group" link type="primary" @click="form.transfer.cookie_group='default'">恢复默认组</el-button>
              <el-input v-model.trim="form.transfer.cookie_group" maxlength="48" placeholder="如 buyer 或 reviewer" />
              <div class="field-hint">将登录与后续请求连线，使用相同组名。不同账号请分组，单接口调试结束即清空。</div>
            </el-form-item>
            <el-form-item label="环境认证">
              <el-select v-model="form.transfer.profile" clearable placeholder="不使用受管凭据" :loading="loadingProfiles">
                <el-option v-for="p in profiles" :key="p.name" :value="p.name"
                  :label="[p.name, p.oauth?'OAuth2':'', p.mtls?'mTLS':''].filter(Boolean).join(' · ')" />
              </el-select>
              <div class="field-hint">{{ profileHint }}</div>
            </el-form-item>
            <el-form-item label="使用说明">
              <div class="field-hint">服务端按项目、环境和 HTTPS 来源管理客户端凭据和证书。接口只保存别名，切换环境后需有同名配置。使用 OAuth2 请移除手填 Authorization，自动 Cookie 请移除手填 Cookie。</div>
            </el-form-item>
          </el-form>
        </el-tab-pane>

        <el-tab-pane label="传输与轮询" name="transfer">
          <el-form label-width="130px">
            <el-form-item label="单次超时 (ms)"><el-input-number v-model="form.transfer.timeout_ms" :min="100" :max="120000" /></el-form-item>
            <el-form-item label="请求策略">
              <el-checkbox v-model="form.transfer.encode_path">按路径段编码变量</el-checkbox>
              <el-checkbox v-model="form.transfer.follow" :disabled="!['GET','HEAD'].includes(form.method)">同源跳转（最多 3 次）</el-checkbox>
            </el-form-item>
            <el-form-item label="响应处理">
              <el-radio-group v-model="form.transfer.mode">
                <el-radio-button label="auto">文本 / JSON · 2 MiB</el-radio-button>
                <el-radio-button label="file">文件校验 · 32 MiB</el-radio-button>
                <el-radio-button label="graphql">GraphQL</el-radio-button>
                <el-radio-button label="sse">SSE</el-radio-button>
                <el-radio-button label="ndjson">NDJSON</el-radio-button>
                <el-radio-button label="xml">XML</el-radio-button>
                <el-radio-button label="soap">SOAP</el-radio-button>
              </el-radio-group>
            </el-form-item>
            <el-form-item v-if="form.transfer.mode==='file'" label="预期 MIME">
              <el-input v-model="form.transfer.mime" placeholder="如 application/pdf，空白表示不限定类型" />
              记录文件名、字节数和 SHA-256，不保存下载正文。空文件、HTML 和 JSON 将判失败。
            </el-form-item>
            <template v-if="['xml','soap'].includes(form.transfer.mode)">
              <el-form-item label="命名空间">
                <el-input v-model="form.transfer.namespaces" type="textarea" :rows="3" placeholder="每行一组，如 m=urn:demo" />
                <div class="field-hint">使用 Raw 请求体。XPath 从文档根开始，例如 .//m:Result 或 ./Item/@id，返回首个匹配值。</div>
              </el-form-item>
              <el-form-item v-if="form.transfer.mode==='soap'" label="SOAP Fault">
                <el-checkbox v-model="form.transfer.expect_fault">必须返回 Fault</el-checkbox>
                <div class="field-hint">已预置 soap 和 soap12 前缀。预期 HTTP 500 时另设状态码断言。SOAP 1.2 请指定 application/soap+xml 请求头。</div>
              </el-form-item>
            </template>
            <template v-if="form.transfer.mode==='graphql'">
              <el-form-item label="业务错误">
                <el-radio-group v-model="form.transfer.error_policy">
                  <el-radio-button label="strict">遇错即失败</el-radio-button>
                  <el-radio-button label="partial">允许部分成功</el-radio-button>
                  <el-radio-button label="expected">必须出现预期错误</el-radio-button>
                </el-radio-group>
              </el-form-item>
              <el-form-item v-if="form.transfer.error_policy!=='strict'" label="允许的错误码">
                <el-input v-model.trim="form.transfer.error_codes" placeholder="如 NOT_FOUND,FORBIDDEN" />
                <div class="field-hint">逐条检查 errors 中的 extensions.code，缺失或不在列表内均失败。</div>
              </el-form-item>
              <el-form-item label="数据校验">
                <div class="field-hint">在请求定义中配置 query、variables 等 JSON 字段。用 JSONPath 断言核对必需数据，例如 $.data.result.id。预期非 2xx 时请另设状态码断言。</div>
              </el-form-item>
            </template>
            <template v-if="['sse','ndjson'].includes(form.transfer.mode)">
              <el-form-item label="结束字段">
                <el-input v-model.trim="form.transfer.end_path" :placeholder="form.transfer.mode==='sse'?'如 $.status，留空匹配整段 data 文本':'必填，例如 $.status'" />
              </el-form-item>
              <el-form-item label="结束值">
                <el-input v-model="form.transfer.end_value" placeholder="如 DONE、true 或 [DONE]" />
                <div class="field-hint">匹配后立即停止，结束事件计入总数。断流、超时或达到上限仍未匹配均失败。</div>
              </el-form-item>
              <el-form-item label="空闲超时 (ms)">
                <el-input-number v-model="form.transfer.idle_ms" :min="100" :max="120000" />
                <span class="field-hint">　整次读取仍受单次超时限制</span>
              </el-form-item>
              <el-form-item label="事件上限">
                <el-input-number v-model="form.transfer.max_events" :min="1" :max="500" />
                <span class="field-hint">　累计最多 2 MiB</span>
              </el-form-item>
              <el-form-item label="断言与提取">
                <div class="field-hint">$.count 为事件总数，$.events[0].data 为首个事件内容，$.last.data 为结束事件。仅支持真实响应。</div>
              </el-form-item>
            </template>
            <template v-if="form.method==='GET' && form.transfer.mode==='auto'">
              <el-divider content-position="left">异步任务查询 · 仅 GET，提交请求不会自动重发</el-divider>
              <el-form-item label="状态 JSONPath"><el-input v-model.trim="form.transfer.poll_path" placeholder="如 $.status，留空关闭轮询" /></el-form-item>
              <template v-if="form.transfer.poll_path">
                <el-form-item v-for="item in [['pending','处理中'],['success','成功'],['failure','失败']]" :key="item[0]" :label="item[1]">
                  <el-input v-model="form.transfer[item[0]]" placeholder="多个状态用英文逗号分隔，遇到未知状态立即停止" />
                </el-form-item>
                <div class="poll-grid"><el-form-item label="最多查询次数"><el-input-number v-model="form.transfer.attempts" :min="1" :max="20" /></el-form-item>
                <el-form-item label="间隔 (ms)"><el-input-number v-model="form.transfer.interval_ms" :min="100" :max="60000" /></el-form-item>
                <el-form-item label="总时限 (ms)"><el-input-number v-model="form.transfer.deadline_ms" :min="100" :max="120000" /></el-form-item></div>
                <small>最多请求 {{ form.transfer.attempts }} 次，总时限 {{ form.transfer.deadline_ms }} ms，先达到的限制生效。</small>
              </template>
            </template>
          </el-form>
        </el-tab-pane>
        <el-tab-pane label="断言与 SQL 校验" name="assertions">
          <div class="form-section">
            <div class="section-head">
              <span class="v3-section-label">响应断言 / SQL 落库校验</span>
              <el-button text size="small" @click="addAssertion"><el-icon><Plus /></el-icon> 添加断言</el-button>
            </div>
            <div v-for="(a, idx) in form.assertions" :key="'a' + idx" class="assertion-row">
              <el-select v-model="a.type" @change="onAssertionTypeChange(a)">
                <el-option label="状态码" value="status_code" />
                <el-option label="JSONPath" value="jsonpath" />
                <el-option label="XPath" value="xpath" />
                <el-option label="SQL 校验" value="sql" />
                <el-option label="响应文本包含" value="body_contains" />
                <el-option label="响应头" value="header" />
                <el-option label="文件名" value="filename" />
                <el-option label="字节数" value="size" />
                <el-option label="内容类型" value="mime" />
                <el-option label="SHA-256" value="sha256" />
                <el-option label="响应耗时(ms)" value="response_time" />
              </el-select>
              <el-input v-if="['xpath','header','jsonpath'].includes(a.type)" v-model="a.expr" :placeholder="a.type==='header'?'响应头名称':a.type==='xpath'?'.//m:Result':'$.data.status'" />
              <el-input v-else-if="a.type==='sql'" v-model="a.column" placeholder="列名（默认首列）"/>
              <span v-else class="field-hint">取自响应</span>
              <el-select v-model="a.operator"><el-option v-for="op in operatorOptions" :key="op.value" :label="op.label.split(' ')[0]" :value="op.value"/></el-select>
              <template v-if="!['exists','not_null'].includes(a.operator)">
                <el-select v-model="a.kind" placeholder="期望类型" @change="a.expectedRaw=''"><el-option v-for="(label,k) in kinds" :key="k" :value="k" :label="label"/></el-select>
                <el-select v-if="a.kind==='boolean'" v-model="a.expectedRaw" placeholder="期望值"><el-option value="true"/><el-option value="false"/></el-select>
                <el-input v-else-if="!['null','empty'].includes(a.kind)" v-model="a.expectedRaw" placeholder="期望值" />
                <span v-else>{{ kinds[a.kind] }}</span>
              </template>
              <span v-else style="grid-column:span 2">无需期望值</span>
              <el-button text type="danger" @click="form.assertions.splice(idx, 1)"><el-icon><Delete /></el-icon></el-button>
              <template v-if="a.type==='sql'">
                <el-input style="grid-column:span 3" v-model="a.sql" placeholder="只读 SELECT 语句"/>
                <el-input style="grid-column:span 2" v-model="a.label" placeholder="校验说明（可选）"/>
              </template>
            </div>
            <div v-if="!form.assertions.length" class="kv-empty">未配置断言：运行时按 HTTP 2xx 判定成功；建议至少配置状态码断言</div>
            <div class="field-hint">SQL 校验针对本地演示库（只读 SELECT）；期望值可使用变量，如 <span class="v3-mono">nodes.createSubs.subsId</span>。</div>
          </div>
          <div class="form-section">
            <div class="section-head">
              <span class="v3-section-label">输出变量提取器</span>
              <el-button text size="small" @click="form.extractors.push({ name: '', source: 'json', expr: '' })"><el-icon><Plus /></el-icon> 添加提取器</el-button>
            </div>
            <div v-for="(ex, idx) in form.extractors" :key="'e' + idx" class="kv-row" :class="{'incomplete':!!ex.name?.trim()!==!!ex.expr?.trim()}">
              <el-input v-model="ex.name" placeholder="变量名，如 token" style="width: 160px" />
              <el-select v-model="ex.source" style="width: 110px">
                <el-option label="JSONPath" value="json" />
                <el-option label="响应头" value="header" />
                <el-option label="XPath" value="xpath" />
                <el-option label="正则" value="regex" />
              </el-select>
              <el-input v-model="ex.expr" :placeholder="ex.source === 'json' ? '$.data.token' : ex.source === 'header' ? 'X-Trace-Id' : ex.source === 'xpath' ? './/m:Result' : '正则表达式'" />
              <el-button text type="danger" @click="form.extractors.splice(idx, 1)"><el-icon><Delete /></el-icon></el-button>
            </div>
            <div v-if="!form.extractors.length" class="kv-empty">未配置提取器；输出可在下游通过 nodes.节点别名.变量名 引用（Token 等敏感输出在证据中会脱敏）</div>
          </div>
        </el-tab-pane>

        <el-tab-pane v-if="interfaceId" label="Mock 场景" name="mock">
          <MockScenes :interface-id="interfaceId"/>
        </el-tab-pane>
        <el-tab-pane label="接口文档与预览" name="preview">
          <el-form-item label="接口文档" required>
            <el-input v-model="form.doc" type="textarea" :rows="5" placeholder="说明业务作用、请求与响应、数据效果及变量约定"/>
          </el-form-item>
          <div class="doc-preview">
            <div class="doc-head">
              <span class="v3-method" :class="'m-' + form.method.toLowerCase()">{{ form.method }}</span>
              <span class="doc-path v3-mono">{{ form.path }}</span>
            </div>
            <h4>{{ form.op_name }} · {{ form.summary || '未填写摘要' }}</h4>
            <pre class="doc-body">{{ form.doc || '未填写接口文档' }}</pre>
            <div class="doc-meta">
              <span>断言 {{ form.assertions.length }} 条</span>
              <span>提取器 {{ filledExtractors.length }} 个</span>
              <span>模块 {{ moduleName(form.module_id) }}</span>
            </div>
          </div>
        </el-tab-pane>
      </el-tabs>
    </el-form>

    <template #footer>
      <div class="dialog-footer">
        <el-button v-if="isEdit" type="danger" plain @click="removeInterface">删除接口</el-button>
        <span class="footer-grow"></span>
        <el-button @click="guardClose(()=>emit('update:modelValue', false))">取消</el-button>
        <el-button type="primary" :loading="saving" @click="save()">保存接口</el-button>
        <el-button :disabled="saving" @click="save(true)">保存并调试</el-button>
      </div>
    </template>

    <el-dialog v-model="importVisible" title="导入接口 JSON" width="600px" append-to-body>
      <div class="field-hint" style="margin-bottom: 8px">粘贴接口 JSON 对象（支持 op_name / summary / doc / method / path / headers / query / body / assertions / extractors / module_id），将填充到当前表单，保存后生效。</div>
      <el-input v-model="importText" type="textarea" :rows="10" class="v3-mono-input" placeholder='{"op_name":"createUser","summary":"...","doc":"...","method":"POST","path":"/api/v1/demo/v3/register"}' />
      <template #footer>
        <el-button @click="importVisible = false">取消</el-button>
        <el-button type="primary" @click="applyImportJson">解析并填充</el-button>
      </template>
    </el-dialog>
  </el-dialog>
</template>

<script setup lang="ts">
import { computed, reactive, ref, watch } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { Connection, Delete, Plus, Upload } from '@element-plus/icons-vue'
import { useV3WorkspaceStore } from '@/stores/v3Workspace'
import { moduleLabel, prettyJson, safeParseJson } from '@/utils/v3'
import V3BodyEditor from './V3BodyEditor.vue'

const props = defineProps<{
  modelValue: boolean
  interfaceId?: string | null
  defaultModuleId?: string | null
}>()
const emit = defineEmits<{
  (e: 'update:modelValue', value: boolean): void
  (e: 'trial', interfaceId: string): void
  (e: 'saved', interfaceId: string): void
}>()

import HttpParts from './HttpParts.vue'
import MockScenes from './MockScenes.vue'
const store = useV3WorkspaceStore()
const isEdit = computed(() => Boolean(props.interfaceId && store.interfaces.some((i) => i.id === props.interfaceId)))
const activeTab = ref('request')
import { http } from '@/api/client'
const profiles = ref<Array<{name:string; oauth:boolean; mtls:boolean}>>([])
const loadingProfiles = ref(false)
const profileHint = ref('')
watch(() => [activeTab.value, store.projectId, store.envId, props.modelValue], async (_, __, invalidate) => {
  if (activeTab.value !== 'session' || !props.modelValue) return
  let stale = false
  invalidate(() => { stale = true })
  profiles.value = []
  profileHint.value = ''
  if (!store.envId) { profileHint.value = '请先选择环境'; return }
  loadingProfiles.value = true
  try {
    const res = await http.get<any,any>('/projects/'+store.projectId+'/v3/http-profiles', { params:{env_id:store.envId} })
    if (stale) return
    profiles.value = res.data
    profileHint.value = profiles.value.length ? '仅显示当前环境已授权的配置。' : '当前环境暂无受管凭据，可继续使用普通请求。'
  } catch {
    if (!stale) profileHint.value = '无法获取配置，请检查项目权限。'
  } finally {
    if (!stale) loadingProfiles.value = false
  }
})
const templateKey = ref('')
const saving = ref(false)
const importVisible = ref(false)
const importText = ref('')
const headerValuePlaceholder = 'Value，如 Bearer {{nodes.xxx.token}}'
const bodyPlaceholder = '{\n  "phone": "{{data.phone}}"\n}'

const defaults = () => ({ timeout_ms: 30000, mode: 'auto', encode_path: false, follow: false, mime: '',
  namespaces: '', expect_fault: false, profile: '', cookie_group: '',
  error_policy: 'strict', error_codes: '', end_path: '', end_value: '', idle_ms: 5000, max_events: 50,
  poll_path: '', success: 'DONE', pending: 'PENDING,RUNNING', failure: 'FAILED', attempts: 5, interval_ms: 1000, deadline_ms: 30000 })
const form = reactive<any>({
  transfer: defaults(), parts: [],
  op_name: '',
  module_id: null as string | null,
  summary: '',
  doc: '',
  method: 'POST',
  path: '',
  body_type: 'json',
  bodyText: '',
  headers: [] as Array<{ key: string; value: string }>,
  query: [] as Array<{ key: string; value: string }>,
  assertions: [] as any[],
  extractors: [] as any[],
})

const moduleOptions = computed(() => store.modules.map((m) => ({ id: m.id, label: moduleLabel(store.modules, m.id) })))
const operatorOptions = [
  { label: '等于 eq', value: 'eq' },
  { label: '不等于 ne', value: 'ne' },
  { label: '包含 contains', value: 'contains' },
  { label: '不包含 not_contains', value: 'not_contains' },
  { label: '大于等于 gte', value: 'gte' },
  { label: '小于等于 lte', value: 'lte' },
  { label: '存在 exists', value: 'exists' },
  { label: '非空 not_null', value: 'not_null' },
]

function moduleName(id: string | null) {
  return id ? moduleLabel(store.modules, id) : '未分组'
}

function rowsFromObject(obj: any): Array<{ key: string; value: string | null }> {
  return Object.keys(obj || {}).flatMap(key => [obj[key]].flat().map(value => ({ key, value: value == null ? null : String(value) })))
}

function rowsToObject(rows: Array<{ key: string; value: string }>): Record<string, string> {
  const out: Record<string, any> = Object.create(null)
  rows.forEach(({key, value}) => {
    const k = key.trim()
    if (k) out[k] = k in out ? [out[k], value].flat() : value
  })
  return out
}

function parseBodyText(bodyType: string, text: string): any {
  if (bodyType === 'none') return null
  if (bodyType === 'raw') return text
  if (!text.trim()) return null
  const parsed = safeParseJson(text)
  if (!parsed.ok) throw new Error('请求体不是合法 JSON：' + parsed.error)
  return parsed.value
}

const kinds:Record<string,string>={string:'字符串',number:'数字',boolean:'布尔',null:'null',empty:'空字符串',json:'JSON'}
function normalizeAssertionForForm(a:any){
  const v=a.expected
  const kind=v===null?'null':v===''?'empty':typeof v==='object'?'json':v===undefined?'string':typeof v
  return {...a,type:a.type||'status_code', operator:a.operator||'eq',expr:a.expr||'',sql:a.sql||'',kind,
    expectedRaw:kind==='json'?JSON.stringify(v):String(v??''),label:a.label||''}
}
function expectedValue(a:any){
  const raw=String(a.expectedRaw??'')
  if(a.kind==='empty')return ''
  if(a.kind==='null')return null
  if(!raw.length)throw Error('请填写期望值，空文本请选择「空字符串」')
  if(a.kind==='number'){
    if(!raw.trim()||!Number.isFinite(Number(raw)))throw Error('需要有效数字')
    return Number(raw)
  }
  if(a.kind==='boolean'){
    if(!['true','false'].includes(raw))throw Error('请选择布尔值')
    return raw==='true'
  }
  if(a.kind==='json'){
    const parsed=JSON.parse(raw)
    if(!parsed||typeof parsed!=='object')throw Error('请填写 JSON 对象或数组')
    return parsed
  }
  return raw
}

const templates: Record<string, any> = {
  register: {
    op_name: 'createUser', summary: '注册测试用户账号', method: 'POST', path: '/api/v1/demo/v3/register',
    doc: 'POST /api/v1/demo/v3/register\n作用：创建一个新的测试会员账号，返回 userId 与鉴权 Token。\n请求体：phone（必填，11 位手机号）、idNo（证件号）、name（姓名）。\n成功响应：code=0，data.userId、data.token；手机号重复返回 409。\n数据效果：写入 v3_demo_members 表。',
    body_type: 'json', body: { phone: '{{data.phone}}', idNo: '{{data.idNo}}', name: '{{data.name}}' },
    headers: {}, query: {},
    assertions: [
      { type: 'status_code', operator: 'eq', expected: 200 },
      { type: 'jsonpath', operator: 'eq', expr: '$.code', expected: 0 },
    ],
    extractors: [
      { name: 'userId', source: 'json', expr: '$.data.userId' },
      { name: 'token', source: 'json', expr: '$.data.token' },
    ],
  },
  login: {
    op_name: 'login', summary: '演示登录获取 Token', method: 'POST', path: '/api/v1/demo/login',
    doc: 'POST /api/v1/demo/login\n作用：登录内置演示系统，返回演示 Token；后续订单接口在请求头携带 Authorization: Bearer Token。\n请求体：username、password。\n成功响应：code=0，data.access_token。',
    body_type: 'json', body: { username: '{{data.username}}', password: '{{data.password}}' },
    headers: {}, query: {},
    assertions: [
      { type: 'status_code', operator: 'eq', expected: 200 },
      { type: 'jsonpath', operator: 'eq', expr: '$.code', expected: 0 },
    ],
    extractors: [{ name: 'token', source: 'json', expr: '$.data.access_token' }],
  },
  createOrder: {
    op_name: 'createOrder', summary: '创建云主机订单（V2 演示靶场）', method: 'POST', path: '/api/v1/demo/orders',
    doc: 'POST /api/v1/demo/orders\n作用：在 V2 演示靶场创建一条云主机订单并扣减配额，可验证动态函数、变量提取与 SQL 落库证据。\n请求头：Authorization: Bearer 上游 token。\n请求体：product（可用动态函数生成唯一规格）、quantity。\n成功响应：201，code=0，data.order_id、data.status=CREATED。',
    body_type: 'json', body: { product: 'ecs-4c8g-{{$uuid}}', quantity: 1 },
    headers: [{ key: 'Authorization', value: 'Bearer {{nodes.login.token}}' }], query: {},
    assertions: [
      { type: 'status_code', operator: 'eq', expected: 201 },
      { type: 'jsonpath', operator: 'eq', expr: '$.data.status', expected: 'CREATED' },
      { type: 'sql', operator: 'eq', sql: "SELECT COUNT(*) AS cnt FROM t_cloud_orders WHERE order_id = '{{nodes.createOrder.order_id}}'", expected: 1, label: '订单落库校验' },
    ],
    extractors: [
      { name: 'order_id', source: 'json', expr: '$.data.order_id' },
      { name: 'created_product', source: 'json', expr: '$.data.product' },
    ],
  },
  queryOrder: {
    op_name: 'queryOrder', summary: '回查订单状态（V2 演示靶场）', method: 'GET', path: '/api/v1/demo/orders/{{data.orderId}}',
    doc: 'GET /api/v1/demo/orders/{order_id}\n作用：按订单号回查订单状态，验证下单闭环。\n请求头：Authorization: Bearer 上游 token。\n路径参数：orderId（节点中可覆盖为上游输出）。\n成功响应：code=0，data.product、data.status=CREATED。',
    body_type: 'none', body: null,
    headers: [{ key: 'Authorization', value: 'Bearer {{data.token}}' }], query: {},
    assertions: [
      { type: 'status_code', operator: 'eq', expected: 200 },
      { type: 'jsonpath', operator: 'eq', expr: '$.data.status', expected: 'CREATED' },
    ],
    extractors: [],
  },
}

const templateTitles: Record<string, string> = {
  register: 'V3 注册用户', login: '演示登录', createOrder: '创建订单', queryOrder: '查询订单',
}

function setFromInterface(iface: any) {
  form.transfer = { ...defaults(), ...iface.transfer }
  cookieEnabled.value=!!form.transfer.cookie_group
  form.parts = iface.body_type === 'multipart' && Array.isArray(iface.body) ? iface.body.map((x:any)=>({...x})) : []
  form.op_name = iface.op_name || ''
  form.module_id = iface.module_id || null
  form.summary = iface.summary || ''
  form.doc = iface.doc || ''
  form.method = (iface.method || 'POST').toUpperCase()
  form.path = iface.path || ''
  form.body_type = iface.body_type || (iface.body === null || iface.body === undefined ? 'none' : 'json')
  form.bodyText = form.body_type === 'json' ? prettyJson(iface.body ?? {}) : form.body_type === 'form' ? prettyJson(iface.body ?? {}) : form.body_type === 'raw' ? String(iface.body ?? '') : ''
  form.headers = rowsFromObject(iface.headers || {})
  form.query = rowsFromObject(iface.query || {})
  form.assertions = (iface.assertions || []).map(normalizeAssertionForForm)
  form.extractors = (iface.extractors || []).map((e: any) => ({ ...e }))
}

function blankForm() {
  setFromInterface({
    op_name: '', module_id: props.defaultModuleId || null, summary: '', doc: '', method: 'POST', path: '',
    body_type: 'json', body: {}, headers: {}, query: {}, assertions: [], extractors: [],
  })
}

const cookieEnabled=ref(false)
let baseline=''
async function guardClose(done:()=>void){
  if(saving.value)return
  if(JSON.stringify(form)!==baseline){
    try{await ElMessageBox.confirm('关闭将丢失本次修改。','接口尚未保存',{confirmButtonText:'放弃修改',cancelButtonText:'继续编辑'})}
    catch{return}
  }
  done()
}
function resetForm() {
  activeTab.value = 'request'
  templateKey.value = ''
  importVisible.value = false
  importText.value = ''
  const existing = props.interfaceId ? store.interfaces.find((i) => i.id === props.interfaceId) : null
  if (existing) setFromInterface(existing)
  else blankForm()
  baseline=JSON.stringify(form)
}

watch(
  () => props.modelValue,
  (open) => {
    if (open) setTimeout(resetForm, 0)
  },
)

watch(
  () => props.interfaceId,
  () => {
    if (props.modelValue) resetForm()
  },
)

function applyTemplate(key: string) {
  if (!key) return
  if (key === 'blank') {
    blankForm()
    templateKey.value = ''
    return
  }
  const tpl = templates[key]
  if (!tpl) return
  setFromInterface({ ...tpl, module_id: form.module_id || props.defaultModuleId || null })
  templateKey.value = ''
  ElMessage.success(`已填充模板：${templateTitles[key] || key}`)
}

function onBodyTypeChange() {
  if (form.body_type === 'none') {
    form.bodyText = ''
  } else if (form.body_type === 'json' && !form.bodyText.trim()) {
    form.bodyText = '{\n  \n}'
  }
}

function addAssertion() {
  form.assertions.push({ type: 'status_code', operator: 'eq', expr: '', sql: '', expectedRaw: '200', kind:'number', label: '' })
}

function onAssertionTypeChange(a: any) {
  a.kind=['sql','status_code','response_time','size'].includes(a.type)?'number':'string'
  a.expr=''
  if (a.type === 'status_code') {
    a.expectedRaw = '200'
    a.operator = 'eq'
  } else if (a.type === 'jsonpath') {
    a.operator = 'eq'
    a.expectedRaw = ''
  } else if (a.type === 'sql') {
    a.operator = 'eq'
    a.expectedRaw = '1'
  } else if (a.type === 'body_contains') {
    a.operator = 'contains'
    a.expectedRaw = ''
  } else if (a.type === 'response_time') {
    a.operator = 'lte'
    a.expectedRaw = '3000'
  } else {
    a.operator = 'eq'
    a.expectedRaw = ''
    a.expr = ''
  }
}

function applyImportJson() {
  const parsed = safeParseJson(importText.value)
  if (!parsed.ok) {
    ElMessage.error('JSON 解析失败：' + parsed.error)
    return
  }
  const data = parsed.value
  if (!data || typeof data !== 'object' || Array.isArray(data)) {
    ElMessage.error('请粘贴一个接口 JSON 对象')
    return
  }
  setFromInterface(data)
  importVisible.value = false
  importText.value = ''
  ElMessage.success('已填充接口字段，请检查后保存')
}

function buildAssertions(){
  return form.assertions.map((a:any,i:number)=>{
    const out:any={type:a.type,operator:a.operator||'eq'}
    try{
      if(['header','jsonpath','xpath'].includes(a.type)){
        if(!a.expr?.trim())throw Error('请填写目标表达式')
        out.expr=a.expr.trim()
      }
      if(a.type==='sql'){
        if(!a.sql?.trim())throw Error('请填写只读 SQL')
        Object.assign(out,{sql:a.sql,label:a.label,column:a.column})
      }
      if(!['exists','not_null'].includes(out.operator))out.expected=expectedValue(a)
      return out
    }catch(e:any){throw Error('断言 '+(i+1)+' · '+e.message)}
  })
}
const filledExtractors=computed(()=>form.extractors.filter((e:any)=>e.name?.trim()||e.expr?.trim()))
async function save(trial=false) {
  if(saving.value)return
  if(cookieEnabled.value&&!form.transfer.cookie_group){
    activeTab.value='session'
    return ElMessage.warning('请填写会话组，或关闭自动 Cookie')
  }
  if (!form.op_name || !form.summary.trim() || !form.doc.trim()) {
    if(!form.doc.trim())activeTab.value='preview'
    ElMessage.warning('操作名、中文摘要、接口文档均为必填')
    return
  }
  if (!/^[a-z][A-Za-z0-9]*$/.test(form.op_name)) {
    ElMessage.warning('操作名需为 lowerCamelCase（小写字母开头，仅字母数字），如 createUser、payOrder')
    return
  }
  if (!form.path.trim()) {
    ElMessage.warning('请求路径不能为空')
    return
  }
  const dup = store.interfaces.find((i) => i.op_name === form.op_name && i.id !== (props.interfaceId || ''))
  if (dup) {
    ElMessage.warning(`操作名已被接口「${dup.summary || dup.op_name}」占用，请修改`)
    return
  }
  const t = form.transfer
  if (form.assertions.some((a:any) => a.type==='xpath' && !a.expr)) {
    activeTab.value = 'assertions'
    ElMessage.warning('请填写 XPath 路径')
    return
  }
  let issue = ''
  if (t.mode === 'graphql' && t.error_policy !== 'strict' && !t.error_codes.split(',').some((x:string) => x.trim())) issue = '请指定 GraphQL 错误码'
  if (['sse','ndjson'].includes(t.mode)) {
    if (form.method === 'HEAD') issue = 'HEAD 没有流式响应体'
    else if (t.mode === 'ndjson' && !t.end_path) issue = '请指定 NDJSON 结束字段'
    else if (!String(t.end_value).trim()) issue = '请指定流结束值'
  }
  if (issue) {
    activeTab.value = 'transfer'
    ElMessage.warning(issue)
    return
  }
  let body: any = null
  try {
    if (form.body_type === 'multipart' && (!form.parts.length || form.parts.some((r:any)=>!r.name.trim() || (r.kind==='file' && !r.value)))) throw Error('请补全表单字段和文件版本')
    body = form.body_type === 'multipart' ? form.parts.map((r:any)=>({...r})) : parseBodyText(form.body_type, form.bodyText)
  } catch (e: any) {
    ElMessage.error(e.message)
    return
  }
  let assertions:any[]
  try{
    assertions=buildAssertions()
    if(filledExtractors.value.some((e:any)=>!e.name?.trim()||!e.expr?.trim()))throw Error('请补全提取器名称和表达式')
    if(!['xml','soap'].includes(t.mode)&&(assertions.some(a=>a.type==='xpath')||filledExtractors.value.some((e:any)=>e.source==='xpath')))throw Error('请先选择 XML 或 SOAP 响应处理')
  }catch(e:any){
    activeTab.value='assertions'
    return ElMessage.warning(e.message)
  }
  const extractors = filledExtractors.value
    .map((e: any) => ({ name: e.name.trim(), source: e.source || 'json', expr: String(e.expr || '').trim() }))
  const payload = {
    op_name: form.op_name.trim(),
    module_id: form.module_id || null,
    summary: form.summary.trim(),
    doc: form.doc.trim(),
    method: form.method,
    path: form.path.trim(),
    headers: rowsToObject(form.headers),
    query: rowsToObject(form.query),
    transfer: { ...form.transfer, follow: ['GET','HEAD'].includes(form.method) && form.transfer.follow,
      poll_path: form.method === 'GET' && form.transfer.mode==='auto' ? form.transfer.poll_path : '' },
    body_type: form.body_type,
    body,
    assertions,
    extractors,
  }
  saving.value = true
  try {
    let id = props.interfaceId || ''
    if (isEdit.value && id) {
      store.updateInterface(id, payload)
    } else {
      const created = store.createInterface(payload)
      id = created.id
    }
    await store.saveNow()
    ElMessage.success(isEdit.value ? '接口已保存' : '接口已创建')
    emit('saved', id)
    if(trial)emit('trial',id)
    emit('update:modelValue', false)
  } catch {
    // axios interceptor already shows error
  } finally {
    saving.value = false
  }
}

async function removeInterface() {
  if (!props.interfaceId) return
  try {
    await ElMessageBox.confirm('删除后不可恢复；被用例节点引用的接口需先解除引用。确定删除该接口吗？', '删除接口', {
      type: 'warning', confirmButtonText: '删除', cancelButtonText: '取消',
    })
  } catch {
    return
  }
  const res = store.deleteInterface(props.interfaceId)
  if (!res.ok) {
    ElMessage.warning(res.reason || '接口正在被引用，无法删除')
    return
  }
  try {
    await store.saveNow()
  } catch {
    // ignored
  }
  ElMessage.success('接口已删除')
  emit('update:modelValue', false)
}
</script>

<style>
.v3-iface-dialog.el-dialog {display:flex;flex-direction:column;height:calc(100dvh - 32px);margin-bottom:0;overflow:hidden;padding:20px 24px}
.v3-iface-dialog .el-dialog__body,.v3-iface-dialog .iface-form,.v3-iface-dialog .iface-tabs {display:flex;flex-direction:column;flex:1;min-height:0}
.v3-iface-dialog .iface-tabs>.el-tabs__content {overflow:auto;overscroll-behavior:contain;padding-right:8px;scrollbar-gutter:stable}
.v3-iface-dialog .iface-tabs>.el-tabs__header {margin-bottom:6px;flex:none}
.v3-iface-dialog .el-dialog__footer {border-top:1px solid var(--el-border-color-lighter);padding-top:12px}
.v3-iface-dialog .form-grid .el-form-item {margin-bottom:8px}
.v3-iface-dialog .form-grid .field-hint {display:none}
.v3-iface-dialog .iface-tabs .el-form-item__content {gap:6px;min-width:0}
@media(max-height:680px),(max-width:840px){
.v3-iface-dialog .iface-top-left {display:none}
.v3-iface-dialog .el-dialog__body {overflow:auto;display:block}
.v3-iface-dialog .iface-top .iface-top-left {display:none}
.v3-iface-dialog .iface-form .form-grid {grid-template-columns:minmax(0,1fr)}
.v3-iface-dialog .iface-form .form-grid .span-2 {grid-column:auto}
.v3-iface-dialog .iface-tabs>.el-tabs__content{overflow:visible}
.v3-iface-dialog .form-grid {grid-template-columns:minmax(0,1fr)}
.v3-iface-dialog .form-grid .span-2 {grid-column:auto}
}
</style>
<style scoped>
.iface-top {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  margin: -4px 0 14px;
  padding: 9px 12px;
  border-radius: 9px;
  background: #f8fafc;
  border: 1px solid #eef2f7;
  flex-wrap: wrap;
}
html.dark .iface-top { background: #141e30; border-color: #263247; }
.iface-top-left {
  display: flex;
  align-items: center;
  gap: 7px;
  font-size: 12.5px;
  color: var(--qa-muted);
  flex: 1;
  min-width: 280px;
}
.iface-top-right { display: flex; align-items: center; gap: 8px; }
.form-grid {
  display: grid;
  grid-template-columns: 1fr 1fr;
  column-gap: 18px;
}
.form-grid .span-2 { grid-column: span 2; }
.form-grid :deep(.el-form-item) { margin-bottom: 14px; }
.field-hint { font-size: 11.5px; line-height: 1.45; color: var(--qa-muted); margin-top: 3px; }
.iface-tabs { margin-top: 2px; }
.poll-grid {display:grid;grid-template-columns:repeat(auto-fit,minmax(300px,1fr));gap:8px}
.kv-row :deep(.el-input:first-child) {flex:0 0 26%}
.kv-row :deep(.el-checkbox__label){padding-left:4px}
.form-grid :deep(.el-form-item__content){align-items:flex-start}
.form-grid :deep(.el-form-item__label){white-space:nowrap}

.form-section { padding: 12px 0 6px; border-bottom: 1px dashed var(--qa-border); }
.form-section:last-child { border-bottom: 0; }
.section-head { display: flex; align-items: center; justify-content: space-between; margin-bottom: 8px; }
.kv-row { display: flex; align-items: center; gap: 8px; margin-bottom: 7px; }
.incomplete :deep(.el-input__wrapper) {box-shadow:0 0 0 1px var(--el-color-warning) inset}
.kv-row .el-input { flex: 1; min-width: 0; }
.kv-empty { font-size: 12px; color: var(--qa-muted); padding: 5px 2px 9px; }
.assertion-row { display:grid;grid-template-columns:1.1fr 1.45fr 1fr 1fr 1.5fr 34px;align-items:center;gap:8px;padding:10px 0;border-bottom:1px solid var(--qa-border); }
.assertion-row>* {min-width:0}
@media(max-width:900px){.assertion-row{grid-template-columns:repeat(3,minmax(0,1fr))}}
.assertion-row .el-input { min-width: 0; }
.body-type-line { display: flex; align-items: center; gap: 8px; }
.v3-mono-input :deep(textarea) { font-family: 'JetBrains Mono', Consolas, Monaco, monospace; font-size: 12px; line-height: 1.55; }
.doc-preview { border: 1px solid var(--qa-border); border-radius: 10px; padding: 16px; background: var(--qa-surface-subtle); }
.doc-head { display: flex; align-items: center; gap: 8px; margin-bottom: 10px; }
.doc-path { color: var(--qa-text); word-break: break-all; }
.doc-preview h4 { margin: 0 0 10px; font-size: 15px; color: var(--qa-text); }
.doc-body { margin: 0; white-space: pre-wrap; word-break: break-word; font-family: inherit; font-size: 13px; line-height: 1.7; color: var(--qa-text); }
.doc-meta { display: flex; gap: 14px; font-size: 12px; color: var(--qa-muted); margin-top: 12px; }
.dialog-footer { display: flex; align-items: center; gap: 8px; }
.footer-grow { flex: 1; }
</style>
