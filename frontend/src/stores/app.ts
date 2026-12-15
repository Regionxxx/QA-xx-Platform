import { defineStore } from 'pinia'
import { api } from '@/api/client'

export interface UserInfo {
  id: number
  username: string
  role: string
}

export interface ProjectItem {
  id: number
  name: string
  description: string
  created_at: string
}

export const useAppStore = defineStore('app', {
  state: () => ({
    token: localStorage.getItem('qa_token') || '',
    user: (JSON.parse(localStorage.getItem('qa_user') || 'null') as UserInfo | null),
    projects: [] as ProjectItem[],
    currentProjectId: Number(localStorage.getItem('qa_current_project_id') || 0) || null as number | null,
    theme: (localStorage.getItem('qa_theme') || 'light') as 'light' | 'dark',
    sidebarCollapsed: localStorage.getItem('qa_sidebar_collapsed') === 'true',
  }),
  getters: {
    isLoggedIn: (state) => Boolean(state.token),
    isDark: (state) => state.theme === 'dark',
    isAdmin: (state) => state.user?.role === 'admin',
    canManageOps: (state) => ['admin', 'sdet'].includes(state.user?.role || ''),
    canWriteAsset: (state) => ['admin', 'sdet', 'tester'].includes(state.user?.role || ''),
    isViewer: (state) => state.user?.role === 'viewer',
    roleLabel: (state) => {
      const map: Record<string, string> = {
        admin: '测试经理',
        sdet: '测试开发',
        tester: '测试工程师',
        viewer: '研发/产品(只读)',
      }
      return map[state.user?.role || 'tester'] || state.user?.role || '测试工程师'
    },
  },
  actions: {
    async refreshMe() {
      if (!this.token) return
      try {
        const res = await api.me()
        this.user = { id: res.data.id, username: res.data.username, role: res.data.role }
        localStorage.setItem('qa_user', JSON.stringify(this.user))
      } catch {
        // handled by axios interceptor
      }
    },
    applyTheme() {
      document.documentElement.classList.toggle('dark', this.theme === 'dark')
    },
    toggleTheme() {
      this.theme = this.theme === 'dark' ? 'light' : 'dark'
      localStorage.setItem('qa_theme', this.theme)
      this.applyTheme()
    },
    toggleSidebar() {
      this.sidebarCollapsed = !this.sidebarCollapsed
      localStorage.setItem('qa_sidebar_collapsed', String(this.sidebarCollapsed))
    },
    setAuth(token: string, user: UserInfo) {
      this.token = token
      this.user = user
      localStorage.setItem('qa_token', token)
      localStorage.setItem('qa_user', JSON.stringify(user))
    },
    logout() {
      this.token = ''
      this.user = null
      this.projects = []
      this.currentProjectId = null
      localStorage.removeItem('qa_token')
      localStorage.removeItem('qa_user')
      localStorage.removeItem('qa_current_project_id')
    },
    setCurrentProject(id: number | null) {
      this.currentProjectId = id
      if (id) {
        localStorage.setItem('qa_current_project_id', String(id))
      } else {
        localStorage.removeItem('qa_current_project_id')
      }
    },
    async fetchProjects() {
      const res = await api.listProjects()
      this.projects = res.data || []
      if (this.projects.length > 0) {
        const exists = this.projects.some((p) => p.id === this.currentProjectId)
        if (!exists) {
          this.setCurrentProject(this.projects[0].id)
        }
      } else {
        this.setCurrentProject(null)
      }
    },
  },
})
