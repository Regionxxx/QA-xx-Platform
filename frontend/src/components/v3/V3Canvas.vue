<template>
  <div
    ref="canvasRef"
    class="v3-canvas"
    :style="{ width: canvasWidth + 'px', height: canvasHeight + 'px' }"
    @pointerdown="beginBox" @pointermove="moveBox" @pointerup="endBox" @pointercancel="cancelBox"
    @click="onBackgroundClick"
    @contextmenu.prevent="onCanvasContext"
  >
    <div v-if="box&&!box.pan" class="marquee" :style="{left:box.left+'px',top:box.top+'px',width:box.w+'px',height:box.h+'px'}"/>
    <svg class="edge-layer" :width="canvasWidth" :height="canvasHeight">
      <defs>
        <marker id="v3-arrow-default" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse">
          <path d="M 0 0 L 10 5 L 0 10 z" fill="#94a3b8" />
        </marker>
        <marker id="v3-arrow-passed" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse">
          <path d="M 0 0 L 10 5 L 0 10 z" fill="#16a34a" />
        </marker>
        <marker id="v3-arrow-failed" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse">
          <path d="M 0 0 L 10 5 L 0 10 z" fill="#dc2626" />
        </marker>
        <marker id="v3-arrow-skipped" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse">
          <path d="M 0 0 L 10 5 L 0 10 z" fill="#94a3b8" />
        </marker>
      </defs>
      <g v-for="edge in edgeRenders" :key="edge.id">
        <path
          :d="edge.path"
          class="edge-hit"
          @click.stop="emit('select-edge', edge.id)"
          @dblclick.stop="emit('delete-edge', edge.id)"
        />
        <path
          :d="edge.path"
          class="edge-line" :stroke-dasharray="edge.diagnostic ? '6 5' : undefined"
          :class="{ selected: selectedEdgeId === edge.id || edge.chosen, failed: edge.state === 'failed', passed: edge.state === 'passed', skipped: edge.state === 'skipped' }"
          :marker-end="'url(#v3-arrow-' + edge.state + ')'"
        />
      </g>
      <path v-if="connecting" :d="connectingPath" class="edge-temp" />
    </svg>

    <div
      v-for="node in nodes"
      :key="node.id"
      class="v3-node"
      :class="[
        'st-' + nodeDisplayStatus(node),
        { selected: selectedNodeIds.includes(node.id), disabled: node.disabled, tool:node.part, marked:scopeNodes?.has(node.id), 'is-expected': isExpected(node), dragging: draggingIds.includes(node.id) },
      ]"
      :data-node-id="node.id"
      :style="{ left: node.x + 'px', top: node.y + 'px', width: NODE_W + 'px', height: NODE_H + 'px' }"
      @pointerdown.stop="onNodePointerDown($event, node)"
      @click.stop="onNodeClick($event, node)"
      @contextmenu.stop.prevent="openMenuFromEvent($event, node)"
    >
      <div class="node-head">
        <span class="v3-method" :class="'m-' + methodOf(node).toLowerCase()">{{ node.part ? (/^log[A-Z]/.test(node.part)?'日志':node.config?.lookup?'数据':['start','stop'].includes(node.part)?'范围':'排查') : methodOf(node) }}</span>
        <span class="node-op" :title="node.config?.name||ifaceOf(node)?.op_name||node.alias">{{ node.nodeType ? node.config?.name : node.part ? node.config?.name||parts[node.part] : ifaceOf(node)?.op_name || '未绑定接口' }}</span>
        <span class="node-state" :title="stateTitle(node)">
          <span class="state-dot"></span>
        </span>
        <button v-if="!readonly" type="button" class="node-more" title="节点操作" @pointerdown.stop @click.stop="openMenuFromButton($event, node)">
          <el-icon><MoreFilled /></el-icon>
        </button>
      </div>
      <div class="node-summary">{{ node.nodeType ? '桌面 · '+node.config?.count+' 步 · #'+node.config?.revision : /^log[A-Z]/.test(node.part||'') ? (node.config?.logRef||node.config?.names?.join('、')||'点击配置采集条件') : node.config?.lookup ? '输出 · '+node.config.lookup.maps.map((m:any)=>m.name).join(' / ') : node.part ? (nodes.find(n=>edges.some(e=>(e.source===node.id&&e.target===n.id)||(e.target===node.id&&e.source===n.id)))?.alias || (node.part==='stop'?'从接口连入':'拖动右侧端口连接接口')) : ifaceOf(node)?.summary || '未填写中文摘要' }}</div>
      <div class="node-foot">
        <button v-if="node.mock_id" type="button" class="mock-chip" :title="mockLabel(node)" @pointerdown.stop @click.stop="emit('mock',node.id)">{{mockLabel(node)}}</button>
        <span v-else class="node-alias" :title="'节点别名：' + node.alias"><template v-if="node.part">{{edges.some(e=>e.target===node.id||e.source===node.id)?'已连接':'待连接'}}</template><template v-else><span class="nodes-prefix">nodes.</span>{{ node.alias }}</template></span>
        <span v-if="isExpected(node)" class="node-expected">预期失败</span>
        <span v-if="!node.nodeType && !node.part && ifaceOf(node)?.debug_status !== 'debugged'" class="node-undebug" title="接口未调试或需重新调试；运行前会给出软警告">待调试</span>
      </div>
      <span v-if="!node.part" class="node-status-text" :class="'txt-' + nodeDisplayStatus(node)">{{ nodeStatusLabel(node) }}</span>

      <span
        v-if="hasIncoming(node.id)||/^log[A-Z]/.test(node.part||'')"
        class="port port-in"
        title="入边（上游完成后执行）"
        @pointerdown.stop
        @click.stop
      ></span>
      <span
        v-if="node.part!=='stop'"
        class="port port-out"
        :title="node.config?.lookup||/^log[A-Z]/.test(node.part||'')?'拖到后续组件或接口':node.part?'拖到接口进行关联':'拖到下游接口或结束采集'"
        @pointerdown.stop="onPortPointerDown($event, node)"
        @click.stop
      ></span>
    </div>

    <template v-for="n in nodes" :key="'parts-'+n.id">
      <button v-if="n.components?.length" type="button" class="linked-parts"
        :style="{left:(n.x+6)+'px',top:(n.y+NODE_H+9)+'px',maxWidth:(NODE_W-12)+'px'}"
        :title="n.components?.map(k=>parts[k]).join('、')" @click.stop="emit('parts',n.id)" @pointerdown.stop>

        <span v-for="k in n.components" :key="k" :class="{solid:['start','stop'].includes(k)}">{{parts[k]}}</span>
      </button>
    </template>
    <div v-if="menu.visible" class="node-menu" :style="{ left: menu.x + 'px', top: menu.y + 'px' }" @click.stop>
      <div class="node-menu-title">{{ menuNode?.alias }}</div>
      <button type="button" v-if="!menuNode?.part&&!menuNode?.nodeType" @click="runAction('debug')"><el-icon><Aim /></el-icon>调试此节点</button>
      <button type="button" v-if="!menuNode?.part&&!menuNode?.nodeType" @click="runAction('docs')"><el-icon><Document /></el-icon>查看接口文档</button>
      <button type="button" v-if="selectedNodeIds.length>1" @click="runAction('run-picked')">运行选中</button>
      <button type="button" @click="runAction('copy')"><el-icon><CopyDocument /></el-icon>{{selectedNodeIds.length>1?'复制选区':'复制节点'}}</button>
      <button type="button" @click="runAction('toggle-disable')"><el-icon><VideoPause /></el-icon>{{ menuNode?.disabled ? '启用节点' : '临时禁用节点' }}</button>
      <button type="button" class="danger" @click="runAction('delete')"><el-icon><Delete /></el-icon>删除节点</button>
    </div>

    <button
      v-if="selectedEdgeBox"
      type="button"
      class="edge-delete"
      :style="{ left: selectedEdgeBox.x + 'px', top: selectedEdgeBox.y + 'px' }"
      title="删除连线"
      @click.stop="emit('delete-edge', selectedEdgeBox.id)"
    >
      <el-icon><Close /></el-icon>
    </button>
  </div>
</template>

<script setup lang="ts">
import { computed, onBeforeUnmount, reactive, ref } from 'vue'
import {
  Aim, Close, CopyDocument, Delete, Document, MoreFilled, VideoPause,
} from '@element-plus/icons-vue'
import type { V3Edge, V3Interface, V3Node } from '@/stores/v3Workspace'
import {parts} from '@/utils/nodeParts'
import { NODE_STATUS_META, V3_NODE_H, V3_NODE_W, expectsFailure } from '@/utils/v3'

const props = defineProps<{
  mocks?: import("@/stores/v3Workspace").V3Mock[]
  scopeNodes?: Set<string>
  nodes: V3Node[]
  edges: V3Edge[]
  interfacesById: Record<string, V3Interface>
  selectedNodeIds: string[]
  selectedEdgeId: string | null
  nodeStatuses: Record<string, string>
  readonly?: boolean
}>()

const emit = defineEmits<{
  (e:'mock',id:string):void
  (e:'box', ids:string[]):void
  (e:'parts', id:string):void
  (e: 'select-node', payload: { id: string; additive: boolean }): void
  (e: 'select-edge', id: string): void
  (e: 'move-nodes', moves: Array<{ id: string; x: number; y: number }>): void
  (e: 'move-end'): void
  (e: 'connect', payload: { source: string; target: string }): void
  (e: 'delete-edge', id: string): void
  (e: 'node-action', payload: { action: string; nodeId: string }): void
  (e: 'background-click'): void
}>()

function mockLabel(n:V3Node){
 const scene=props.mocks?.find(m=>m.id===n.mock_id&&m.interface_id===n.interface_id)
 return scene?'Mock · '+(scene.timeout?'超时':scene.status)+' · '+scene.name+' v'+scene.version:'Mock · 场景失效'
}
const NODE_W = V3_NODE_W
const NODE_H = V3_NODE_H
const canvasRef = ref<HTMLElement | null>(null)

const canvasWidth = computed(() => {
  const maxX = props.nodes.reduce((m, n) => Math.max(m, n.x), 0)
  return Math.max(1280, maxX + NODE_W + 180)
})
const canvasHeight = computed(() => {
  const maxY = props.nodes.reduce((m, n) => Math.max(m, n.y), 0)
  return Math.max(600, maxY + NODE_H + 160)
})

function ifaceOf(node: V3Node): V3Interface | undefined {
  return props.interfacesById[node.interface_id]
}
function methodOf(node: V3Node): string {
  if(node.nodeType)return 'UI'
  return String(ifaceOf(node)?.method || 'GET').toUpperCase()
}
function isExpected(node: V3Node): boolean {
  return expectsFailure(node, ifaceOf(node))
}
function hasIncoming(nodeId: string): boolean {
  return props.edges.some((e) => e.target === nodeId)
}
function nodeDisplayStatus(node: V3Node): string {
  if (node.disabled) return 'disabled'
  return props.nodeStatuses[node.id] || 'idle'
}
function nodeStatusLabel(node: V3Node): string {
  return NODE_STATUS_META[nodeDisplayStatus(node)]?.label || '待运行'
}
function stateTitle(node: V3Node): string {
  return `节点状态：${nodeStatusLabel(node)}`
}

interface EdgeRender {
  chosen:boolean
  diagnostic?: boolean
  id: string
  path: string
  state: 'default' | 'passed' | 'failed' | 'skipped'
  midpoint: { x: number; y: number }
}

const edgeRenders = computed<EdgeRender[]>(() => {
  const byId: Record<string, V3Node> = {}
  props.nodes.forEach((n) => {
    byId[n.id] = n
  })
  return props.edges
    .filter((e) => byId[e.source] && byId[e.target])
    .map((e) => {
      const s = byId[e.source]
      const t = byId[e.target]
      const sx = s.x + NODE_W
      const sy = s.y + NODE_H / 2
      const tx = t.x
      const ty = t.y + NODE_H / 2
      const dx = Math.max(46, Math.abs(tx - sx) * 0.45)
      const path = `M ${sx} ${sy} C ${sx + dx} ${sy}, ${tx - dx} ${ty}, ${tx} ${ty}`
      const sStatus = props.nodeStatuses[e.source] || 'idle'
      const tStatus = props.nodeStatuses[e.target] || 'idle'
      let state: EdgeRender['state'] = 'default'
      if (sStatus === 'passed') state = 'passed'
      if (sStatus === 'failed' || tStatus === 'failed') state = 'failed'
      if (sStatus === 'skipped') state = 'skipped'
      return { id: e.id, chosen:props.selectedNodeIds.includes(s.id)&&props.selectedNodeIds.includes(t.id), path, state, diagnostic: !s.config?.lookup && !!s.part && !/^log[A-Z]/.test(s.part) && s.part!=='start', midpoint: { x: (sx + tx) / 2, y: (sy + ty) / 2 } }
    })
})

const selectedEdgeBox = computed(() => {
  if (!props.selectedEdgeId) return null
  const found = edgeRenders.value.find((e) => e.id === props.selectedEdgeId)
  if (!found) return null
  return { id: found.id, x: found.midpoint.x - 10, y: found.midpoint.y - 26 }
})

// ---------- Dragging nodes ----------
const draggingIds = ref<string[]>([])
let dragState: {
  startX: number
  startY: number
  positions: Record<string, { x: number; y: number }>
  moved: boolean
} | null = null

let pendingClick:string|null=null
function onNodeClick(event: MouseEvent, node: V3Node) {
  event.stopPropagation()
  if(pendingClick===node.id && !props.readonly)emit('select-node',{id:node.id,additive:false})
  pendingClick=null
}

function onNodePointerDown(event: PointerEvent, node: V3Node) {
  if (props.readonly || event.button !== 0) return
  const additive = event.shiftKey || event.metaKey || event.ctrlKey
  // Opening the inspector can move the canvas before pointerup. Keep this click on the node.
  const target=event.currentTarget as HTMLElement
  if(event.isTrusted)target.setPointerCapture(event.pointerId)
  pendingClick=props.selectedNodeIds.includes(node.id)&&!additive?node.id:null
  if (!props.selectedNodeIds.includes(node.id) || additive) {
    emit('select-node', { id: node.id, additive })
  }
  const dragIds = !additive && props.selectedNodeIds.includes(node.id) && props.selectedNodeIds.length > 1
    ? [...props.selectedNodeIds]
    : [node.id]
  if (additive) return
  const positions: Record<string, { x: number; y: number }> = {}
  props.nodes.forEach((n) => {
    if (dragIds.includes(n.id)) positions[n.id] = { x: n.x, y: n.y }
  })
  dragState = { startX: event.clientX, startY: event.clientY, positions, moved: false }
  draggingIds.value = dragIds
  window.addEventListener('pointermove', onDragMove)
  window.addEventListener('pointerup', onDragEnd, { once: true })
}

function onDragMove(event: PointerEvent) {
  if (!dragState) return
  const dx = event.clientX - dragState.startX
  const dy = event.clientY - dragState.startY
  if (!dragState.moved && Math.abs(dx) < 3 && Math.abs(dy) < 3) return
  pendingClick=null
  dragState.moved = true
  const moves = Object.keys(dragState.positions).map((id) => ({
    id,
    x: Math.max(8, dragState!.positions[id].x + dx),
    y: Math.max(8, dragState!.positions[id].y + dy),
  }))
  emit('move-nodes', moves)
}

function onDragEnd() {
  window.removeEventListener('pointermove', onDragMove)
  if (dragState?.moved) emit('move-end')
  dragState = null
  draggingIds.value = []
}

// ---------- Connecting edges ----------
const connecting = ref<{ source: string; x: number; y: number; targetId: string | null } | null>(null)

function canvasPoint(event: PointerEvent): { x: number; y: number } {
  const rect = canvasRef.value?.getBoundingClientRect()
  return { x: event.clientX - (rect?.left || 0), y: event.clientY - (rect?.top || 0) }
}

function onPortPointerDown(event: PointerEvent, node: V3Node) {
  if (props.readonly || event.button !== 0) return
  event.preventDefault()
  event.stopPropagation()
  const p = canvasPoint(event)
  connecting.value = { source: node.id, x: p.x, y: p.y, targetId: null }
  window.addEventListener('pointermove', onConnectMove)
  window.addEventListener('pointerup', onConnectEnd, { once: true })
}

function onConnectMove(event: PointerEvent) {
  if (!connecting.value) return
  const p = canvasPoint(event)
  const el = document.elementFromPoint(event.clientX, event.clientY) as HTMLElement | null
  const targetEl = el?.closest?.('[data-node-id]') as HTMLElement | null
  connecting.value = {
    ...connecting.value,
    x: p.x,
    y: p.y,
    targetId: targetEl?.dataset?.nodeId || null,
  }
}

function onConnectEnd(event: PointerEvent) {
  window.removeEventListener('pointermove', onConnectMove)
  const state = connecting.value
  connecting.value = null
  if (!state) return
  const el = document.elementFromPoint(event.clientX, event.clientY) as HTMLElement | null
  const targetEl = el?.closest?.('[data-node-id]') as HTMLElement | null
  const target = targetEl?.dataset?.nodeId
  if (target && target !== state.source) {
    emit('connect', { source: state.source, target })
  }
}

const connectingPath = computed(() => {
  if (!connecting.value) return ''
  const source = props.nodes.find((n) => n.id === connecting.value!.source)
  if (!source) return ''
  const sx = source.x + NODE_W
  const sy = source.y + NODE_H / 2
  const tx = connecting.value.x
  const ty = connecting.value.y
  const dx = Math.max(40, Math.abs(tx - sx) * 0.45)
  return `M ${sx} ${sy} C ${sx + dx} ${sy}, ${tx - dx} ${ty}, ${tx} ${ty}`
})

// ---------- Context menu ----------
const menu = reactive<{ visible: boolean; x: number; y: number; nodeId: string | null }>({
  visible: false,
  x: 0,
  y: 0,
  nodeId: null,
})
const menuNode = computed<V3Node | null>(() => props.nodes.find((n) => n.id === menu.nodeId) || null)

function openMenuAt(clientX: number, clientY: number, node: V3Node) {
  const p = canvasPoint({ clientX, clientY } as PointerEvent)
  menu.visible = true
  menu.nodeId = node.id
  menu.x = Math.max(6, Math.min(p.x, canvasWidth.value - 176))
  menu.y = Math.max(6, Math.min(p.y, canvasHeight.value - 190))
  if(!props.selectedNodeIds.includes(node.id))emit('select-node', { id: node.id, additive: false })
}

function openMenuFromEvent(event: MouseEvent, node: V3Node) {
  if (props.readonly) return
  openMenuAt(event.clientX, event.clientY, node)
}

function openMenuFromButton(event: MouseEvent, node: V3Node) {
  if (props.readonly) return
  const rect = (event.currentTarget as HTMLElement).getBoundingClientRect()
  openMenuAt(rect.right, rect.bottom + 4, node)
}

function runAction(action: string) {
  if (!menu.nodeId) return
  const nodeId = menu.nodeId
  menu.visible = false
  emit('node-action', { action, nodeId })
}

function closeMenu() {
  menu.visible = false
}

function onCanvasContext() {
  closeMenu()
}

let space=false, suppress=false
const box=ref<any>()
function spaceKey(e:KeyboardEvent){
 if(e.code==='Space')space=e.type==='keydown'
 if(e.key==='Escape'&&(menu.visible||connecting.value)){e.stopImmediatePropagation();closeMenu();connecting.value=null;return}
 if(e.key==='Escape'&&box.value){e.stopImmediatePropagation();cancelBox()}
}
function cancelBox(){
 space=false
 box.value=null
}
window.addEventListener('keydown',spaceKey,true)
window.addEventListener('keyup',spaceKey)
window.addEventListener('blur',cancelBox)
onBeforeUnmount(()=>{
 window.removeEventListener('keydown',spaceKey,true)
 window.removeEventListener('keyup',spaceKey)
 window.removeEventListener('blur',cancelBox)
})
function beginBox(e:PointerEvent){
 suppress=false
 if(props.readonly||e.button!==0||connecting.value||(e.target as Element).closest('.edge-hit,button,.node-menu,.v3-node'))return
 const el=canvasRef.value!,r=el.getBoundingClientRect()
 el.setPointerCapture(e.pointerId)
 box.value={x:e.clientX-r.left,y:e.clientY-r.top,left:e.clientX-r.left,top:e.clientY-r.top,w:0,h:0,pan:space,append:e.shiftKey}
}
function moveBox(e:PointerEvent){
 const b=box.value
 if(!b)return
 const el=canvasRef.value!,wrap=el.parentElement!
 if(b.pan){wrap.scrollBy(-e.movementX,-e.movementY);suppress=true;return}
 const area=wrap.getBoundingClientRect()
 wrap.scrollBy(e.clientX>area.right-16?14:e.clientX<area.left+16?-14:0,e.clientY>area.bottom-16?14:e.clientY<area.top+16?-14:0)
 const r=el.getBoundingClientRect(),x=e.clientX-r.left,y=e.clientY-r.top
 Object.assign(b,{left:Math.min(b.x,x),top:Math.min(b.y,y),w:Math.abs(x-b.x),h:Math.abs(y-b.y)})
}
function endBox(){
 const b=box.value
 box.value=null
 if(!b||b.pan||b.w+b.h<4)return
 suppress=true
 const ids=props.nodes.filter(n=>n.x<b.left+b.w&&n.x+NODE_W>b.left&&n.y<b.top+b.h&&n.y+NODE_H>b.top).map(n=>n.id)
 emit('box',b.append?[...new Set([...props.selectedNodeIds,...ids])]:ids)
}
function onBackgroundClick() {
  if(suppress){suppress=false;return}
  closeMenu()
  connecting.value = null
  emit('background-click')
}

window.addEventListener('pointerdown', (event) => {
  const target = event.target as HTMLElement | null
  if (menu.visible && !target?.closest?.('.node-menu') && !target?.closest?.('.node-more')) {
    menu.visible = false
  }
})

onBeforeUnmount(() => {
  window.removeEventListener('pointermove', onDragMove)
  window.removeEventListener('pointermove', onConnectMove)
})

defineExpose({ closeMenu })
</script>

<style scoped>
.v3-method.m-ui{background:#ede9fe;color:#6d28d9}
.v3-canvas {
  position: relative;
  min-width: 100%;
  min-height: 100%;
  background-color: #f8fafc;
  background-image: radial-gradient(#dbe3ef 1px, transparent 1px);
  background-size: 22px 22px;
  user-select: none;
}
html.dark .v3-canvas {
  background-color: #0b1220;
  background-image: radial-gradient(#263247 1px, transparent 1px);
}
.edge-layer {
  position: absolute;
  inset: 0;
  pointer-events: none;
  overflow: visible;
}
.edge-hit {
  fill: none;
  stroke: transparent;
  stroke-width: 16;
  pointer-events: stroke;
  cursor: pointer;
}
.edge-line {
  fill: none;
  stroke: #94a3b8;
  stroke-width: 1.8;
  transition: stroke 0.16s ease;
  pointer-events: none;
}
.edge-line.selected {
  stroke: #4f46e5;
  stroke-width: 2.6;
}
.edge-line.passed { stroke: #16a34a; }
.edge-line.failed { stroke: #dc2626; }
.edge-line.skipped { stroke: #94a3b8; stroke-dasharray: 5 5; }
.edge-temp {
  fill: none;
  stroke: #6366f1;
  stroke-width: 2;
  stroke-dasharray: 5 4;
  pointer-events: none;
}
.edge-delete {
  position: absolute;
  z-index: 12;
  width: 22px;
  height: 22px;
  border-radius: 50%;
  border: 1px solid #fecaca;
  background: #fff;
  color: #dc2626;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  font-size: 11px;
  cursor: pointer;
  box-shadow: 0 2px 8px rgba(15, 23, 42, 0.12);
}
html.dark .edge-delete {
  background: #1e293b;
  border-color: rgba(248, 113, 113, 0.4);
}
.v3-node {
  position: absolute;
  z-index: 5;
  display: flex;
  flex-direction: column;
  gap: 4px;
  padding: 10px 11px 9px;
  border-radius: 12px;
  background: #ffffff;
  border: 1.5px solid #e2e8f0;
  box-shadow: 0 4px 14px rgba(15, 23, 42, 0.06);
  cursor: grab;
  transition: border-color 0.14s ease, box-shadow 0.14s ease, opacity 0.14s ease;
  overflow: hidden;
}
html.dark .v3-node {
  background: #141e30;
  border-color: #29364d;
  box-shadow: 0 6px 18px rgba(0, 0, 0, 0.35);
}
.v3-node:hover {
  border-color: #a5b4fc;
  box-shadow: 0 8px 22px rgba(79, 70, 229, 0.13);
}
.v3-node.selected {
  border-color: #4f46e5;
  box-shadow: 0 0 0 3px rgba(79, 70, 229, 0.14), 0 8px 22px rgba(79, 70, 229, 0.16);
}
.v3-node.dragging {
  cursor: grabbing;
  z-index: 8;
}
.v3-node.disabled {
  opacity: 0.55;
  border-style: dashed;
  background: #f1f5f9;
}
html.dark .v3-node.disabled {
  background: #0f172a;
}
.v3-node.st-passed { border-color: #86efac; }
.v3-node.st-failed { border-color: #fca5a5; }
.v3-node.st-skipped { border-style: dashed; }
html.dark .v3-node.st-passed { border-color: rgba(74, 222, 128, 0.55); }
html.dark .v3-node.st-failed { border-color: rgba(248, 113, 113, 0.6); }
.node-head {
  display: flex;
  align-items: center;
  gap: 6px;
  min-width: 0;
  height: 20px;
}
.node-op {
  flex: 1;
  min-width: 0;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  font-family: 'JetBrains Mono', Consolas, monospace;
  font-size: 12.5px;
  font-weight: 700;
  color: #0f172a;
}
html.dark .node-op { color: #f1f5f9; }
.node-state {
  width: 9px;
  height: 9px;
  border-radius: 50%;
  background: #94a3b8;
  flex-shrink: 0;
}
.node-state .state-dot {
  display: block;
  width: 100%;
  height: 100%;
  border-radius: 50%;
  background: inherit;
}
.v3-node.st-passed .node-state { background: #16a34a; }
.v3-node.st-failed .node-state { background: #dc2626; }
.v3-node.st-running .node-state,
.v3-node.st-retrying .node-state { background: #3b82f6; box-shadow: 0 0 0 3px rgba(59, 130, 246, 0.18); }
.v3-node.st-skipped .node-state { background: #94a3b8; }
.v3-node.st-disabled .node-state { background: #64748b; }
.node-more {
  width: 20px;
  height: 20px;
  padding: 0;
  border: 0;
  border-radius: 5px;
  background: transparent;
  color: #94a3b8;
  cursor: pointer;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  font-size: 13px;
  flex-shrink: 0;
}
.node-more:hover { background: #eef2ff; color: #4f46e5; }
html.dark .node-more:hover { background: #1e293b; }
.node-summary {
  font-size: 12px;
  line-height: 1.35;
  color: #475569;
  height: 32px;
  overflow: hidden;
  display: -webkit-box;
  -webkit-line-clamp: 2;
  -webkit-box-orient: vertical;
}
html.dark .node-summary { color: #cbd5e1; }
.node-foot {
  display: flex;
  align-items: center;
  gap: 5px;
  min-width: 0;
  height: 18px;
}
.node-alias {
  flex: 1;
  min-width: 0;
  font-family: 'JetBrains Mono', Consolas, monospace;
  font-size: 10.5px;
  color: #64748b;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}
html.dark .node-alias { color: #94a3b8; }
.nodes-prefix { color: #94a3b8; opacity: 0.7; }
.node-expected {
  font-size: 9.5px;
  font-weight: 700;
  color: #b45309;
  background: #fef3c7;
  border-radius: 4px;
  padding: 0 4px;
  line-height: 16px;
  flex-shrink: 0;
}
html.dark .node-expected { color: #fcd34d; background: rgba(180, 83, 9, 0.28); }
.node-undebug {
  font-size: 9.5px;
  font-weight: 700;
  color: #b45309;
  background: #fff7ed;
  border: 1px solid #fed7aa;
  border-radius: 4px;
  padding: 0 4px;
  line-height: 14px;
  flex-shrink: 0;
}
html.dark .node-undebug { border-color: rgba(251, 146, 60, 0.4); background: rgba(154, 52, 18, 0.22); color: #fdba74; }
.node-status-text {
  position: absolute;
  right: 10px;
  top: 33px;
  font-size: 10px;
  font-weight: 600;
  color: #94a3b8;
  opacity: 0.85;
  pointer-events: none;
}
.node-status-text.txt-passed { color: #16a34a; }
.node-status-text.txt-failed { color: #dc2626; }
.port {
  position: absolute;
  top: 50%;
  width: 13px;
  height: 13px;
  margin-top: -6.5px;
  border-radius: 50%;
  background: #ffffff;
  border: 2px solid #a5b4fc;
  box-shadow: 0 1px 4px rgba(79, 70, 229, 0.22);
  z-index: 3;
}
html.dark .port { background: #0f172a; border-color: #818cf8; }
.port-in { left: -7px; }
.port-out { right: -7px; cursor: crosshair; }
.port-out:hover { background: #6366f1; border-color: #6366f1; transform: scale(1.15); }
.node-menu {
  position: absolute;
  z-index: 25;
  min-width: 164px;
  padding: 6px;
  border-radius: 10px;
  background: #ffffff;
  border: 1px solid #e2e8f0;
  box-shadow: 0 12px 32px rgba(15, 23, 42, 0.16);
  display: flex;
  flex-direction: column;
  gap: 2px;
}
html.dark .node-menu { background: #172033; border-color: #2c3a52; box-shadow: 0 12px 32px rgba(0, 0, 0, 0.5); }
.node-menu-title {
  font-family: 'JetBrains Mono', Consolas, monospace;
  font-size: 11px;
  color: #94a3b8;
  padding: 4px 8px 5px;
  border-bottom: 1px solid #f1f5f9;
  margin-bottom: 2px;
}
html.dark .node-menu-title { border-color: #24304a; }
.node-menu button {
  display: flex;
  align-items: center;
  gap: 8px;
  width: 100%;
  padding: 7px 8px;
  border: 0;
  border-radius: 6px;
  background: transparent;
  color: #334155;
  font-size: 12.5px;
  text-align: left;
  cursor: pointer;
}
html.dark .node-menu button { color: #e2e8f0; }
.node-menu button:hover { background: #eef2ff; color: #4338ca; }
html.dark .node-menu button:hover { background: #1e293b; color: #c7d2fe; }
.node-menu button.danger { color: #dc2626; }
.node-menu button.danger:hover { background: #fef2f2; }
html.dark .node-menu button.danger:hover { background: rgba(185, 28, 28, 0.2); }
.linked-parts{position:absolute;z-index:6;background:var(--qa-surface);color:var(--el-color-primary);font-size:11px;cursor:pointer;display:flex;gap:4px;flex-wrap:wrap;border:none;padding:0}
.linked-parts span,.linked-parts b{border:1px dashed currentColor;border-radius:5px;position:relative;padding:2px 4px}
.linked-parts span:before,.linked-parts b:before{content:'';position:absolute;left:50%;bottom:100%;height:10px;border-left:1px dashed currentColor}
.linked-parts .solid,.linked-parts b,.linked-parts .solid:before,.linked-parts b:before{border-style:solid}
.linked-parts b{color:var(--el-color-warning)}
.v3-node.tool .v3-method{background:var(--el-color-primary-light-9);color:var(--el-color-primary)}
.v3-node.marked{outline:2px solid var(--el-color-primary);outline-offset:3px}
.marquee{position:absolute;z-index:18;background:#6366f125;border:1px solid #6366f1;pointer-events:none}
.v3-canvas{user-select:none}.node-summary{padding-right:46px}.tool .node-summary{padding-right:0}
.mock-chip{border:0;background:var(--el-color-warning-light-9);color:var(--el-color-warning-dark-2);border-radius:5px;cursor:pointer;min-width:0;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;font:600 10px/17px system-ui;padding:0 5px;text-align:left}
.mock-chip:hover{text-decoration:underline}
</style>
