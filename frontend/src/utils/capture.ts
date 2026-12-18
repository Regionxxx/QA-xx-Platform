import type {V3Case} from '@/stores/v3Workspace'

export function capturePlan(flow?: V3Case['orchestration']){
 const nodes=(flow?.nodes||[]).filter(n=>!n.part||!n.disabled).map(n=>n.config?.lookup||/^log[A-Z]/.test(n.part||'')?{...n,part:undefined}:n), edges=flow?.edges||[]
 const apis=nodes.filter(n=>!n.part&&!n.disabled)
 const ids=new Set(apis.map(n=>n.id))
 const starts:string[]=[], stops:string[]=[]
 const groups=new Map<string,Set<string>>()
 const fail=(error:string,id='')=>({error,id,groups})
 for(const n of nodes){
   const tags=n.part?[n.part]:n.components||[]
   for(const part of tags){
     if(part!=='start'&&part!=='stop')continue
     const target=!n.part?n.id:part==='start'?edges.find(e=>e.source===n.id)?.target:edges.find(e=>e.target===n.id)?.source
     if(!target||!ids.has(target))return fail('请将采集边界连接到启用的接口',n.id)
     ;(part==='start'?starts:stops).push(target)
   }
 }
 const reached=new Set<string>()
 for(const start of starts){
   const pending=[start], region=new Set<string>()
   while(pending.length){
     const id=pending.pop()!
     if(region.has(id))continue
     if(reached.has(id))return fail('采集范围不能交叉或嵌套',id)
     region.add(id)
     reached.add(id)
     if(stops.includes(id))continue
     const next=edges.filter(e=>e.source===id&&ids.has(e.target)).map(e=>e.target)
     if(!next.length)return fail('分支缺少结束采集 · '+apis.find(n=>n.id===id)?.alias,id)
     pending.push(...next)
   }
   if(stops.filter(i=>region.has(i)).length!==1)return fail('每个开始必须汇合到一个结束采集',start)
   if(edges.some(e=>region.has(e.target)&&e.target!==start&&ids.has(e.source)&&!region.has(e.source)))return fail('存在绕过开始采集的路径',start)
   const marked=new Set(region)
   for(const n of nodes.filter(n=>n.part==='start'||n.part==='stop')){
     if(edges.some(e=>e.source===n.id&&region.has(e.target)||e.target===n.id&&region.has(e.source)))marked.add(n.id)
   }
   marked.forEach(i=>groups.set(i,marked))
 }
 if(stops.length!==starts.length)return fail('开始和结束采集必须一一配对',stops.find(i=>!reached.has(i)))
 return fail('')
}
