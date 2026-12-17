<template>
  <section class="folders">
    <div class="folder-head"><strong>文件夹</strong>
      <el-button v-if="app.canWriteAsset" link type="primary" @click="edit(false)">＋ 新建</el-button>
      <el-button v-if="selected && app.canWriteAsset" link @click="edit(true)">管理</el-button>
    </div>
    <el-input v-if="items.length>3" v-model="search" clearable size="small" placeholder="查找目录路径"/>
    <button v-for="item in visible" :key="item.id" :class="{chosen:item.id===modelValue}" @click="emit('update:modelValue',item.id)">
      <i v-if="item.id&&items.some(f=>f.parent_id===item.id)" title="展开或收起" @click.stop="collapse(item.id)">{{closed.includes(item.id)?'▸':'▾'}}</i>
      <span :style="{paddingLeft:item.depth*12+'px'}" :title="item.path">{{ item.depth?'└ ':'' }}{{ item.name }}</span>
      <small>{{ item.count }}</small>
    </button>
    <el-dialog v-model="open" append-to-body width="min(420px,94vw)" :title="editing?'管理文件夹':'新建文件夹'">
      <el-form label-position="top">
        <el-form-item label="文件夹名称"><el-input v-model="name" maxlength="60" placeholder="例如：版本回归" @keyup.enter="save"/></el-form-item>
        <el-form-item label="所在位置"><el-select v-model="parent">
          <el-option label="根目录" value=""/>
          <el-option v-for="f in parents" :key="f.id" :value="f.id" :label="folderPath(items,f.id)"/>
        </el-select></el-form-item>
      </el-form>
      <template #footer>
        <el-button v-if="editing" type="danger" plain @click="remove">删除空目录</el-button>
        <el-button @click="open=false">取消</el-button><el-button type="primary" @click="save">保存</el-button>
      </template>
    </el-dialog>
  </section>
</template>
<script setup lang="ts">
import {computed,ref,watch} from 'vue'
import {ElMessage,ElMessageBox} from 'element-plus'
import {useAppStore} from '@/stores/app'
import {useV3WorkspaceStore} from '@/stores/v3Workspace'
import {inFolder,folderPath,lineage} from '@/utils/folders'
const props=defineProps<{modelValue:string}>()
const emit=defineEmits<{(e:'update:modelValue',v:string):void}>()
const app=useAppStore(), store=useV3WorkspaceStore()
const items=computed(()=>store.workspace?.folders||[])
const selected=computed(()=>items.value.find(f=>f.id===props.modelValue))
const open=ref(false), editing=ref(false), name=ref(''), parent=ref('')
const parents=computed(()=>items.value.filter(f=>!editing.value||!inFolder(items.value,f.id,props.modelValue)))
const options=computed(()=>{
 const sorted=items.value.map(f=>({...f,path:folderPath(items.value,f.id),depth:lineage(items.value,f.id).length-1}))
 sorted.sort((a,b)=>a.path.localeCompare(b.path,'zh'))
 return [{id:'',name:'全部用例',depth:0,path:''},{id:'_none',name:'未归档',depth:0,path:''},...sorted]
  .map(f=>({...f,count:store.cases.filter(c=>inFolder(items.value,c.folder_id,f.id)).length}))
})
const closed=ref<string[]>([]),search=ref('')
function collapse(id:string){
 closed.value=closed.value.includes(id)?closed.value.filter(k=>k!==id):[...closed.value,id]
}
const visible=computed(()=>options.value.filter(item=>{
 if(!item.path)return true
 if(search.value.trim())return item.path.toLowerCase().includes(search.value.trim().toLowerCase())
 return !lineage(items.value,item.id).slice(0,-1).some(f=>closed.value.includes(f.id))
}))
watch(()=>store.projectId,()=>{open.value=false;search.value='';closed.value=[];emit('update:modelValue','')})
function edit(existing:boolean){
 editing.value=existing
 name.value=existing?selected.value!.name:''
 parent.value=(existing?selected.value?.parent_id:selected.value?.id)||''
 open.value=true
}
function save(){
 if(!app.canWriteAsset||!store.workspace)return
 const title=name.value.trim(), id=editing.value?props.modelValue:crypto.randomUUID()
 if(!title||title.includes('/'))return ElMessage.warning('请输入名称，不含斜线')
 if(items.value.some(f=>f.id!==id&&(f.parent_id||'')===parent.value&&f.name.toLowerCase()===title.toLowerCase()))return ElMessage.warning('同级文件夹已存在')
 store.workspace.folders=[...items.value.filter(f=>f.id!==id),{id,name:title,parent_id:parent.value||null}]
 store.touch()
 closed.value=[]
 search.value=''
 emit('update:modelValue',id)
 open.value=false
}
async function remove(){
 const id=props.modelValue
 if(!app.canWriteAsset||!store.workspace)return
 if(items.value.some(f=>f.parent_id===id)||store.cases.some(c=>c.folder_id===id))return ElMessage.warning('请先移出用例和子目录')
 if(!await ElMessageBox.confirm('确认删除此空目录？').then(()=>true,()=>false))return
 store.workspace.folders=items.value.filter(f=>f.id!==id)
 store.touch()
 emit('update:modelValue','')
 open.value=false
}
</script>
<style scoped>
.folders{max-height:250px;overflow:auto;width:100%;flex:none;padding:2px 0;font-size:13px}
.folder-head,.folders button:not(.el-button){display:flex;align-items:center;gap:6px;width:100%;padding:7px 8px}
.folder-head strong,.folders span{flex:1;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.folders button:not(.el-button){text-align:left;cursor:pointer;border:none;background:transparent;color:var(--qa-text);border-radius:7px}
.folders button.chosen,.folders button:hover{background:#6366f11c;color:var(--el-color-primary)}
.folders small{color:var(--qa-muted)}
</style>
