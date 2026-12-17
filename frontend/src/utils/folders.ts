import type { V3Folder } from '@/stores/v3Workspace'

export function lineage(items: V3Folder[] = [], id?: string | null) {
  const chain: V3Folder[] = []
  while (id) {
    const next = items.find(f => f.id === id)
    if (!next || chain.includes(next)) break
    chain.unshift(next)
    id = next.parent_id
  }
  return chain
}
export function folderPath(items: V3Folder[] = [], id?: string | null) {
  return lineage(items,id).map(f=>f.name).join(' / ') || '未归档'
}
export function inFolder(items: V3Folder[] = [], id: string | null, filter: string) {
  return !filter || (filter === '_none' ? !id : lineage(items,id).some(f=>f.id===filter))
}
