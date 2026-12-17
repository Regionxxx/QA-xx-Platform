<template>
  <span class="v3-log-capture" :class="{ compact, active: modelValue, disabled }">
    <span class="lc-status" :class="{ on: modelValue }" :title="modelValue ? '运行时会采集执行日志' : '运行时不采集执行日志'">
      <span class="lc-dot"></span>
      <span v-if="!compact" class="lc-text">{{ modelValue ? '执行日志提取中' : '执行日志提取已关闭' }}</span>
    </span>
    <button
      type="button"
      class="lc-btn"
      :class="{ stop: modelValue }"
      :disabled="disabled"
      :title="modelValue ? '关闭提取日志：后续运行不再采集执行日志' : '开始提取日志：后续运行采集执行日志'"
      @click="toggle"
    >
      {{ modelValue ? '关闭提取日志' : '开始提取日志' }}
    </button>
  </span>
</template>

<script setup lang="ts">
const props = withDefaults(
  defineProps<{
    modelValue: boolean
    compact?: boolean
    disabled?: boolean
  }>(),
  { compact: false, disabled: false },
)

const emit = defineEmits<{
  (e: 'update:modelValue', value: boolean): void
  (e: 'change', value: boolean): void
}>()

function toggle() {
  const next = !props.modelValue
  emit('update:modelValue', next)
  emit('change', next)
}
</script>

<style scoped>
.v3-log-capture {
  display: inline-flex;
  align-items: center;
  gap: 8px;
  vertical-align: middle;
}
.lc-status {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  padding: 3px 8px;
  border-radius: 999px;
  font-size: 11px;
  font-weight: 600;
  color: #64748b;
  background: rgba(100, 116, 139, 0.1);
  border: 1px solid rgba(100, 116, 139, 0.16);
  white-space: nowrap;
}
.lc-status.on {
  color: #047857;
  background: rgba(16, 185, 129, 0.11);
  border-color: rgba(16, 185, 129, 0.22);
}
.lc-dot {
  width: 6px;
  height: 6px;
  border-radius: 50%;
  background: #94a3b8;
}
.lc-status.on .lc-dot {
  background: #10b981;
  box-shadow: 0 0 0 3px rgba(16, 185, 129, 0.14);
}
.lc-btn {
  border: 1px solid var(--qa-border, #e2e8f0);
  background: var(--qa-surface, #fff);
  color: var(--qa-text, #0f172a);
  border-radius: 7px;
  padding: 4px 9px;
  font-size: 11.5px;
  font-weight: 600;
  cursor: pointer;
  transition: all 0.15s ease;
  white-space: nowrap;
}
.lc-btn:hover:not(:disabled) {
  border-color: #818cf8;
  color: #4f46e5;
  background: rgba(99, 102, 241, 0.06);
}
.lc-btn.stop {
  color: #b45309;
  border-color: rgba(245, 158, 11, 0.35);
  background: rgba(245, 158, 11, 0.06);
}
.lc-btn.stop:hover:not(:disabled) {
  color: #92400e;
  border-color: #f59e0b;
  background: rgba(245, 158, 11, 0.1);
}
.lc-btn:disabled {
  opacity: 0.55;
  cursor: not-allowed;
}
.compact .lc-status {
  padding: 2px 6px;
}
html.dark .lc-btn {
  background: rgba(30, 41, 59, 0.8);
  border-color: rgba(148, 163, 184, 0.25);
  color: #e2e8f0;
}
</style>
