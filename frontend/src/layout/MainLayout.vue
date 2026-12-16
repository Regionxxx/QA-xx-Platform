<template>
  <el-container class="layout-root">
    <el-aside :width="store.sidebarCollapsed ? '68px' : '236px'" class="sidebar">
      <div class="brand" :class="{ collapsed: store.sidebarCollapsed }">
        <div class="brand-logo">Q</div>
        <div v-if="!store.sidebarCollapsed" class="brand-text">
          <div class="brand-title">QA-xx-Platform</div>
          <div class="brand-sub">全链路质量效能平台</div>
        </div>
      </div>

      <div class="menu-scroll">
        <div v-if="!store.sidebarCollapsed" class="menu-group-label">总览</div>
        <el-menu
          :default-active="route.path"
          :collapse="store.sidebarCollapsed"
          :collapse-transition="false"
          router
          background-color="transparent"
          text-color="#94a3b8"
          active-text-color="#ffffff"
          class="sidebar-menu"
        >
          <el-menu-item index="/dashboard">
            <el-icon><DataBoard /></el-icon>
            <template #title>工作台概览</template>
          </el-menu-item>

          <div v-if="!store.sidebarCollapsed" class="menu-group-label">测试资产</div>
          <el-menu-item index="/projects">
            <el-icon><FolderOpened /></el-icon>
            <template #title>项目管理</template>
          </el-menu-item>
          <el-menu-item index="/environments">
            <el-icon><Setting /></el-icon>
            <template #title>环境配置</template>
          </el-menu-item>
          <el-menu-item index="/test-cases">
            <el-icon><Notebook /></el-icon>
            <template #title>
              <span>测试用例库</span>
              <span v-if="v2.pendingDraftCount > 0" class="nav-badge warn">{{ v2.pendingDraftCount }}</span>
            </template>
          </el-menu-item>

          <div v-if="!store.sidebarCollapsed" class="menu-group-label">自动化引擎</div>
          <el-menu-item index="/api-cases">
            <el-icon><Connection /></el-icon>
            <template #title>模块化接口调试</template>
          </el-menu-item>
          <el-menu-item index="/ui-cases">
            <el-icon><Monitor /></el-icon>
            <template #title>UI 自动化</template>
          </el-menu-item>
          <el-menu-item index="/perf">
            <el-icon><Odometer /></el-icon>
            <template #title>性能压测</template>
          </el-menu-item>

          <div v-if="!store.sidebarCollapsed" class="menu-group-label">调度与质量闭环</div>
          <el-menu-item index="/suites">
            <el-icon><Collection /></el-icon>
            <template #title>测试套件</template>
          </el-menu-item>
          <el-menu-item index="/schedules">
            <el-icon><Timer /></el-icon>
            <template #title>定时巡检</template>
          </el-menu-item>
          <el-menu-item index="/defects">
            <el-icon><WarningFilled /></el-icon>
            <template #title>
              <span>缺陷与研判</span>
              <span v-if="v2.pendingTriageCount + v2.openDefectCount > 0" class="nav-badge danger">
                {{ v2.pendingTriageCount + v2.openDefectCount }}
              </span>
            </template>
          </el-menu-item>
          <el-menu-item index="/reports">
            <el-icon><DocumentChecked /></el-icon>
            <template #title>测试报告</template>
          </el-menu-item>

          <template v-if="store.isAdmin">
            <div v-if="!store.sidebarCollapsed" class="menu-group-label">系统管理</div>
            <el-menu-item index="/users">
              <el-icon><UserFilled /></el-icon>
              <template #title>用户与权限</template>
            </el-menu-item>
          </template>
        </el-menu>
      </div>

      <div v-if="!store.sidebarCollapsed" class="sidebar-footer">
        <span class="ver-pill">v2.0 · Library-Style QA</span>
      </div>
    </el-aside>

    <el-container class="right-pane">
      <el-header class="topbar">
        <div class="topbar-left">
          <el-button text class="icon-btn" @click="store.toggleSidebar()">
            <el-icon :size="18">
              <Expand v-if="store.sidebarCollapsed" />
              <Fold v-else />
            </el-icon>
          </el-button>

          <div class="crumb-title">{{ currentPageTitle }}</div>

          <el-divider direction="vertical" />

          <div class="project-picker">
            <span class="ctx-label">项目</span>
            <el-select
              :model-value="store.currentProjectId"
              placeholder="请先创建项目"
              size="default"
              style="width: 220px"
              @change="(val: number) => store.setCurrentProject(val)"
            >
              <el-option v-for="p in store.projects" :key="p.id" :label="p.name" :value="p.id" />
            </el-select>
          </div>
        </div>

        <div class="topbar-right">
          <button type="button" class="catalog-trigger" @click="catalogVisible = true">
            <el-icon :size="15"><Search /></el-icon>
            <span class="catalog-trigger-text">图书馆前台全局检索 (索书号 / TC / API / SQL / BUG)</span>
            <kbd class="catalog-kbd">Ctrl K</kbd>
          </button>

          <el-tooltip :content="store.isDark ? '切换亮色模式' : '切换暗黑模式'" placement="bottom">
            <el-button circle class="theme-btn" @click="store.toggleTheme()">
              <el-icon :size="16">
                <Sunny v-if="store.isDark" />
                <Moon v-else />
              </el-icon>
            </el-button>
          </el-tooltip>

          <div class="user-pill">
            <div class="user-avatar">{{ (store.user?.username || 'Q')[0].toUpperCase() }}</div>
            <span class="user-name">{{ store.user?.username || 'tester' }}</span>
            <el-tag size="small" :type="store.isAdmin ? 'danger' : 'info'" effect="plain">
              {{ store.roleLabel }}
            </el-tag>
          </div>

          <el-button link type="danger" @click="handleLogout">退出</el-button>
        </div>
      </el-header>

      <el-main class="main-content">
        <router-view v-slot="{ Component }">
          <transition name="fade-slide" mode="out-in">
            <component :is="Component" />
          </transition>
        </router-view>
      </el-main>

      <GlobalCatalogModal v-model="catalogVisible" />
    </el-container>
  </el-container>
</template>

<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import {
  Collection,
  Connection,
  DataBoard,
  DocumentChecked,
  Expand,
  Fold,
  FolderOpened,
  Monitor,
  Moon,
  Notebook,
  Odometer,
  Search,
  Setting,
  Sunny,
  Timer,
  UserFilled,
  WarningFilled,
} from '@element-plus/icons-vue'
import GlobalCatalogModal from '@/components/GlobalCatalogModal.vue'
import { useAppStore } from '@/stores/app'
import { useV2WorkspaceStore } from '@/stores/v2Workspace'

const route = useRoute()
const router = useRouter()
const store = useAppStore()
const v2 = useV2WorkspaceStore()
const catalogVisible = ref(false)

const titleMap: Record<string, string> = {
  '/dashboard': '工作台概览',
  '/projects': '项目管理',
  '/environments': '环境配置',
  '/test-cases': '测试用例库与 AI 草稿中心',
  '/api-cases': '模块化接口调试与数据驱动',
  '/ui-cases': 'UI 自动化',
  '/perf': '性能压测',
  '/suites': '测试套件',
  '/schedules': '定时巡检',
  '/defects': '失败研判与缺陷管理',
  '/reports': '测试报告',
  '/users': '用户与权限管理',
}

const currentPageTitle = computed(() => titleMap[route.path] || 'QA-xx-Platform')

function onGlobalKeydown(e: KeyboardEvent) {
  if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 'k') {
    e.preventDefault()
    catalogVisible.value = !catalogVisible.value
  }
}

watch(
  () => store.currentProjectId,
  (pid) => {
    if (pid) {
      v2.syncFromBackend(pid)
    }
  },
  { immediate: true },
)

onMounted(() => {
  window.addEventListener('keydown', onGlobalKeydown)
  store.applyTheme()
  store.refreshMe()
  store.fetchProjects()
})

onBeforeUnmount(() => {
  window.removeEventListener('keydown', onGlobalKeydown)
})

function handleLogout() {
  store.logout()
  router.push('/login')
}
</script>

<style scoped>
.layout-root {
  height: 100vh;
  background: var(--qa-bg);
}

.sidebar {
  background: var(--qa-sidebar);
  border-right: 1px solid var(--qa-sidebar-border);
  color: #fff;
  display: flex;
  flex-direction: column;
  transition: width 0.22s cubic-bezier(0.4, 0, 0.2, 1);
  overflow: hidden;
}

.brand {
  height: 62px;
  display: flex;
  align-items: center;
  gap: 11px;
  padding: 0 18px;
  border-bottom: 1px solid var(--qa-sidebar-border);
  flex-shrink: 0;
}

.brand.collapsed {
  justify-content: center;
  padding: 0;
}

.brand-logo {
  width: 32px;
  height: 32px;
  border-radius: 9px;
  background: linear-gradient(135deg, #6366f1 0%, #22d3ee 100%);
  color: #fff;
  font-weight: 800;
  font-size: 16px;
  display: flex;
  align-items: center;
  justify-content: center;
  box-shadow: 0 0 18px rgba(99, 102, 241, 0.45);
  flex-shrink: 0;
}

.brand-title {
  font-size: 15px;
  font-weight: 700;
  letter-spacing: -0.01em;
  color: #f8fafc;
}

.brand-sub {
  font-size: 11px;
  color: #64748b;
  margin-top: 1px;
}

.menu-scroll {
  flex: 1;
  overflow-y: auto;
  padding: 10px 8px;
}

.menu-group-label {
  font-size: 11px;
  font-weight: 600;
  letter-spacing: 0.06em;
  color: #475569;
  padding: 12px 12px 6px;
  text-transform: uppercase;
}

.sidebar-menu {
  border-right: none;
}

.sidebar-menu :deep(.el-menu-item) {
  height: 40px;
  line-height: 40px;
  border-radius: 8px;
  margin-bottom: 3px;
  font-size: 13.5px;
  transition: background-color 0.16s ease, color 0.16s ease;
}

.sidebar-menu :deep(.el-menu-item:hover) {
  background-color: rgba(148, 163, 184, 0.1) !important;
  color: #f8fafc !important;
}

.sidebar-menu :deep(.el-menu-item.is-active) {
  background: linear-gradient(90deg, rgba(79, 70, 229, 0.92), rgba(99, 102, 241, 0.72)) !important;
  color: #ffffff !important;
  font-weight: 600;
  box-shadow: 0 4px 12px rgba(79, 70, 229, 0.35);
}

.sidebar-footer {
  padding: 12px 16px;
  border-top: 1px solid var(--qa-sidebar-border);
}

.ver-pill {
  display: inline-block;
  font-size: 11px;
  color: #94a3b8;
  background: rgba(30, 41, 59, 0.8);
  padding: 3px 9px;
  border-radius: 999px;
}

.nav-badge {
  margin-left: 8px;
  padding: 1px 6px;
  border-radius: 999px;
  font-size: 11px;
  font-weight: 700;
  line-height: 1.3;
  color: #fff;
}
.nav-badge.warn {
  background: #f59e0b;
}
.nav-badge.danger {
  background: #ef4444;
}

.right-pane {
  min-width: 0;
}

.topbar {
  height: 62px;
  background: var(--qa-surface);
  border-bottom: 1px solid var(--qa-border);
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 0 22px;
}

.topbar-left,
.topbar-right {
  display: flex;
  align-items: center;
  gap: 12px;
}

.icon-btn {
  padding: 6px;
  color: var(--qa-muted);
}

.crumb-title {
  font-size: 15px;
  font-weight: 600;
  color: var(--qa-text);
  white-space: nowrap;
}

.project-picker {
  display: flex;
  align-items: center;
  gap: 8px;
  flex-shrink: 0;
}

.ctx-label {
  font-size: 12.5px;
  color: var(--qa-muted);
  white-space: nowrap;
}

.catalog-trigger {
  display: inline-flex;
  align-items: center;
  gap: 8px;
  height: 34px;
  padding: 0 12px;
  border-radius: 999px;
  border: 1px solid var(--qa-border);
  background: var(--qa-surface-subtle);
  color: var(--qa-muted);
  font-size: 12.5px;
  cursor: pointer;
  transition: all 0.16s;
  white-space: nowrap;
}
.catalog-trigger:hover {
  border-color: #4f46e5;
  color: var(--qa-text);
}
.catalog-trigger-text {
  max-width: 215px;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}
.catalog-kbd {
  font-family: Consolas, monospace;
  font-size: 11px;
  padding: 1px 6px;
  border-radius: 5px;
  border: 1px solid var(--qa-border);
  background: var(--qa-surface);
  color: var(--qa-text);
  white-space: nowrap;
}

.theme-btn {
  border-color: var(--qa-border);
  background: var(--qa-surface-subtle);
  color: var(--qa-text);
}

.user-pill {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 4px 10px 4px 4px;
  border-radius: 999px;
  background: var(--qa-surface-subtle);
  border: 1px solid var(--qa-border);
}

.user-avatar {
  width: 24px;
  height: 24px;
  border-radius: 50%;
  background: linear-gradient(135deg, #4f46e5, #06b6d4);
  color: #fff;
  font-size: 12px;
  font-weight: 700;
  display: flex;
  align-items: center;
  justify-content: center;
}

.user-name {
  font-size: 13px;
  font-weight: 500;
  color: var(--qa-text);
}

.main-content {
  padding: 22px 26px;
  overflow-y: auto;
  background: var(--qa-bg);
}
</style>
