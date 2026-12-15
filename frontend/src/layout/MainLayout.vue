<template>
  <el-container class="layout-root">
    <el-aside width="224px" class="sidebar">
      <div class="brand">
        <div class="brand-dot" />
        <div>
          <div class="brand-title">QA-xx-Platform</div>
          <div class="brand-sub">全链路质量效能平台</div>
        </div>
      </div>

      <el-menu
        :default-active="route.path"
        router
        background-color="#0f172a"
        text-color="#cbd5e1"
        active-text-color="#ffffff"
        class="sidebar-menu"
      >
        <el-menu-item index="/dashboard">
          <el-icon><DataBoard /></el-icon>
          <span>工作台概览</span>
        </el-menu-item>
        <el-menu-item index="/projects">
          <el-icon><FolderOpened /></el-icon>
          <span>项目管理</span>
        </el-menu-item>
        <el-menu-item index="/environments">
          <el-icon><Setting /></el-icon>
          <span>环境配置</span>
        </el-menu-item>
        <el-menu-item index="/api-cases">
          <el-icon><Connection /></el-icon>
          <span>接口自动化</span>
        </el-menu-item>
        <el-menu-item index="/ui-cases">
          <el-icon><Monitor /></el-icon>
          <span>UI 自动化</span>
        </el-menu-item>
        <el-menu-item index="/perf">
          <el-icon><Odometer /></el-icon>
          <span>性能压测</span>
        </el-menu-item>
        <el-menu-item index="/suites">
          <el-icon><Collection /></el-icon>
          <span>测试套件</span>
        </el-menu-item>
        <el-menu-item index="/schedules">
          <el-icon><Timer /></el-icon>
          <span>定时巡检</span>
        </el-menu-item>
        <el-menu-item index="/reports">
          <el-icon><DocumentChecked /></el-icon>
          <span>测试报告</span>
        </el-menu-item>
      </el-menu>
    </el-aside>

    <el-container>
      <el-header class="topbar">
        <div class="topbar-left">
          <span class="ctx-label">当前项目：</span>
          <el-select
            :model-value="store.currentProjectId"
            placeholder="请先创建项目"
            style="width: 240px"
            @change="(val: number) => store.setCurrentProject(val)"
          >
            <el-option v-for="p in store.projects" :key="p.id" :label="p.name" :value="p.id" />
          </el-select>
        </div>

        <div class="topbar-right">
          <el-tag type="info" effect="plain">{{ store.user?.username || 'tester' }}</el-tag>
          <el-button link type="danger" @click="handleLogout">退出登录</el-button>
        </div>
      </el-header>

      <el-main class="main-content">
        <router-view />
      </el-main>
    </el-container>
  </el-container>
</template>

<script setup lang="ts">
import { onMounted } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import {
  Collection,
  Connection,
  DataBoard,
  DocumentChecked,
  FolderOpened,
  Monitor,
  Odometer,
  Setting,
  Timer,
} from '@element-plus/icons-vue'
import { useAppStore } from '@/stores/app'

const route = useRoute()
const router = useRouter()
const store = useAppStore()

onMounted(() => {
  store.fetchProjects()
})

function handleLogout() {
  store.logout()
  router.push('/login')
}
</script>

<style scoped>
.layout-root {
  height: 100vh;
}
.sidebar {
  background: #0f172a;
  color: #fff;
  display: flex;
  flex-direction: column;
}
.brand {
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 18px 16px;
  border-bottom: 1px solid #1e293b;
}
.brand-dot {
  width: 12px;
  height: 12px;
  border-radius: 50%;
  background: linear-gradient(135deg, #6366f1, #22d3ee);
}
.brand-title {
  font-size: 15px;
  font-weight: 700;
  letter-spacing: 0.3px;
}
.brand-sub {
  font-size: 11px;
  color: #94a3b8;
}
.sidebar-menu {
  border-right: none;
  flex: 1;
}
.topbar {
  background: #ffffff;
  border-bottom: 1px solid #e2e8f0;
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 0 24px;
}
.topbar-left,
.topbar-right {
  display: flex;
  align-items: center;
  gap: 12px;
}
.ctx-label {
  font-size: 13px;
  color: #64748b;
}
.main-content {
  padding: 20px 24px;
  overflow-y: auto;
}
</style>
