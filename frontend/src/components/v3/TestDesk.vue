<template>
<section class="desk">
 <header><strong>{{session?'测试数据占用':'我的未完成测试 · '+data.drafts.length}}</strong>
 <el-button link type="primary" @click="load">刷新</el-button></header>
 <div v-if="session" class="row">
  <el-input style="width:230px" v-model="label" placeholder="数据标识，如测试账号编号" maxlength="120"/>
  <el-button :disabled="!env?.trim()||!label.trim()||busy" @click="reserve">占用</el-button>
  <small>{{env||'先在上方填写环境'}} · 仅填写脱敏标识</small>
 </div>
 <template v-else>
  <p v-if="!data.drafts.length">本项目暂无待继续的草稿</p>
  <div v-for="d in data.drafts" :key="d.id" class="row">
   <span>{{d.case}} · {{d.title}}</span><small>{{d.env||'未选环境'}} · {{new Date(d.stamp).toLocaleString()}}</small>
   <router-link :to="{path:'/test-cases/'+d.case,query:{session:d.id}}">继续测试 →</router-link>
  </div>
 </template>
 <details :open="!!session"><summary>清理清单 · {{uses.filter((u:any)=>!u.released).length}} 待处理</summary>
 <div class="row" v-for="u in uses" :key="u.id">
  <span>{{u.env}} / {{u.label}} · {{u.case}}</span><small>{{u.actor}} · {{new Date(u.at).toLocaleString()}}</small>
  <span v-if="u.released">已释放 · {{u.releasedBy}} · {{new Date(u.released).toLocaleString()}}</span>
  <el-button v-else-if="u.canRelease" size="small" @click="release(u.id)">确认清理并释放</el-button>
  <span v-else>占用中</span>
 </div>
 </details>
</section>
</template>
<script setup lang="ts">
import {computed,onMounted,ref} from 'vue'
import {ElMessageBox} from 'element-plus'
import {http} from '@/api/client'
import {useAppStore} from '@/stores/app'
const props=defineProps<{session?:string;env?:string}>()
const base='/projects/'+useAppStore().currentProjectId+'/v34'
const data=ref<{drafts:any[],uses:any[]}>({drafts:[],uses:[]}),label=ref(''),busy=ref(false)
const uses=computed(()=>data.value.uses.filter(u=>!props.session||u.session===props.session).sort((a,b)=>b.at.localeCompare(a.at)))
async function load(){data.value=(await http.get(base+'/desk')).data}
async function reserve(){
 busy.value=true
 try{await http.post(base+'/uses',{session:props.session,env:props.env,label:label.value});label.value='';await load()}finally{busy.value=false}
}
async function release(id:string){
 try{await ElMessageBox.confirm('请先自行清理测试数据。本操作仅解除占用并留存记录。','确认已经清理')}catch{return}
 await http.post(base+'/uses/'+id+'/release');await load()
}
onMounted(load)
</script>
<style scoped>
.desk{padding:16px 20px;border-radius:14px;border:1px solid var(--el-border-color);background:var(--el-bg-color);margin-bottom:18px;font-size:14px}
header,.row{display:flex;align-items:center;gap:16px;flex-wrap:wrap}.row{padding:10px 0;border-bottom:1px solid var(--el-border-color-light)}
a{color:var(--el-color-primary);margin-left:auto}small,p{color:var(--el-text-color-secondary)}summary{cursor:pointer;margin-top:12px}
</style>