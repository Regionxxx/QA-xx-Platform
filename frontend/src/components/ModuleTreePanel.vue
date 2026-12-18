<template>
  <el-card shadow="never" class="module-tree-card" body-style="padding: 12px">
    <div class="tree-head">
      <span class="tree-title">业务模块树</span>
      <el-button v-if="appStore.canWriteAsset" size="small" type="primary" link @click="openEditModal()">
        + 根模块
      </el-button>
    </div>

    <el-input
      v-model="keyword"
      size="small"
      clearable
      placeholder="搜索模块或开发负责人..."
      style="margin-bottom: 8px"
    />

    <div class="anomaly-bar">
      <span style="font-size: 12px; color: var(--qa-muted)">只看存在异常的模块</span>
      <el-switch v-model="onlyAnomaly" size="small" />
    </div>

    <!-- All Modules Root Item -->
    <div
      class="all-row"
      :class="{ active: v2.selectedModuleId === 'ALL' }"
      @click="v2.selectedModuleId = 'ALL'"
    >
      <div style="display: flex; align-items: center; gap: 6px">
        <el-icon><FolderOpened /></el-icon>
        <span>全部业务模块</span>
      </div>
      <div style="display: flex; align-items: center; gap: 4px">
        <span v-if="totalAnomaly > 0" class="err-pill">{{ totalAnomaly }} 异常</span>
        <span class="cnt-pill">{{ totalCount }}</span>
      </div>
    </div>

    <el-tree
      :data="treeData"
      node-key="id"
      default-expand-all
      :expand-on-click-node="false"
      highlight-current
      class="custom-tree"
      @node-click="(data: any) => (v2.selectedModuleId = data.id)"
    >
      <template #default="{ data }">
        <div class="tree-node-row" :class="{ selected: v2.selectedModuleId === data.id }">
          <div class="node-left">
            <el-icon style="color: #6366f1"><Folder /></el-icon>
            <span class="node-name" :title="`${data.name}（开发：${data.devOwner}）`">{{ data.name }}</span>
          </div>
          <div class="node-right">
            <span v-if="data.anomalyCount > 0" class="err-dot" :title="`${data.anomalyCount} 项失败/待处理缺陷`">
              {{ data.anomalyCount }}
            </span>
            <span class="cnt-pill">{{ data.itemCount }}</span>
            <el-dropdown
              v-if="appStore.canWriteAsset"
              trigger="click"
              @command="(cmd: string) => handleNodeCmd(cmd, data)"
            >
              <span class="more-btn" @click.stop>···</span>
              <template #dropdown>
                <el-dropdown-menu>
                  <el-dropdown-item command="addChild">新建子模块</el-dropdown-item>
                  <el-dropdown-item command="edit">编辑 / 绑定模块开发</el-dropdown-item>
                  <el-dropdown-item command="delete" divided style="color: #ef4444">删除模块</el-dropdown-item>
                </el-dropdown-menu>
              </template>
            </el-dropdown>
          </div>
        </div>
      </template>
    </el-tree>

    <!-- Current Module Dev Owner Card -->
    <div v-if="selectedModuleObj" class="dev-owner-box">
      <div class="dev-owner-title">
        <span>当前模块责任开发</span>
        <el-button v-if="appStore.canWriteAsset" link type="primary" size="small" @click="openEditModal(selectedModuleObj)">
          配置
        </el-button>
      </div>
      <div class="dev-owner-line"><strong>{{ selectedModuleObj.devOwner }}</strong></div>
      <div class="dev-owner-sub">{{ selectedModuleObj.devContact || '未配置邮箱/工号' }}</div>
      <div class="dev-owner-sub" style="margin-top: 2px">
        {{ selectedModuleObj.devWebhook ? '✅ 已绑定开发侧通知连接器' : '⚪ 未配置外部 Webhook' }}
      </div>
    </div>

    <!-- Create / Edit Module & Dev Owner Dialog -->
    <el-dialog v-model="modalVisible" :title="form.id ? '编辑模块与责任开发' : '新建业务模块'" width="480px">
      <el-form :model="form" label-position="top">
        <el-form-item label="上级模块">
          <el-select v-model="form.parentId" clearable placeholder="作为一级根模块" style="width: 100%">
            <el-option v-for="m in v2.modules" :key="m.id" :label="v2.getModulePath(m.id)" :value="m.id" />
          </el-select>
        </el-form-item>
        <el-row :gutter="10">
          <el-col :span="15">
            <el-form-item label="模块文件夹名称">
              <el-input v-model="form.name" placeholder="例如：优惠券与营销中心" />
            </el-form-item>
          </el-col>
          <el-col :span="9">
            <el-form-item label="编号前缀短码 (2-5位)">
              <el-input v-model="form.code" placeholder="如 MKT / BILL" maxlength="5" />
            </el-form-item>
          </el-col>
        </el-row>
        <el-row :gutter="10">
          <el-col :span="12">
            <el-form-item label="对应模块开发负责人">
              <el-input v-model="form.devOwner" placeholder="例如：赵工 (营销研发组)" />
            </el-form-item>
          </el-col>
          <el-col :span="12">
            <el-form-item label="开发联系方式 / 账号">
              <el-input v-model="form.devContact" placeholder="zhao@corp.local" />
            </el-form-item>
          </el-col>
        </el-row>
        <el-form-item label="开发侧通知 Webhook（预留企微/钉钉/飞书/研发平台接口）">
          <el-input v-model="form.devWebhook" placeholder="https://open.feishu.cn/open-apis/bot/v2/hook/..." />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="modalVisible = false">取消</el-button>
        <el-button type="primary" @click="handleSaveModule">保存模块</el-button>
      </template>
    </el-dialog>
  </el-card>
</template>

<script setup lang="ts">
import { computed, reactive, ref } from 'vue'
import { Folder, FolderOpened } from '@element-plus/icons-vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { useAppStore } from '@/stores/app'
import {
  useV2WorkspaceStore,
  type DefectItem,
  type FunctionalCase,
  type GroupedApiItem,
  type ModuleNode,
  type TriageFailureItem,
} from '@/stores/v2Workspace'

const props = withDefaults(
  defineProps<{
    mode?: 'cases' | 'apis' | 'defects'
  }>(),
  { mode: 'cases' },
)

const appStore = useAppStore()
const v2 = useV2WorkspaceStore()
const keyword = ref('')
const onlyAnomaly = ref(false)
const modalVisible = ref(false)

const form = reactive({
  id: '' as string,
  parentId: null as string | null,
  code: '',
  name: '',
  devOwner: '',
  devContact: '',
  devWebhook: '',
})

const selectedModuleObj = computed(() =>
  v2.selectedModuleId !== 'ALL' ? v2.getModuleById(v2.selectedModuleId) : undefined,
)

function statsForModule(moduleId: string) {
  const ids = new Set(v2.getDescendantModuleIds(moduleId))
  if (props.mode === 'cases') {
    const list = v2.cases.filter((c: FunctionalCase) => ids.has(c.moduleId) && c.reviewStatus !== 'ai_draft')
    const anomaly = list.filter((c: FunctionalCase) => c.autoStatus === 'failed').length
    return { itemCount: list.length, anomalyCount: anomaly }
  }
  if (props.mode === 'apis') {
    const list = v2.apis.filter((a: GroupedApiItem) => ids.has(a.moduleId))
    const anomaly = list.filter((a: GroupedApiItem) => a.lastStatus === 'failed').length
    return { itemCount: list.length, anomalyCount: anomaly }
  }
  const tri = v2.triageQueue.filter((t: TriageFailureItem) => ids.has(t.moduleId) && t.status === 'pending').length
  const bugs = v2.defects.filter(
    (b: DefectItem) => ids.has(b.moduleId) && !['closed', 'rejected'].includes(b.status),
  ).length
  return { itemCount: tri + bugs, anomalyCount: tri + bugs }
}

const totalCount = computed(() => statsForModule('ALL').itemCount)
const totalAnomaly = computed(() => statsForModule('ALL').anomalyCount)

const treeData = computed(() => {
  const kw = keyword.value.trim().toLowerCase()
  const buildLevel = (parentId: string | null): any[] => {
    return v2.modules
      .filter((m: ModuleNode) => m.parentId === parentId)
      .map((m: ModuleNode) => {
        const st = statsForModule(m.id)
        const children = buildLevel(m.id)
        return {
          ...m,
          itemCount: st.itemCount,
          anomalyCount: st.anomalyCount,
          children,
        }
      })
      .filter((node: any) => {
        const matchKw =
          !kw ||
          node.name.toLowerCase().includes(kw) ||
          (node.devOwner || '').toLowerCase().includes(kw) ||
          node.children.length > 0
        const matchAnomaly = !onlyAnomaly.value || node.anomalyCount > 0 || node.children.length > 0
        return matchKw && matchAnomaly
      })
  }
  return buildLevel(null)
})

function openEditModal(target?: ModuleNode, parentId: string | null = null) {
  form.id = target?.id || ''
  form.parentId = target ? target.parentId : parentId
  form.code = target?.code || (parentId ? v2.getModuleById(parentId)?.code || '' : '')
  form.name = target?.name || ''
  form.devOwner = target?.devOwner || (parentId ? v2.getModuleById(parentId)?.devOwner || '' : '')
  form.devContact = target?.devContact || (parentId ? v2.getModuleById(parentId)?.devContact || '' : '')
  form.devWebhook = target?.devWebhook || (parentId ? v2.getModuleById(parentId)?.devWebhook || '' : '')
  modalVisible.value = true
}

function handleNodeCmd(cmd: string, data: ModuleNode) {
  if (cmd === 'addChild') {
    openEditModal(undefined, data.id)
  } else if (cmd === 'edit') {
    openEditModal(data)
  } else if (cmd === 'delete') {
    ElMessageBox.confirm(`确定删除模块「${data.name}」及其子文件夹吗？`, '删除模块', { type: 'warning' }).then(() => {
      v2.deleteModule(data.id)
      ElMessage.success('模块已删除')
    })
  }
}

function handleSaveModule() {
  if (!form.name.trim()) {
    ElMessage.warning('请输入模块名称')
    return
  }
  v2.saveModule({
    id: form.id || undefined,
    parentId: form.parentId,
    code: form.code.trim().toUpperCase(),
    name: form.name.trim(),
    devOwner: form.devOwner.trim() || '待分配开发',
    devContact: form.devContact.trim(),
    devWebhook: form.devWebhook.trim(),
  })
  modalVisible.value = false
  ElMessage.success('模块配置已保存')
}
</script>

<style scoped>
.module-tree-card {
  height: 100%;
  min-height: calc(100vh - 155px);
}
.tree-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-bottom: 10px;
}
.tree-title {
  font-size: 14px;
  font-weight: 700;
  color: var(--qa-text);
}
.anomaly-bar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 4px 6px 8px;
  border-bottom: 1px solid var(--qa-border);
  margin-bottom: 8px;
}
.all-row {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 7px 10px;
  border-radius: 8px;
  font-size: 13px;
  font-weight: 600;
  cursor: pointer;
  margin-bottom: 4px;
  color: var(--qa-text);
}
.all-row:hover {
  background: var(--qa-surface-subtle);
}
.all-row.active {
  background: rgba(99, 102, 241, 0.14);
  color: var(--qa-accent);
}
.custom-tree {
  background: transparent;
}
.tree-node-row {
  flex: 1;
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding-right: 4px;
  font-size: 13px;
  min-width: 0;
}
.tree-node-row.selected .node-name {
  color: var(--qa-accent);
  font-weight: 600;
}
.node-left {
  display: flex;
  align-items: center;
  gap: 6px;
  min-width: 0;
}
.node-name {
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}
.node-right {
  display: flex;
  align-items: center;
  gap: 4px;
  flex-shrink: 0;
}
.cnt-pill {
  font-size: 11px;
  padding: 1px 6px;
  border-radius: 999px;
  background: var(--qa-surface-subtle);
  color: var(--qa-muted);
}
.err-pill {
  font-size: 11px;
  padding: 1px 6px;
  border-radius: 999px;
  background: rgba(239, 68, 68, 0.14);
  color: #ef4444;
  font-weight: 600;
}
.err-dot {
  font-size: 11px;
  min-width: 18px;
  height: 18px;
  padding: 0 5px;
  border-radius: 999px;
  background: #ef4444;
  color: #fff;
  font-weight: 700;
  display: inline-flex;
  align-items: center;
  justify-content: center;
}
.more-btn {
  padding: 0 4px;
  color: var(--qa-muted);
  font-weight: 700;
  cursor: pointer;
}
.dev-owner-box {
  margin-top: 14px;
  padding: 10px 12px;
  border-radius: 10px;
  background: var(--qa-surface-subtle);
  border: 1px dashed var(--qa-border);
  font-size: 12px;
}
.dev-owner-title {
  display: flex;
  justify-content: space-between;
  align-items: center;
  color: var(--qa-muted);
  margin-bottom: 4px;
}
.dev-owner-line {
  font-size: 13px;
  color: var(--qa-text);
}
.dev-owner-sub {
  color: var(--qa-muted);
  font-size: 11.5px;
}
</style>
