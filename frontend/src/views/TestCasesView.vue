<template>
  <div>
    <div class="page-header">
      <div>
        <h2 class="page-title">测试用例库与 AI 辅助设计</h2>
        <p class="page-subtitle">
          按业务模块树沉淀功能/接口用例，支持需求文档 AI 生成草稿审批、批量导入自动编排与一键跳转自动化执行
        </p>
      </div>
      <div v-if="appStore.canWriteAsset" style="display: flex; gap: 8px; flex-wrap: wrap">
        <el-button type="warning" plain @click="aiDialogVisible = true">✨ AI 需求生成草稿</el-button>
        <el-button plain @click="openImportDialog">📥 导入并自动编排</el-button>
        <el-button
          type="success"
          plain
          :disabled="selectedRows.length === 0"
          :loading="batchRunning"
          @click="handleBatchExecute"
        >
          ⚡ 批量自动化执行 ({{ selectedRows.length }})
        </el-button>
        <el-button type="primary" @click="openCreateDialog()">+ 新建用例</el-button>
      </div>
    </div>

    <el-row :gutter="16" class="module-split-row">
      <!-- Left Shared Module Tree -->
      <el-col :xs="24" :lg="6" class="module-split-tree">
        <ModuleTreePanel mode="cases" />
      </el-col>

      <!-- Right Case Hub -->
      <el-col :xs="24" :lg="18">
        <el-card shadow="never" class="module-split-card">
          <el-tabs v-model="activeTab">
            <el-tab-pane :label="`正式用例库 (${filteredApprovedCases.length})`" name="approved">
              <div class="filter-bar">
                <el-input
                  v-model="searchKw"
                  placeholder="搜索索书编号 / 标题 / 需求号 / SQL..."
                  clearable
                  style="width: 230px"
                />
                <el-select v-model="sortBy" style="width: 175px">
                  <el-option label="按模块编号 A→Z 排序" value="code_asc" />
                  <el-option label="🔥 按优先级 P0→P3" value="priority_asc" />
                  <el-option label="🚨 自动化失败优先" value="failed_first" />
                  <el-option label="🕒 按最近更新排序" value="updated_desc" />
                </el-select>
                <el-select v-model="filterPriority" clearable placeholder="优先级" style="width: 100px">
                  <el-option v-for="p in ['P0', 'P1', 'P2', 'P3']" :key="p" :label="p" :value="p" />
                </el-select>
                <el-select v-model="filterAuto" clearable placeholder="自动化状态" style="width: 135px">
                  <el-option label="自动化通过" value="passed" />
                  <el-option label="自动化失败" value="failed" />
                  <el-option label="未关联自动化" value="unlinked" />
                </el-select>
                <el-button v-if="appStore.canWriteAsset" plain @click="handleNormalizeCodes">
                  🔢 一键统一规范编号
                </el-button>
              </div>

              <el-table
                :data="filteredApprovedCases"
                stripe
                row-key="id"
                @selection-change="(rows: FunctionalCase[]) => (selectedRows = rows)"
                @row-click="openDetailDrawer"
                style="cursor: pointer"
              >
                <el-table-column type="selection" width="44" @click.stop />
                <el-table-column prop="caseCode" label="用例索书编号" width="148" sortable>
                  <template #default="{ row }">
                    <code style="white-space: nowrap; font-weight: 600">{{ row.caseCode }}</code>
                  </template>
                </el-table-column>
                <el-table-column label="等级" width="72">
                  <template #default="{ row }">
                    <el-tag size="small" :type="priorityTag(row.priority)" effect="dark">{{ row.priority }}</el-tag>
                  </template>
                </el-table-column>
                <el-table-column prop="title" label="用例标题（点击查看完整详情）" min-width="230" />
                <el-table-column label="所属模块" min-width="150">
                  <template #default="{ row }">
                    <span style="font-size: 12px; color: var(--qa-muted)">{{ v2.getModulePath(row.moduleId) }}</span>
                  </template>
                </el-table-column>
                <el-table-column label="自动化联动状态" width="150">
                  <template #default="{ row }">
                    <el-tag v-if="row.autoStatus === 'passed'" size="small" type="success">已关联 · 通过</el-tag>
                    <el-tag v-else-if="row.autoStatus === 'failed'" size="small" type="danger">已关联 · 失败</el-tag>
                    <el-tag v-else size="small" type="info" effect="plain">未关联脚本</el-tag>
                  </template>
                </el-table-column>
                <el-table-column label="快捷操作" width="220">
                  <template #default="{ row }">
                    <el-button link type="primary" @click.stop="openDetailDrawer(row)">详情</el-button>
                    <el-button
                      v-if="appStore.canWriteAsset"
                      link
                      type="success"
                      :loading="runningCaseId === row.id"
                      @click.stop="handleSingleRun(row)"
                    >
                      执行
                    </el-button>
                    <el-button link type="warning" @click.stop="jumpToApiOrchestration(row)">
                      {{ row.linkedApiId ? '跳接口编排' : '生成自动化' }}
                    </el-button>
                  </template>
                </el-table-column>
              </el-table>
            </el-tab-pane>

            <!-- AI Draft Approval Inbox -->
            <el-tab-pane name="drafts">
              <template #label>
                <span>AI 草稿待审批箱</span>
                <el-badge
                  v-if="draftCases.length > 0"
                  :value="draftCases.length"
                  type="warning"
                  style="margin-left: 6px"
                />
              </template>

              <el-alert
                title="质量把关机制：AI 根据需求文档生成的用例草稿必须经过测试工程师或测试经理人工核对前置条件与预期断言，审批通过后才写入正式库并自动生成自动化编排。"
                type="warning"
                show-icon
                :closable="false"
                style="margin-bottom: 12px"
              />

              <div v-if="draftCases.length > 0 && appStore.canWriteAsset" style="margin-bottom: 10px; text-align: right">
                <el-button type="primary" size="small" @click="approveAllDrafts">
                  ✅ 全部审批入库并自动生成接口编排
                </el-button>
              </div>

              <el-table :data="draftCases" stripe @row-click="openDetailDrawer" style="cursor: pointer">
                <el-table-column label="草稿编号 (审批后自动转正式号)" width="190">
                  <template #default="{ row }">
                    <code style="white-space: nowrap; color: #d97706; font-weight: 600">{{ row.caseCode }}</code>
                  </template>
                </el-table-column>
                <el-table-column prop="priority" label="等级" width="70" />
                <el-table-column prop="caseType" label="类型" width="95" />
                <el-table-column prop="title" label="AI 拟定用例标题" min-width="230" />
                <el-table-column label="目标模块" min-width="150">
                  <template #default="{ row }">{{ v2.getModulePath(row.moduleId) }}</template>
                </el-table-column>
                <el-table-column v-if="appStore.canWriteAsset" label="审批操作" width="250">
                  <template #default="{ row }">
                    <el-button link type="primary" @click.stop="openDetailDrawer(row)">审阅微调</el-button>
                    <el-button link type="success" @click.stop="handleApproveSingle(row, true)">
                      审批+转自动化
                    </el-button>
                    <el-button link type="danger" @click.stop="rejectDraft(row.id)">剔除</el-button>
                  </template>
                </el-table-column>
              </el-table>
            </el-tab-pane>
          </el-tabs>
        </el-card>
      </el-col>
    </el-row>

    <!-- Full Single-Case Detail Drawer -->
    <el-drawer v-model="drawerVisible" :title="detailCase ? `${detailCase.caseCode} · 用例完整档案` : '用例详情'" size="58%">
      <div v-if="detailCase" style="display: flex; flex-direction: column; gap: 14px">
        <!-- Linkage Action Bar -->
        <div class="detail-action-bar">
          <div style="display: flex; gap: 8px; align-items: center; flex-wrap: wrap">
            <el-tag :type="priorityTag(detailCase.priority)" effect="dark">{{ detailCase.priority }}</el-tag>
            <el-tag type="info">{{ detailCase.caseType }}</el-tag>
            <el-tag :type="detailCase.reviewStatus === 'ai_draft' ? 'warning' : 'success'">
              {{ detailCase.reviewStatus === 'ai_draft' ? 'AI 草稿待审批' : '已评审生效' }}
            </el-tag>
          </div>
          <div style="display: flex; gap: 8px; flex-wrap: wrap">
            <el-button
              v-if="detailCase.reviewStatus === 'ai_draft' && appStore.canWriteAsset"
              size="small"
              type="success"
              @click="handleApproveSingle(detailCase, true)"
            >
              ✅ 审批入库并生成自动化
            </el-button>
            <el-button
              v-if="appStore.canWriteAsset"
              size="small"
              type="primary"
              :loading="runningCaseId === detailCase.id"
              @click="handleSingleRun(detailCase)"
            >
              ⚡ 单条自动化执行
            </el-button>
            <el-button size="small" type="warning" plain @click="jumpToApiOrchestration(detailCase)">
              🔗 跳转接口自动化编排
            </el-button>
            <el-button size="small" plain @click="router.push('/suites')">📦 跳转测试套件</el-button>
            <el-button
              v-if="detailCase.autoStatus === 'failed'"
              size="small"
              type="danger"
              plain
              @click="router.push('/defects')"
            >
              🐞 前往失败研判/提Bug
            </el-button>
          </div>
        </div>

        <el-descriptions :column="2" border size="small">
          <el-descriptions-item label="用例标题" :span="2">
            <strong>{{ detailCase.title }}</strong>
          </el-descriptions-item>
          <el-descriptions-item label="所属业务模块">
            {{ v2.getModulePath(detailCase.moduleId) }}
          </el-descriptions-item>
          <el-descriptions-item label="模块对应开发">
            <el-tag size="small" type="warning" effect="plain">
              {{ v2.getModuleById(detailCase.moduleId)?.devOwner || '未绑定' }}
            </el-tag>
          </el-descriptions-item>
          <el-descriptions-item label="关联需求文档">
            {{ detailCase.requirementRef || '未关联需求编号' }}
          </el-descriptions-item>
          <el-descriptions-item label="维护人 / 更新时间">
            {{ detailCase.maintainer }} · {{ detailCase.updatedAt }}
          </el-descriptions-item>
        </el-descriptions>

        <el-row :gutter="12">
          <el-col :span="12">
            <div class="sec-box">
              <div class="sec-label">1. 前置条件 (Precondition)</div>
              <el-input v-model="detailCase.precondition" type="textarea" :rows="3" @change="v2.persist()" />
            </div>
          </el-col>
          <el-col :span="12">
            <div class="sec-box">
              <div class="sec-label">2. 预置条件与测试数据 (Setup &amp; Test Data)</div>
              <el-input v-model="detailCase.setupData" type="textarea" :rows="3" @change="v2.persist()" />
            </div>
          </el-col>
        </el-row>

        <div class="sec-box">
          <div style="display: flex; justify-content: space-between; align-items: center; margin-bottom: 8px">
            <span class="sec-label" style="margin-bottom: 0">3. 分步操作与预期结果 (Test Steps)</span>
            <el-button
              v-if="appStore.canWriteAsset"
              link
              type="primary"
              size="small"
              @click="detailCase.steps.push({ stepNo: detailCase.steps.length + 1, action: '', testData: '', expected: '' })"
            >
              + 新增步骤
            </el-button>
          </div>
          <el-table :data="detailCase.steps" size="small" border>
            <el-table-column prop="stepNo" label="步序" width="55" />
            <el-table-column label="操作动作" min-width="170">
              <template #default="{ row }">
                <el-input v-model="row.action" size="small" @change="v2.persist()" />
              </template>
            </el-table-column>
            <el-table-column label="输入数据" min-width="130">
              <template #default="{ row }">
                <el-input v-model="row.testData" size="small" @change="v2.persist()" />
              </template>
            </el-table-column>
            <el-table-column label="预期结果" min-width="160">
              <template #default="{ row }">
                <el-input v-model="row.expected" size="small" @change="v2.persist()" />
              </template>
            </el-table-column>
          </el-table>
        </div>

        <el-row :gutter="12">
          <el-col :span="12">
            <div class="sec-box">
              <div class="sec-label">4. 总体预期结果 (Expected Summary)</div>
              <el-input v-model="detailCase.expectedSummary" type="textarea" :rows="3" @change="v2.persist()" />
            </div>
          </el-col>
          <el-col :span="12">
            <div class="sec-box" :class="{ 'fail-box': detailCase.autoStatus === 'failed' }">
              <div class="sec-label">5. 最近实际结果 (Actual Result · 接口+SQL落库自动回填)</div>
              <el-input v-model="detailCase.actualResult" type="textarea" :rows="3" @change="v2.persist()" />
            </div>
          </el-col>
        </el-row>

        <div class="sec-box">
          <div style="display: flex; justify-content: space-between; align-items: center; margin-bottom: 6px">
            <span class="sec-label" style="margin-bottom: 0">
              6. 数据库落库与数据变化校验 SQL（可带入关联接口自动核查底层表数据）
            </span>
            <el-button size="small" link type="primary" @click="jumpToApiOrchestration(detailCase)">
              在接口编排中配置 SQL 断言 →
            </el-button>
          </div>
          <el-input
            v-model="detailCase.sqlCheckNote"
            type="textarea"
            :rows="2"
            placeholder="例如：SELECT status, quantity FROM t_cloud_orders WHERE order_id = '{{order_id}}';"
            style="font-family: Consolas, monospace"
            @change="v2.persist()"
          />
        </div>
      </div>
    </el-drawer>

    <!-- AI Requirement-to-Cases Generator Dialog -->
    <el-dialog v-model="aiDialogVisible" title="✨ AI 需求文档智能拆解用例草稿" width="680px">
      <el-form label-position="top">
        <el-row :gutter="12">
          <el-col :span="12">
            <el-form-item label="归属业务模块文件夹">
              <el-select v-model="aiForm.moduleId" style="width: 100%">
                <el-option v-for="m in v2.modules" :key="m.id" :label="v2.getModulePath(m.id)" :value="m.id" />
              </el-select>
            </el-form-item>
          </el-col>
          <el-col :span="12">
            <el-form-item label="AI 引擎模式">
              <el-select v-model="v2.aiConfig.provider" style="width: 100%">
                <el-option label="内置离线智能拆解引擎（免 Key 即刻体验）" value="offline_smart" />
                <el-option label="真实大模型 API (DeepSeek / OpenAI 兼容)" value="openai_compatible" />
              </el-select>
            </el-form-item>
          </el-col>
        </el-row>

        <el-row v-if="v2.aiConfig.provider === 'openai_compatible'" :gutter="10">
          <el-col :span="9">
            <el-form-item label="API Base URL">
              <el-input v-model="v2.aiConfig.baseUrl" placeholder="https://api.deepseek.com/v1" />
            </el-form-item>
          </el-col>
          <el-col :span="7">
            <el-form-item label="模型名称">
              <el-input v-model="v2.aiConfig.model" placeholder="deepseek-chat" />
            </el-form-item>
          </el-col>
          <el-col :span="8">
            <el-form-item label="API Key">
              <el-input v-model="v2.aiConfig.apiKey" type="password" show-password placeholder="sk-..." />
            </el-form-item>
          </el-col>
        </el-row>

        <el-form-item label="粘贴需求文档 / 接口说明（AI 将自动拆解正向流、边界值、异常幂等与越权场景）">
          <el-input v-model="aiForm.reqDoc" type="textarea" :rows="6" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="aiDialogVisible = false">取消</el-button>
        <el-button type="primary" :loading="aiGenerating" @click="handleAiGenerate">
          生成草稿并送入待审批箱
        </el-button>
      </template>
    </el-dialog>

    <!-- Strict Case File Import Adapter & Auto-Orchestration Dialog -->
    <el-dialog v-model="importDialogVisible" title="📥 用例文件严格格式适配与自动识别编排" width="800px">
      <el-alert
        title="严格格式准入规范：仅接受标准 .csv（支持 UTF-8 / Excel UTF-8-BOM / GBK 编码）、.json（对象数组）、.md（Markdown 表格），单文件上限 ≤ 2MB。对于 .xlsx / .docx / .pdf / .xmind 等非结构化二进制文件将自动拦截（Excel 请另存为 CSV UTF-8 后上传）。"
        type="warning"
        show-icon
        :closable="false"
        style="margin-bottom: 12px"
      />

      <!-- Template Download Bar -->
      <div class="import-tpl-bar">
        <div style="display: flex; gap: 6px; align-items: center; flex-wrap: wrap">
          <span style="font-size: 12.5px; font-weight: 600">📄 下载官方标准模板：</span>
          <el-button size="small" plain @click="downloadStandardTemplate('csv')">⬇ Excel 兼容模板 (.csv)</el-button>
          <el-button size="small" plain @click="downloadStandardTemplate('json')">⬇ 结构化数组模板 (.json)</el-button>
          <el-button size="small" plain @click="downloadStandardTemplate('md')">⬇ 文档表格模板 (.md)</el-button>
        </div>
        <div style="display: flex; gap: 8px; align-items: center">
          <el-button size="small" type="primary" link @click="fillImportTemplate('clean')">填入合规示例</el-button>
          <el-button size="small" type="warning" link @click="fillImportTemplate('with_error')">
            填入含异常行示例(测试逐行校验)
          </el-button>
        </div>
      </div>

      <div style="display: flex; justify-content: space-between; align-items: center; margin: 10px 0 8px; flex-wrap: wrap; gap: 8px">
        <div style="display: flex; gap: 8px; align-items: center">
          <el-upload :auto-upload="false" :show-file-list="false" accept=".csv,.json,.md" :on-change="handleFileRead">
            <el-button size="small" type="primary" plain>📂 选择本地 .csv / .json / .md 文件校验</el-button>
          </el-upload>
          <el-select v-model="importFormat" size="small" style="width: 145px" @change="resetImportPreview">
            <el-option label="解析格式：CSV" value=".csv" />
            <el-option label="解析格式：JSON" value=".json" />
            <el-option label="解析格式：Markdown" value=".md" />
          </el-select>
          <span v-if="importFileName" style="font-size: 12px; color: var(--qa-muted)">已选：{{ importFileName }}</span>
        </div>
        <el-button size="small" type="success" plain :loading="importValidating" @click="handleValidateText">
          🔍 预校验格式与字段规范
        </el-button>
      </div>

      <el-input
        v-model="importRawText"
        type="textarea"
        :rows="6"
        placeholder="字段顺序：模块路径, 用例标题, 优先级(P0-P3), 前置条件, 预期结果, HTTP方法(选填), 接口路径(选填), 落库校验SQL(选填)"
        style="font-family: Consolas, monospace; font-size: 12px"
        @input="resetImportPreview"
      />

      <el-alert
        v-if="importRejectMsg"
        :title="importRejectMsg"
        type="error"
        show-icon
        :closable="false"
        style="margin-top: 10px"
      />

      <!-- Validation Preview Result -->
      <div v-if="importPreview" class="import-preview-box">
        <div style="display: flex; justify-content: space-between; align-items: center; margin-bottom: 8px">
          <div style="display: flex; gap: 8px; align-items: center">
            <el-tag type="success">✅ 校验通过 {{ importPreview.valid_count }} 条</el-tag>
            <el-tag :type="importPreview.error_count > 0 ? 'danger' : 'info'">
              ❌ 格式异常拦截 {{ importPreview.error_count }} 条
            </el-tag>
          </div>
          <span style="font-size: 12px; color: var(--qa-muted)">仅合规行可导入入库，异常行已精确标出原因</span>
        </div>

        <div v-if="importPreview.errors.length > 0" class="import-err-list">
          <div v-for="(err, idx) in importPreview.errors" :key="idx" class="import-err-item">
            ❌ 第 <strong>{{ err.line }}</strong> 行拦截：{{ err.reason }}
          </div>
        </div>

        <el-table v-if="importPreview.valid_rows.length > 0" :data="importPreview.valid_rows" size="small" border max-height="170">
          <el-table-column prop="line" label="行号" width="55" />
          <el-table-column prop="module_path" label="自动归档模块" min-width="140" />
          <el-table-column prop="title" label="用例标题" min-width="180" />
          <el-table-column prop="priority" label="等级" width="62" />
          <el-table-column label="自动编排接口" min-width="155">
            <template #default="{ row }">
              <code v-if="row.api_path">{{ row.method || 'POST' }} {{ row.api_path }}</code>
              <span v-else style="color: var(--qa-muted); font-size: 12px">纯功能用例</span>
            </template>
          </el-table-column>
        </el-table>
      </div>

      <el-checkbox v-model="importAutoCreateApi" style="margin-top: 10px">
        识别到合法 HTTP 方法与接口路径时，同步在对应模块下生成接口自动化编排（含继承落库 SQL）并双向绑定
      </el-checkbox>

      <template #footer>
        <el-button @click="importDialogVisible = false">取消</el-button>
        <el-button type="success" plain :loading="importValidating" @click="handleValidateText">
          1. 校验格式
        </el-button>
        <el-button
          type="primary"
          :disabled="!importPreview || importPreview.valid_count === 0"
          @click="handleCommitValidatedImport"
        >
          2. 确认导入合规用例 ({{ importPreview?.valid_count || 0 }} 条)
        </el-button>
      </template>
    </el-dialog>

    <!-- Create Manual Case Dialog -->
    <el-dialog v-model="createDialogVisible" title="新建功能/接口测试用例" width="640px">
      <el-form :model="createForm" label-position="top">
        <el-row :gutter="12">
          <el-col :span="14">
            <el-form-item label="所属业务模块">
              <el-select v-model="createForm.moduleId" style="width: 100%">
                <el-option v-for="m in v2.modules" :key="m.id" :label="v2.getModulePath(m.id)" :value="m.id" />
              </el-select>
            </el-form-item>
          </el-col>
          <el-col :span="5">
            <el-form-item label="优先级">
              <el-select v-model="createForm.priority" style="width: 100%">
                <el-option v-for="p in ['P0', 'P1', 'P2', 'P3']" :key="p" :label="p" :value="p" />
              </el-select>
            </el-form-item>
          </el-col>
          <el-col :span="5">
            <el-form-item label="类型">
              <el-select v-model="createForm.caseType" style="width: 100%">
                <el-option v-for="t in ['接口测试', '功能测试', '异常边界', '安全越权', 'UI测试']" :key="t" :label="t" :value="t" />
              </el-select>
            </el-form-item>
          </el-col>
        </el-row>
        <el-form-item label="用例标题">
          <el-input v-model="createForm.title" placeholder="例如：余额不足时提交订单应拦截并提示充值" />
        </el-form-item>
        <el-row :gutter="12">
          <el-col :span="12">
            <el-form-item label="前置条件">
              <el-input v-model="createForm.precondition" type="textarea" :rows="2" />
            </el-form-item>
          </el-col>
          <el-col :span="12">
            <el-form-item label="预置条件 / 测试数据">
              <el-input v-model="createForm.setupData" type="textarea" :rows="2" />
            </el-form-item>
          </el-col>
        </el-row>
        <el-form-item label="预期结果">
          <el-input v-model="createForm.expectedSummary" type="textarea" :rows="2" />
        </el-form-item>
        <el-form-item label="数据库落库校验 SQL（可选，生成自动化时自动继承）">
          <el-input
            v-model="createForm.sqlCheckNote"
            type="textarea"
            :rows="2"
            placeholder="SELECT status FROM t_cloud_orders WHERE order_id = '{{order_id}}';"
          />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="createDialogVisible = false">取消</el-button>
        <el-button type="primary" @click="handleCreateManual">保存入库</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
import { computed, onMounted, reactive, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import { api } from '@/api/client'
import ModuleTreePanel from '@/components/ModuleTreePanel.vue'
import { useAppStore } from '@/stores/app'
import { useV2WorkspaceStore, type FunctionalCase } from '@/stores/v2Workspace'

const route = useRoute()
const router = useRouter()
const appStore = useAppStore()
const v2 = useV2WorkspaceStore()

const activeTab = ref('approved')
const searchKw = ref('')
const sortBy = ref<'code_asc' | 'priority_asc' | 'failed_first' | 'updated_desc'>('code_asc')
const filterPriority = ref('')
const filterAuto = ref('')
const selectedRows = ref<FunctionalCase[]>([])

const drawerVisible = ref(false)
const detailCase = ref<FunctionalCase | null>(null)
const runningCaseId = ref<string | null>(null)
const batchRunning = ref(false)

const aiDialogVisible = ref(false)
const aiGenerating = ref(false)
const aiForm = reactive({
  moduleId: v2.modules[5]?.id || v2.modules[0]?.id || '',
  reqDoc:
    '【需求编号 REQ-BILL-209：云主机代金券抵扣下单接口】\n接口：POST /api/v1/demo/orders\n1. 已登录租户传入有效代金券码 coupon_code 可抵扣订单金额并创建订单（HTTP 201）；\n2. 同一张单次代金券并发或重复使用必须幂等拦截（HTTP 400）；\n3. 已过期或不属于当前租户的代金券禁止跨租户横向越权核销（HTTP 403）。',
})

const importDialogVisible = ref(false)
const importRawText = ref('')
const importFormat = ref<'.csv' | '.json' | '.md'>('.csv')
const importFileName = ref('')
const importValidating = ref(false)
const importRejectMsg = ref('')
const importPreview = ref<{
  valid_count: number
  error_count: number
  valid_rows: any[]
  errors: { line: number; reason: string }[]
} | null>(null)
const importAutoCreateApi = ref(true)

const createDialogVisible = ref(false)
const createForm = reactive({
  moduleId: v2.modules[0]?.id || '',
  priority: 'P1' as 'P0' | 'P1' | 'P2' | 'P3',
  caseType: '接口测试' as FunctionalCase['caseType'],
  title: '',
  precondition: '服务正常运行且租户已登录。',
  setupData: '标准测试数据集',
  expectedSummary: '接口返回成功且状态符合预期',
  sqlCheckNote: '',
})

function priorityTag(p: string) {
  if (p === 'P0') return 'danger'
  if (p === 'P1') return 'warning'
  if (p === 'P2') return 'primary'
  return 'info'
}

const allowedModuleIds = computed(() => new Set(v2.getDescendantModuleIds(v2.selectedModuleId)))

const filteredApprovedCases = computed(() => {
  const kw = searchKw.value.trim().toLowerCase()
  const prioWeight: Record<string, number> = { P0: 0, P1: 1, P2: 2, P3: 3 }
  const list = v2.cases.filter((c: FunctionalCase) => {
    if (c.reviewStatus === 'ai_draft') return false
    if (!allowedModuleIds.value.has(c.moduleId)) return false
    if (filterPriority.value && c.priority !== filterPriority.value) return false
    if (filterAuto.value && c.autoStatus !== filterAuto.value) return false
    if (
      kw &&
      !c.title.toLowerCase().includes(kw) &&
      !c.caseCode.toLowerCase().includes(kw) &&
      !(c.requirementRef || '').toLowerCase().includes(kw) &&
      !(c.sqlCheckNote || '').toLowerCase().includes(kw)
    ) {
      return false
    }
    return true
  })
  return list.slice().sort((a: FunctionalCase, b: FunctionalCase) => {
    if (sortBy.value === 'priority_asc') {
      const diff = (prioWeight[a.priority] ?? 9) - (prioWeight[b.priority] ?? 9)
      if (diff !== 0) return diff
    } else if (sortBy.value === 'failed_first') {
      const fa = a.autoStatus === 'failed' ? 0 : a.autoStatus === 'unlinked' ? 1 : 2
      const fb = b.autoStatus === 'failed' ? 0 : b.autoStatus === 'unlinked' ? 1 : 2
      if (fa !== fb) return fa - fb
    } else if (sortBy.value === 'updated_desc') {
      return (b.updatedAt || '').localeCompare(a.updatedAt || '')
    }
    return a.caseCode.localeCompare(b.caseCode)
  })
})

function checkFocusCaseQuery() {
  const focusCaseId = route.query.focusCaseId as string | undefined
  if (focusCaseId) {
    const found = v2.cases.find((c: FunctionalCase) => c.id === focusCaseId)
    if (found) {
      activeTab.value = found.reviewStatus === 'ai_draft' ? 'drafts' : 'approved'
      openDetailDrawer(found)
    }
  }
}

onMounted(checkFocusCaseQuery)
watch(() => route.query.focusCaseId, checkFocusCaseQuery)

const draftCases = computed(() =>
  v2.cases.filter((c: FunctionalCase) => c.reviewStatus === 'ai_draft' && allowedModuleIds.value.has(c.moduleId)),
)

function openDetailDrawer(row: FunctionalCase) {
  detailCase.value = row
  drawerVisible.value = true
}

function jumpToApiOrchestration(row: FunctionalCase) {
  let apiId = row.linkedApiId
  if (!apiId) {
    const created = v2.createOrLinkApiForCase(row.id, 'POST', '/api/v1/demo/orders')
    apiId = created?.id || null
    ElMessage.success(`已为用例 ${row.caseCode} 自动生成接口编排草稿并绑定！`)
  }
  v2.selectedModuleId = row.moduleId
  router.push({ path: '/api-cases', query: apiId ? { focusApiId: apiId } : {} })
}

async function handleSingleRun(row: FunctionalCase) {
  runningCaseId.value = row.id
  try {
    let apiId = row.linkedApiId
    if (!apiId) {
      const created = v2.createOrLinkApiForCase(row.id, 'POST', '/api/v1/demo/login')
      apiId = created?.id || null
    }
    if (!apiId) return
    const res = await v2.executeGroupedApi(apiId, { source: '单条执行' })
    if (res && res.failed === 0) {
      ElMessage.success(`${row.caseCode} 执行通过（${res.passed}/${res.total} 组数据），实际结果已自动回填！`)
    } else {
      ElMessage.warning(`${row.caseCode} 发现断言失败，现场证据已进入「缺陷管理 -> 待研判池」！`)
    }
  } finally {
    runningCaseId.value = null
  }
}

async function handleBatchExecute() {
  batchRunning.value = true
  let passCases = 0
  let failCases = 0
  try {
    for (const tc of selectedRows.value) {
      let apiId = tc.linkedApiId
      if (!apiId) {
        apiId = v2.createOrLinkApiForCase(tc.id, 'POST', '/api/v1/demo/login')?.id || null
      }
      if (apiId) {
        const r = await v2.executeGroupedApi(apiId, { source: '批量数据驱动' })
        if (r && r.failed === 0) passCases++
        else failCases++
      }
    }
    ElMessage.success(`批量数据驱动执行完成：通过 ${passCases} 条，失败 ${failCases} 条（失败项已送入待研判池）`)
  } finally {
    batchRunning.value = false
  }
}

async function handleAiGenerate() {
  if (!aiForm.reqDoc.trim()) {
    ElMessage.warning('请先粘贴需求文档内容')
    return
  }
  aiGenerating.value = true
  try {
    let generatedItems: Partial<FunctionalCase>[] = []

    if (v2.aiConfig.provider === 'openai_compatible' && v2.aiConfig.apiKey.trim()) {
      const resp = await fetch(`${v2.aiConfig.baseUrl.replace(/\/$/, '')}/chat/completions`, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
          Authorization: `Bearer ${v2.aiConfig.apiKey.trim()}`,
        },
        body: JSON.stringify({
          model: v2.aiConfig.model || 'deepseek-chat',
          messages: [
            {
              role: 'system',
              content:
                '你是一名资深测试架构师。请根据需求文档拆解出4条测试用例（含正向P0、参数边界P1、重复幂等P1、越权安全P1），严格只返回JSON数组：[{"title":"","priority":"P0","caseType":"接口测试","precondition":"","setupData":"","expectedSummary":""}]',
            },
            { role: 'user', content: aiForm.reqDoc },
          ],
          temperature: 0.3,
        }),
      })
      const json = await resp.json()
      const content: string = json.choices?.[0]?.message?.content || '[]'
      const match = content.match(/\[[\s\S]*\]/)
      if (match) {
        generatedItems = JSON.parse(match[0])
      }
    }

    if (generatedItems.length === 0) {
      // Built-in smart requirement decomposition engine
      const firstLine = aiForm.reqDoc.split('\n')[0].replace(/[【】\[\]]/g, '').slice(0, 28) || '新业务需求'
      generatedItems = [
        {
          title: `[AI草稿] ${firstLine} - 有效参数正向主流程核销下单成功`,
          priority: 'P0',
          caseType: '接口测试',
          requirementRef: firstLine,
          precondition: '租户已登录获取有效 JWT，目标代金券状态为 UNUSED 且在有效期内。',
          setupData: 'coupon_code=CPN-{{$uuid}}, product=ecs-4c8g, quantity=1',
          expectedSummary: '返回 HTTP 201 Created，订单实付金额正确扣减且券状态流转为 USED',
        },
        {
          title: `[AI草稿] ${firstLine} - 同一单次代金券并发/重复提交应幂等拦截`,
          priority: 'P1',
          caseType: '异常边界',
          requirementRef: firstLine,
          precondition: '代金券 CPN-USED-01 已被核销过一次。',
          setupData: 'coupon_code=CPN-USED-01 重复发起第 2 次下单请求',
          expectedSummary: '服务端幂等拦截并返回 HTTP 400，提示代金券已使用，严禁二次扣减资损',
        },
        {
          title: `[AI草稿] ${firstLine} - 跨租户横向越权核销他人代金券应返回 403`,
          priority: 'P1',
          caseType: '安全越权',
          requirementRef: firstLine,
          precondition: '登录租户 A 的 Token，准备归属租户 B 的有效代金券码 CPN-TENANT-B。',
          setupData: 'Authorization=Tenant_A_Token, coupon_code=CPN-TENANT-B',
          expectedSummary: '触发租户隔离校验返回 HTTP 403 Forbidden，拒绝跨租户越权使用',
        },
      ]
    }

    for (let i = 0; i < generatedItems.length; i++) {
      const g = generatedItems[i]
      v2.saveCase({
        moduleId: aiForm.moduleId || v2.modules[0].id,
        title: g.title || 'AI 生成待审用例',
        priority: (g.priority as any) || 'P1',
        caseType: (g.caseType as any) || '接口测试',
        reviewStatus: 'ai_draft',
        tags: ['AI生成草稿'],
        maintainer: 'AI 助手 (待审批)',
        requirementRef: g.requirementRef || 'AI 需求解析',
        precondition: g.precondition || '服务已就绪',
        setupData: g.setupData || 'AI 推荐测试数据集',
        expectedSummary: g.expectedSummary || '符合需求预期',
        sqlCheckNote: "SELECT status FROM t_cloud_orders WHERE order_id = '{{order_id}}';",
      })
    }

    aiDialogVisible.value = false
    activeTab.value = 'drafts'
    ElMessage.success(`AI 已拆解生成 ${generatedItems.length} 条用例草稿，请在「待审批箱」核对审批！`)
  } catch (e: any) {
    ElMessage.error(`AI 调用异常：${e.message || '请检查配置或切换内置离线拆解引擎'}`)
  } finally {
    aiGenerating.value = false
  }
}

function handleApproveSingle(row: FunctionalCase, withApi: boolean) {
  v2.approveDraftCase(row.id, withApi, 'POST', '/api/v1/demo/orders')
  ElMessage.success(`已审批入库并换发正式编号：${row.caseCode}${withApi ? '，同时生成关联接口编排！' : ''}`)
}

function handleNormalizeCodes() {
  v2.normalizeAllCodes()
  ElMessage.success('已按「TC-模块短码-4位序号 / DRAFT-4位序号」全量统一重排编号！')
}

function approveAllDrafts() {
  const count = draftCases.value.length
  for (const d of [...draftCases.value]) {
    v2.approveDraftCase(d.id, true, 'POST', '/api/v1/demo/orders')
  }
  activeTab.value = 'approved'
  ElMessage.success(`已批量审批 ${count} 条用例入库，并自动生成对应模块下的接口编排！`)
}

function rejectDraft(id: string) {
  v2.cases = v2.cases.filter((c: FunctionalCase) => c.id !== id)
  v2.persist()
  ElMessage.info('已剔除该草稿')
}

function resetImportPreview() {
  importPreview.value = null
  importRejectMsg.value = ''
}

function openImportDialog() {
  if (!importRawText.value) fillImportTemplate('clean')
  importDialogVisible.value = true
}

function fillImportTemplate(mode: 'clean' | 'with_error' = 'clean') {
  importFormat.value = '.csv'
  importFileName.value = ''
  resetImportPreview()
  const rows = [
    '模块路径,用例标题,优先级,前置条件,预期结果,HTTP方法,接口路径,落库校验SQL',
    'MKT · 营销代金券中心/代金券并发核销与幂等,新客首单领券下单并核对订单主表落库,P0,活动处于开启期且库存>0,返回 HTTP 201 且订单表真实落库,POST,/api/v1/demo/orders,SELECT status FROM t_cloud_orders WHERE order_id = \'{{order_id}}\'',
    'IAM · 鉴权与多租户中心/统一登录与越权防线,子账号登录成功并写入登录审计日志表,P1,子账号已激活,返回 HTTP 200 且 t_iam_audit_log 新增 SUCCESS 记录,POST,/api/v1/demo/login,SELECT login_status FROM t_iam_audit_log ORDER BY id DESC LIMIT 1',
  ]
  if (mode === 'with_error') {
    rows.push('BILL · 订单与计费结算中心,非法优先级与错误接口路径示例,P9,测试异常拦截,应被校验器精确拦截,FETCH,api_without_slash,')
  }
  importRawText.value = rows.join('\n')
}

function downloadStandardTemplate(kind: 'csv' | 'json' | 'md') {
  let content = ''
  let filename = ''
  let mime = 'text/plain;charset=utf-8'
  if (kind === 'csv') {
    filename = 'qa_test_cases_template.csv'
    mime = 'text/csv;charset=utf-8'
    content =
      '\uFEFF模块路径,用例标题,优先级,前置条件,预期结果,HTTP方法,接口路径,落库校验SQL\n' +
      'BILL · 订单与计费结算中心/订单创建与配额扣减,按需购买云主机订单落库校验,P0,已获取合法Token,HTTP 201且订单表status=CREATED,POST,/api/v1/demo/orders,"SELECT status FROM t_cloud_orders WHERE order_id = \'{{order_id}}\'"\n' +
      'IAM · 鉴权与多租户中心/统一登录与越权防线,租户正常登录签发JWT并记录审计表,P0,账号状态正常,HTTP 200返回access_token,POST,/api/v1/demo/login,"SELECT login_status FROM t_iam_audit_log WHERE username = \'gov_tenant\'"\n'
  } else if (kind === 'json') {
    filename = 'qa_test_cases_template.json'
    mime = 'application/json;charset=utf-8'
    content = JSON.stringify(
      [
        {
          module_path: 'BILL · 订单与计费结算中心/订单创建与配额扣减',
          title: '按需购买云主机订单落库校验',
          priority: 'P0',
          precondition: '已获取合法 Bearer Token',
          expected: 'HTTP 201 且 t_cloud_orders 落库 status=CREATED',
          method: 'POST',
          api_path: '/api/v1/demo/orders',
          sql_check: "SELECT status FROM t_cloud_orders WHERE order_id = '{{order_id}}'",
        },
      ],
      null,
      2,
    )
  } else {
    filename = 'qa_test_cases_template.md'
    mime = 'text/markdown;charset=utf-8'
    content =
      '| 模块路径 | 用例标题 | 优先级 | 前置条件 | 预期结果 | HTTP方法 | 接口路径 | 落库校验SQL |\n' +
      '| --- | --- | --- | --- | --- | --- | --- | --- |\n' +
      "| MKT · 营销代金券中心/代金券并发核销与幂等 | 实名租户满减券核销落库校验 | P0 | 券在有效期内 | HTTP 201 且落库成功 | POST | /api/v1/demo/orders | SELECT status FROM t_cloud_orders WHERE order_id = '{{order_id}}' |\n"
  }
  const blob = new Blob([content], { type: mime })
  const url = URL.createObjectURL(blob)
  const a = document.createElement('a')
  a.href = url
  a.download = filename
  a.click()
  URL.revokeObjectURL(url)
  ElMessage.success(`已下载标准模板：${filename}`)
}

function localValidateFallback(ext: '.csv' | '.json' | '.md', rawContent: string) {
  const raw = rawContent.replace(/^\uFEFF/, '').trim()
  if (!raw) throw new Error('内容为空，请上传或粘贴有效用例数据')
  const valid_rows: any[] = []
  const errors: { line: number; reason: string }[] = []
  const validPrio = new Set(['P0', 'P1', 'P2', 'P3'])
  const validMethods = new Set(['', 'GET', 'POST', 'PUT', 'DELETE', 'PATCH'])

  const checkObj = (line: number, obj: any) => {
    const mod = String(obj.module_path || '').trim()
    const title = String(obj.title || '').trim()
    const prio = String(obj.priority || 'P1').trim().toUpperCase()
    const method = String(obj.method || '').trim().toUpperCase()
    const apiPath = String(obj.api_path || '').trim()
    if (!mod) return errors.push({ line, reason: '缺少必填项「模块路径」' })
    if (title.length < 3) return errors.push({ line, reason: '「用例标题」不能为空且至少 3 个字符' })
    if (!validPrio.has(prio)) return errors.push({ line, reason: `优先级 '${prio}' 非法，仅允许 P0 / P1 / P2 / P3` })
    if (!validMethods.has(method)) return errors.push({ line, reason: `HTTP 方法 '${method}' 非法，仅允许 GET/POST/PUT/DELETE/PATCH` })
    if (apiPath && !/^(\/|https?:\/\/)/.test(apiPath)) {
      return errors.push({ line, reason: `接口路径 '${apiPath}' 必须以 '/' 或 'http(s)://' 开头` })
    }
    valid_rows.push({
      line,
      module_path: mod,
      title,
      priority: prio,
      precondition: String(obj.precondition || '基础环境正常').trim(),
      expected: String(obj.expected || '响应与落库符合预期').trim(),
      method: method || (apiPath ? 'POST' : ''),
      api_path: apiPath,
      sql_check: String(obj.sql_check || '').trim(),
    })
  }

  if (ext === '.json') {
    const arr = JSON.parse(raw)
    if (!Array.isArray(arr)) throw new Error('JSON 根节点必须是数组 [...]')
    arr.forEach((it, idx) => checkObj(idx + 1, it || {}))
  } else {
    const lines = raw.split(/\r?\n/)
    lines.forEach((ln, idx) => {
      const t = ln.trim()
      if (!t || t.startsWith('#')) return
      if (ext === '.md' && /^[\s|:-]+$/.test(t)) return
      const cols = (ext === '.md' || t.includes('|') ? t.replace(/^\|+|\|+$/g, '').split('|') : t.split(',')).map((s) =>
        s.trim().replace(/^"|"$/g, ''),
      )
      if (idx === 0 && /模块|module/i.test(cols[0] || '')) return
      if (cols.length < 2) {
        errors.push({ line: idx + 1, reason: '列数不足（至少包含：模块路径、用例标题）' })
        return
      }
      checkObj(idx + 1, {
        module_path: cols[0],
        title: cols[1],
        priority: cols[2] || 'P1',
        precondition: cols[3],
        expected: cols[4],
        method: cols[5],
        api_path: cols[6],
        sql_check: cols[7],
      })
    })
  }
  return { valid_count: valid_rows.length, error_count: errors.length, valid_rows, errors }
}

async function handleFileRead(uploadFile: any) {
  const raw: File | undefined = uploadFile?.raw
  if (!raw) return
  resetImportPreview()
  const name = raw.name || ''
  importFileName.value = name
  const dotIdx = name.lastIndexOf('.')
  const ext = dotIdx >= 0 ? name.slice(dotIdx).toLowerCase() : ''
  if (!['.csv', '.json', '.md'].includes(ext)) {
    importRejectMsg.value = `格式拦截：不支持上传 '${ext || '未知后缀'}' 文件（如 .xlsx / .pdf / .docx / .xmind）！请将 Excel 另存为「CSV UTF-8 (.csv)」或下载上方标准模板。`
    return
  }
  if (raw.size > 2 * 1024 * 1024) {
    importRejectMsg.value = '文件体积超限：单个用例导入文件不得超过 2MB！'
    return
  }
  importFormat.value = ext as '.csv' | '.json' | '.md'

  const reader = new FileReader()
  reader.onload = () => {
    importRawText.value = String(reader.result || '')
  }
  reader.readAsText(raw, 'utf-8')

  importValidating.value = true
  try {
    const res = await api.validateImportFile(raw)
    importPreview.value = res.data
  } catch (err: any) {
    const detail = err?.response?.data?.detail
    if (typeof detail === 'string') {
      importRejectMsg.value = detail
    } else {
      try {
        importPreview.value = localValidateFallback(importFormat.value, await raw.text())
      } catch (e: any) {
        importRejectMsg.value = e.message || '文件解析失败'
      }
    }
  } finally {
    importValidating.value = false
  }
}

async function handleValidateText() {
  resetImportPreview()
  if (!importRawText.value.trim()) {
    importRejectMsg.value = '请先上传合规文件或在文本框中填入用例数据'
    return
  }
  importValidating.value = true
  try {
    const res = await api.validateImportText({
      filename: importFileName.value || `pasted${importFormat.value}`,
      content: importRawText.value,
    })
    importPreview.value = res.data
  } catch (err: any) {
    const detail = err?.response?.data?.detail
    if (typeof detail === 'string') {
      importRejectMsg.value = detail
    } else {
      try {
        importPreview.value = localValidateFallback(importFormat.value, importRawText.value)
      } catch (e: any) {
        importRejectMsg.value = e.message || '格式校验未通过'
      }
    }
  } finally {
    importValidating.value = false
  }
}

function handleCommitValidatedImport() {
  if (!importPreview.value || importPreview.value.valid_rows.length === 0) return
  let importedCases = 0
  let orchestratedApis = 0

  for (const row of importPreview.value.valid_rows) {
    const modId = v2.ensureModulePath(row.module_path || '导入默认模块', '赵工 (营销研发组)')
    const created = v2.saveCase({
      moduleId: modId,
      title: row.title,
      priority: row.priority,
      caseType: row.api_path ? '接口测试' : '功能测试',
      reviewStatus: 'approved',
      tags: ['标准导入'],
      precondition: row.precondition,
      expectedSummary: row.expected,
      sqlCheckNote: row.sql_check || '',
    })
    importedCases++
    if (importAutoCreateApi.value && row.api_path && created) {
      v2.createOrLinkApiForCase(created.id, (row.method || 'POST') as any, row.api_path)
      orchestratedApis++
    }
  }

  importDialogVisible.value = false
  resetImportPreview()
  ElMessage.success(`成功导入 ${importedCases} 条合规用例（自动按模块编号建树归档），并自动编排 ${orchestratedApis} 个接口！`)
}

function openCreateDialog() {
  createForm.moduleId = v2.selectedModuleId !== 'ALL' ? v2.selectedModuleId : v2.modules[0]?.id || ''
  createForm.title = ''
  createDialogVisible.value = true
}

function handleCreateManual() {
  if (!createForm.title.trim()) {
    ElMessage.warning('请填写用例标题')
    return
  }
  v2.saveCase({ ...createForm })
  createDialogVisible.value = false
  ElMessage.success('测试用例已入库')
}
</script>

<style scoped>
.filter-bar {
  display: flex;
  gap: 10px;
  margin-bottom: 12px;
  flex-wrap: wrap;
}
.detail-action-bar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  flex-wrap: wrap;
  padding: 10px 12px;
  border-radius: 10px;
  background: var(--qa-surface-subtle);
  border: 1px solid var(--qa-border);
}
.sec-box {
  padding: 10px 12px;
  border-radius: 10px;
  border: 1px solid var(--qa-border);
  background: var(--qa-surface);
}
.fail-box {
  border-color: rgba(239, 68, 68, 0.5);
  background: rgba(239, 68, 68, 0.04);
}
.sec-label {
  font-size: 12.5px;
  font-weight: 600;
  color: var(--qa-text);
  margin-bottom: 6px;
}
.import-tpl-bar {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
  padding: 8px 12px;
  border-radius: 8px;
  background: var(--qa-surface-subtle);
  border: 1px solid var(--qa-border);
}
.import-preview-box {
  margin-top: 10px;
  padding: 10px 12px;
  border-radius: 8px;
  border: 1px solid var(--qa-border);
  background: var(--qa-surface-subtle);
}
.import-err-list {
  display: flex;
  flex-direction: column;
  gap: 4px;
  margin-bottom: 8px;
}
.import-err-item {
  font-size: 12px;
  color: #dc2626;
  padding: 4px 8px;
  border-radius: 6px;
  background: rgba(239, 68, 68, 0.08);
}
</style>
