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
  }),
  getters: {
    isLoggedIn: (state) => Boolean(state.token),
  },
  actions: {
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
