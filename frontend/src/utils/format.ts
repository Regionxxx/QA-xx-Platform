export function formatTime(iso?: string | null): string {
  if (!iso) return '-'
  // Backend SQLite datetimes may omit trailing Z; treat naive ISO as UTC
  const normalized = /[zZ]|[+-]\d{2}:\d{2}$/.test(iso) ? iso : `${iso}Z`
  const date = new Date(normalized)
  if (Number.isNaN(date.getTime())) return iso
  const pad = (n: number) => String(n).padStart(2, '0')
  return `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(date.getDate())} ${pad(date.getHours())}:${pad(date.getMinutes())}:${pad(date.getSeconds())}`
}

export function formatTrigger(trigger?: string | null): string {
  const map: Record<string, string> = {
    manual: '手动执行',
    cron: '定时巡检',
    schedule_manual: '定时手动触发',
    ci_gate: 'CI 质量门禁',
  }
  return map[trigger || 'manual'] || trigger || '手动执行'
}

export function formatStatus(status?: string | null): { label: string; type: 'success' | 'danger' | 'warning' | 'info' } {
  const map: Record<string, { label: string; type: 'success' | 'danger' | 'warning' | 'info' }> = {
    passed: { label: '通过', type: 'success' },
    failed: { label: '失败', type: 'danger' },
    running: { label: '运行中', type: 'warning' },
    error: { label: '异常', type: 'danger' },
  }
  return map[status || ''] || { label: status || '未知', type: 'info' }
}
