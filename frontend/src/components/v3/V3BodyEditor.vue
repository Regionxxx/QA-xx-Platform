<template>
  <div class="v3-body-editor" :data-body-type="bodyType" :data-mode="showForm ? 'form' : 'json'">
    <div v-if="showSwitch" class="be-toolbar">
      <div class="be-mode-switch" role="group" aria-label="请求体编辑模式">
        <button
          type="button"
          class="be-mode-btn"
          :class="{ active: showForm }"
          :aria-pressed="showForm"
          data-body-mode="form"
          title="键值表单：仅顶层 JSON 对象可切换，保留原字段类型"
          @click="switchMode('form')"
        >
          <el-icon><Grid /></el-icon>
          <span>表单键值</span>
        </button>
        <button
          type="button"
          class="be-mode-btn"
          :class="{ active: !showForm }"
          :aria-pressed="!showForm"
          data-body-mode="json"
          title="原版 JSON 源码模式：保留原文与格式"
          @click="switchMode('json')"
        >
          <el-icon><EditPen /></el-icon>
          <span>JSON 源码</span>
        </button>
      </div>
      <span class="be-toolbar-grow"></span>
      <template v-if="showForm">
        <el-button text size="small" class="be-add-btn" data-body-action="add" title="添加一个键值字段" @click="addField">
          <el-icon><Plus /></el-icon>
          <span>添加字段</span>
        </el-button>
      </template>
      <span v-else class="be-mode-tip">原版 JSON 源码（默认）</span>
    </div>

    <template v-if="showForm">
      <div class="be-rows">
        <div v-for="(row, idx) in fields" :key="row.uid" class="be-row" :data-body-row="idx">
          <el-input
            v-model="row.key"
            class="be-key-input"
            data-body-field="key"
            :size="size"
            placeholder="字段名"
            @focus="handleFocus"
            @blur="handleBlur"
            @input="onRowsChanged"
          />
          <el-input
            v-model="row.value"
            class="be-value-input"
            :class="{ 'be-json-value': isJsonLikeRow(row) }"
            data-body-field="value"
            :size="size"
            :placeholder="valuePlaceholder(row)"
            @focus="handleFocus"
            @blur="handleBlur"
            @input="onRowsChanged"
          />
          <span class="be-type-tag" :class="'t-' + effectiveFieldType(row)" :title="typeTitle(row)">{{ fieldTypeLabel(effectiveFieldType(row)) }}</span>
          <button type="button" class="be-row-del" title="删除该字段" data-body-action="delete" @click="removeField(idx)">
            <el-icon><Delete /></el-icon>
          </button>
        </div>
        <div v-if="!fields.length" class="be-empty">
          <span class="be-empty-title">暂无请求体字段</span>
          <span class="be-empty-sub">点击「添加字段」新增键值行，或切换到「JSON 源码」直接编辑；仅顶层 JSON 对象支持表单编辑。</span>
        </div>
      </div>
      <div class="be-hint">
        表单保留字段原类型（字符串 / 数字 / 布尔 / null / 对象 / 数组）；新增字段默认字符串，值以 <code>{</code> 或 <code>[</code> 开头且为合法 JSON 时按 JSON 解析。
      </div>
    </template>

    <el-input
      v-else-if="bodyType !== 'none'"
      v-model="textValue"
      type="textarea"
      :rows="rows"
      class="be-json-input"
      :placeholder="placeholder"
      @focus="handleFocus"
      @blur="handleBlur"
    />
    <div v-else class="be-empty be-empty-none">
      <span class="be-empty-title">当前接口不发送请求体</span>
    </div>
  </div>
</template>

<script lang="ts">
export type BodyFieldType = 'string' | 'number' | 'boolean' | 'null' | 'object' | 'array'

export interface BodyFieldRow {
  uid: number
  key: string
  value: string
  /** 原始类型：从 JSON 对象进入表单时记录；新增字段初始记为 string，并结合 isNew 处理 */
  type: BodyFieldType
  /** 是否表单内新增字段：默认字符串；值以 { 或 [ 开头且为合法 JSON 时按 JSON 解析为对象/数组 */
  isNew: boolean
}

export type BodyTextToRowsResult =
  | { ok: true; rows: BodyFieldRow[]; empty: boolean }
  | { ok: false; reason: 'invalid' | 'not-object'; message: string }

export interface BodyRowsConversion {
  value: Record<string, unknown>
  duplicates: string[]
}

let bodyFieldUidSeed = 0

function nextBodyFieldUid(): number {
  bodyFieldUidSeed += 1
  return bodyFieldUidSeed
}

export function createBodyFieldRow(
  key = '',
  value = '',
  type: BodyFieldType = 'string',
  isNew = false,
): BodyFieldRow {
  return { uid: nextBodyFieldUid(), key, value, type, isNew }
}

export function classifyBodyFieldType(value: unknown): BodyFieldType {
  if (value === null || value === undefined) return 'null'
  if (Array.isArray(value)) return 'array'
  if (typeof value === 'number') return 'number'
  if (typeof value === 'boolean') return 'boolean'
  if (typeof value === 'string') return 'string'
  return 'object'
}

export function isPlainBodyObject(value: unknown): value is Record<string, unknown> {
  return typeof value === 'object' && value !== null && !Array.isArray(value)
}

function describeTopLevelKind(value: unknown): string {
  if (value === null) return 'null'
  if (Array.isArray(value)) return '数组'
  if (typeof value === 'string') return '字符串'
  if (typeof value === 'number') return '数字'
  if (typeof value === 'boolean') return '布尔值'
  return '标量'
}

/** 表单行内展示文本：对象/数组用紧凑 JSON；null 显示 null；字符串原样（不加引号） */
export function formatBodyFieldValue(value: unknown, type: BodyFieldType): string {
  if (type === 'string') return value === null || value === undefined ? '' : String(value)
  if (type === 'null') return 'null'
  if (type === 'object' || type === 'array') {
    try {
      return JSON.stringify(value) ?? ''
    } catch {
      return ''
    }
  }
  return value === null || value === undefined ? '' : String(value)
}

/**
 * JSON 源码 → 表单行。
 * 仅顶层 JSON 对象可转表单；空文本视为空 body（显示空态）；顶层数组/标量/非法 JSON 返回失败原因，不切换。
 */
export function bodyTextToRows(text: string): BodyTextToRowsResult {
  const raw = text === null || text === undefined ? '' : String(text)
  if (!raw.trim()) return { ok: true, rows: [], empty: true }
  let parsed: unknown
  try {
    parsed = JSON.parse(raw)
  } catch (e: any) {
    const detail = e && typeof e === 'object' && 'message' in e ? String((e as any).message) : 'JSON 解析失败'
    return { ok: false, reason: 'invalid', message: '请求体不是合法 JSON，无法切换为表单：' + detail }
  }
  if (!isPlainBodyObject(parsed)) {
    return {
      ok: false,
      reason: 'not-object',
      message: '仅顶层 JSON 对象可切换为表单；当前是' + describeTopLevelKind(parsed) + '，请继续使用 JSON 源码模式',
    }
  }
  const rows: BodyFieldRow[] = Object.keys(parsed).map((key) => {
    const val = parsed[key]
    const type = classifyBodyFieldType(val)
    return createBodyFieldRow(key, formatBodyFieldValue(val, type), type, false)
  })
  return { ok: true, rows, empty: rows.length === 0 }
}

function parseStructuredBodyText(text: string): { ok: boolean; value?: unknown } {
  const trimmed = text.trim()
  if (!trimmed.startsWith('{') && !trimmed.startsWith('[')) return { ok: false }
  try {
    return { ok: true, value: JSON.parse(trimmed) }
  } catch {
    return { ok: false }
  }
}

/**
 * 单个表单行 → JSON 值。
 * - 原 string：始终保留字符串（手机号等不会被转成数字）
 * - 原 number：合法 JSON 数字保持 number，否则回退字符串
 * - 原 boolean：true/false 保持布尔，否则回退字符串
 * - 原 null：空值或 null 保持 null，否则回退字符串
 * - 原 object/array：合法 JSON 则解析，否则回退字符串
 * - 新增字段（isNew）：默认字符串；仅以 { 或 [ 开头且为合法 JSON 时解析为对象/数组
 * - 任意类型空值：保留空字符串（原 null 类型除外）
 */
export function bodyRowToJsonValue(row: Pick<BodyFieldRow, 'value' | 'type' | 'isNew'>): unknown {
  const text = row.value === null || row.value === undefined ? '' : String(row.value)
  if (row.isNew) {
    if (!text.trim()) return ''
    const structured = parseStructuredBodyText(text)
    return structured.ok ? structured.value : text
  }
  switch (row.type) {
    case 'string':
      return text
    case 'number': {
      const trimmed = text.trim()
      if (!trimmed) return ''
      try {
        const parsed = JSON.parse(trimmed)
        return typeof parsed === 'number' && Number.isFinite(parsed) ? parsed : text
      } catch {
        return text
      }
    }
    case 'boolean': {
      const trimmed = text.trim()
      if (trimmed === 'true') return true
      if (trimmed === 'false') return false
      return text
    }
    case 'null': {
      const trimmed = text.trim()
      if (!trimmed || trimmed === 'null') return null
      return text
    }
    case 'object':
    case 'array': {
      if (!text.trim()) return ''
      try {
        return JSON.parse(text)
      } catch {
        return text
      }
    }
    default:
      return text
  }
}

/**
 * 表单行 → 顶层对象。
 * - 空键（含纯空白）忽略
 * - 重复键后者覆盖前者，并在 duplicates 中返回（按首次出现去重）
 * - 输出保持键首次出现顺序
 */
export function rowsToBodyObject(
  rows: ReadonlyArray<Pick<BodyFieldRow, 'key' | 'value' | 'type' | 'isNew'>>,
): BodyRowsConversion {
  const out: Record<string, unknown> = {}
  const seen = new Set<string>()
  const duplicates: string[] = []
  for (const row of rows) {
    const key = row.key === null || row.key === undefined ? '' : String(row.key)
    if (!key.trim()) continue
    if (seen.has(key)) {
      if (!duplicates.includes(key)) duplicates.push(key)
    } else {
      seen.add(key)
    }
    out[key] = bodyRowToJsonValue(row)
  }
  return { value: out, duplicates }
}

/** 表单行 → 合法 JSON 文本（pretty，2 空格） */
export function bodyRowsToText(
  rows: ReadonlyArray<Pick<BodyFieldRow, 'key' | 'value' | 'type' | 'isNew'>>,
): { text: string; duplicates: string[] } {
  const { value, duplicates } = rowsToBodyObject(rows)
  return { text: JSON.stringify(value, null, 2), duplicates }
}
</script>

<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { ElMessage } from 'element-plus'
import { Delete, EditPen, Grid, Plus } from '@element-plus/icons-vue'

const props = withDefaults(
  defineProps<{
    modelValue: string
    bodyType?: string
    placeholder?: string
    rows?: number
    size?: 'small' | 'default' | 'large'
  }>(),
  { bodyType: 'json', placeholder: '', rows: 8, size: 'default' },
)

const emit = defineEmits<{
  (e: 'update:modelValue', value: string): void
  (e: 'focus', event: FocusEvent): void
  (e: 'blur', event?: FocusEvent): void
}>()

const mode = ref<'json' | 'form'>('json')
const fields = ref<BodyFieldRow[]>([])
let lastEmitted: string | null = null
let duplicateSignature = ''

const showSwitch = computed(() => {
  const bt = props.bodyType || 'json'
  return bt === 'json' || bt === 'form'
})
const showForm = computed(() => showSwitch.value && mode.value === 'form')

const textValue = computed<string>({
  get: () => (props.modelValue === null || props.modelValue === undefined ? '' : String(props.modelValue)),
  set: (value: string) => {
    emit('update:modelValue', value)
  },
})

/** 外部修改（模板填充 / 恢复继承 / 恢复默认 / 切接口）时同步表单行；无法用表单表达则回退 JSON 源码 */
function syncFieldsFromText(text: string) {
  const result = bodyTextToRows(text)
  if (result.ok) {
    fields.value = result.rows
    lastEmitted = null
    duplicateSignature = ''
    return
  }
  resetToJsonMode()
}

function resetToJsonMode() {
  mode.value = 'json'
  fields.value = []
  lastEmitted = null
  duplicateSignature = ''
}

watch(
  () => props.modelValue,
  (value) => {
    if (!showForm.value) return
    const next = value === null || value === undefined ? '' : String(value)
    if (lastEmitted !== null && next === lastEmitted) return
    syncFieldsFromText(next)
  },
)

watch(
  () => props.bodyType,
  (bt) => {
    if (bt === 'raw' || bt === 'none') resetToJsonMode()
  },
)

function emitRowsFromFields() {
  const { value, duplicates } = rowsToBodyObject(fields.value)
  const text = JSON.stringify(value, null, 2)
  const sortedDup = [...duplicates].sort()
  const nextSignature = sortedDup.join('\u0000')
  if (nextSignature && nextSignature !== duplicateSignature) {
    ElMessage.warning('字段键重复：' + sortedDup.join('、') + '，已按后者覆盖')
  }
  duplicateSignature = nextSignature
  lastEmitted = text
  emit('update:modelValue', text)
}

function onRowsChanged() {
  if (!showForm.value) return
  emitRowsFromFields()
}

function addField() {
  if (!showForm.value) return
  fields.value.push(createBodyFieldRow('', '', 'string', true))
  // 新增空键行不会进入 JSON；但若源码为空文本，则统一为合法对象文本 "{}" 便于后续切换
  emitRowsFromFields()
  emit('blur')
}

function removeField(idx: number) {
  if (!showForm.value || idx < 0 || idx >= fields.value.length) return
  fields.value.splice(idx, 1)
  emitRowsFromFields()
  emit('blur')
}

/** 切换编辑模式：JSON→表单失败时阻止、提示并保留源码；成功后通知父级（检查器借此 applyBody） */
function switchMode(next: 'json' | 'form') {
  if (next === mode.value) return
  if (next === 'form') {
    if (!showSwitch.value) return
    const result = bodyTextToRows(props.modelValue)
    if (!result.ok) {
      ElMessage.warning(result.message)
      return
    }
    fields.value = result.rows
    mode.value = 'form'
    lastEmitted = null
    duplicateSignature = ''
    emit('blur')
    return
  }
  mode.value = 'json'
  lastEmitted = null
  duplicateSignature = ''
  emit('blur')
}

function handleFocus(event: FocusEvent) {
  emit('focus', event)
}

function handleBlur(event: FocusEvent) {
  emit('blur', event)
}

const FIELD_TYPE_LABELS: Record<BodyFieldType, string> = {
  string: '字符串',
  number: '数字',
  boolean: '布尔',
  null: 'null',
  object: '对象',
  array: '数组',
}

function fieldTypeLabel(type: BodyFieldType): string {
  return FIELD_TYPE_LABELS[type] || '字符串'
}

function effectiveFieldType(row: BodyFieldRow): BodyFieldType {
  return classifyBodyFieldType(bodyRowToJsonValue(row))
}

function isJsonLikeRow(row: BodyFieldRow): boolean {
  if (row.type === 'object' || row.type === 'array') return true
  return row.isNew && /^[\[{]/.test((row.value || '').trim())
}

function valuePlaceholder(row: BodyFieldRow): string {
  if (row.type === 'object') return '字段值（JSON 对象），如 {"a":1}'
  if (row.type === 'array') return '字段值（JSON 数组），如 [1,2]'
  if (row.type === 'number') return '字段值（数字），如 1'
  if (row.type === 'boolean') return '字段值（布尔），如 true / false'
  if (row.type === 'null') return '字段值（null）'
  return '字段值，支持变量'
}

function typeTitle(row: BodyFieldRow): string {
  const current = fieldTypeLabel(effectiveFieldType(row))
  if (row.isNew) {
    return '新增字段：默认按字符串保存；值以 { 或 [ 开头且为合法 JSON 时按对象/数组解析。当前按' + current + '输出。'
  }
  const origin = fieldTypeLabel(row.type)
  return '原始类型：' + origin + '；切回 JSON 源码时按原类型还原（不合法时回退为字符串）。当前按' + current + '输出。'
}

defineExpose({ mode, fields, switchMode, addField, removeField })
</script>

<style scoped>
.v3-body-editor {
  display: flex;
  flex-direction: column;
  gap: 7px;
  min-width: 0;
}
.be-toolbar {
  display: flex;
  align-items: center;
  gap: 7px;
  flex-wrap: wrap;
  min-height: 28px;
}
.be-toolbar-grow {
  flex: 1;
  min-width: 0;
}
.be-mode-switch {
  display: inline-flex;
  align-items: center;
  gap: 1px;
  padding: 2px;
  border-radius: 7px;
  background: var(--qa-surface-subtle);
  border: 1px solid var(--qa-border);
}
.be-mode-btn {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  border: 0;
  background: transparent;
  color: var(--qa-muted);
  font-size: 11.5px;
  line-height: 18px;
  padding: 3px 9px;
  border-radius: 5px;
  cursor: pointer;
  white-space: nowrap;
  transition: background 0.15s ease, color 0.15s ease;
}
.be-mode-btn .el-icon {
  font-size: 12px;
}
.be-mode-btn:hover {
  color: var(--qa-text);
}
.be-mode-btn.active {
  background: var(--qa-surface);
  color: #4338ca;
  font-weight: 650;
  box-shadow: 0 1px 3px rgba(15, 23, 42, 0.1);
}
html.dark .be-mode-btn.active {
  background: #1e293b;
  color: #c7d2fe;
}
.be-mode-tip {
  font-size: 10.5px;
  color: var(--qa-muted);
  white-space: nowrap;
}
.be-add-btn {
  padding-left: 7px;
  padding-right: 7px;
}
.be-rows {
  display: flex;
  flex-direction: column;
  gap: 6px;
  min-width: 0;
}
.be-row {
  display: flex;
  align-items: center;
  gap: 5px;
  min-width: 0;
}
.be-key-input {
  flex: 0 1 150px;
  width: 150px;
  min-width: 82px;
}
.be-value-input {
  flex: 1 1 110px;
  min-width: 0;
}
.be-json-value :deep(.el-input__inner) {
  font-family: 'JetBrains Mono', Consolas, Monaco, monospace;
  font-size: 11.5px;
}
.be-type-tag {
  flex-shrink: 0;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  height: 20px;
  padding: 0 5px;
  border-radius: 4px;
  border: 1px solid var(--qa-border);
  background: var(--qa-surface-subtle);
  color: var(--qa-muted);
  font-size: 10px;
  font-weight: 650;
  line-height: 18px;
  white-space: nowrap;
}
.be-type-tag.t-number {
  color: #0369a1;
  background: #e0f2fe;
  border-color: #bae6fd;
}
.be-type-tag.t-boolean {
  color: #b45309;
  background: #fef3c7;
  border-color: #fde68a;
}
.be-type-tag.t-null {
  color: #64748b;
  background: #f1f5f9;
  border-color: #e2e8f0;
}
.be-type-tag.t-object {
  color: #6d28d9;
  background: #f3e8ff;
  border-color: #e9d5ff;
}
.be-type-tag.t-array {
  color: #0f766e;
  background: #ccfbf1;
  border-color: #99f6e4;
}
html.dark .be-type-tag.t-number {
  color: #7dd3fc;
  background: rgba(3, 105, 161, 0.24);
  border-color: rgba(125, 211, 252, 0.28);
}
html.dark .be-type-tag.t-boolean {
  color: #fcd34d;
  background: rgba(180, 83, 9, 0.22);
  border-color: rgba(251, 191, 36, 0.3);
}
html.dark .be-type-tag.t-null {
  color: #cbd5e1;
  background: rgba(71, 85, 105, 0.34);
  border-color: rgba(100, 116, 139, 0.4);
}
html.dark .be-type-tag.t-object {
  color: #d8b4fe;
  background: rgba(126, 34, 206, 0.24);
  border-color: rgba(192, 132, 252, 0.3);
}
html.dark .be-type-tag.t-array {
  color: #5eead4;
  background: rgba(13, 148, 136, 0.22);
  border-color: rgba(45, 212, 191, 0.3);
}
.be-row-del {
  flex-shrink: 0;
  width: 24px;
  height: 26px;
  padding: 0;
  border: 0;
  border-radius: 5px;
  background: transparent;
  color: var(--qa-muted);
  display: inline-flex;
  align-items: center;
  justify-content: center;
  cursor: pointer;
}
.be-row-del:hover {
  background: #fef2f2;
  color: #dc2626;
}
html.dark .be-row-del:hover {
  background: rgba(185, 28, 28, 0.2);
  color: #fca5a5;
}
.be-empty {
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  gap: 3px;
  padding: 16px 12px;
  border: 1px dashed var(--qa-border);
  border-radius: 8px;
  background: var(--qa-surface-subtle);
  text-align: center;
}
.be-empty-none {
  padding: 12px;
}
.be-empty-title {
  font-size: 12px;
  font-weight: 600;
  color: var(--qa-text);
}
.be-empty-sub {
  font-size: 11px;
  line-height: 1.5;
  color: var(--qa-muted);
  max-width: 340px;
}
.be-hint {
  font-size: 10.5px;
  line-height: 1.5;
  color: var(--qa-muted);
  padding: 0 1px;
}
.be-hint code {
  font-family: 'JetBrains Mono', Consolas, Monaco, monospace;
  font-size: 10.5px;
  padding: 0 3px;
  border-radius: 3px;
  border: 1px solid var(--qa-border);
  background: var(--qa-surface-subtle);
}
.be-json-input :deep(textarea) {
  font-family: 'JetBrains Mono', Consolas, Monaco, monospace;
  font-size: 12px;
  line-height: 1.55;
}
</style>
