import axios from 'axios'
import { ElMessage } from 'element-plus'

export interface ApiResponse<T = any> {
  code: number
  message: string
  data: T
}

export const http = axios.create({
  baseURL: '/api/v1',
  timeout: 150000,
})

http.interceptors.request.use((config) => {
  const token = localStorage.getItem('qa_token')
  if (token) {
    config.headers.Authorization = `Bearer ${token}`
  }
  return config
})

http.interceptors.response.use(
  (resp) => resp.data,
  (error) => {
    const status = error.response?.status
    const rawDetail = error.response?.data?.detail
    let detail = error.message || '请求失败'
    if (typeof rawDetail === 'string') {
      detail = rawDetail
    } else if (Array.isArray(rawDetail)) {
      detail = rawDetail.map((e: any) => `${(e.loc || []).slice(-1)[0] || '参数'}: ${e.msg}`).join('；')
    } else if (rawDetail && typeof rawDetail === 'object' && rawDetail.message) {
      detail = rawDetail.message
    }
    if (status === 401 && !window.location.pathname.includes('/login')) {
      localStorage.removeItem('qa_token')
      localStorage.removeItem('qa_user')
      window.location.href = '/login'
    } else {
      ElMessage.error(detail)
    }
    return Promise.reject(error)
  },
)

export const api = {
  // Auth
  register: (payload: { username: string; password: string; role?: string }) =>
    http.post<any, ApiResponse>('/auth/register', payload),
  login: (payload: { username: string; password: string }) =>
    http.post<any, ApiResponse>('/auth/login', payload),
  me: () => http.get<any, ApiResponse>('/auth/me'),
  listUsers: () => http.get<any, ApiResponse>('/auth/users'),
  updateUserRole: (userId: number, payload: { role?: string; is_active?: boolean }) =>
    http.patch<any, ApiResponse>(`/auth/users/${userId}`, payload),

  // Dashboard
  dashboardSummary: (projectId?: number | null) =>
    http.get<any, ApiResponse>('/dashboard/summary', {
      params: projectId ? { project_id: projectId } : {},
    }),
  seedDemoWorkspace: () => http.post<any, ApiResponse>('/demo/seed', {}),

  // Projects
  listProjects: () => http.get<any, ApiResponse>('/projects'),
  createProject: (payload: { name: string; description?: string }) =>
    http.post<any, ApiResponse>('/projects', payload),
  updateProject: (id: number, payload: { name?: string; description?: string }) =>
    http.put<any, ApiResponse>(`/projects/${id}`, payload),
  deleteProject: (id: number) => http.delete<any, ApiResponse>(`/projects/${id}`),

  // Environments
  listEnvironments: (projectId: number) =>
    http.get<any, ApiResponse>(`/projects/${projectId}/environments`),
  createEnvironment: (projectId: number, payload: any) =>
    http.post<any, ApiResponse>(`/projects/${projectId}/environments`, payload),
  updateEnvironment: (envId: number, payload: any) =>
    http.put<any, ApiResponse>(`/environments/${envId}`, payload),
  deleteEnvironment: (envId: number) => http.delete<any, ApiResponse>(`/environments/${envId}`),

  // API Cases
  listCases: (projectId: number, keyword?: string) =>
    http.get<any, ApiResponse>(`/projects/${projectId}/api-cases`, { params: keyword ? { keyword } : {} }),
  createCase: (projectId: number, payload: any) =>
    http.post<any, ApiResponse>(`/projects/${projectId}/api-cases`, payload),
  updateCase: (caseId: number, payload: any) => http.put<any, ApiResponse>(`/api-cases/${caseId}`, payload),
  deleteCase: (caseId: number) => http.delete<any, ApiResponse>(`/api-cases/${caseId}`),
  debugCase: (payload: any) => http.post<any, ApiResponse>('/api-cases/debug', payload),
  importOpenApi: (
    projectId: number,
    payload: { url?: string; spec?: Record<string, any>; path_prefix?: string; overwrite?: boolean },
  ) => http.post<any, ApiResponse>(`/projects/${projectId}/api-cases/import-openapi`, payload),

  // Suites
  listSuites: (projectId: number) => http.get<any, ApiResponse>(`/projects/${projectId}/suites`),
  createSuite: (projectId: number, payload: any) =>
    http.post<any, ApiResponse>(`/projects/${projectId}/suites`, payload),
  updateSuite: (suiteId: number, payload: any) => http.put<any, ApiResponse>(`/suites/${suiteId}`, payload),
  deleteSuite: (suiteId: number) => http.delete<any, ApiResponse>(`/suites/${suiteId}`),

  // Executions & Reports
  runExecution: (payload: {
    project_id: number
    env_id: number
    suite_id?: number
    case_ids?: number[]
    variables?: Record<string, any>
  }) => http.post<any, ApiResponse>('/executions/run', payload),
  listReports: (projectId: number) => http.get<any, ApiResponse>(`/projects/${projectId}/reports`),
  getReport: (reportId: number) => http.get<any, ApiResponse>(`/reports/${reportId}`),

  // Scheduled Tasks & Webhooks
  listSchedules: (projectId: number) => http.get<any, ApiResponse>(`/projects/${projectId}/schedules`),
  createSchedule: (projectId: number, payload: any) =>
    http.post<any, ApiResponse>(`/projects/${projectId}/schedules`, payload),
  updateSchedule: (taskId: number, payload: any) => http.put<any, ApiResponse>(`/schedules/${taskId}`, payload),
  toggleSchedule: (taskId: number) => http.patch<any, ApiResponse>(`/schedules/${taskId}/toggle`),
  deleteSchedule: (taskId: number) => http.delete<any, ApiResponse>(`/schedules/${taskId}`),
  triggerSchedule: (taskId: number) => http.post<any, ApiResponse>(`/schedules/${taskId}/trigger`),
  testWebhook: (payload: { webhook_type: string; webhook_url: string }) =>
    http.post<any, ApiResponse>('/schedules/test-webhook', payload),

  // UI Automation (Playwright)
  listUiCases: (projectId: number) => http.get<any, ApiResponse>(`/projects/${projectId}/ui-cases`),
  createUiCase: (projectId: number, payload: any) =>
    http.post<any, ApiResponse>(`/projects/${projectId}/ui-cases`, payload),
  updateUiCase: (caseId: number, payload: any) => http.put<any, ApiResponse>(`/ui-cases/${caseId}`, payload),
  deleteUiCase: (caseId: number) => http.delete<any, ApiResponse>(`/ui-cases/${caseId}`),
  runUiCase: (caseId: number, payload?: { headless?: boolean; base_url?: string }) =>
    http.post<any, ApiResponse>(`/ui-cases/${caseId}/run`, payload || {}),
  listUiReports: (projectId: number) => http.get<any, ApiResponse>(`/projects/${projectId}/ui-reports`),

  // Performance Testing
  listPerfTasks: (projectId: number) => http.get<any, ApiResponse>(`/projects/${projectId}/perf-tasks`),
  createPerfTask: (projectId: number, payload: any) =>
    http.post<any, ApiResponse>(`/projects/${projectId}/perf-tasks`, payload),
  deletePerfTask: (taskId: number) => http.delete<any, ApiResponse>(`/perf-tasks/${taskId}`),
  runPerfTask: (taskId: number) => http.post<any, ApiResponse>(`/perf-tasks/${taskId}/run`),
  exportLocustfile: (taskId: number) => http.get<any, ApiResponse>(`/perf-tasks/${taskId}/locustfile`),
  listPerfReports: (projectId: number) => http.get<any, ApiResponse>(`/projects/${projectId}/perf-reports`),

  // Workspace v2.0 (Persisted Catalog, Real SQL Probe & Strict Case Import)
  getV2Workspace: (projectId: number) => http.get<any, ApiResponse>(`/projects/${projectId}/v2-workspace`),
  saveV2Workspace: (projectId: number, payload: any) =>
    http.put<any, ApiResponse>(`/projects/${projectId}/v2-workspace`, { payload }),
  sqlProbe: (payload: { sql: string; variables?: Record<string, any>; read_only_guard?: boolean }) =>
    http.post<any, ApiResponse>('/v2/sql-probe', payload),
  validateImportText: (payload: { filename: string; content: string }) =>
    http.post<any, ApiResponse>('/v2/import-text', payload),
  validateImportFile: (file: File) => {
    const fd = new FormData()
    fd.append('file', file)
    return http.post<any, ApiResponse>('/v2/import-file', fd, {
      headers: { 'Content-Type': 'multipart/form-data' },
    })
  },

  // V3.0 Automation Workbench (interfaces, orchestration, data-driven, report)
  getV3Workspace: (projectId: number) =>
    http.get<any, ApiResponse>(`/projects/${projectId}/v3-workspace`),
  saveV3Workspace: (projectId: number, payload: any) =>
    http.put<any, ApiResponse>(`/projects/${projectId}/v3-workspace`, { payload }),
  resetV3Demo: (projectId: number) =>
    http.post<any, ApiResponse>(`/projects/${projectId}/v3-workspace/reset-demo`, {}),
  debugV3Interface: (projectId: number, interfaceId: string, payload: any) =>
    http.post<any, ApiResponse>(`/projects/${projectId}/v3/interfaces/${interfaceId}/debug`, payload),
  runV3Case: (projectId: number, caseId: string, payload: any) =>
    http.post<any, ApiResponse>(`/projects/${projectId}/v3/cases/${caseId}/run`, payload),
  markV3Case: (projectId: number, caseId: string, payload: { mark: string; note?: string }) =>
    http.post<any, ApiResponse>(`/projects/${projectId}/v3/cases/${caseId}/mark`, payload),
  listV3CaseRuns: (projectId: number, caseId: string, limit = 10) =>
    http.get<any, ApiResponse>(`/projects/${projectId}/v3/cases/${caseId}/runs`, { params: { limit } }),
  getV3Run: (projectId: number, runId: number) =>
    http.get<any, ApiResponse>(`/projects/${projectId}/v3/runs/${runId}`),
  exportV3Run: (projectId: number, runId: number, format: 'json' | 'junit' = 'json') =>
    http.get<any, Blob>(`/projects/${projectId}/v3/runs/${runId}/export`, {
      params: { format },
      responseType: 'blob',
    }),
  getV3Report: (projectId: number, params?: { date?: string; module_id?: string; tester?: string }) =>
    http.get<any, ApiResponse>(`/projects/${projectId}/v3/report`, { params: params || {} }),
  previewV3Db: (projectId: number, payload: { sql: string; limit?: number }) =>
    http.post<any, ApiResponse>(`/projects/${projectId}/v3/db/preview`, payload),
  // V3.1 public components / adapters (JMeter, scheduler, webhook, screenshot reserved entries)
  getV3Adapters: (projectId: number) =>
    http.get<any, ApiResponse>(`/projects/${projectId}/v3/adapters`),
  // V3.1 AI-MCP safe collaboration: manifest, proposal inbox, approval (admin/owner only)
  getV3AiManifest: (projectId: number) =>
    http.get<any, ApiResponse>(`/projects/${projectId}/v3/ai-mcp/manifest`),
  listV3AiProposals: (projectId: number, params?: { status?: string }) =>
    http.get<any, ApiResponse>(`/projects/${projectId}/v3/ai-mcp/proposals`, { params: params || {} }),
  getV3AiProposal: (projectId: number, proposalId: number) =>
    http.get<any, ApiResponse>(`/projects/${projectId}/v3/ai-mcp/proposals/${proposalId}`),
  createV3AiProposal: (projectId: number, payload: any) =>
    http.post<any, ApiResponse>(`/projects/${projectId}/v3/ai-mcp/proposals`, payload),
  approveV3AiProposal: (projectId: number, proposalId: number, payload?: { note?: string }) =>
    http.post<any, ApiResponse>(`/projects/${projectId}/v3/ai-mcp/proposals/${proposalId}/approve`, payload || {}),
  rejectV3AiProposal: (projectId: number, proposalId: number, payload?: { reason?: string }) =>
    http.post<any, ApiResponse>(`/projects/${projectId}/v3/ai-mcp/proposals/${proposalId}/reject`, payload || {}),
  createV3AiDemoProposal: (projectId: number, payload: { requirement: string; base_case_id?: string; title?: string }) =>
    http.post<any, ApiResponse>(`/projects/${projectId}/v3/ai-mcp/demo-proposal`, payload),
}
