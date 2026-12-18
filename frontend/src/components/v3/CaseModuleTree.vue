<template>
 <section class="business" :class="{compact}">
  <div class="branch root" :class="{current:!modelValue}">
   <button class="label" @click="select('')">全部业务模块</button>
   <button v-if="stats.all.bad" class="alert" @click="select('',true)">{{stats.all.bad}} 异常</button>
   <small>{{cases.length}}</small>
  </div>
  <div ref="tree" class="tree-scroll">
   <template v-for="r in visible" :key="r.id">
    <div :class="['branch',{current:r.id===modelValue}]" :style="{paddingLeft:4+Math.min(5,r.depth)*14+'px'}">
     <button class="arrow" :aria-expanded="expanded(r.id)" :aria-label="'展开或折叠'+r.name" @click="toggle(r.id)">{{expanded(r.id)?'▾':'▸'}}</button>
     <button class="label" :title="r.name" @click="select(r.id)"><i/>{{r.name}}</button>
     <button v-if="r.bad" class="alert" title="只看失败、阻塞" @click="select(r.id,true)">{{r.bad}}</button>
     <span v-if="r.retry" class="retry" title="需复测">{{r.retry}}</span>
     <small>{{r.count}}</small>
    </div>
    <template v-if="!compact&&expanded(r.id)">
     <button class="leaf" v-for="c in leaves(r.direct).slice(0,limit[r.id]||25)" :key="c.id" :title="c.title" @click="open(c,r.id)">
      <span>{{c.id}} · {{c.title}}</span><em :class="{bad:isBad(c),retry:c.needs_retest}">{{c.needs_retest?'需复测':statusLabel(c.status)}}</em>
     </button>
     <button class="leaf" v-if="leaves(r.direct).length>(limit[r.id]||25)" @click="limit[r.id]=(limit[r.id]||25)+25">显示更多用例</button>
    </template>
   </template>
  </div>
  <div v-if="!compact&&modelValue" class="owner">模块责任人 · {{owner||'未配置'}}</div>
  <button v-if="badOnly" class="clear" @click="select(modelValue)">仅异常 ×</button>
 </section>
</template>
<script setup lang="ts">
import {computed,reactive,ref,watch} from 'vue'
import {useV3WorkspaceStore,type V3Case} from '@/stores/v3Workspace'
import {statusLabel} from '@/utils/v3'
const props=defineProps<{cases:V3Case[];modelValue:string;badOnly:boolean;compact?:boolean}>()
const emit=defineEmits<{(e:'update:modelValue',id:string):void;(e:'update:badOnly',b:boolean):void;(e:'open',c:V3Case):void}>()
const store=useV3WorkspaceStore()
const tree=ref<HTMLElement>()
watch(()=>props.modelValue,()=>{
 const pane=tree.value
 const row=pane?.querySelector('.branch.current')
 if(!pane||!row)return
 const box=pane.getBoundingClientRect(), item=row.getBoundingClientRect()
 if(item.top<box.top||item.bottom+2*item.height>box.bottom)pane.scrollTop+=item.top-box.top
},{flush:'post'})
const key=()=> 'qa:case-tree:'+store.projectId+':'+(props.compact?'small':'full')
const state=reactive<Record<string,boolean>>(JSON.parse(sessionStorage.getItem(key())||'{}'))
const limit=reactive<Record<string,number>>({})
const owner=computed(()=>store.modules.find(m=>m.id===props.modelValue)?.owner)
const isBad=(c:V3Case)=>!c.needs_retest&&['failed','blocked'].includes(c.status)
function leaves(items:V3Case[]){return props.badOnly?items.filter(isBad):items}
function expanded(id:string){return state[id]??(props.compact||stats.value.map.get(id)?.depth===0)}
function toggle(id:string){state[id]=!expanded(id);sessionStorage.setItem(key(),JSON.stringify(state))}
function select(id:string,bad=false){
 emit('update:modelValue',id)
 emit('update:badOnly',bad)
 if(id&&!expanded(id))toggle(id)
}
function open(c:V3Case,id:string){select(id,props.badOnly);emit('open',c)}
const stats=computed(()=>{
 const map=new Map([...store.modules,{id:'_none',name:'未分配模块',parent_id:null}].map(m=>[m.id,{...m,count:0,bad:0,retry:0,depth:0,direct:[] as V3Case[]}]))
 const all={bad:0}
 for(const c of props.cases){
  let item=map.get(c.module_id||'')||map.get('_none')
  item?.direct.push(c)
  const seen=new Set<string>()
  if(isBad(c))all.bad++
  while(item&&!seen.has(item.id)){
   seen.add(item.id);item.count++;item.bad+=Number(isBad(c));item.retry+=Number(!!c.needs_retest)
   item=map.get(item.parent_id||'')
  }
 }
 const rows=Array.from(map.values())
 const children=new Map<string,typeof rows>()
 for(const row of rows){
  const id=row.parent_id&&map.has(row.parent_id)?row.parent_id:''
  if(!children.has(id))children.set(id,[])
  children.get(id)!.push(row)
 }
 return {all,map,children,rows}
})
const visible=computed(()=>{
 const {rows,children}=stats.value
 const out:typeof rows=[]
 function walk(id:string,depth:number){
  for(const r of children.get(id)||[]){
   if(props.badOnly&&!r.bad)continue
   r.depth=depth;out.push(r)
   if(expanded(r.id))walk(r.id,depth+1)
  }
 }
 walk('',0)
 return out
})
</script>
<style scoped>
.business{width:100%;min-width:0;font-size:12px;color:var(--el-text-color-regular)}
.tree-scroll{max-height:32vh;overflow:auto}.compact .tree-scroll{max-height:20vh}
.business button{cursor:pointer;border:0;background:none;color:inherit;font:inherit;text-align:left;padding:0}
.branch,.leaf{display:flex;align-items:center;gap:5px;border-radius:6px;min-height:28px;padding:0 6px}
.branch:hover,.leaf:hover,.branch.current{background:var(--el-color-primary-light-9);color:var(--el-color-primary)}
.root{font-weight:bold}.label,.leaf span{flex:1;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.label i{display:inline-block;width:6px;height:6px;border-radius:50%;background:#93afff;margin-right:6px}
.business .arrow{color:var(--el-text-color-secondary);width:12px}
.business .alert{color:white;border-radius:12px;background:#e94a52;padding:1px 5px;font-size:11px}
.business .leaf{width:100%;padding-left:28px;font-size:11px}.leaf em{font-style:normal}.bad{color:var(--el-color-danger)}.retry{color:#df8719}
.owner{background:var(--el-fill-color-light);padding:9px;margin:6px 0;border-radius:6px}.business .clear{color:var(--el-color-danger)}
</style>
