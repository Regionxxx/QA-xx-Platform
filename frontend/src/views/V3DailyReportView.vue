<template>
  <div class="daily-report">
    <details v-if="report?.simulations?.length" style="padding:12px;background:var(--qa-surface);border-radius:10px">
      <summary>Mock · 项目各用例最近模拟记录（跨日期，不计入真实执行统计）</summary>
      <p v-for="s in report.simulations" :key="s.run_id">#{{s.run_id}} · {{s.title}} · {{s.status}} · <span v-for="m in s.scenes" :key="m.name">{{m.name}} v{{m.version}}　</span></p>
    </details>
    <div v-if="report" class="attribution"><b>失败与阻塞归因</b>
      <el-tag v-for="k in ['产品失败','环境故障','数据问题','待研判']" :key="k">{{k}} · {{caseRows.filter(c=>c.cause===k).length}}</el-tag>
      <small>按当前筛选统计，未明确归因的异常归入待研判</small>
    </div>
    <section class="report-hero">
      <div class="hero-main">
        <div class="hero-kicker">
          <span class="hero-kicker-icon"><el-icon :size="14"><DataAnalysis /></el-icon></span>
          <span>测试日报与进度</span>
          <span class="kicker-sep">/</span>
          <span class="kicker-project">{{ currentProjectName }}</span>
        </div>
        <div class="hero-title-row">
          <h1 class="hero-title">测试日报</h1>
          <span class="hero-date">
            <el-icon><Calendar /></el-icon>
            <span>{{ selectedDateLabel }}</span>
          </span>
          <el-tag v-if="report" size="small" effect="plain" round :type="isToday ? 'success' : 'info'">
            {{ isToday ? '今日实时' : '历史日终快照' }}
          </el-tag>
          <span v-else-if="hasProject" class="soft-tag">{{ loading ? '日报加载中' : error ? '加载失败' : '等待加载' }}</span>
        </div>
        <p class="hero-desc">
          按用例主状态自动汇总应测、完成与人员产出；每次执行、标记与需复测变更后，刷新即可看到最新结果，历史日期按当日日终快照回看。
        </p>
        <div v-if="report" class="hero-summary">
          <el-icon class="summary-icon"><TrendCharts /></el-icon>
          <span>{{ summarySentence }}</span>
        </div>
        <div v-else-if="hasProject" class="hero-summary is-muted">
          <el-icon class="summary-icon"><Loading /></el-icon>
          <span>{{ loading ? '正在汇总当前范围的日报数据…' : error ? '日报尚未成功加载，重试后将自动生成摘要。' : '日报摘要将在数据加载完成后自动生成。' }}</span>
        </div>
      </div>
      <div class="hero-actions">
        <el-button :disabled="!report||loading||!!error" @click="exportOpen=true">导出日报</el-button>
        <el-button plain :icon="InfoFilled" @click="caliberVisible = true">口径说明</el-button>
        <el-button type="primary" :icon="Refresh" :loading="loading" :disabled="!hasProject" @click="refreshReport">刷新</el-button>
      </div>
    </section>

    <!-- Filter bar -->
    <section class="filter-bar" aria-label="日报筛选条件">
      <div class="filter-controls">
        <div class="filter-field">
          <span class="filter-label"><el-icon><Calendar /></el-icon>日期</span>
          <div class="date-stepper">
            <el-button
              class="stepper-btn"
              circle
              size="small"
              :icon="ArrowLeft"
              :disabled="!hasProject || selectedDate <= minDate"
              aria-label="前一天"
              title="前一天"
              @click="stepDate(-1)"
            />
            <el-date-picker
              v-model="selectedDate"
              class="date-picker"
              type="date"
              value-format="YYYY-MM-DD"
              format="YYYY-MM-DD"
              placeholder="选择日期"
              :clearable="false"
              :editable="false"
              :disabled="!hasProject"
              :disabled-date="isFutureDate"
            />
            <el-button
              class="stepper-btn"
              circle
              size="small"
              :icon="ArrowRight"
              :disabled="!hasProject || selectedDate >= maxDate"
              aria-label="后一天"
              title="后一天"
              @click="stepDate(1)"
            />
            <el-button v-if="!isToday" link type="primary" class="today-link" @click="goToday">回到今天</el-button>
          </div>
        </div>

        <div class="filter-field">
          <span class="filter-label"><el-icon><Grid /></el-icon>模块</span>
          <el-select
            v-model="moduleFilter"
            class="module-select"
            placeholder="全部模块"
            clearable
            filterable
            :value-on-clear="''"
            :disabled="!hasProject"
            aria-label="按模块筛选"
          >
            <template v-for="group in moduleGroups" :key="group.key">
              <el-option-group v-if="group.isGroup" :label="group.label">
                <el-option v-for="opt in group.options" :key="opt.id" :label="opt.fullLabel" :value="opt.id">
                  <div class="module-option" :class="{ 'is-child': opt.depth > 0 }">
                    <span class="module-option-name">{{ opt.name }}</span>
                    <span v-if="opt.hasChildren" class="module-option-hint">含子模块</span>
                  </div>
                </el-option>
              </el-option-group>
              <el-option v-else :key="group.key + '-opt'" :label="group.options[0].fullLabel" :value="group.options[0].id">
                <div class="module-option">
                  <span class="module-option-name">{{ group.options[0].name }}</span>
                </div>
              </el-option>
            </template>
          </el-select>
        </div>

        <div class="filter-field">
          <span class="filter-label"><el-icon><User /></el-icon>人员</span>
          <el-select
            v-model="testerFilter"
            class="tester-select"
            placeholder="全部人员"
            clearable
            filterable
            :value-on-clear="''"
            :disabled="!hasProject"
            aria-label="按人员筛选"
          >
            <el-option v-for="name in testerChoices" :key="name" :label="name" :value="name">
              <div class="person-option">
                <span class="person-avatar" :class="avatarToneClass(name)">{{ personInitial(name) }}</span>
                <span class="person-option-name">{{ name }}</span>
              </div>
            </el-option>
          </el-select>
        </div>

        <el-button v-if="hasActiveFilters" link type="primary" class="reset-link" :icon="RefreshLeft" @click="resetFilters">
          重置筛选
        </el-button>
      </div>

      <div class="filter-meta">
        <span v-if="report" class="meta-item"><el-icon><Clock /></el-icon>更新于 {{ generatedTimeText }}</span>
        <span v-if="report" class="meta-sep" />
        <span class="meta-item">时区 Asia/Shanghai</span>
        <span class="meta-sep" />
        <span class="meta-item">日界 00:00–23:59</span>
      </div>
    </section>

    <!-- Caliber strip always visible -->
    <div class="caliber-strip" role="note">
      <span class="caliber-icon"><el-icon :size="15"><InfoFilled /></el-icon></span>
      <div class="caliber-content">
        <span class="caliber-title">口径说明</span>
        <span class="caliber-text">已完成 = 自动化通过 + 人工通过；人工阻塞、需复测不计入完成；定时巡检回写关闭时不计入日报（见附录 I）。</span>
      </div>
      <button type="button" class="caliber-more" @click="caliberVisible = true">
        <span>完整口径</span>
        <el-icon :size="12"><ArrowRight /></el-icon>
      </button>
    </div>

    <!-- No project selected -->
    <section v-if="!hasProject" class="state-card">
      <div class="state-icon"><el-icon :size="26"><FolderOpened /></el-icon></div>
      <h3 class="state-title">尚未选择项目</h3>
      <p class="state-desc">测试日报按项目隔离统计，请先在页面顶部的项目选择器中选择一个项目，再查看每日进度与人员产出。</p>
      <div class="state-actions">
        <el-button type="primary" :icon="FolderOpened" @click="router.push('/projects')">前往项目管理</el-button>
      </div>
    </section>

    <!-- Error without previous data -->
    <section v-else-if="showErrorCard" class="state-card is-error" role="alert">
      <div class="state-icon is-error"><el-icon :size="26"><WarningFilled /></el-icon></div>
      <h3 class="state-title">日报加载失败</h3>
      <p class="state-desc">{{ error }}</p>
      <p class="state-hint">请检查所选日期是否在可查询范围内，或稍后重试；若问题持续，请确认后端服务与项目数据状态。</p>
      <div class="state-actions">
        <el-button type="primary" :icon="Refresh" :loading="loading" @click="refreshReport">重新加载</el-button>
        <el-button v-if="hasActiveFilters" plain :icon="RefreshLeft" @click="resetFilters">重置筛选</el-button>
      </div>
    </section>

    <!-- Initial skeleton -->
    <section v-else-if="!report" class="report-skeleton" aria-busy="true" aria-label="正在加载测试日报">
      <div class="skeleton-metrics">
        <div v-for="n in 6" :key="n" class="sk-card">
          <span class="sk-line w-40" />
          <span class="sk-line tall w-60" />
          <span class="sk-line w-70" />
        </div>
      </div>
      <div class="skeleton-charts">
        <div class="sk-card sk-chart">
          <span class="sk-line w-40" />
          <span class="sk-line w-70" />
        </div>
        <div class="sk-card sk-chart">
          <span class="sk-line w-40" />
          <span class="sk-line w-70" />
        </div>
      </div>
      <div class="sk-card sk-wide">
        <span class="sk-line w-40" />
        <span class="sk-line w-60" />
      </div>
    </section>

    <!-- Report body -->
    <div v-else class="report-content">
      <div class="refresh-progress" :class="{ 'is-active': loading }" aria-hidden="true"><span /></div>

      <div v-if="error" class="inline-error" role="alert">
        <el-icon><WarningFilled /></el-icon>
        <div class="inline-error-text">
          <strong>刷新失败</strong>
          <span>{{ error }}。当前展示的是上次成功加载的数据。</span>
        </div>
        <el-button size="small" plain :icon="Refresh" :loading="loading" @click="refreshReport">重试</el-button>
      </div>

      <div v-if="metrics.total === 0" class="empty-banner">
        <span class="empty-banner-icon"><el-icon :size="18"><Search /></el-icon></span>
        <div class="empty-banner-text">
          <strong>当前筛选范围内没有应测用例</strong>
          <span>{{ emptyHint }}</span>
        </div>
        <div class="empty-banner-actions">
          <el-button v-if="hasActiveFilters" size="small" plain :icon="RefreshLeft" @click="resetFilters">重置筛选</el-button>
          <el-button v-if="!isToday" size="small" plain @click="goToday">回到今天</el-button>
          <el-button
            v-if="!hasActiveFilters && isToday"
            size="small"
            type="primary"
            plain
            :icon="Tickets"
            @click="router.push('/test-cases')"
          >
            前往用例库
          </el-button>
        </div>
      </div>

      <!-- KPI cards -->
      <section class="metric-grid" aria-label="日报总览指标">
        <article v-for="card in metricCards" :key="card.key" class="metric-card" :class="'tone-' + card.tone">
          <div class="metric-top">
            <span class="metric-label">{{ card.label }}</span>
            <span class="metric-icon"><el-icon :size="16"><component :is="card.icon" /></el-icon></span>
          </div>
          <div class="metric-value-row">
            <span class="metric-value">{{ card.value }}</span>
            <span v-if="card.suffix" class="metric-suffix">{{ card.suffix }}</span>
          </div>
          <div class="metric-sub">{{ card.sub }}</div>
          <div v-if="card.showProgress" class="metric-bar" aria-hidden="true">
            <span :style="{ width: card.progress + '%' }" />
          </div>
        </article>
      </section>

      <!-- Row 1: completion ring + status distribution -->
      <div class="charts-row row-top">
        <div class="chart-card ring-card">
          <div class="card-head">
            <div class="card-head-left">
              <span class="card-icon tone-green"><el-icon><PieChart /></el-icon></span>
              <div class="card-heading">
                <h3 class="card-title">完成进度</h3>
                <p class="card-sub">已完成与未完成占比，环形中心显示完成率</p>
              </div>
            </div>
            <span v-if="hasTotal" class="soft-tag">已完成 {{ metrics.completed }} / 应测 {{ metrics.total }}</span>
          </div>

          <div v-if="hasTotal" class="card-body ring-body">
            <div class="ring-layout">
              <div class="ring-chart-wrap">
                <div ref="ringChartRef" class="chart-canvas ring-canvas" role="img" :aria-label="ringAriaLabel"></div>
              </div>
              <div class="ring-side">
                <div class="ring-stat is-done">
                  <div class="ring-stat-top">
                    <span class="legend-dot" style="background: #10b981"></span>
                    <span class="ring-stat-label">已完成</span>
                    <span class="ring-stat-pct">{{ completionRateText }}</span>
                  </div>
                  <div class="ring-stat-bottom">
                    <span class="ring-stat-num">{{ metrics.completed }}</span>
                    <span class="ring-stat-unit">个用例</span>
                    <span class="ring-stat-tag">计入完成</span>
                  </div>
                </div>
                <div class="ring-stat is-open">
                  <div class="ring-stat-top">
                    <span class="legend-dot" style="background: #94a3b8"></span>
                    <span class="ring-stat-label">未完成</span>
                    <span class="ring-stat-pct">{{ incompleteRateText }}</span>
                  </div>
                  <div class="ring-stat-bottom">
                    <span class="ring-stat-num">{{ metrics.incomplete }}</span>
                    <span class="ring-stat-unit">个用例</span>
                    <span class="ring-stat-tag">未计入完成</span>
                  </div>
                </div>
                <div class="ring-note">
                  <el-icon><InfoFilled /></el-icon>
                  <span>已完成 = 自动化通过 + 人工通过；人工阻塞、需复测不计入完成；完成率 = 已完成 ÷ 应测，应测为 0 时显示 —。</span>
                </div>
              </div>
            </div>

            <div class="inc-section">
              <div class="inc-head">
                <span class="section-label">未完成构成</span>
                <span class="inc-total">共 {{ metrics.incomplete }} 个 · 合计等于未完成</span>
              </div>
              <div v-if="metrics.incomplete > 0" class="inc-grid">
                <div v-for="item in incompleteItems" :key="item.key" class="inc-tile">
                  <div class="inc-tile-head">
                    <span class="legend-dot" :style="{ background: statusColor(item.key) }"></span>
                    <span class="inc-tile-label">{{ item.label }}</span>
                  </div>
                  <div class="inc-tile-value">{{ item.count }}<span class="inc-tile-unit">个</span></div>
                  <div class="inc-tile-pct">占未完成 {{ formatRateNumber(item.percent) }}%</div>
                </div>
              </div>
              <div v-else class="all-done-note">
                <el-icon><CircleCheck /></el-icon>
                <span>当前范围内应测用例已全部完成，无未完成构成。</span>
              </div>
            </div>
          </div>

          <div v-else class="card-empty">
            <span class="card-empty-icon"><el-icon :size="22"><PieChart /></el-icon></span>
            <span class="card-empty-title">暂无可统计的应测用例</span>
            <span class="card-empty-hint">调整日期、模块或人员筛选后再查看完成进度与未完成构成。</span>
          </div>
        </div>

        <div class="chart-card status-card">
          <div class="card-head">
            <div class="card-head-left">
              <span class="card-icon tone-indigo"><el-icon><Histogram /></el-icon></span>
              <div class="card-heading">
                <h3 class="card-title">结果状态分布</h3>
                <p class="card-sub">各状态数量与占应测比例，按计入完成 / 未计入完成分组</p>
              </div>
            </div>
            <span v-if="hasTotal" class="soft-tag">共 {{ metrics.total }} 个用例</span>
          </div>

          <div v-if="hasTotal" class="card-body status-body">
            <div class="status-strip-wrap">
              <div ref="statusChartRef" class="chart-canvas status-canvas" role="img" :aria-label="statusAriaLabel"></div>
            </div>

            <div class="status-groups">
              <div class="status-group">
                <div class="status-group-head">
                  <span class="group-pill is-pass">计入已完成</span>
                  <span class="group-total">{{ metrics.completed }} 个</span>
                  <span class="group-formula">自动化通过 + 人工通过</span>
                </div>
                <div v-if="passStatusItems.length" class="status-item-grid">
                  <div v-for="item in passStatusItems" :key="item.key" class="status-item">
                    <span class="legend-dot" :style="{ background: statusColor(item.key) }"></span>
                    <span class="status-item-label">{{ item.label }}</span>
                    <span class="status-item-count">{{ item.count }} 个</span>
                    <span class="status-item-pct">{{ formatRateNumber(item.percent) }}%</span>
                  </div>
                </div>
                <div v-else class="status-group-empty">暂无已完成用例</div>
              </div>

              <div class="status-group">
                <div class="status-group-head">
                  <span class="group-pill is-open">计入未完成</span>
                  <span class="group-total">{{ metrics.incomplete }} 个</span>
                  <span class="group-formula">人工阻塞、需复测不计完成</span>
                </div>
                <div v-if="openStatusItems.length" class="status-item-grid">
                  <div v-for="item in openStatusItems" :key="item.key" class="status-item">
                    <span class="legend-dot" :style="{ background: statusColor(item.key) }"></span>
                    <span class="status-item-label">{{ item.label }}</span>
                    <span class="status-item-count">{{ item.count }} 个</span>
                    <span class="status-item-pct">{{ formatRateNumber(item.percent) }}%</span>
                  </div>
                </div>
                <div v-else class="status-group-empty">当前无未完成用例</div>
              </div>
            </div>

            <div class="status-foot">
              <el-icon><InfoFilled /></el-icon>
              <span>状态分布与进度环形图、指标卡同源；未出现的状态不展示，百分比分母为应测。</span>
            </div>
          </div>

          <div v-else class="card-empty">
            <span class="card-empty-icon"><el-icon :size="22"><Histogram /></el-icon></span>
            <span class="card-empty-title">暂无状态分布数据</span>
            <span class="card-empty-hint">当前筛选范围内没有应测用例，状态分布将在有可用例后展示。</span>
          </div>
        </div>
      </div>

      <!-- Row 2: trend & burn-down + module completion -->
      <div class="charts-row row-bottom">
        <div class="chart-card trend-card">
          <div class="card-head">
            <div class="card-head-left">
              <span class="card-icon tone-indigo"><el-icon><TrendCharts /></el-icon></span>
              <div class="card-heading">
                <h3 class="card-title">近 7 天进度趋势与燃尽</h3>
                <p class="card-sub">{{ trendSubtitle }}</p>
              </div>
            </div>
            <span v-if="trendData.length" class="soft-tag">{{ trendRangeText }}</span>
          </div>

          <div v-if="trendHasData" class="card-body trend-body">
            <div ref="trendChartRef" class="chart-canvas trend-canvas" role="img" :aria-label="trendAriaLabel"></div>
            <div class="trend-foot">
              <el-icon><InfoFilled /></el-icon>
              <span>剩余未完成（燃尽）= 当日应测 − 当日已完成；悬浮可查看当日应测、失败、人工阻塞与需复测明细；图例可切换显示系列。</span>
            </div>
          </div>

          <div v-else class="card-empty">
            <span class="card-empty-icon"><el-icon :size="22"><TrendCharts /></el-icon></span>
            <span class="card-empty-title">近 7 天暂无进度数据</span>
            <span class="card-empty-hint">所选日期及此前 6 天均无应测用例，切换日期或调整筛选后查看趋势。</span>
          </div>
        </div>

        <div class="chart-card module-card">
          <div class="card-head">
            <div class="card-head-left">
              <span class="card-icon tone-teal"><el-icon><Grid /></el-icon></span>
              <div class="card-heading">
                <h3 class="card-title">模块完成分布</h3>
                <p class="card-sub">{{ moduleSubtitle }}</p>
              </div>
            </div>
          </div>

          <div v-if="hasTotal && moduleRows.length" class="card-body module-body">
            <div class="module-legend">
              <span class="module-legend-item"><span class="legend-swatch" style="background: #10b981"></span>已完成</span>
              <span class="module-legend-item"><span class="legend-swatch" style="background: #f59e0b"></span>人工阻塞</span>
              <span class="module-legend-item"><span class="legend-swatch" :style="{ background: otherIncompleteColor }"></span>其他未完成</span>
              <span class="module-legend-hint">按未完成数降序 · 柱右侧为完成率</span>
            </div>
            <div class="module-chart-scroll">
              <div
                ref="moduleChartRef"
                class="chart-canvas module-canvas"
                :style="{ height: moduleChartHeight + 'px' }"
                role="img"
                :aria-label="moduleAriaLabel"
              ></div>
            </div>
            <div class="module-foot">
              <el-icon><InfoFilled /></el-icon>
              <span>人工阻塞为未完成的子集；其他未完成 = 未完成 − 人工阻塞；悬浮可查看应测、已完成、未完成与完成率。</span>
            </div>
          </div>

          <div v-else class="card-empty">
            <span class="card-empty-icon"><el-icon :size="22"><Grid /></el-icon></span>
            <span class="card-empty-title">暂无模块完成数据</span>
            <span class="card-empty-hint">当前筛选范围内没有应测用例，模块完成分布将在有可用例后展示。</span>
          </div>
        </div>
      </div>

      <!-- Tester daily completion & quality -->
      <div class="chart-card tester-card">
        <div class="card-head">
          <div class="card-head-left">
            <span class="card-icon tone-sky"><el-icon><User /></el-icon></span>
            <div class="card-heading">
              <h3 class="card-title">测试人员每日完成与执行质量</h3>
              <p class="card-sub">{{ testerSubtitle }}</p>
            </div>
          </div>
          <div v-if="testersData.length" class="card-head-right">
            <span class="soft-tag">团队当日完成 {{ teamTotals.completed }} 个</span>
            <span class="soft-tag">参与人员 {{ testersData.length }} 人</span>
          </div>
        </div>

        <div v-if="testersData.length" class="card-body tester-body">
          <div class="tester-legend">
            <span class="module-legend-item"><span class="legend-swatch" style="background: #10b981"></span>完成（计入完成）</span>
            <span class="module-legend-item"><span class="legend-swatch" style="background: #ef4444"></span>失败</span>
            <span class="module-legend-item"><span class="legend-swatch" style="background: #f59e0b"></span>人工阻塞</span>
            <span class="module-legend-hint">条形展示完成 / 失败 / 人工阻塞；右侧标注每日完成与占团队比</span>
          </div>

          <div v-if="teamTotals.completed === 0" class="tester-zero-hint">
            <el-icon><InfoFilled /></el-icon>
            <span>团队当日暂无人员完成记录，下方展示执行与阻塞情况；每日完成与占团队比显示为 0 或 —。</span>
          </div>

          <div class="tester-chart-scroll">
            <div
              ref="testerChartRef"
              class="chart-canvas tester-canvas"
              :style="{ height: testerChartHeight + 'px' }"
              role="img"
              :aria-label="testerAriaLabel"
            ></div>
          </div>

          <div class="team-strip">
            <div class="team-strip-title"><el-icon><User /></el-icon><span>团队合计</span></div>
            <div class="team-stat"><span>完成</span><b>{{ teamTotals.completed }}</b></div>
            <div class="team-stat"><span>执行</span><b>{{ teamTotals.executed }}</b></div>
            <div class="team-stat"><span>通过</span><b>{{ teamTotals.passed }}</b></div>
            <div class="team-stat"><span>失败</span><b :class="{ 'is-danger': teamTotals.failed > 0 }">{{ teamTotals.failed }}</b></div>
            <div class="team-stat"><span>人工阻塞</span><b :class="{ 'is-warning': teamTotals.blocked > 0 }">{{ teamTotals.blocked }}</b></div>
            <div class="team-stat">
              <span>执行通过率</span>
              <b>{{ teamPassRateText }}</b>
              <small v-if="teamTotals.executed > 0">{{ teamTotals.passed }} / {{ teamTotals.executed }}</small>
            </div>
          </div>

          <div class="tester-table-wrap">
            <el-table :data="testersData" row-key="name" class="dr-table tester-table">
              <el-table-column label="姓名" fixed min-width="128">
                <template #default="{ row, $index }">
                  <div class="tester-name-cell">
                    <span class="rank-badge" :class="{ 'is-top': $index === 0 && row.completed > 0 }">{{ $index + 1 }}</span>
                    <span class="person-avatar is-sm" :class="avatarToneClass(row.name)">{{ personInitial(row.name) }}</span>
                    <span class="tester-name" :title="row.name">{{ row.name }}</span>
                  </div>
                </template>
              </el-table-column>
              <el-table-column label="每日完成" width="88" align="center">
                <template #default="{ row }">
                  <span class="num-cell" :class="{ 'is-strong': row.completed > 0 }">{{ row.completed }}</span>
                </template>
              </el-table-column>
              <el-table-column label="占团队比" width="142" align="left">
                <template #header>
                  <span class="th-tip" title="个人每日完成 ÷ 团队当日完成；团队当日无人完成时显示 —">占团队比</span>
                </template>
                <template #default="{ row }">
                  <div class="share-cell">
                    <span class="share-val">{{ formatShare(row) }}</span>
                    <span class="share-track" aria-hidden="true"><span class="share-fill" :style="{ width: shareWidth(row) }" /></span>
                  </div>
                </template>
              </el-table-column>
              <el-table-column prop="executed" label="执行数" width="78" align="center" />
              <el-table-column prop="passed" label="通过数" width="78" align="center" />
              <el-table-column label="失败数" width="78" align="center">
                <template #default="{ row }">
                  <span class="num-cell" :class="{ 'is-danger': row.failed > 0 }">{{ row.failed }}</span>
                </template>
              </el-table-column>
              <el-table-column label="人工阻塞" width="86" align="center">
                <template #default="{ row }">
                  <span class="num-cell" :class="{ 'is-warning': row.blocked > 0 }">{{ row.blocked }}</span>
                </template>
              </el-table-column>
              <el-table-column label="执行通过率" width="144" align="left">
                <template #header>
                  <span class="th-tip" title="个人通过数 ÷ 个人执行数（通过 + 失败）；人工阻塞单列、不计入通过；执行数为 0 时显示 —">执行通过率</span>
                </template>
                <template #default="{ row }">
                  <div class="passrate-cell">
                    <span class="passrate-val" :class="passRateToneClass(row)">{{ formatPassRate(row) }}</span>
                    <span class="passrate-frac">{{ row.executed > 0 ? row.passed + ' / ' + row.executed : '—' }}</span>
                  </div>
                </template>
              </el-table-column>
            </el-table>
          </div>
        </div>

        <div v-else class="card-empty">
          <span class="card-empty-icon"><el-icon :size="22"><User /></el-icon></span>
          <span class="card-empty-title">所选日期暂无人员执行记录</span>
          <span class="card-empty-hint">当日没有通过、失败或人工阻塞事件；可切换日期或人员筛选查看其他记录，团队当日无人完成时也会在此提示。</span>
        </div>
      </div>

      <!-- Case detail table -->
      <div class="chart-card cases-card">
        <div class="card-head">
          <div class="card-head-left">
            <span class="card-icon tone-indigo"><el-icon><List /></el-icon></span>
            <div class="card-heading">
              <h3 class="card-title">用例状态明细</h3>
              <p class="card-sub">共 {{ caseRows.length }} 条 · 已完成优先排序 · 点击用例标题进入用例详情</p>
            </div>
          </div>
          <div class="card-head-right case-summary">
            <span class="case-summary-item"><span class="legend-dot" style="background: #10b981"></span>已完成 <b>{{ metrics.completed }}</b></span>
            <span class="case-summary-item"><span class="legend-dot" style="background: #94a3b8"></span>未完成 <b>{{ metrics.incomplete }}</b></span>
            <span v-if="needsRetestCount > 0" class="case-summary-item is-warn">
              <el-icon><Warning /></el-icon>需复测 <b>{{ needsRetestCount }}</b>
            </span>
          </div>
        </div>

        <div class="card-body cases-body">
          <div class="cases-table-wrap">
            <el-table :data="caseRows" row-key="id" class="dr-table case-table" :max-height="620">
              <el-table-column label="用例" min-width="222" fixed>
                <template #default="{ row }">
                  <div class="case-cell">
                    <button type="button" class="case-link" :title="'查看用例：' + row.title" @click="openCase(row)">
                      <span class="case-title">{{ row.title }}</span>
                      <el-icon class="case-arrow" :size="13"><ArrowRight /></el-icon>
                    </button>
                    <div class="case-meta">
                      <span class="case-id">{{ row.id }}</span>
                      <span v-for="tag in row.tags.slice(0, 2)" :key="tag" class="v3-tag">{{ tag }}</span>
                    </div>
                  </div>
                </template>
              </el-table-column>
              <el-table-column label="模块" min-width="120">
                <template #default="{ row }">
                  <div class="module-cell">
                    <span class="module-dot" :style="{ background: row.module_id ? moduleColor(row.module_id) : '#94a3b8' }"></span>
                    <span class="module-name" :title="caseModuleLabel(row)">{{ caseModuleLabel(row) }}</span>
                  </div>
                </template>
              </el-table-column>
              <el-table-column label="优先级" width="80" align="center">
                <template #default="{ row }">
                  <span class="v3-prio" :class="priorityClass(row.priority)">{{ row.priority || '—' }}</span>
                </template>
              </el-table-column>
              <el-table-column label="状态" width="112" align="left">
                <template #default="{ row }">
                  <span
                    class="v3-status-pill"
                    :class="[statusPillClass(row), { 'has-icon': row.bucket === 'needs_retest' }]"
                    :title="row.bucket === 'needs_retest' ? '需复测：不计入完成，需重新执行或确认' : undefined"
                  >
                    <el-icon v-if="row.bucket === 'needs_retest'" :size="12"><Warning /></el-icon>
                    {{ caseStatusLabel(row) }}
                  </span>
                </template>
              </el-table-column>
              <el-table-column label="是否完成" width="100" align="left">
                <template #default="{ row }">
                  <span class="done-flag" :class="row.completed ? 'is-done' : 'is-open'">
                    <el-icon :size="14">
                      <CircleCheck v-if="row.completed" />
                      <Clock v-else />
                    </el-icon>
                    <span>{{ row.completed ? '已完成' : '未完成' }}</span>
                  </span>
                </template>
              </el-table-column>
              <el-table-column label="归属执行人" min-width="106">
                <template #default="{ row }">
                  <span v-if="row.actor" class="actor-cell">
                    <span class="person-avatar is-sm" :class="avatarToneClass(row.actor)">{{ personInitial(row.actor) }}</span>
                    <span class="actor-name" :title="row.actor">{{ row.actor }}</span>
                  </span>
                  <span v-else class="muted-dash" title="尚无执行或标记记录">—</span>
                </template>
              </el-table-column>

              <template #empty>
                <div class="table-empty">
                  <span class="card-empty-icon"><el-icon :size="20"><Search /></el-icon></span>
                  <span class="table-empty-title">当前筛选范围内没有用例</span>
                  <span class="table-empty-hint">
                    {{ hasActiveFilters ? '调整模块或人员筛选，或重置筛选查看全部用例。' : '可尝试切换日期回看其他时间点的用例状态。' }}
                  </span>
                  <el-button v-if="hasActiveFilters" size="small" plain :icon="RefreshLeft" @click="resetFilters">重置筛选</el-button>
                </div>
              </template>
            </el-table>
          </div>
        </div>
      </div>
    </div>

    <!-- Caliber dialog -->
    <el-dialog v-model="caliberVisible" title="测试日报统计口径" width="min(680px, 94vw)" append-to-body>
      <div class="caliber-dialog">
        <p class="caliber-intro">
          日报由 V3 用例主状态、运行记录与人工标记自动计算，仅统计 V3 正式测试用例，不混入 UI 自动化、性能压测与定时巡检执行；时区固定为 Asia/Shanghai（日界 00:00–23:59），历史日期按当日日终快照回看。
        </p>
        <div class="caliber-list">
          <div class="caliber-item">
            <span class="caliber-name">应测</span>
            <p>当前项目内处于启用状态的正式测试用例总数（不含 AI 草稿、已归档或已删除用例）。按模块筛选时统计所选模块及其子模块；按人员筛选时统计该人员最近一次执行 / 标记所归属的用例。</p>
          </div>
          <div class="caliber-item">
            <span class="caliber-name">已完成</span>
            <p>状态为「自动化通过」或「人工通过」，且当前不带「需复测」标记的用例数，即 自动化通过 + 人工通过。</p>
          </div>
          <div class="caliber-item">
            <span class="caliber-name">未完成</span>
            <p>应测 − 已完成，包含未开始、编排中、失败、人工阻塞、需复测；人工阻塞与需复测均不计入完成。未完成构成各项之和等于未完成。</p>
          </div>
          <div class="caliber-item">
            <span class="caliber-name">完成率 / 未完成占比</span>
            <p>完成率 = 已完成 ÷ 应测；未完成占比 = 未完成 ÷ 应测。应测为 0 时统一显示「—」，不以 0% 误导。</p>
          </div>
          <div class="caliber-item">
            <span class="caliber-name">今日新增完成</span>
            <p>所选日期内达到「自动化通过」或「人工通过」并计入完成的去重用例数；同一用例同日多次重测不重复计。历史日期展示「当日新增完成」。</p>
          </div>
          <div class="caliber-item">
            <span class="caliber-name">人员归属</span>
            <p>沿用现有用户体系，不新增测试人员名单。自动通过归属触发该次通过运行的用户，人工通过归属标记人；人员每日完成、占团队比与执行通过率均按实际执行人 / 标记人归属。</p>
          </div>
          <div class="caliber-item">
            <span class="caliber-name">占团队比 / 执行通过率</span>
            <p>占团队比 = 个人每日完成 ÷ 团队当日完成；执行通过率 = 个人通过数 ÷ 个人执行数（通过 + 失败），人工阻塞单列、不计入通过；执行数为 0 或团队当日无人完成时显示「—」。</p>
          </div>
          <div class="caliber-item">
            <span class="caliber-name">趋势与燃尽</span>
            <p>以所选日期为终点向前取 7 个自然日：柱为每日新增完成，折线为当日完成率（右轴），虚线为当日剩余未完成（燃尽）。历史日期使用当日日终快照，不因后续操作改变。</p>
          </div>
          <div class="caliber-item">
            <span class="caliber-name">定时巡检回写</span>
            <p>回写关闭时，巡检记录不计入日报、不修改用例主状态与完成率；开启回写后按上述口径统计（见产品文档附录 I）。</p>
          </div>
        </div>
        <div class="caliber-footnote">
          <el-icon><InfoFilled /></el-icon>
          <span>口径以用例主状态为准：人工阻塞、需复测、失败、编排中、未开始均计入未完成；自动化通过、人工通过计入已完成。定时巡检回写关闭时不计入日报（见附录 I）。</span>
        </div>
      </div>
      <template #footer>
        <div class="caliber-dialog-footer">
          <el-button type="primary" @click="caliberVisible = false">知道了</el-button>
        </div>
      </template>
    </el-dialog>
  </div>
  <el-dialog v-model="exportOpen" width="min(540px,94vw)" title="导出测试日报" append-to-body>
    <template v-if="report">
      <strong>{{currentProjectName}} · {{report.date}}</strong>
      <p>{{exportScope}} · 全部 {{caseRows.length}} 条结果 · 完成 {{completionRateText}}</p>
      <p>包含日报概览、近七日趋势、模块统计、人员产出、用例及异常明细。排除跨日期 Mock 记录。历史日期不回填当前缺陷。</p>
      <p v-if="!caseRows.length">当前范围无用例，仅导出统计及空表。</p>
    </template>
    <template #footer>
      <el-button @click="exportDaily(true)" :disabled="loading||!!error">打印 / PDF</el-button>
      <el-button @click="exportDaily(false)" type="primary" :loading="exporting" :disabled="loading||!!error">下载 Excel</el-button>
    </template>
  </el-dialog>
</template>

<script setup lang="ts">
import {downloadBook,printReport,type Sheet} from '@/utils/dailyExport'
import { computed, nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import type { Component, Ref } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import * as echarts from 'echarts'
import {
  ArrowLeft,
  ArrowRight,
  Calendar,
  CircleCheck,
  Clock,
  DataAnalysis,
  DataLine,
  FolderOpened,
  Grid,
  Histogram,
  InfoFilled,
  List,
  Loading,
  PieChart,
  Refresh,
  RefreshLeft,
  Search,
  Tickets,
  TrendCharts,
  User,
  Warning,
  WarningFilled,
} from '@element-plus/icons-vue'
import { api } from '@/api/client'
import { useAppStore } from '@/stores/app'
import { moduleColor } from '@/utils/v3'

/* ============================== Types ============================== */

interface ReportMetrics {
  total: number
  completed: number
  incomplete: number
  completion_rate: number
  incomplete_rate: number
  newly_completed: number
  status_counts: Record<string, number>
  incomplete_breakdown: Record<string, number>
  testers_count: number
}

interface StatusCountItem {
  key: string
  label: string
  count: number
  percent: number
}

interface ModuleReportRow {
  module_id: string
  name: string
  total: number
  completed: number
  incomplete: number
  blocked: number
  completion_rate: number
  parent_id: string | null
}

interface ModuleDisplayRow extends ModuleReportRow {
  path: string
  other: number
  order: number
}

interface TesterReportRow {
  name: string
  completed: number
  executed: number
  passed: number
  failed: number
  blocked: number
  pass_rate: number
  share: number
}

interface TrendReportPoint {
  date: string
  total: number
  completed: number
  incomplete: number
  completion_rate: number
  newly_completed: number
  status_counts: Record<string, number>
}

interface CaseReportRow {
  last_action:string
  cause:string
  action_type:string
  owner:string
  bugs:string[]
  id: string
  title: string
  module_id: string | null
  module_name: string
  priority: string
  tags: string[]
  status: string
  bucket: string
  display_status: string
  needs_retest: boolean
  completed: boolean
  actor: string
}

interface ModuleOptionItem {
  id: string
  name: string
  parent_id: string | null
}

interface DailyReport {
  simulations?: {case_id:string;title:string;run_id:number;status:string;scenes:{name:string;version:number}[]}[]
  date: string
  today: string
  timezone: string
  generated_at: string
  metrics: ReportMetrics
  status_distribution: StatusCountItem[]
  incomplete_composition: StatusCountItem[]
  modules: ModuleReportRow[]
  testers: TesterReportRow[]
  trend: TrendReportPoint[]
  cases: CaseReportRow[]
  module_options: ModuleOptionItem[]
  tester_options: string[]
}

interface MetricCard {
  key: string
  label: string
  value: string
  suffix: string
  sub: string
  tone: string
  icon: Component
  progress: number
  showProgress: boolean
}

interface ModuleChoice {
  id: string
  name: string
  fullLabel: string
  depth: number
  hasChildren: boolean
}

interface ModuleGroupOption {
  key: string
  label: string
  isGroup: boolean
  options: ModuleChoice[]
}

interface TeamTotals {
  completed: number
  executed: number
  passed: number
  failed: number
  blocked: number
  passRate: number
}

interface ChartTheme {
  isDark: boolean
  text: string
  muted: string
  surface: string
  track: string
  ringTrack: string
  otherIncomplete: string
  gridLine: string
  axisLine: string
  hoverShadow: string
  tooltipBg: string
  tooltipBorder: string
}

interface TooltipCommon {
  backgroundColor: string
  borderColor: string
  borderWidth: number
  padding: number
  textStyle: { color: string; fontSize: number; fontFamily: string }
  extraCssText: string
  confine: boolean
  transitionDuration: number
}

type ChartKey = 'ring' | 'status' | 'trend' | 'tester' | 'module'

/* ============================== Constants ============================== */

const FONT_FAMILY = "Inter, -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, 'PingFang SC', 'Microsoft YaHei', sans-serif"
const COLOR_GREEN = '#10b981'
const COLOR_TEAL = '#14b8a6'
const COLOR_RED = '#ef4444'
const COLOR_AMBER = '#f59e0b'
const COLOR_ORANGE = '#f97316'
const COLOR_INDIGO = '#6366f1'
const COLOR_SLATE = '#94a3b8'

const PASS_KEY_SET = new Set<string>(['auto_passed', 'manual_passed'])
const STATUS_ORDER: string[] = ['auto_passed', 'manual_passed', 'blocked', 'failed', 'needs_retest', 'orchestrating', 'not_started']
const INCOMPLETE_ORDER: string[] = ['not_started', 'orchestrating', 'failed', 'blocked', 'needs_retest']
const STATUS_LABELS: Record<string, string> = {
  not_started: '未开始',
  orchestrating: '编排中',
  auto_passed: '自动化通过',
  manual_passed: '人工通过',
  blocked: '人工阻塞',
  failed: '失败',
  needs_retest: '需复测',
}
const STATUS_COLORS: Record<string, string> = {
  auto_passed: COLOR_GREEN,
  manual_passed: COLOR_TEAL,
  blocked: COLOR_AMBER,
  failed: COLOR_RED,
  needs_retest: COLOR_ORANGE,
  orchestrating: COLOR_INDIGO,
  not_started: COLOR_SLATE,
}
const PILL_CLASS_MAP: Record<string, string> = {
  auto_passed: 'is-auto-passed',
  manual_passed: 'is-manual-passed',
  orchestrating: 'is-orchestrating',
  not_started: 'is-not-started',
  failed: 'is-failed',
  blocked: 'is-blocked',
  needs_retest: 'is-needs-retest',
}
const WEEKDAY_LABELS = ['周日', '周一', '周二', '周三', '周四', '周五', '周六']

/* ============================== Pure helpers ============================== */

function toNumber(value: unknown, fallback = 0): number {
  if (typeof value === 'number') return Number.isFinite(value) ? value : fallback
  if (typeof value === 'string' && value.trim() !== '') {
    const parsed = Number(value)
    return Number.isFinite(parsed) ? parsed : fallback
  }
  return fallback
}

function toText(value: unknown, fallback = ''): string {
  if (typeof value === 'string') return value
  if (typeof value === 'number' || typeof value === 'boolean') return String(value)
  return fallback
}

function toBool(value: unknown): boolean {
  return value === true || value === 1 || value === 'true' || value === '1'
}

function toRecords(value: unknown): Record<string, unknown>[] {
  if (!Array.isArray(value)) return []
  return value.filter((item): item is Record<string, unknown> => Boolean(item) && typeof item === 'object' && !Array.isArray(item))
}

function toNumberMap(value: unknown): Record<string, number> {
  const out: Record<string, number> = {}
  if (value && typeof value === 'object' && !Array.isArray(value)) {
    Object.entries(value as Record<string, unknown>).forEach(([key, raw]) => {
      out[key] = toNumber(raw)
    })
  }
  return out
}

function toStringArray(value: unknown): string[] {
  if (!Array.isArray(value)) return []
  return value.filter((item): item is string => typeof item === 'string')
}

function statusLabel(key: string): string {
  return STATUS_LABELS[key] || key || '未开始'
}

function statusColor(key: string): string {
  return STATUS_COLORS[key] || COLOR_SLATE
}

function pad2(value: number): string {
  return value < 10 ? '0' + value : String(value)
}

function formatYmdDate(date: Date): string {
  return date.getFullYear() + '-' + pad2(date.getMonth() + 1) + '-' + pad2(date.getDate())
}

function parseYmdDate(ymd: string): Date | null {
  const text = String(ymd || '')
  const parts = text.split('-')
  if (parts.length !== 3) return null
  if (parts[0].length !== 4 || parts[1].length !== 2 || parts[2].length !== 2) return null
  const year = Number(parts[0])
  const month = Number(parts[1])
  const day = Number(parts[2])
  if (!Number.isFinite(year) || !Number.isFinite(month) || !Number.isFinite(day)) return null
  const date = new Date(year, month - 1, day)
  if (date.getFullYear() !== year || date.getMonth() !== month - 1 || date.getDate() !== day) return null
  return date
}

function addDays(ymd: string, delta: number): string {
  const date = parseYmdDate(ymd)
  if (!date) return ymd
  date.setDate(date.getDate() + delta)
  return formatYmdDate(date)
}

function getShanghaiToday(): string {
  try {
    const parts = new Intl.DateTimeFormat('en-US', {
      timeZone: 'Asia/Shanghai',
      year: 'numeric',
      month: '2-digit',
      day: '2-digit',
    }).formatToParts(new Date())
    let year = ''
    let month = ''
    let day = ''
    parts.forEach((part) => {
      if (part.type === 'year') year = part.value
      if (part.type === 'month') month = part.value
      if (part.type === 'day') day = part.value
    })
    if (year && month && day) return year + '-' + month + '-' + day
  } catch {
    // fall back to local date below
  }
  return formatYmdDate(new Date())
}

function weekdayOf(ymd: string): string {
  const date = parseYmdDate(ymd)
  return date ? WEEKDAY_LABELS[date.getDay()] : ''
}

function formatShortDate(ymd: string): string {
  return ymd && ymd.length >= 10 ? ymd.slice(5) : ymd || '—'
}

function formatShanghaiClock(iso: string): string {
  if (!iso) return '—'
  const date = new Date(iso)
  if (Number.isNaN(date.getTime())) return '—'
  try {
    const parts = new Intl.DateTimeFormat('en-GB', {
      timeZone: 'Asia/Shanghai',
      hour: '2-digit',
      minute: '2-digit',
      second: '2-digit',
      hour12: false,
    }).formatToParts(date)
    let hour = ''
    let minute = ''
    let second = ''
    parts.forEach((part) => {
      if (part.type === 'hour') hour = part.value
      if (part.type === 'minute') minute = part.value
      if (part.type === 'second') second = part.value
    })
    if (hour && minute && second) return hour + ':' + minute + ':' + second
  } catch {
    // fall back to local clock below
  }
  return pad2(date.getHours()) + ':' + pad2(date.getMinutes()) + ':' + pad2(date.getSeconds())
}

function formatRateNumber(value: number): string {
  if (!Number.isFinite(value)) return '0'
  return String(Math.round(value * 100) / 100)
}

function formatRateText(rate: number, denominator: number): string {
  if (!denominator || denominator <= 0 || !Number.isFinite(rate)) return '—'
  return formatRateNumber(rate) + '%'
}

function clampPercent(value: number): number {
  if (!Number.isFinite(value)) return 0
  return Math.max(0, Math.min(100, value))
}

function hashString(text: string): number {
  let hash = 0
  for (let index = 0; index < text.length; index += 1) {
    hash = (hash * 31 + text.charCodeAt(index)) % 1000003
  }
  return hash
}

function avatarToneClass(name: string): string {
  return 'avatar-tone-' + (hashString(name || '?') % 6)
}

function personInitial(name: string): string {
  const text = String(name || '').trim()
  if (!text) return '?'
  return text.charAt(0).toUpperCase()
}

function escapeHtml(value: string): string {
  return String(value == null ? '' : value)
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;')
    .replace(/'/g, '&#39;')
}

function dotHtml(color: string): string {
  return '<span style="display:inline-block;width:7px;height:7px;border-radius:50%;background:' + color + ';margin-right:6px;vertical-align:1px;"></span>'
}

function tooltipTitle(text: string): string {
  return '<div style="font-weight:700;font-size:12.5px;margin-bottom:5px;">' + escapeHtml(text) + '</div>'
}

function tooltipLine(label: string, value: string, color?: string): string {
  return (
    '<div style="display:flex;justify-content:space-between;gap:18px;line-height:1.8;font-size:12px;">' +
    '<span style="opacity:.78;">' + (color ? dotHtml(color) : '') + escapeHtml(label) + '</span>' +
    '<span style="font-weight:600;white-space:nowrap;">' + escapeHtml(value) + '</span>' +
    '</div>'
  )
}

function tooltipNote(text: string): string {
  return (
    '<div style="margin-top:5px;padding-top:5px;border-top:1px dashed rgba(148,163,184,.35);font-size:11px;opacity:.72;line-height:1.5;">' +
    escapeHtml(text) +
    '</div>'
  )
}

function extractErrorMessage(error: unknown, fallback = '加载测试日报失败，请稍后重试'): string {
  const err = error as { response?: { data?: { detail?: unknown } }; message?: string } | null
  const detail = err && err.response && err.response.data ? err.response.data.detail : undefined
  if (typeof detail === 'string' && detail.trim()) return detail
  if (Array.isArray(detail)) {
    const joined = detail
      .map((item) => {
        if (item && typeof item === 'object' && 'msg' in item) return String((item as { msg?: unknown }).msg || '')
        return String(item || '')
      })
      .filter(Boolean)
      .join('；')
    if (joined) return joined
  }
  if (detail && typeof detail === 'object' && 'message' in detail) {
    const message = String((detail as { message?: unknown }).message || '')
    if (message) return message
  }
  if (err && typeof err.message === 'string' && err.message.trim()) return err.message
  return fallback
}

function createEmptyMetrics(): ReportMetrics {
  return {
    total: 0,
    completed: 0,
    incomplete: 0,
    completion_rate: 0,
    incomplete_rate: 0,
    newly_completed: 0,
    status_counts: {},
    incomplete_breakdown: {},
    testers_count: 0,
  }
}

function buildStatusDistribution(counts: Record<string, number>, total: number): StatusCountItem[] {
  const items: StatusCountItem[] = []
  STATUS_ORDER.forEach((key) => {
    const count = counts[key] || 0
    if (count > 0) {
      items.push({
        key,
        label: statusLabel(key),
        count,
        percent: total > 0 ? Math.round((count / total) * 10000) / 100 : 0,
      })
    }
  })
  return items
}

function buildIncompleteComposition(counts: Record<string, number>, incomplete: number): StatusCountItem[] {
  return INCOMPLETE_ORDER.map((key) => {
    const count = counts[key] || 0
    return {
      key,
      label: statusLabel(key),
      count,
      percent: incomplete > 0 ? Math.round((count / incomplete) * 10000) / 100 : 0,
    }
  })
}

function normalizeReport(raw: unknown): DailyReport {
  const data = (raw && typeof raw === 'object' && !Array.isArray(raw) ? raw : {}) as Record<string, unknown>
  const metricsRaw = (data.metrics && typeof data.metrics === 'object' && !Array.isArray(data.metrics) ? data.metrics : {}) as Record<string, unknown>

  const moduleOptions: ModuleOptionItem[] = toRecords(data.module_options)
    .map((item) => ({
      id: toText(item.id),
      name: toText(item.name) || '未命名模块',
      parent_id: toText(item.parent_id) || null,
    }))
    .filter((item) => Boolean(item.id))

  const modules: ModuleReportRow[] = toRecords(data.modules).map((item) => {
    const rowTotal = toNumber(item.total)
    const rowCompleted = toNumber(item.completed)
    return {
      module_id: toText(item.module_id),
      name: toText(item.name) || '未分组',
      total: rowTotal,
      completed: rowCompleted,
      incomplete: toNumber(item.incomplete, Math.max(rowTotal - rowCompleted, 0)),
      blocked: toNumber(item.blocked),
      completion_rate: toNumber(item.completion_rate),
      parent_id: toText(item.parent_id) || null,
    }
  })

  if (!moduleOptions.length) {
    const seenModuleIds = new Set<string>()
    modules.forEach((row) => {
      if (row.module_id && !seenModuleIds.has(row.module_id)) {
        seenModuleIds.add(row.module_id)
        moduleOptions.push({ id: row.module_id, name: row.name, parent_id: row.parent_id })
      }
    })
  }

  const testers: TesterReportRow[] = toRecords(data.testers).map((item) => ({
    name: toText(item.name) || '未知',
    completed: toNumber(item.completed),
    executed: toNumber(item.executed),
    passed: toNumber(item.passed),
    failed: toNumber(item.failed),
    blocked: toNumber(item.blocked),
    pass_rate: toNumber(item.pass_rate),
    share: toNumber(item.share),
  }))

  const distributionRaw: StatusCountItem[] = toRecords(data.status_distribution)
    .map((item) => ({
      key: toText(item.key),
      label: toText(item.label) || statusLabel(toText(item.key)),
      count: toNumber(item.count),
      percent: toNumber(item.percent),
    }))
    .filter((item) => Boolean(item.key))

  const incompleteRaw: StatusCountItem[] = toRecords(data.incomplete_composition)
    .map((item) => ({
      key: toText(item.key),
      label: toText(item.label) || statusLabel(toText(item.key)),
      count: toNumber(item.count),
      percent: toNumber(item.percent),
    }))
    .filter((item) => Boolean(item.key))

  const total = toNumber(metricsRaw.total)
  const completed = toNumber(metricsRaw.completed)
  const incomplete = toNumber(metricsRaw.incomplete, Math.max(total - completed, 0))
  let statusCounts = toNumberMap(metricsRaw.status_counts)
  let incompleteBreakdown = toNumberMap(metricsRaw.incomplete_breakdown)

  const distribution = distributionRaw.length ? distributionRaw : buildStatusDistribution(statusCounts, total)
  const incompleteComposition = incompleteRaw.length ? incompleteRaw : buildIncompleteComposition(incompleteBreakdown, incomplete)

  if (!Object.keys(statusCounts).length && distribution.length) {
    statusCounts = {}
    distribution.forEach((item) => {
      statusCounts[item.key] = item.count
    })
  }
  if (!Object.keys(incompleteBreakdown).length && incompleteComposition.length) {
    incompleteBreakdown = {}
    incompleteComposition.forEach((item) => {
      incompleteBreakdown[item.key] = item.count
    })
  }

  const completionRateRaw = metricsRaw.completion_rate
  const incompleteRateRaw = metricsRaw.incomplete_rate
  const metrics: ReportMetrics = {
    total,
    completed,
    incomplete,
    completion_rate:
      completionRateRaw === undefined || completionRateRaw === null
        ? total > 0
          ? Math.round((completed / total) * 10000) / 100
          : 0
        : toNumber(completionRateRaw),
    incomplete_rate:
      incompleteRateRaw === undefined || incompleteRateRaw === null
        ? total > 0
          ? Math.round((incomplete / total) * 10000) / 100
          : 0
        : toNumber(incompleteRateRaw),
    newly_completed: toNumber(metricsRaw.newly_completed),
    status_counts: statusCounts,
    incomplete_breakdown: incompleteBreakdown,
    testers_count: toNumber(metricsRaw.testers_count, testers.length),
  }

  const optionNameById = new Map<string, string>()
  moduleOptions.forEach((item) => {
    if (item.id) optionNameById.set(item.id, item.name)
  })

  const cases: CaseReportRow[] = toRecords(data.cases)
    .map((item) => {
      const rawBucket = toText(item.bucket)
      const needsRetest = toBool(item.needs_retest) || rawBucket === 'needs_retest'
      const bucket = needsRetest ? 'needs_retest' : rawBucket || toText(item.status) || 'not_started'
      const rawCompleted = item.completed === undefined || item.completed === null ? PASS_KEY_SET.has(bucket) : toBool(item.completed)
      const moduleId = toText(item.module_id) || null
      return {
        id: toText(item.id),
        title: toText(item.title) || '未命名用例',
        module_id: moduleId,
        module_name: toText(item.module_name) || (moduleId ? optionNameById.get(moduleId) || '' : ''),
        priority: toText(item.priority),
        tags: toStringArray(item.tags),
        status: toText(item.status) || bucket,
        bucket,
        display_status: toText(item.display_status) || (needsRetest ? '需复测' : statusLabel(bucket)),
        needs_retest: needsRetest,
        completed: rawCompleted && !needsRetest,
        actor: toText(item.actor),
        cause:toText(item.cause),last_action: toText(item.last_action), action_type: toText(item.action_type),
        owner:toText(item.owner),bugs:toStringArray(item.bugs),
      }
    })
    .filter((item) => Boolean(item.id))

  const trend: TrendReportPoint[] = toRecords(data.trend)
    .map((item) => {
      const pointTotal = toNumber(item.total)
      const pointCompleted = toNumber(item.completed)
      return {
        date: toText(item.date),
        total: pointTotal,
        completed: pointCompleted,
        incomplete: toNumber(item.incomplete, Math.max(pointTotal - pointCompleted, 0)),
        completion_rate: toNumber(item.completion_rate),
        newly_completed: toNumber(item.newly_completed),
        status_counts: toNumberMap(item.status_counts),
      }
    })
    .filter((item) => Boolean(item.date))
    .sort((a, b) => a.date.localeCompare(b.date))

  let testerOptions = toStringArray(data.tester_options)
  if (!testerOptions.length) {
    const names = new Set<string>()
    testers.forEach((row) => {
      if (row.name) names.add(row.name)
    })
    cases.forEach((row) => {
      if (row.actor) names.add(row.actor)
    })
    testerOptions = Array.from(names).sort()
  }

  return {
    date: toText(data.date),
    today: toText(data.today),
    timezone: toText(data.timezone) || 'Asia/Shanghai',
    generated_at: toText(data.generated_at),
    simulations: Array.isArray(data.simulations) ? data.simulations : [],
    metrics,
    status_distribution: distribution,
    incomplete_composition: incompleteComposition,
    modules,
    testers,
    trend,
    cases,
    module_options: moduleOptions,
    tester_options: testerOptions,
  }
}

/* ============================== State ============================== */

const router = useRouter()
const appStore = useAppStore()

const initialToday = getShanghaiToday()
const selectedDate = ref(initialToday)
const serverToday = ref('')
const moduleFilter = ref('')
const testerFilter = ref('')
const report = ref<DailyReport | null>(null)
const loading = ref(false)
const error = ref('')
const caliberVisible = ref(false)

let requestSeq = 0

/* ============================== Base computed ============================== */

const hasProject = computed(() => Boolean(appStore.currentProjectId))
const maxDate = computed(() => serverToday.value || getShanghaiToday())
const minDate = computed(() => addDays(maxDate.value, -3650))
const isToday = computed(() => selectedDate.value === maxDate.value)
const hasActiveFilters = computed(() => Boolean(moduleFilter.value || testerFilter.value))
const showErrorCard = computed(() => !report.value && !loading.value && Boolean(error.value) && hasProject.value)

const currentProjectName = computed(() => {
  const projects = appStore.projects || []
  const current = projects.find((item) => item.id === appStore.currentProjectId)
  if (current) return current.name
  return appStore.currentProjectId ? '项目 #' + appStore.currentProjectId : '未选择项目'
})

const selectedDateLabel = computed(() => {
  const weekday = weekdayOf(selectedDate.value)
  const base = selectedDate.value + (weekday ? ' ' + weekday : '')
  return isToday.value ? base + ' · 今天' : base
})

const metrics = computed<ReportMetrics>(() => (report.value ? report.value.metrics : createEmptyMetrics()))
const hasTotal = computed(() => metrics.value.total > 0)
const caseRows = computed<CaseReportRow[]>(() => (report.value ? report.value.cases : []))
const testersData = computed<TesterReportRow[]>(() => (report.value ? report.value.testers : []))
const trendData = computed<TrendReportPoint[]>(() => (report.value ? report.value.trend : []))
const allModules = computed<ModuleReportRow[]>(() => (report.value ? report.value.modules : []))

const completionRateText = computed(() => formatRateText(metrics.value.completion_rate, metrics.value.total))
const incompleteRateText = computed(() => formatRateText(metrics.value.incomplete_rate, metrics.value.total))
const generatedTimeText = computed(() => (report.value ? formatShanghaiClock(report.value.generated_at) : '—'))

const statusItems = computed<StatusCountItem[]>(() => {
  const raw = report.value ? report.value.status_distribution : []
  const order = new Map<string, number>()
  STATUS_ORDER.forEach((key, index) => order.set(key, index))
  return raw
    .filter((item) => item.count > 0)
    .slice()
    .sort((a, b) => (order.has(a.key) ? order.get(a.key) as number : 99) - (order.has(b.key) ? order.get(b.key) as number : 99))
})

const passStatusItems = computed<StatusCountItem[]>(() => statusItems.value.filter((item) => PASS_KEY_SET.has(item.key)))
const openStatusItems = computed<StatusCountItem[]>(() => statusItems.value.filter((item) => !PASS_KEY_SET.has(item.key)))

const incompleteItems = computed<StatusCountItem[]>(() => {
  const raw = report.value ? report.value.incomplete_composition : []
  const order = new Map<string, number>()
  INCOMPLETE_ORDER.forEach((key, index) => order.set(key, index))
  return raw
    .slice()
    .sort((a, b) => (order.has(a.key) ? order.get(a.key) as number : 99) - (order.has(b.key) ? order.get(b.key) as number : 99))
})

const needsRetestCount = computed(() => caseRows.value.filter((row) => row.bucket === 'needs_retest').length)

function buildModuleLabel(moduleId: string | null | undefined, fallbackName: string): string {
  if (!moduleId) return fallbackName || '未分组'
  const options = report.value ? report.value.module_options : []
  const byId = new Map<string, ModuleOptionItem>()
  options.forEach((item) => {
    if (item.id) byId.set(item.id, item)
  })
  const names: string[] = []
  const visited = new Set<string>()
  let current: string | null | undefined = moduleId
  while (current && !visited.has(current)) {
    visited.add(current)
    const node = byId.get(current)
    if (!node) break
    names.unshift(node.name)
    current = node.parent_id
  }
  if (!names.length) return fallbackName || moduleId
  return names.join(' / ')
}

const moduleRows = computed<ModuleDisplayRow[]>(() =>
  allModules.value
    .map((row, index) => ({
      ...row,
      path: buildModuleLabel(row.module_id, row.name),
      other: Math.max(row.incomplete - row.blocked, 0),
      order: index,
    }))
    .sort((a, b) => b.incomplete - a.incomplete || b.total - a.total || a.order - b.order),
)

const moduleSummary = computed(() => {
  const rows = moduleRows.value
  const allDone = rows.filter((row) => row.incomplete === 0).length
  return { count: rows.length, allDone, pending: rows.length - allDone }
})

const teamTotals = computed<TeamTotals>(() => {
  let completed = 0
  let executed = 0
  let passed = 0
  let failed = 0
  let blocked = 0
  testersData.value.forEach((row) => {
    completed += row.completed
    executed += row.executed
    passed += row.passed
    failed += row.failed
    blocked += row.blocked
  })
  return {
    completed,
    executed,
    passed,
    failed,
    blocked,
    passRate: executed > 0 ? (passed / executed) * 100 : 0,
  }
})

const teamPassRateText = computed(() => (teamTotals.value.executed > 0 ? formatRateText(teamTotals.value.passRate, teamTotals.value.executed) : '—'))
const exportOpen=ref(false),exporting=ref(false)
const exportScope=computed(()=> (moduleRows.value.find(m=>m.module_id===moduleFilter.value)?.path || moduleFilter.value || '全部模块')+' · '+(testerFilter.value||'全部人员'))
async function exportDaily(print:boolean){
 const r=report.value
 if(!r||loading.value||error.value||exporting.value)return
 const title='QA日报_'+currentProjectName.value+'_'+r.date
 const head=['用例编号','标题','模块路径','优先级','状态','负责人','操作人','自动执行时间','人工标记时间','关联缺陷','异常归因']
 const paths=new Map(moduleRows.value.map(m=>[m.module_id,m.path]))
 const detail=(c:CaseReportRow)=>[c.id,c.title,paths.get(c.module_id||'')||c.module_name,c.priority,c.display_status,c.owner,c.actor,c.action_type==='auto'?c.last_action:'',c.action_type==='manual'?c.last_action:'',c.bugs.join('、'),c.cause]
 const sheets:Sheet[]=[
  ['日报概览',[['项目','日期','筛选','应测','已完成','未完成','完成率','新增完成','数据口径'],[currentProjectName.value,r.date,exportScope.value,r.metrics.total,r.metrics.completed,r.metrics.incomplete,completionRateText.value,r.metrics.newly_completed,'上海时间 · 排除模拟记录']]],
  ['七日趋势',[['日期','应测','已完成','未完成','新增完成','完成率'],...r.trend.map(t=>[t.date,t.total,t.completed,t.incomplete,t.newly_completed,formatRateText(t.completion_rate,t.total)])]],
  ['模块统计',[['模块','应测','完成','未完成','阻塞','完成率'],...moduleRows.value.map(m=>[m.path,m.total,m.completed,m.incomplete,m.blocked,formatRateText(m.completion_rate,m.total)])]],
  ['人员产出',[['操作人','执行','通过','失败','阻塞','完成'],...r.testers.map(t=>[t.name,t.executed,t.passed,t.failed,t.blocked,t.completed])]],
  ['异常与缺陷',[head,...r.cases.filter(c=>['failed','blocked','needs_retest'].includes(c.bucket)||c.bugs.length).map(detail)]],
  ['用例明细',[head,...r.cases.map(detail)]]
 ]
 exporting.value=true
 try{
  if(print)printReport(title,sheets)
  else await downloadBook(title,sheets)
  exportOpen.value=false
 }catch(e){ElMessage.error('导出失败，请确认浏览器允许弹窗和下载后重试')}
 finally{exporting.value=false}
}
const trendHasData = computed(() => trendData.value.some((point) => point.total > 0 || point.completed > 0 || point.newly_completed > 0))

const trendRangeText = computed(() => {
  const rows = trendData.value
  if (!rows.length) return '近 7 天'
  return formatShortDate(rows[0].date) + ' – ' + formatShortDate(rows[rows.length - 1].date)
})

const trendSubtitle = computed(() => {
  return '以所选日期为终点（' + trendRangeText.value + '）· 柱为每日新增完成，双线为完成率与剩余未完成'
})

const moduleSubtitle = computed(() => {
  if (!moduleRows.value.length) return '按模块统计应测、已完成、未完成与人工阻塞'
  return '涉及 ' + moduleSummary.value.count + ' 个模块 · ' + moduleSummary.value.allDone + ' 个已全部完成 · 按未完成数降序'
})

const testerSubtitle = computed(() => '按实际执行人 / 标记人归属 · 统计所选日期 ' + selectedDate.value + ' 的完成与执行质量')

const otherIncompleteColor = computed(() => (appStore.isDark ? '#475569' : '#cbd5e1'))
const moduleChartHeight = computed(() => Math.max(220, moduleRows.value.length * 34 + 58))
const testerChartHeight = computed(() => Math.max(140, testersData.value.length * 48 + 46))

const emptyHint = computed(() => {
  if (hasActiveFilters.value) return '可调整模块或人员筛选，或重置筛选查看全部用例。'
  if (!isToday.value) return '所选日期暂无应测用例，可能早于用例创建时间；可回到今天查看实时进度。'
  return '当前项目尚未创建 V3 测试用例。前往用例库新建并编排首个用例后，日报会自动生成。'
})

const summarySentence = computed(() => {
  const data = report.value
  if (!data) return ''
  const m = data.metrics
  const dateText = data.date || selectedDate.value
  const scopeSuffix = hasActiveFilters.value ? '（当前筛选）' : ''
  if (m.total <= 0) {
    if (hasActiveFilters.value) return dateText + scopeSuffix + '：暂无应测用例，请调整模块或人员筛选。'
    if (dateText !== maxDate.value) return dateText + scopeSuffix + '：暂无应测用例，可回到今天或切换日期回看。'
    return dateText + scopeSuffix + '：暂无应测用例，项目尚未建立 V3 测试用例。'
  }
  const blocked = toNumber(m.incomplete_breakdown.blocked)
  const isCurrentDay = dateText === maxDate.value
  const newLabel = isCurrentDay ? '今日新增完成' : '当日新增完成'
  const contributors = data.testers.filter((row) => row.completed > 0).map((row) => row.name + ' ' + row.completed)
  let newPart = newLabel + ' ' + m.newly_completed
  if (m.newly_completed > 0 && contributors.length) {
    const shown = contributors.slice(0, 4).join('、')
    newPart += '（' + shown + (contributors.length > 4 ? ' 等' : '') + '）'
  }
  return (
    dateText + scopeSuffix + '：应测 ' + m.total + '，已完成 ' + m.completed + '，未完成 ' + m.incomplete +
    '（含人工阻塞 ' + blocked + '），完成率 ' + formatRateText(m.completion_rate, m.total) + '；' + newPart + '。'
  )
})

const metricCards = computed<MetricCard[]>(() => {
  const m = metrics.value
  const hasData = m.total > 0
  const currentDay = isToday.value
  return [
    {
      key: 'total',
      label: '应测',
      value: String(m.total),
      suffix: '个',
      sub: '当前筛选范围内的正式用例',
      tone: 'indigo',
      icon: Tickets,
      progress: 0,
      showProgress: false,
    },
    {
      key: 'completed',
      label: '已完成',
      value: String(m.completed),
      suffix: '个',
      sub: '自动化通过 + 人工通过',
      tone: 'green',
      icon: CircleCheck,
      progress: 0,
      showProgress: false,
    },
    {
      key: 'incomplete',
      label: '未完成',
      value: String(m.incomplete),
      suffix: '个',
      sub: '人工阻塞 / 需复测等不计完成',
      tone: 'amber',
      icon: Clock,
      progress: 0,
      showProgress: false,
    },
    {
      key: 'rate',
      label: '完成率',
      value: hasData ? formatRateNumber(m.completion_rate) : '—',
      suffix: hasData ? '%' : '',
      sub: hasData ? m.completed + ' / ' + m.total + ' · 已完成 ÷ 应测' : '应测为 0 时显示 —',
      tone: 'green',
      icon: TrendCharts,
      progress: hasData ? clampPercent(m.completion_rate) : 0,
      showProgress: hasData,
    },
    {
      key: 'incomplete_rate',
      label: '未完成占比',
      value: hasData ? formatRateNumber(m.incomplete_rate) : '—',
      suffix: hasData ? '%' : '',
      sub: hasData ? m.incomplete + ' / ' + m.total + ' · 未完成 ÷ 应测' : '应测为 0 时显示 —',
      tone: 'orange',
      icon: PieChart,
      progress: hasData ? clampPercent(m.incomplete_rate) : 0,
      showProgress: hasData,
    },
    {
      key: 'newly',
      label: currentDay ? '今日新增完成' : '当日新增完成',
      value: String(m.newly_completed),
      suffix: '个',
      sub: '当日通过并计入完成的用例',
      tone: 'sky',
      icon: DataLine,
      progress: 0,
      showProgress: false,
    },
  ]
})

const moduleGroups = computed<ModuleGroupOption[]>(() => {
  const options = report.value ? report.value.module_options : []
  const byId = new Map<string, ModuleOptionItem>()
  options.forEach((item) => {
    if (item.id) byId.set(item.id, item)
  })
  const children = new Map<string, ModuleOptionItem[]>()
  const roots: ModuleOptionItem[] = []
  options.forEach((item) => {
    if (!item.id) return
    if (item.parent_id && byId.has(item.parent_id) && item.parent_id !== item.id) {
      const list = children.get(item.parent_id) || []
      list.push(item)
      children.set(item.parent_id, list)
    } else {
      roots.push(item)
    }
  })
  const seen = new Set<string>()
  const walk = (node: ModuleOptionItem, depth: number, parentLabel: string): ModuleChoice[] => {
    if (seen.has(node.id)) return []
    seen.add(node.id)
    const fullLabel = parentLabel ? parentLabel + ' / ' + node.name : node.name
    const kids = (children.get(node.id) || []).filter((kid) => !seen.has(kid.id))
    const result: ModuleChoice[] = [
      { id: node.id, name: node.name, fullLabel, depth, hasChildren: kids.length > 0 },
    ]
    kids.forEach((kid) => {
      result.push(...walk(kid, depth + 1, fullLabel))
    })
    return result
  }
  const groups: ModuleGroupOption[] = []
  roots.forEach((root) => {
    const choices = walk(root, 0, '')
    if (!choices.length) return
    const hasChildren = choices.length > 1
    choices[0].hasChildren = hasChildren
    if (hasChildren) {
      choices[0].fullLabel = choices[0].name + '（含子模块）'
      groups.push({ key: 'group-' + root.id, label: root.name, isGroup: true, options: choices })
    } else {
      groups.push({ key: 'leaf-' + root.id, label: root.name, isGroup: false, options: choices })
    }
  })
  options.forEach((item) => {
    if (item.id && !seen.has(item.id)) {
      seen.add(item.id)
      groups.push({
        key: 'orphan-' + item.id,
        label: item.name,
        isGroup: false,
        options: [{ id: item.id, name: item.name, fullLabel: item.name, depth: 0, hasChildren: false }],
      })
    }
  })
  if (moduleFilter.value && !byId.has(moduleFilter.value)) {
    groups.push({
      key: 'selected-fallback',
      label: '当前筛选',
      isGroup: false,
      options: [{ id: moduleFilter.value, name: '当前筛选模块', fullLabel: '当前筛选模块', depth: 0, hasChildren: false }],
    })
  }
  return groups
})

const testerChoices = computed<string[]>(() => {
  const list = report.value ? report.value.tester_options.slice() : []
  if (testerFilter.value && !list.includes(testerFilter.value)) list.push(testerFilter.value)
  return list
})

/* ============================== Template helpers ============================== */

function caseModuleLabel(row: CaseReportRow): string {
  return buildModuleLabel(row.module_id, row.module_name || '未分组')
}

function caseStatusLabel(row: CaseReportRow): string {
  if (row.bucket === 'needs_retest') return '需复测'
  return row.display_status || statusLabel(row.bucket)
}

function statusPillClass(row: CaseReportRow): string {
  const bucket = row.needs_retest ? 'needs_retest' : row.bucket
  return PILL_CLASS_MAP[bucket] || 'is-not-started'
}

function priorityClass(priority: string): string {
  if (priority === 'P0') return 'p0'
  if (priority === 'P1') return 'p1'
  return 'p2'
}

function formatShare(row: TesterReportRow): string {
  if (teamTotals.value.completed <= 0) return '—'
  return formatRateText(row.share, teamTotals.value.completed)
}

function shareWidth(row: TesterReportRow): string {
  if (teamTotals.value.completed <= 0) return '0%'
  return clampPercent(row.share) + '%'
}

function formatPassRate(row: TesterReportRow): string {
  if (row.executed <= 0) return '—'
  return formatRateText(row.pass_rate, row.executed)
}

function passRateToneClass(row: TesterReportRow): string {
  if (row.executed <= 0) return 'is-muted'
  if (row.pass_rate >= 90) return 'is-good'
  if (row.pass_rate >= 70) return 'is-warn'
  return 'is-bad'
}

const ringAriaLabel = computed(() => {
  const m = metrics.value
  return '完成进度环形图：应测 ' + m.total + ' 个，已完成 ' + m.completed + ' 个，完成率 ' + completionRateText.value
})

const statusAriaLabel = computed(() => {
  const parts = statusItems.value.map((item) => item.label + ' ' + item.count + ' 个，占 ' + formatRateNumber(item.percent) + '%')
  return '结果状态分布：' + (parts.length ? parts.join('；') : '暂无数据')
})

const trendAriaLabel = computed(() => {
  const parts = trendData.value.map((point) => {
    return point.date + ' 完成率 ' + formatRateText(point.completion_rate, point.total) + '，新增完成 ' + point.newly_completed + '，剩余未完成 ' + point.incomplete
  })
  return '近 7 天进度趋势与燃尽：' + (parts.length ? parts.join('；') : '暂无数据')
})

const testerAriaLabel = computed(() => {
  const parts = testersData.value.map((row) => {
    return row.name + ' 完成 ' + row.completed + ' 个，占团队 ' + formatRateText(row.share, teamTotals.value.completed) + '，执行通过率 ' + formatRateText(row.pass_rate, row.executed)
  })
  return '测试人员每日完成与执行质量：' + (parts.length ? parts.join('；') : '暂无数据')
})

const moduleAriaLabel = computed(() => {
  const parts = moduleRows.value.map((row) => row.path + ' 应测 ' + row.total + ' 个，完成率 ' + formatRateText(row.completion_rate, row.total))
  return '模块完成分布：' + (parts.length ? parts.join('；') : '暂无数据')
})

/* ============================== Event handlers ============================== */

function isFutureDate(time: Date): boolean {
  return formatYmdDate(time) > maxDate.value
}

function stepDate(delta: number): void {
  if (!hasProject.value) return
  const current = selectedDate.value || maxDate.value
  let next = addDays(current, delta)
  if (next > maxDate.value) next = maxDate.value
  if (next < minDate.value) next = minDate.value
  if (next && next !== selectedDate.value) selectedDate.value = next
}

function goToday(): void {
  if (!hasProject.value) return
  const today = maxDate.value
  if (selectedDate.value !== today) selectedDate.value = today
}

function resetFilters(): void {
  moduleFilter.value = ''
  testerFilter.value = ''
}

function openCase(row: CaseReportRow): void {
  void router.push('/test-cases/' + row.id)
}

function refreshReport(): void {
  if (!appStore.currentProjectId) return
  void loadReport(true)
}

/* ============================== Data loading ============================== */

async function loadReport(manual = false): Promise<void> {
  const pid = appStore.currentProjectId
  const seq = ++requestSeq
  if (!pid) {
    loading.value = false
    error.value = ''
    report.value = null
    return
  }
  loading.value = true
  error.value = ''
  const params: { date?: string; module_id?: string; tester?: string } = {}
  const dateValue = selectedDate.value || maxDate.value
  if (dateValue) params.date = dateValue
  if (moduleFilter.value) params.module_id = moduleFilter.value
  if (testerFilter.value) params.tester = testerFilter.value
  try {
    const res = await api.getV3Report(pid, params)
    if (seq !== requestSeq || appStore.currentProjectId !== pid) return
    const normalized = normalizeReport(res.data)
    report.value = normalized
    if (normalized.today) serverToday.value = normalized.today
    await nextTick()
    if (seq !== requestSeq) return
    renderAllCharts()
    if (manual) ElMessage.success('日报数据已刷新')
  } catch (err) {
    if (seq !== requestSeq) return
    error.value = extractErrorMessage(err)
  } finally {
    if (seq === requestSeq) loading.value = false
  }
}

watch(
  () => [appStore.currentProjectId, selectedDate.value, moduleFilter.value, testerFilter.value] as const,
  (next, prev) => {
    const pid = next[0]
    const date = next[1]
    const mod = next[2]
    const tester = next[3]
    const prevPid = prev ? prev[0] : null
    const projectChanged = prev !== undefined && pid !== prevPid
    if (projectChanged) {
      report.value = null
      error.value = ''
      disposeCharts()
      serverToday.value = ''
      const today = getShanghaiToday()
      const resetNeeded = date !== today || mod !== '' || tester !== ''
      selectedDate.value = today
      moduleFilter.value = ''
      testerFilter.value = ''
      if (!resetNeeded) void loadReport()
      return
    }
    void loadReport()
  },
  { immediate: true },
)

/* ============================== Charts ============================== */

const ringChartRef = ref<HTMLElement | null>(null)
const statusChartRef = ref<HTMLElement | null>(null)
const trendChartRef = ref<HTMLElement | null>(null)
const testerChartRef = ref<HTMLElement | null>(null)
const moduleChartRef = ref<HTMLElement | null>(null)

const chartRefs: Record<ChartKey, Ref<HTMLElement | null>> = {
  ring: ringChartRef,
  status: statusChartRef,
  trend: trendChartRef,
  tester: testerChartRef,
  module: moduleChartRef,
}

const chartInstances: Partial<Record<ChartKey, echarts.ECharts>> = {}
let resizeObserver: ResizeObserver | null = null
let resizeFrame = 0

function handleResize(): void {
  if (resizeFrame) cancelAnimationFrame(resizeFrame)
  resizeFrame = requestAnimationFrame(() => {
    resizeFrame = 0
    ;(Object.keys(chartInstances) as ChartKey[]).forEach((key) => {
      const chart = chartInstances[key]
      if (chart && !chart.isDisposed()) chart.resize()
    })
  })
}

function ensureResizeObserver(): void {
  if (resizeObserver || typeof ResizeObserver === 'undefined') return
  resizeObserver = new ResizeObserver(handleResize)
}

function ensureChart(key: ChartKey): echarts.ECharts | null {
  const el = chartRefs[key].value
  const existing = chartInstances[key]
  if (!el) {
    if (existing) {
      if (resizeObserver) resizeObserver.unobserve(existing.getDom())
      if (!existing.isDisposed()) existing.dispose()
      delete chartInstances[key]
    }
    return null
  }
  if (existing && (existing.isDisposed() || existing.getDom() !== el)) {
    if (resizeObserver) resizeObserver.unobserve(existing.getDom())
    if (!existing.isDisposed()) existing.dispose()
    delete chartInstances[key]
  }
  let chart = chartInstances[key]
  if (!chart) {
    chart = echarts.init(el)
    chartInstances[key] = chart
    ensureResizeObserver()
    if (resizeObserver) resizeObserver.observe(el)
  }
  return chart
}

function disposeCharts(): void {
  ;(Object.keys(chartInstances) as ChartKey[]).forEach((key) => {
    const chart = chartInstances[key]
    if (chart && resizeObserver) resizeObserver.unobserve(chart.getDom())
    if (chart && !chart.isDisposed()) chart.dispose()
    delete chartInstances[key]
  })
}

function getChartTheme(): ChartTheme {
  const isDark = appStore.isDark
  return {
    isDark,
    text: isDark ? '#f1f5f9' : '#0f172a',
    muted: isDark ? '#94a3b8' : '#64748b',
    surface: isDark ? '#111827' : '#ffffff',
    track: isDark ? 'rgba(148,163,184,0.16)' : '#eef2f7',
    ringTrack: isDark ? '#334155' : '#e2e8f0',
    otherIncomplete: isDark ? '#475569' : '#cbd5e1',
    gridLine: isDark ? 'rgba(148,163,184,0.14)' : 'rgba(148,163,184,0.22)',
    axisLine: isDark ? 'rgba(148,163,184,0.3)' : 'rgba(148,163,184,0.4)',
    hoverShadow: isDark ? 'rgba(148,163,184,0.08)' : 'rgba(99,102,241,0.06)',
    tooltipBg: isDark ? '#0f172a' : '#ffffff',
    tooltipBorder: isDark ? 'rgba(148,163,184,0.3)' : 'rgba(148,163,184,0.35)',
  }
}

function tooltipCommon(t: ChartTheme): TooltipCommon {
  return {
    backgroundColor: t.tooltipBg,
    borderColor: t.tooltipBorder,
    borderWidth: 1,
    padding: 10,
    textStyle: { color: t.text, fontSize: 12, fontFamily: FONT_FAMILY },
    extraCssText: 'border-radius: 12px; box-shadow: 0 12px 32px -8px ' + (t.isDark ? 'rgba(0,0,0,0.65)' : 'rgba(15,23,42,0.18)') + ';',
    confine: true,
    transitionDuration: 0,
  }
}

function buildRingOption(): echarts.EChartsOption | null {
  const data = report.value
  if (!data || data.metrics.total <= 0) return null
  const t = getChartTheme()
  const m = data.metrics
  const total = m.total
  return {
    animationDuration: 500,
    animationEasing: 'cubicOut',
    title: {
      text: formatRateText(m.completion_rate, total),
      subtext: '完成率 · ' + m.completed + ' / ' + total,
      left: 'center',
      top: 'center',
      itemGap: 6,
      textStyle: { color: t.text, fontSize: 25, fontWeight: 700, fontFamily: FONT_FAMILY },
      subtextStyle: { color: t.muted, fontSize: 11, fontWeight: 500, fontFamily: FONT_FAMILY },
    },
    tooltip: {
      ...tooltipCommon(t),
      trigger: 'item',
      formatter: (params: any) => {
        const value = toNumber(params && params.value)
        const isCompleted = toNumber(params && params.dataIndex) === 0
        const label = isCompleted ? '已完成' : '未完成'
        const color = isCompleted ? COLOR_GREEN : COLOR_SLATE
        const percent = total > 0 ? Math.round((value / total) * 10000) / 100 : 0
        const note = isCompleted ? '已完成 = 自动化通过 + 人工通过' : '未完成 = 应测 − 已完成；人工阻塞、需复测不计完成'
        return tooltipTitle(label) + tooltipLine('用例数', value + ' 个', color) + tooltipLine('占应测', formatRateNumber(percent) + '%') + tooltipNote(note)
      },
    },
    series: [
      {
        name: '完成进度',
        type: 'pie',
        radius: ['68%', '88%'],
        center: ['50%', '50%'],
        startAngle: 90,
        selectedMode: false,
        avoidLabelOverlap: false,
        label: { show: false },
        labelLine: { show: false },
        emphasis: { scale: true, scaleSize: 4 },
        itemStyle: { borderColor: t.surface, borderWidth: 3, borderRadius: 6 },
        data: [
          { value: m.completed, name: '已完成', itemStyle: { color: COLOR_GREEN } },
          { value: m.incomplete, name: '未完成', itemStyle: { color: t.ringTrack } },
        ],
      },
    ],
  }
}

function buildStatusOption(): echarts.EChartsOption | null {
  const data = report.value
  if (!data || data.metrics.total <= 0) return null
  const items = statusItems.value
  if (!items.length) return null
  const t = getChartTheme()
  const total = data.metrics.total
  const series: echarts.SeriesOption[] = items.map((item) => ({
    name: item.label,
    type: 'bar',
    stack: 'status',
    barWidth: 22,
    emphasis: { focus: 'series' },
    itemStyle: { color: statusColor(item.key), borderColor: t.surface, borderWidth: 2, borderRadius: 5 },
    data: [item.count],
  }))
  return {
    animationDuration: 400,
    tooltip: {
      ...tooltipCommon(t),
      trigger: 'item',
      formatter: (params: any) => {
        const item = items[toNumber(params && params.seriesIndex)]
        if (!item) return ''
        const hint = PASS_KEY_SET.has(item.key)
          ? '计入已完成'
          : item.key === 'blocked' || item.key === 'needs_retest'
            ? '不计入完成'
            : '计入未完成'
        return (
          tooltipTitle(item.label) +
          tooltipLine('用例数', item.count + ' 个', statusColor(item.key)) +
          tooltipLine('占应测', formatRateNumber(item.percent) + '%') +
          tooltipNote(hint)
        )
      },
    },
    grid: { left: 0, right: 0, top: 8, bottom: 8, containLabel: false },
    xAxis: { type: 'value', max: total > 0 ? total : 1, show: false },
    yAxis: { type: 'category', data: ['结果状态'], show: false },
    series,
  }
}

function buildTrendOption(): echarts.EChartsOption | null {
  const data = report.value
  const rows = trendData.value
  if (!data || !trendHasData.value || !rows.length) return null
  const t = getChartTheme()
  const labels = rows.map((row) => (row.date ? row.date.slice(5) : ''))
  const maxCount = rows.reduce((acc, row) => Math.max(acc, row.total, row.newly_completed, row.incomplete), 0)
  const countMax = Math.max(4, Math.ceil(Math.max(maxCount, 1) / 4) * 4)
  const barTop = t.isDark ? '#818cf8' : '#6366f1'
  const barBottom = t.isDark ? '#4f46e5' : '#a5b4fc'
  return {
    animationDuration: 500,
    animationEasing: 'cubicOut',
    tooltip: {
      ...tooltipCommon(t),
      trigger: 'axis',
      axisPointer: { type: 'shadow', shadowStyle: { color: t.hoverShadow } },
      formatter: (params: any) => {
        const list = Array.isArray(params) ? params : [params]
        const first = list.length ? list[0] : null
        const row = rows[toNumber(first && first.dataIndex, -1)]
        if (!row) return ''
        const counts = row.status_counts || {}
        const lines: string[] = []
        lines.push(tooltipTitle(row.date + ' ' + weekdayOf(row.date)))
        lines.push(tooltipLine('应测', row.total + ' 个'))
        lines.push(tooltipLine('已完成', row.completed + ' 个', COLOR_GREEN))
        lines.push(tooltipLine('未完成', row.incomplete + ' 个', COLOR_AMBER))
        lines.push(tooltipLine('完成率', formatRateText(row.completion_rate, row.total)))
        lines.push(tooltipLine('新增完成', row.newly_completed + ' 个', COLOR_INDIGO))
        lines.push(tooltipLine('失败', toNumber(counts.failed) + ' 个', COLOR_RED))
        lines.push(tooltipLine('人工阻塞', toNumber(counts.blocked) + ' 个', COLOR_AMBER))
        lines.push(tooltipLine('需复测', toNumber(counts.needs_retest) + ' 个', COLOR_ORANGE))
        return lines.join('')
      },
    },
    legend: {
      show: true,
      top: 0,
      right: 0,
      itemWidth: 14,
      itemHeight: 8,
      itemGap: 14,
      textStyle: { color: t.muted, fontSize: 11.5, fontFamily: FONT_FAMILY },
      data: ['新增完成', '完成率', '剩余未完成'],
    },
    grid: { left: 42, right: 46, top: 42, bottom: 28 },
    xAxis: {
      type: 'category',
      boundaryGap: true,
      data: labels,
      axisTick: { show: false },
      axisLine: { lineStyle: { color: t.axisLine } },
      axisLabel: {
        color: t.muted,
        fontSize: 11,
        margin: 12,
        formatter: (value: string, index: number) => (index === rows.length - 1 ? '{sel|' + value + '}' : value),
        rich: {
          sel: { color: t.text, fontWeight: 700, fontSize: 11, fontFamily: FONT_FAMILY },
        },
      },
    },
    yAxis: [
      {
        type: 'value',
        min: 0,
        max: countMax,
        minInterval: 1,
        splitNumber: 4,
        axisLabel: {
          color: t.muted,
          fontSize: 10.5,
          formatter: (value: any) => (Number.isInteger(Number(value)) ? String(value) : ''),
        },
        splitLine: { lineStyle: { color: t.gridLine, type: 'dashed' } },
        axisLine: { show: false },
        axisTick: { show: false },
      },
      {
        type: 'value',
        min: 0,
        max: 100,
        interval: 25,
        axisLabel: { color: t.muted, fontSize: 10.5, formatter: '{value}%' },
        splitLine: { show: false },
        axisLine: { show: false },
        axisTick: { show: false },
      },
    ],
    series: [
      {
        name: '新增完成',
        type: 'bar',
        yAxisIndex: 0,
        barMaxWidth: 22,
        z: 2,
        itemStyle: {
          borderRadius: [5, 5, 0, 0],
          color: new echarts.graphic.LinearGradient(0, 0, 0, 1, [
            { offset: 0, color: barTop },
            { offset: 1, color: barBottom },
          ]),
        },
        emphasis: { itemStyle: { color: barTop } },
        data: rows.map((row) => row.newly_completed),
      },
      {
        name: '完成率',
        type: 'line',
        yAxisIndex: 1,
        smooth: 0.35,
        symbol: 'circle',
        symbolSize: 7,
        showSymbol: true,
        z: 4,
        lineStyle: { width: 2.5, color: COLOR_GREEN },
        itemStyle: { color: COLOR_GREEN, borderColor: t.surface, borderWidth: 2 },
        emphasis: { focus: 'series', scale: 1.4 },
        areaStyle: {
          color: new echarts.graphic.LinearGradient(0, 0, 0, 1, [
            { offset: 0, color: t.isDark ? 'rgba(16,185,129,0.22)' : 'rgba(16,185,129,0.14)' },
            { offset: 1, color: 'rgba(16,185,129,0)' },
          ]),
        },
        data: rows.map((row) => row.completion_rate),
      },
      {
        name: '剩余未完成',
        type: 'line',
        yAxisIndex: 0,
        smooth: 0.35,
        symbol: 'circle',
        symbolSize: 6,
        z: 3,
        lineStyle: { width: 2, type: 'dashed', color: t.isDark ? '#fbbf24' : COLOR_AMBER },
        itemStyle: { color: t.isDark ? '#fbbf24' : COLOR_AMBER, borderColor: t.surface, borderWidth: 2 },
        emphasis: { focus: 'series', scale: 1.4 },
        data: rows.map((row) => row.incomplete),
      },
    ],
  }
}

function buildTesterOption(): echarts.EChartsOption | null {
  const rows = testersData.value
  if (!rows.length) return null
  const t = getChartTheme()
  const totals = teamTotals.value
  const totalsPerTester = rows.map((row) => Math.max(row.completed, 0) + Math.max(row.failed, 0) + Math.max(row.blocked, 0))
  const xMax = Math.max(1, ...totalsPerTester)
  const names = rows.map((row) => row.name)
  const series: echarts.SeriesOption[] = [
    {
      name: '完成',
      type: 'bar',
      stack: 'tester',
      barWidth: 14,
      showBackground: true,
      backgroundStyle: { color: t.track, borderRadius: 7 },
      itemStyle: { color: COLOR_GREEN, borderRadius: 7 },
      emphasis: { focus: 'series' },
      data: rows.map((row) => row.completed),
    },
    {
      name: '失败',
      type: 'bar',
      stack: 'tester',
      barWidth: 14,
      itemStyle: { color: COLOR_RED, borderRadius: 7 },
      emphasis: { focus: 'series' },
      data: rows.map((row) => row.failed),
    },
    {
      name: '人工阻塞',
      type: 'bar',
      stack: 'tester',
      barWidth: 14,
      itemStyle: { color: COLOR_AMBER, borderRadius: 7 },
      emphasis: { focus: 'series' },
      data: rows.map((row) => row.blocked),
    },
    {
      name: '汇总标注',
      type: 'bar',
      stack: 'tester',
      barWidth: 14,
      silent: true,
      z: 10,
      itemStyle: { color: 'transparent' },
      label: {
        show: true,
        position: 'right',
        distance: 8,
        color: t.muted,
        fontSize: 11,
        fontWeight: 600,
        fontFamily: FONT_FAMILY,
        formatter: (params: any) => {
          const row = rows[toNumber(params && params.dataIndex, -1)]
          if (!row) return ''
          return '完成 ' + row.completed + ' · 占团队 ' + formatRateText(row.share, totals.completed)
        },
      },
      data: rows.map(() => 0),
    },
  ]
  return {
    animationDuration: 450,
    tooltip: {
      ...tooltipCommon(t),
      trigger: 'axis',
      axisPointer: { type: 'shadow', shadowStyle: { color: t.hoverShadow } },
      formatter: (params: any) => {
        const list = Array.isArray(params) ? params : [params]
        const first = list.length ? list[0] : null
        const row = rows[toNumber(first && first.dataIndex, -1)]
        if (!row) return ''
        return (
          tooltipTitle(row.name) +
          tooltipLine('每日完成', row.completed + ' 个', COLOR_GREEN) +
          tooltipLine('占团队比', formatRateText(row.share, totals.completed)) +
          tooltipLine('执行数', row.executed + ' 个') +
          tooltipLine('通过数', row.passed + ' 个') +
          tooltipLine('失败数', row.failed + ' 个', COLOR_RED) +
          tooltipLine('人工阻塞', row.blocked + ' 个', COLOR_AMBER) +
          tooltipLine('执行通过率', formatRateText(row.pass_rate, row.executed))
        )
      },
    },
    grid: { left: 92, right: 136, top: 10, bottom: 26 },
    xAxis: {
      type: 'value',
      min: 0,
      max: xMax,
      minInterval: 1,
      splitNumber: 4,
      axisLabel: {
        color: t.muted,
        fontSize: 10.5,
        formatter: (value: any) => (Number.isInteger(Number(value)) ? String(value) : ''),
      },
      splitLine: { lineStyle: { color: t.gridLine, type: 'dashed' } },
      axisLine: { show: false },
      axisTick: { show: false },
    },
    yAxis: {
      type: 'category',
      inverse: true,
      data: names,
      axisLabel: { color: t.text, fontSize: 12, fontWeight: 600, width: 76, overflow: 'truncate' },
      axisLine: { show: false },
      axisTick: { show: false },
    },
    series,
  }
}

function buildModuleOption(): echarts.EChartsOption | null {
  const data = report.value
  const rows = moduleRows.value
  if (!data || data.metrics.total <= 0 || !rows.length) return null
  const t = getChartTheme()
  const names = rows.map((row) => row.path)
  const maxTotal = Math.max(1, ...rows.map((row) => row.total))
  const series: echarts.SeriesOption[] = [
    {
      name: '已完成',
      type: 'bar',
      stack: 'module',
      barWidth: 14,
      itemStyle: { color: COLOR_GREEN, borderRadius: 5 },
      emphasis: { focus: 'series' },
      data: rows.map((row) => row.completed),
    },
    {
      name: '人工阻塞',
      type: 'bar',
      stack: 'module',
      barWidth: 14,
      itemStyle: { color: COLOR_AMBER, borderRadius: 5 },
      emphasis: { focus: 'series' },
      data: rows.map((row) => row.blocked),
    },
    {
      name: '其他未完成',
      type: 'bar',
      stack: 'module',
      barWidth: 14,
      itemStyle: { color: t.otherIncomplete, borderRadius: 5 },
      emphasis: { focus: 'series' },
      data: rows.map((row) => row.other),
    },
    {
      name: '完成率标注',
      type: 'bar',
      stack: 'module',
      barWidth: 14,
      silent: true,
      z: 10,
      itemStyle: { color: 'transparent' },
      label: {
        show: true,
        position: 'right',
        distance: 8,
        color: t.text,
        fontSize: 11,
        fontWeight: 700,
        fontFamily: FONT_FAMILY,
        formatter: (params: any) => {
          const row = rows[toNumber(params && params.dataIndex, -1)]
          return row ? formatRateText(row.completion_rate, row.total) : ''
        },
      },
      data: rows.map(() => 0),
    },
  ]
  return {
    animationDuration: 450,
    tooltip: {
      ...tooltipCommon(t),
      trigger: 'axis',
      axisPointer: { type: 'shadow', shadowStyle: { color: t.hoverShadow } },
      formatter: (params: any) => {
        const list = Array.isArray(params) ? params : [params]
        const first = list.length ? list[0] : null
        const row = rows[toNumber(first && first.dataIndex, -1)]
        if (!row) return ''
        return (
          tooltipTitle(row.path) +
          tooltipLine('应测', row.total + ' 个') +
          tooltipLine('已完成', row.completed + ' 个', COLOR_GREEN) +
          tooltipLine('未完成', row.incomplete + ' 个', COLOR_AMBER) +
          tooltipLine('人工阻塞', row.blocked + ' 个', COLOR_AMBER) +
          tooltipLine('其他未完成', row.other + ' 个', t.otherIncomplete) +
          tooltipLine('完成率', formatRateText(row.completion_rate, row.total))
        )
      },
    },
    grid: { left: 140, right: 50, top: 8, bottom: 24 },
    xAxis: {
      type: 'value',
      min: 0,
      max: maxTotal,
      minInterval: 1,
      splitNumber: 4,
      axisLabel: {
        color: t.muted,
        fontSize: 10.5,
        formatter: (value: any) => (Number.isInteger(Number(value)) ? String(value) : ''),
      },
      splitLine: { lineStyle: { color: t.gridLine, type: 'dashed' } },
      axisLine: { show: false },
      axisTick: { show: false },
    },
    yAxis: {
      type: 'category',
      inverse: true,
      data: names,
      axisLabel: { color: t.text, fontSize: 11.5, width: 124, overflow: 'truncate' },
      axisLine: { show: false },
      axisTick: { show: false },
    },
    series,
  }
}

function applyChart(key: ChartKey, builder: () => echarts.EChartsOption | null): void {
  const chart = ensureChart(key)
  if (!chart) return
  const option = builder()
  if (!option) {
    chart.clear()
    return
  }
  chart.setOption(option, true)
  chart.resize()
}

function renderAllCharts(): void {
  if (!report.value) {
    disposeCharts()
    return
  }
  applyChart('ring', buildRingOption)
  applyChart('status', buildStatusOption)
  applyChart('trend', buildTrendOption)
  applyChart('tester', buildTesterOption)
  applyChart('module', buildModuleOption)
}

watch(
  () => appStore.isDark,
  () => {
    void nextTick().then(() => {
      renderAllCharts()
    })
  },
)

onMounted(() => {
  window.addEventListener('resize', handleResize)
})

onBeforeUnmount(() => {
  requestSeq += 1
  window.removeEventListener('resize', handleResize)
  if (resizeFrame) cancelAnimationFrame(resizeFrame)
  if (resizeObserver) {
    resizeObserver.disconnect()
    resizeObserver = null
  }
  disposeCharts()
})
</script>

<style scoped>
/* ============================== Page shell ============================== */
.daily-report {
  display: flex;
  flex-direction: column;
  gap: 14px;
  min-width: 0;
  color: var(--qa-text);
}

/* ============================== Hero ============================== */
.attribution{display:flex;gap:12px;align-items:center;flex-wrap:wrap;padding:14px;background:var(--el-bg-color);border-radius:12px;font-size:14px}
.report-hero {
  position: relative;
  overflow: hidden;
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 20px;
  padding: 20px 22px;
  border-radius: 18px;
  border: 1px solid var(--qa-border);
  background:
    radial-gradient(120% 160% at 100% 0%, rgba(99, 102, 241, 0.14) 0%, rgba(99, 102, 241, 0) 55%),
    radial-gradient(110% 150% at 0% 100%, rgba(20, 184, 166, 0.1) 0%, rgba(20, 184, 166, 0) 55%),
    var(--qa-surface);
  box-shadow: var(--qa-shadow-sm);
}
html.dark .report-hero {
  background:
    radial-gradient(120% 160% at 100% 0%, rgba(99, 102, 241, 0.24) 0%, rgba(99, 102, 241, 0) 58%),
    radial-gradient(110% 150% at 0% 100%, rgba(20, 184, 166, 0.14) 0%, rgba(20, 184, 166, 0) 55%),
    var(--qa-surface);
}
.hero-main {
  flex: 1;
  min-width: 0;
  position: relative;
  z-index: 1;
}
.hero-kicker {
  display: inline-flex;
  align-items: center;
  gap: 8px;
  font-size: 12px;
  font-weight: 600;
  color: var(--qa-muted);
  letter-spacing: 0.01em;
}
.hero-kicker-icon {
  width: 24px;
  height: 24px;
  border-radius: 8px;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  color: var(--el-color-primary);
  background: var(--el-color-primary-light-9);
  border: 1px solid var(--el-color-primary-light-8);
}
.kicker-sep {
  color: var(--qa-border);
}
.kicker-project {
  color: var(--qa-text);
  font-weight: 600;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  max-width: 360px;
}
.hero-title-row {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 10px;
  margin-top: 10px;
}
.hero-title {
  margin: 0;
  font-size: 24px;
  font-weight: 800;
  letter-spacing: -0.02em;
  line-height: 1.2;
  color: var(--qa-text);
}
.hero-date {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  padding: 3px 10px;
  border-radius: 999px;
  font-size: 12.5px;
  font-weight: 600;
  color: var(--qa-text);
  background: var(--qa-surface);
  border: 1px solid var(--qa-border);
  box-shadow: var(--qa-shadow-sm);
  font-variant-numeric: tabular-nums;
  white-space: nowrap;
}
.hero-date .el-icon {
  color: var(--el-color-primary);
}
.hero-desc {
  margin: 9px 0 0;
  font-size: 12.5px;
  line-height: 1.7;
  color: var(--qa-muted);
  max-width: 780px;
}
.hero-summary {
  display: flex;
  align-items: flex-start;
  gap: 8px;
  margin-top: 12px;
  padding: 9px 12px;
  border-radius: 10px;
  background: var(--qa-surface-subtle);
  border: 1px solid var(--qa-border);
  font-size: 12.5px;
  line-height: 1.65;
  color: var(--qa-text);
  max-width: 840px;
}
.hero-summary .summary-icon {
  color: var(--el-color-primary);
  margin-top: 2px;
  flex-shrink: 0;
}
.hero-summary.is-muted {
  color: var(--qa-muted);
}
.hero-actions {
  display: flex;
  align-items: center;
  gap: 8px;
  flex-shrink: 0;
  position: relative;
  z-index: 1;
}
.soft-tag {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  padding: 3px 9px;
  border-radius: 999px;
  font-size: 11.5px;
  font-weight: 600;
  color: var(--qa-muted);
  background: var(--qa-surface-subtle);
  border: 1px solid var(--qa-border);
  white-space: nowrap;
}

/* ============================== Filter bar ============================== */
.filter-bar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  flex-wrap: wrap;
  padding: 11px 16px;
  background: var(--qa-surface);
  border: 1px solid var(--qa-border);
  border-radius: 14px;
  box-shadow: var(--qa-shadow-sm);
}
.filter-controls {
  display: flex;
  align-items: center;
  gap: 14px;
  flex-wrap: wrap;
  min-width: 0;
}
.filter-field {
  display: flex;
  align-items: center;
  gap: 8px;
  min-width: 0;
}
.filter-label {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  font-size: 12px;
  font-weight: 600;
  color: var(--qa-muted);
  white-space: nowrap;
}
.filter-label .el-icon {
  font-size: 13px;
}
.date-stepper {
  display: flex;
  align-items: center;
  gap: 6px;
  flex-wrap: wrap;
}
.stepper-btn {
  border-color: var(--qa-border);
  color: var(--qa-muted);
  background: var(--qa-surface-subtle);
}
.stepper-btn:hover:not(.is-disabled) {
  color: var(--el-color-primary);
  border-color: var(--el-color-primary-light-5);
}
.date-stepper :deep(.date-picker) {
  --el-date-editor-width: 146px;
  width: 146px;
  flex: 0 0 146px;
}
.date-stepper :deep(.date-picker .el-input__wrapper) {
  border-radius: 9px;
  background: var(--qa-surface-subtle);
  box-shadow: 0 0 0 1px var(--qa-border) inset;
}
.date-stepper :deep(.date-picker .el-input__wrapper.is-focus) {
  background: var(--qa-surface);
  box-shadow: 0 0 0 1px var(--el-color-primary) inset;
}
.module-select {
  width: 216px;
}
.tester-select {
  width: 162px;
}
.module-select :deep(.el-select__wrapper),
.tester-select :deep(.el-select__wrapper) {
  border-radius: 9px;
  background: var(--qa-surface-subtle);
  box-shadow: 0 0 0 1px var(--qa-border) inset;
  min-height: 32px;
}
.module-select :deep(.el-select__wrapper.is-focused),
.tester-select :deep(.el-select__wrapper.is-focused) {
  background: var(--qa-surface);
  box-shadow: 0 0 0 1px var(--el-color-primary) inset;
}
.module-select :deep(.el-select__wrapper:hover),
.tester-select :deep(.el-select__wrapper:hover) {
  box-shadow: 0 0 0 1px var(--el-color-primary-light-5) inset;
}
.today-link {
  padding: 0 2px;
  font-size: 12px;
  font-weight: 600;
}
.reset-link {
  padding: 0 2px;
  font-size: 12px;
}
.filter-meta {
  display: flex;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
  margin-left: auto;
  font-size: 11.5px;
  color: var(--qa-muted);
}
.meta-item {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  white-space: nowrap;
  font-variant-numeric: tabular-nums;
}
.meta-sep {
  width: 1px;
  height: 11px;
  background: var(--qa-border);
}
.module-option {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  width: 100%;
}
.module-option.is-child {
  position: relative;
  padding-left: 16px;
}
.module-option.is-child::before {
  content: '';
  position: absolute;
  left: 5px;
  top: 50%;
  width: 5px;
  height: 5px;
  margin-top: -2.5px;
  border-radius: 50%;
  background: var(--qa-border);
}
.module-option-name {
  flex: 1;
  min-width: 0;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}
.module-option-hint {
  flex-shrink: 0;
  font-size: 10.5px;
  color: var(--qa-muted);
}
.person-option {
  display: flex;
  align-items: center;
  gap: 8px;
}
.person-option-name {
  min-width: 0;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

/* Avatars */
.person-avatar {
  width: 24px;
  height: 24px;
  border-radius: 50%;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  font-size: 11px;
  font-weight: 700;
  line-height: 1;
  flex-shrink: 0;
  border: 1px solid transparent;
}
.person-avatar.is-sm {
  width: 22px;
  height: 22px;
  font-size: 10.5px;
}
.person-avatar.avatar-tone-0 {
  color: #4f46e5;
  background: #eef2ff;
  border-color: #e0e7ff;
}
.person-avatar.avatar-tone-1 {
  color: #0284c7;
  background: #e0f2fe;
  border-color: #bae6fd;
}
.person-avatar.avatar-tone-2 {
  color: #0f766e;
  background: #ccfbf1;
  border-color: #99f6e4;
}
.person-avatar.avatar-tone-3 {
  color: #b45309;
  background: #fef3c7;
  border-color: #fde68a;
}
.person-avatar.avatar-tone-4 {
  color: #be185d;
  background: #fce7f3;
  border-color: #fbcfe8;
}
.person-avatar.avatar-tone-5 {
  color: #6d28d9;
  background: #ede9fe;
  border-color: #ddd6fe;
}
html.dark .person-avatar.avatar-tone-0 {
  color: #a5b4fc;
  background: rgba(99, 102, 241, 0.2);
  border-color: rgba(129, 140, 248, 0.32);
}
html.dark .person-avatar.avatar-tone-1 {
  color: #7dd3fc;
  background: rgba(14, 165, 233, 0.2);
  border-color: rgba(56, 189, 248, 0.3);
}
html.dark .person-avatar.avatar-tone-2 {
  color: #5eead4;
  background: rgba(20, 184, 166, 0.2);
  border-color: rgba(45, 212, 191, 0.3);
}
html.dark .person-avatar.avatar-tone-3 {
  color: #fcd34d;
  background: rgba(245, 158, 11, 0.2);
  border-color: rgba(251, 191, 36, 0.3);
}
html.dark .person-avatar.avatar-tone-4 {
  color: #f9a8d4;
  background: rgba(236, 72, 153, 0.2);
  border-color: rgba(244, 114, 182, 0.3);
}
html.dark .person-avatar.avatar-tone-5 {
  color: #c4b5fd;
  background: rgba(139, 92, 246, 0.2);
  border-color: rgba(167, 139, 250, 0.3);
}

/* ============================== Caliber strip ============================== */
.caliber-strip {
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 10px 14px;
  border-radius: 12px;
  background: linear-gradient(90deg, rgba(79, 70, 229, 0.07), rgba(20, 184, 166, 0.05));
  border: 1px solid rgba(99, 102, 241, 0.18);
}
html.dark .caliber-strip {
  background: linear-gradient(90deg, rgba(99, 102, 241, 0.14), rgba(20, 184, 166, 0.08));
  border-color: rgba(129, 140, 248, 0.26);
}
.caliber-icon {
  display: inline-flex;
  flex-shrink: 0;
  color: var(--el-color-primary);
}
.caliber-content {
  display: flex;
  align-items: baseline;
  gap: 8px;
  flex-wrap: wrap;
  flex: 1;
  min-width: 0;
  font-size: 12.5px;
  line-height: 1.65;
}
.caliber-title {
  font-weight: 700;
  color: var(--qa-text);
  white-space: nowrap;
}
.caliber-text {
  color: var(--qa-muted);
}
.caliber-more {
  display: inline-flex;
  align-items: center;
  gap: 3px;
  flex-shrink: 0;
  padding: 2px 6px;
  border: none;
  border-radius: 6px;
  background: transparent;
  color: var(--el-color-primary);
  font-size: 12px;
  font-weight: 600;
  font-family: inherit;
  cursor: pointer;
  white-space: nowrap;
  transition: background-color 0.16s ease;
}
.caliber-more:hover {
  background: var(--el-color-primary-light-9);
}

/* ============================== State cards ============================== */
.state-card {
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  gap: 8px;
  padding: 48px 24px;
  text-align: center;
  background: var(--qa-surface);
  border: 1px solid var(--qa-border);
  border-radius: 16px;
  box-shadow: var(--qa-shadow-sm);
}
.state-icon {
  width: 56px;
  height: 56px;
  border-radius: 16px;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  color: var(--el-color-primary);
  background: var(--el-color-primary-light-9);
  border: 1px solid var(--el-color-primary-light-8);
  margin-bottom: 4px;
}
.state-icon.is-error {
  color: #dc2626;
  background: #fef2f2;
  border-color: #fecaca;
}
html.dark .state-icon.is-error {
  color: #fca5a5;
  background: rgba(185, 28, 28, 0.16);
  border-color: rgba(248, 113, 113, 0.3);
}
.state-title {
  margin: 0;
  font-size: 16px;
  font-weight: 700;
  color: var(--qa-text);
}
.state-desc {
  margin: 0;
  max-width: 540px;
  font-size: 13px;
  line-height: 1.65;
  color: var(--qa-text);
}
.state-hint {
  margin: 0;
  max-width: 540px;
  font-size: 12px;
  line-height: 1.65;
  color: var(--qa-muted);
}
.state-actions {
  display: flex;
  align-items: center;
  justify-content: center;
  flex-wrap: wrap;
  gap: 8px;
  margin-top: 8px;
}

/* ============================== Skeleton ============================== */
.report-skeleton {
  display: flex;
  flex-direction: column;
  gap: 14px;
}
.skeleton-metrics {
  display: grid;
  grid-template-columns: repeat(6, minmax(0, 1fr));
  gap: 14px;
}
.skeleton-charts {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 14px;
}
.sk-card {
  display: flex;
  flex-direction: column;
  gap: 10px;
  min-height: 112px;
  padding: 16px;
  background: var(--qa-surface);
  border: 1px solid var(--qa-border);
  border-radius: 14px;
}
.sk-chart {
  min-height: 280px;
}
.sk-wide {
  min-height: 200px;
}
.sk-line {
  display: block;
  height: 10px;
  border-radius: 6px;
  background: linear-gradient(90deg, var(--qa-surface-subtle) 25%, rgba(148, 163, 184, 0.22) 37%, var(--qa-surface-subtle) 63%);
  background-size: 400% 100%;
  animation: sk-shimmer 1.4s ease infinite;
}
.sk-line.tall {
  height: 26px;
}
.sk-line.w-40 {
  width: 40%;
}
.sk-line.w-60 {
  width: 60%;
}
.sk-line.w-70 {
  width: 70%;
}
@keyframes sk-shimmer {
  0% {
    background-position: 100% 50%;
  }
  100% {
    background-position: 0 50%;
  }
}

/* ============================== Report content ============================== */
.report-content {
  display: flex;
  flex-direction: column;
  gap: 14px;
  min-width: 0;
}
.refresh-progress {
  position: relative;
  height: 2px;
  border-radius: 999px;
  overflow: hidden;
  background: transparent;
}
.refresh-progress > span {
  display: block;
  width: 38%;
  height: 100%;
  border-radius: inherit;
  background: linear-gradient(90deg, #6366f1, #22d3ee);
  opacity: 0;
}
.refresh-progress.is-active > span {
  opacity: 1;
  animation: refresh-slide 1.1s ease-in-out infinite;
}
@keyframes refresh-slide {
  0% {
    transform: translateX(-110%);
  }
  100% {
    transform: translateX(290%);
  }
}
.inline-error {
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 10px 12px;
  border-radius: 12px;
  border: 1px solid rgba(239, 68, 68, 0.28);
  background: rgba(239, 68, 68, 0.07);
  color: #b91c1c;
  font-size: 12px;
}
html.dark .inline-error {
  color: #fca5a5;
  background: rgba(239, 68, 68, 0.1);
  border-color: rgba(248, 113, 113, 0.3);
}
.inline-error > .el-icon {
  flex-shrink: 0;
  font-size: 16px;
}
.inline-error-text {
  flex: 1;
  min-width: 0;
  display: flex;
  flex-wrap: wrap;
  gap: 2px 8px;
  line-height: 1.55;
}
.inline-error-text strong {
  font-weight: 700;
}
.empty-banner {
  display: flex;
  align-items: center;
  gap: 12px;
  padding: 12px 14px;
  border-radius: 12px;
  border: 1px solid rgba(99, 102, 241, 0.2);
  background: linear-gradient(90deg, rgba(99, 102, 241, 0.07), rgba(14, 165, 233, 0.05));
}
html.dark .empty-banner {
  background: linear-gradient(90deg, rgba(99, 102, 241, 0.14), rgba(14, 165, 233, 0.08));
  border-color: rgba(129, 140, 248, 0.28);
}
.empty-banner-icon {
  width: 34px;
  height: 34px;
  border-radius: 10px;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
  color: var(--el-color-primary);
  background: var(--qa-surface);
  border: 1px solid var(--qa-border);
}
.empty-banner-text {
  flex: 1;
  min-width: 0;
  display: flex;
  flex-direction: column;
  gap: 2px;
}
.empty-banner-text strong {
  font-size: 12.5px;
  font-weight: 700;
  color: var(--qa-text);
}
.empty-banner-text span {
  font-size: 11.5px;
  line-height: 1.55;
  color: var(--qa-muted);
}
.empty-banner-actions {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 6px;
  flex-shrink: 0;
}

/* ============================== Metric cards ============================== */
.metric-grid {
  display: grid;
  grid-template-columns: repeat(6, minmax(0, 1fr));
  gap: 14px;
}
.metric-card {
  --tone: #6366f1;
  --tone-soft: rgba(99, 102, 241, 0.1);
  --tone-border: rgba(99, 102, 241, 0.22);
  display: flex;
  flex-direction: column;
  min-width: 0;
  padding: 14px 16px;
  border-radius: 14px;
  border: 1px solid var(--qa-border);
  background: var(--qa-surface);
  box-shadow: var(--qa-shadow-sm);
  transition: border-color 0.2s ease, box-shadow 0.2s ease, transform 0.2s ease;
}
.metric-card:hover {
  border-color: var(--tone-border);
  box-shadow: var(--qa-shadow-md);
  transform: translateY(-1px);
}
.metric-card.tone-green {
  --tone: #10b981;
  --tone-soft: rgba(16, 185, 129, 0.1);
  --tone-border: rgba(16, 185, 129, 0.24);
}
.metric-card.tone-amber {
  --tone: #f59e0b;
  --tone-soft: rgba(245, 158, 11, 0.1);
  --tone-border: rgba(245, 158, 11, 0.26);
}
.metric-card.tone-orange {
  --tone: #f97316;
  --tone-soft: rgba(249, 115, 22, 0.1);
  --tone-border: rgba(249, 115, 22, 0.26);
}
.metric-card.tone-sky {
  --tone: #0ea5e9;
  --tone-soft: rgba(14, 165, 233, 0.1);
  --tone-border: rgba(14, 165, 233, 0.24);
}
.metric-top {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
}
.metric-label {
  font-size: 12px;
  font-weight: 600;
  color: var(--qa-muted);
  white-space: nowrap;
}
.metric-icon {
  width: 30px;
  height: 30px;
  border-radius: 9px;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
  color: var(--tone);
  background: var(--tone-soft);
  border: 1px solid var(--tone-border);
}
.metric-value-row {
  display: flex;
  align-items: baseline;
  gap: 4px;
  margin-top: 6px;
}
.metric-value {
  font-size: 27px;
  font-weight: 800;
  letter-spacing: -0.02em;
  line-height: 1.15;
  color: var(--qa-text);
  font-variant-numeric: tabular-nums;
}
.metric-suffix {
  font-size: 12px;
  font-weight: 600;
  color: var(--qa-muted);
}
.metric-sub {
  margin-top: 5px;
  font-size: 11px;
  line-height: 1.5;
  color: var(--qa-muted);
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}
.metric-bar {
  margin-top: 9px;
  height: 4px;
  border-radius: 999px;
  background: var(--qa-surface-subtle);
  border: 1px solid var(--qa-border);
  overflow: hidden;
}
.metric-bar > span {
  display: block;
  height: 100%;
  border-radius: inherit;
  background: var(--tone);
  transition: width 0.45s ease;
}

/* ============================== Chart cards ============================== */
.charts-row {
  display: grid;
  gap: 14px;
  align-items: stretch;
  min-width: 0;
}
.charts-row.row-top {
  grid-template-columns: minmax(0, 1fr) minmax(0, 1fr);
}
.charts-row.row-bottom {
  grid-template-columns: minmax(0, 7fr) minmax(0, 5fr);
}
.chart-card {
  display: flex;
  flex-direction: column;
  min-width: 0;
  height: 100%;
  padding: 16px 18px;
  background: var(--qa-surface);
  border: 1px solid var(--qa-border);
  border-radius: 16px;
  box-shadow: var(--qa-shadow-sm);
}
.card-head {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 12px;
  margin-bottom: 12px;
  min-width: 0;
}
.card-head-left {
  display: flex;
  align-items: flex-start;
  gap: 10px;
  min-width: 0;
}
.card-heading {
  min-width: 0;
}
.card-icon {
  width: 32px;
  height: 32px;
  border-radius: 10px;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
  font-size: 16px;
  border: 1px solid transparent;
}
.card-icon.tone-green {
  color: #10b981;
  background: rgba(16, 185, 129, 0.1);
  border-color: rgba(16, 185, 129, 0.22);
}
.card-icon.tone-indigo {
  color: #6366f1;
  background: rgba(99, 102, 241, 0.1);
  border-color: rgba(99, 102, 241, 0.22);
}
.card-icon.tone-teal {
  color: #14b8a6;
  background: rgba(20, 184, 166, 0.1);
  border-color: rgba(20, 184, 166, 0.22);
}
.card-icon.tone-sky {
  color: #0ea5e9;
  background: rgba(14, 165, 233, 0.1);
  border-color: rgba(14, 165, 233, 0.22);
}
.card-title {
  margin: 0;
  font-size: 14.5px;
  font-weight: 700;
  line-height: 1.4;
  letter-spacing: -0.01em;
  color: var(--qa-text);
}
.card-sub {
  margin: 3px 0 0;
  font-size: 11.5px;
  line-height: 1.55;
  color: var(--qa-muted);
}
.card-head-right {
  display: flex;
  align-items: center;
  justify-content: flex-end;
  flex-wrap: wrap;
  gap: 8px;
  flex-shrink: 0;
}
.card-body {
  min-width: 0;
}
.card-empty {
  flex: 1;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  gap: 6px;
  min-height: 200px;
  padding: 28px 16px;
  text-align: center;
}
.card-empty-icon {
  width: 42px;
  height: 42px;
  border-radius: 12px;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
  margin-bottom: 4px;
  color: var(--qa-muted);
  background: var(--qa-surface-subtle);
  border: 1px dashed var(--qa-border);
}
.card-empty-title {
  font-size: 13px;
  font-weight: 600;
  color: var(--qa-text);
}
.card-empty-hint {
  max-width: 300px;
  font-size: 11.5px;
  line-height: 1.6;
  color: var(--qa-muted);
}
.chart-canvas {
  width: 100%;
  min-width: 0;
}
.legend-dot {
  display: inline-block;
  width: 7px;
  height: 7px;
  border-radius: 50%;
  flex-shrink: 0;
}
.section-label {
  font-size: 11px;
  font-weight: 700;
  letter-spacing: 0.06em;
  text-transform: uppercase;
  color: var(--qa-muted);
}

/* Ring card */
.ring-body {
  flex: 1;
  display: flex;
  flex-direction: column;
  gap: 14px;
}
.ring-layout {
  display: flex;
  align-items: center;
  gap: 12px;
}
.ring-chart-wrap {
  position: relative;
  flex: 0 0 190px;
  width: 190px;
  height: 190px;
}
.ring-canvas {
  width: 100%;
  height: 100%;
}
.ring-side {
  flex: 1;
  min-width: 0;
  display: flex;
  flex-direction: column;
  gap: 8px;
}
.ring-stat {
  display: flex;
  flex-direction: column;
  gap: 4px;
  padding: 9px 11px;
  border-radius: 11px;
  border: 1px solid var(--qa-border);
  background: var(--qa-surface-subtle);
}
.ring-stat.is-done {
  background: rgba(16, 185, 129, 0.07);
  border-color: rgba(16, 185, 129, 0.2);
}
.ring-stat.is-open {
  background: rgba(148, 163, 184, 0.08);
  border-color: var(--qa-border);
}
html.dark .ring-stat.is-done {
  background: rgba(16, 185, 129, 0.1);
  border-color: rgba(52, 211, 153, 0.22);
}
.ring-stat-top {
  display: flex;
  align-items: center;
  gap: 6px;
  min-width: 0;
}
.ring-stat-label {
  font-size: 12px;
  font-weight: 600;
  color: var(--qa-text);
  white-space: nowrap;
}
.ring-stat-pct {
  margin-left: auto;
  font-size: 12px;
  font-weight: 700;
  color: var(--qa-text);
  font-variant-numeric: tabular-nums;
  white-space: nowrap;
}
.ring-stat-bottom {
  display: flex;
  align-items: baseline;
  gap: 5px;
  flex-wrap: wrap;
}
.ring-stat-num {
  font-size: 20px;
  font-weight: 800;
  letter-spacing: -0.02em;
  line-height: 1.15;
  color: var(--qa-text);
  font-variant-numeric: tabular-nums;
}
.ring-stat-unit {
  font-size: 11px;
  color: var(--qa-muted);
  white-space: nowrap;
}
.ring-stat-tag {
  margin-left: auto;
  padding: 1px 6px;
  border-radius: 999px;
  font-size: 10.5px;
  font-weight: 600;
  white-space: nowrap;
}
.ring-stat.is-done .ring-stat-tag {
  color: #047857;
  background: rgba(16, 185, 129, 0.12);
}
.ring-stat.is-open .ring-stat-tag {
  color: var(--qa-muted);
  background: rgba(148, 163, 184, 0.14);
}
html.dark .ring-stat.is-done .ring-stat-tag {
  color: #6ee7b7;
}
.ring-note {
  display: flex;
  align-items: flex-start;
  gap: 5px;
  padding: 0 2px;
  font-size: 11px;
  line-height: 1.55;
  color: var(--qa-muted);
}
.ring-note .el-icon {
  flex-shrink: 0;
  margin-top: 2px;
}
.inc-section {
  border-top: 1px dashed var(--qa-border);
  padding-top: 12px;
}
.inc-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  flex-wrap: wrap;
  margin-bottom: 8px;
}
.inc-total {
  font-size: 11px;
  color: var(--qa-muted);
}
.inc-grid {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(74px, 1fr));
  gap: 8px;
}
.inc-tile {
  min-width: 0;
  padding: 8px 9px;
  border-radius: 10px;
  background: var(--qa-surface-subtle);
  border: 1px solid var(--qa-border);
}
.inc-tile-head {
  display: flex;
  align-items: center;
  gap: 5px;
  font-size: 11px;
  color: var(--qa-muted);
  white-space: nowrap;
}
.inc-tile-label {
  overflow: hidden;
  text-overflow: ellipsis;
}
.inc-tile-value {
  margin-top: 4px;
  font-size: 18px;
  font-weight: 800;
  line-height: 1.2;
  color: var(--qa-text);
  font-variant-numeric: tabular-nums;
}
.inc-tile-unit {
  margin-left: 2px;
  font-size: 10.5px;
  font-weight: 500;
  color: var(--qa-muted);
}
.inc-tile-pct {
  margin-top: 2px;
  font-size: 10.5px;
  color: var(--qa-muted);
  font-variant-numeric: tabular-nums;
  white-space: nowrap;
}
.all-done-note {
  display: flex;
  align-items: center;
  gap: 6px;
  padding: 10px 12px;
  border-radius: 10px;
  background: rgba(16, 185, 129, 0.08);
  color: #047857;
  font-size: 12px;
  line-height: 1.55;
}
html.dark .all-done-note {
  color: #6ee7b7;
  background: rgba(16, 185, 129, 0.12);
}

/* Status card */
.status-body {
  flex: 1;
  display: flex;
  flex-direction: column;
  gap: 12px;
}
.status-strip-wrap {
  padding: 2px 4px;
  border-radius: 10px;
  background: var(--qa-surface-subtle);
  border: 1px solid var(--qa-border);
}
.status-canvas {
  height: 44px;
}
.status-groups {
  display: flex;
  flex-direction: column;
  gap: 10px;
}
.status-group {
  padding: 9px 10px 10px;
  border-radius: 11px;
  border: 1px solid var(--qa-border);
  background: var(--qa-surface-subtle);
}
.status-group-head {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 7px;
  margin-bottom: 7px;
}
.group-pill {
  display: inline-flex;
  align-items: center;
  padding: 1px 7px;
  border-radius: 999px;
  font-size: 10.5px;
  font-weight: 700;
  letter-spacing: 0.01em;
  white-space: nowrap;
}
.group-pill.is-pass {
  color: #047857;
  background: rgba(16, 185, 129, 0.12);
}
.group-pill.is-open {
  color: #b45309;
  background: rgba(245, 158, 11, 0.14);
}
html.dark .group-pill.is-pass {
  color: #6ee7b7;
}
html.dark .group-pill.is-open {
  color: #fcd34d;
}
.group-total {
  font-size: 12px;
  font-weight: 700;
  color: var(--qa-text);
  font-variant-numeric: tabular-nums;
}
.group-formula {
  margin-left: auto;
  font-size: 10.5px;
  color: var(--qa-muted);
}
.status-item-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 6px;
}
.status-item {
  display: flex;
  align-items: center;
  gap: 6px;
  min-width: 0;
  padding: 6px 8px;
  border-radius: 8px;
  background: var(--qa-surface);
  border: 1px solid var(--qa-border);
}
.status-item-label {
  font-size: 12px;
  color: var(--qa-text);
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}
.status-item-count {
  margin-left: auto;
  font-size: 12px;
  font-weight: 700;
  color: var(--qa-text);
  white-space: nowrap;
  font-variant-numeric: tabular-nums;
}
.status-item-pct {
  min-width: 44px;
  text-align: right;
  font-size: 11px;
  color: var(--qa-muted);
  white-space: nowrap;
  font-variant-numeric: tabular-nums;
}
.status-group-empty {
  padding: 2px 2px 0;
  font-size: 11.5px;
  color: var(--qa-muted);
}
.status-foot {
  display: flex;
  align-items: flex-start;
  gap: 5px;
  margin-top: auto;
  font-size: 11px;
  line-height: 1.55;
  color: var(--qa-muted);
}
.status-foot .el-icon {
  flex-shrink: 0;
  margin-top: 2px;
}

/* Trend card */
.trend-body {
  flex: 1;
  display: flex;
  flex-direction: column;
}
.trend-canvas {
  height: 330px;
}
.trend-foot,
.module-foot {
  display: flex;
  align-items: flex-start;
  gap: 5px;
  margin-top: 4px;
  font-size: 11px;
  line-height: 1.55;
  color: var(--qa-muted);
}
.trend-foot .el-icon,
.module-foot .el-icon {
  flex-shrink: 0;
  margin-top: 2px;
}

/* Module card */
.module-body {
  flex: 1;
  display: flex;
  flex-direction: column;
}
.module-legend,
.tester-legend {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 6px 12px;
  margin-bottom: 8px;
  padding: 6px 10px;
  border-radius: 9px;
  background: var(--qa-surface-subtle);
  border: 1px solid var(--qa-border);
  font-size: 11.5px;
  color: var(--qa-muted);
}
.module-legend-item {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  white-space: nowrap;
}
.legend-swatch {
  display: inline-block;
  width: 10px;
  height: 10px;
  border-radius: 3px;
  flex-shrink: 0;
}
.module-legend-hint {
  margin-left: auto;
  font-size: 10.5px;
  color: var(--qa-muted);
}
.module-chart-scroll {
  max-height: 340px;
  overflow-y: auto;
  overflow-x: hidden;
  padding-right: 2px;
}
.module-canvas {
  width: 100%;
}

/* Tester card */
.tester-body {
  display: flex;
  flex-direction: column;
  gap: 10px;
}
.tester-zero-hint {
  display: flex;
  align-items: flex-start;
  gap: 6px;
  padding: 8px 10px;
  border-radius: 9px;
  background: rgba(245, 158, 11, 0.08);
  border: 1px solid rgba(245, 158, 11, 0.22);
  color: #b45309;
  font-size: 11.5px;
  line-height: 1.55;
}
html.dark .tester-zero-hint {
  color: #fcd34d;
  background: rgba(245, 158, 11, 0.1);
}
.tester-zero-hint .el-icon {
  flex-shrink: 0;
  margin-top: 2px;
}
.tester-chart-scroll {
  max-height: 300px;
  overflow-y: auto;
  overflow-x: hidden;
  padding-right: 2px;
}
.tester-canvas {
  width: 100%;
}
.team-strip {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 8px 16px;
  padding: 9px 12px;
  border-radius: 11px;
  background: var(--qa-surface-subtle);
  border: 1px solid var(--qa-border);
}
.team-strip-title {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  font-size: 11.5px;
  font-weight: 700;
  color: var(--qa-text);
  white-space: nowrap;
}
.team-strip-title .el-icon {
  color: var(--el-color-primary);
}
.team-stat {
  display: inline-flex;
  align-items: baseline;
  gap: 5px;
  font-size: 11.5px;
  color: var(--qa-muted);
  white-space: nowrap;
}
.team-stat b {
  font-size: 13px;
  font-weight: 700;
  color: var(--qa-text);
  font-variant-numeric: tabular-nums;
}
.team-stat small {
  font-size: 10.5px;
  color: var(--qa-muted);
  font-variant-numeric: tabular-nums;
}
.tester-table-wrap,
.cases-table-wrap {
  border: 1px solid var(--qa-border);
  border-radius: 12px;
  overflow: hidden;
}

/* ============================== Tables ============================== */
.dr-table {
  --el-table-bg-color: transparent;
  --el-table-tr-bg-color: transparent;
  --el-table-header-bg-color: var(--qa-surface-subtle);
  --el-table-header-text-color: var(--qa-muted);
  --el-table-text-color: var(--qa-text);
  --el-table-border-color: var(--qa-border);
  --el-table-row-hover-bg-color: var(--qa-surface-subtle);
  --el-table-current-row-bg-color: var(--qa-surface-subtle);
  background: transparent;
  font-size: 12.5px;
  color: var(--qa-text);
}
.dr-table :deep(.el-table__inner-wrapper::before) {
  display: none;
}
.dr-table :deep(th.el-table__cell) {
  padding: 9px 0;
  font-size: 11.5px;
  font-weight: 600;
  color: var(--qa-muted);
  background: var(--qa-surface-subtle);
  border-bottom: 1px solid var(--qa-border);
}
.dr-table :deep(td.el-table__cell) {
  padding: 9px 0;
  border-bottom: 1px solid var(--qa-border);
  background: transparent;
}
.dr-table :deep(.el-table__row:last-child td.el-table__cell) {
  border-bottom: none;
}
.dr-table :deep(.el-table__body tr.el-table__row:hover > td.el-table__cell) {
  background: var(--qa-surface-subtle);
}
.dr-table :deep(.cell) {
  padding-left: 12px;
  padding-right: 12px;
  line-height: 1.45;
}
.dr-table :deep(.el-table__empty-block) {
  background: transparent;
  min-height: 140px;
}
.dr-table :deep(.el-scrollbar__bar.is-horizontal .el-scrollbar__thumb) {
  background: rgba(148, 163, 184, 0.45);
}
.tester-name-cell {
  display: flex;
  align-items: center;
  gap: 8px;
  min-width: 0;
}
.rank-badge {
  width: 20px;
  height: 20px;
  border-radius: 6px;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
  font-size: 10.5px;
  font-weight: 700;
  color: var(--qa-muted);
  background: var(--qa-surface-subtle);
  border: 1px solid var(--qa-border);
  font-variant-numeric: tabular-nums;
}
.rank-badge.is-top {
  color: #b45309;
  background: #fef3c7;
  border-color: #fde68a;
}
html.dark .rank-badge.is-top {
  color: #fcd34d;
  background: rgba(180, 83, 9, 0.22);
  border-color: rgba(251, 191, 36, 0.32);
}
.tester-name {
  font-size: 12.5px;
  font-weight: 600;
  color: var(--qa-text);
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}
.num-cell {
  font-size: 12.5px;
  font-weight: 500;
  color: var(--qa-text);
  font-variant-numeric: tabular-nums;
}
.num-cell.is-strong {
  font-weight: 700;
}
.num-cell.is-danger,
.team-stat b.is-danger {
  color: #dc2626;
  font-weight: 700;
}
.num-cell.is-warning,
.team-stat b.is-warning {
  color: #d97706;
  font-weight: 700;
}
html.dark .num-cell.is-danger,
html.dark .team-stat b.is-danger {
  color: #f87171;
}
html.dark .num-cell.is-warning,
html.dark .team-stat b.is-warning {
  color: #fbbf24;
}
.share-cell {
  display: flex;
  align-items: center;
  gap: 7px;
  min-width: 0;
}
.share-val {
  min-width: 42px;
  font-size: 12px;
  font-weight: 700;
  color: var(--qa-text);
  font-variant-numeric: tabular-nums;
  white-space: nowrap;
}
.share-track {
  width: 58px;
  height: 5px;
  border-radius: 999px;
  background: var(--qa-surface-subtle);
  border: 1px solid var(--qa-border);
  overflow: hidden;
  flex-shrink: 0;
}
.share-fill {
  display: block;
  height: 100%;
  border-radius: inherit;
  background: linear-gradient(90deg, #6366f1, #818cf8);
  transition: width 0.4s ease;
}
.passrate-cell {
  display: flex;
  align-items: baseline;
  gap: 6px;
  min-width: 0;
}
.passrate-val {
  font-size: 12px;
  font-weight: 700;
  font-variant-numeric: tabular-nums;
  white-space: nowrap;
}
.passrate-val.is-good {
  color: #059669;
}
.passrate-val.is-warn {
  color: #d97706;
}
.passrate-val.is-bad {
  color: #dc2626;
}
.passrate-val.is-muted {
  color: var(--qa-muted);
}
html.dark .passrate-val.is-good {
  color: #34d399;
}
html.dark .passrate-val.is-warn {
  color: #fbbf24;
}
html.dark .passrate-val.is-bad {
  color: #f87171;
}
.passrate-frac {
  font-size: 10.5px;
  color: var(--qa-muted);
  font-variant-numeric: tabular-nums;
  white-space: nowrap;
}
.th-tip {
  border-bottom: 1px dashed var(--qa-border);
  cursor: help;
}

/* Case table */
.cases-body {
  min-width: 0;
}
.case-cell {
  display: flex;
  flex-direction: column;
  gap: 4px;
  min-width: 0;
}
.case-link {
  display: inline-flex;
  align-items: flex-start;
  gap: 4px;
  max-width: 100%;
  padding: 0;
  border: none;
  background: transparent;
  color: var(--qa-text);
  font: inherit;
  font-size: 13px;
  font-weight: 600;
  line-height: 1.45;
  text-align: left;
  cursor: pointer;
  transition: color 0.16s ease;
}
.case-link:hover {
  color: var(--el-color-primary);
}
.case-link:focus-visible {
  outline: 2px solid var(--el-color-primary);
  outline-offset: 2px;
  border-radius: 4px;
}
.case-title {
  min-width: 0;
  overflow: hidden;
  text-overflow: ellipsis;
  display: -webkit-box;
  -webkit-line-clamp: 2;
  -webkit-box-orient: vertical;
}
.case-arrow {
  flex-shrink: 0;
  margin-top: 3px;
  opacity: 0.45;
  transition: transform 0.16s ease, opacity 0.16s ease;
}
.case-link:hover .case-arrow {
  opacity: 1;
  transform: translateX(2px);
}
.case-meta {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 5px;
}
.case-id {
  font-family: 'JetBrains Mono', Consolas, Monaco, monospace;
  font-size: 10.5px;
  color: var(--qa-muted);
}
.module-cell {
  display: flex;
  align-items: center;
  gap: 6px;
  min-width: 0;
}
.module-dot {
  width: 7px;
  height: 7px;
  border-radius: 2px;
  flex-shrink: 0;
}
.module-name {
  font-size: 12.5px;
  color: var(--qa-text);
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}
.v3-status-pill.has-icon {
  gap: 4px;
}
.v3-status-pill.has-icon::before {
  display: none;
}
.done-flag {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  font-size: 12px;
  font-weight: 600;
  white-space: nowrap;
}
.done-flag.is-done {
  color: #059669;
}
.done-flag.is-open {
  color: var(--qa-muted);
}
html.dark .done-flag.is-done {
  color: #34d399;
}
.actor-cell {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  min-width: 0;
}
.actor-name {
  font-size: 12.5px;
  color: var(--qa-text);
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}
.muted-dash {
  color: var(--qa-muted);
}
.case-summary {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 10px;
}
.case-summary-item {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  font-size: 11.5px;
  color: var(--qa-muted);
  white-space: nowrap;
}
.case-summary-item b {
  color: var(--qa-text);
  font-weight: 700;
  font-variant-numeric: tabular-nums;
}
.case-summary-item.is-warn {
  color: #b45309;
}
.case-summary-item.is-warn b {
  color: #b45309;
}
html.dark .case-summary-item.is-warn,
html.dark .case-summary-item.is-warn b {
  color: #fdba74;
}
.table-empty {
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  gap: 6px;
  padding: 30px 16px;
  text-align: center;
}
.table-empty-title {
  font-size: 13px;
  font-weight: 600;
  color: var(--qa-text);
}
.table-empty-hint {
  max-width: 320px;
  font-size: 11.5px;
  line-height: 1.6;
  color: var(--qa-muted);
}

/* ============================== Caliber dialog ============================== */
.caliber-dialog {
  display: flex;
  flex-direction: column;
  gap: 12px;
  color: var(--qa-text);
}
.caliber-intro {
  margin: 0;
  padding: 10px 12px;
  border-radius: 10px;
  background: var(--qa-surface-subtle);
  border: 1px solid var(--qa-border);
  font-size: 12.5px;
  line-height: 1.7;
  color: var(--qa-muted);
}
.caliber-list {
  display: flex;
  flex-direction: column;
  gap: 10px;
  max-height: 54vh;
  overflow-y: auto;
  padding-right: 4px;
}
.caliber-item {
  display: flex;
  align-items: flex-start;
  gap: 10px;
}
.caliber-name {
  flex: 0 0 140px;
  font-size: 12.5px;
  font-weight: 700;
  line-height: 1.7;
  color: var(--qa-text);
}
.caliber-item p {
  flex: 1;
  margin: 0;
  font-size: 12.5px;
  line-height: 1.7;
  color: var(--qa-muted);
}
.caliber-footnote {
  display: flex;
  align-items: flex-start;
  gap: 6px;
  padding: 9px 11px;
  border-radius: 10px;
  background: rgba(245, 158, 11, 0.08);
  border: 1px solid rgba(245, 158, 11, 0.22);
  color: #b45309;
  font-size: 12px;
  line-height: 1.65;
}
html.dark .caliber-footnote {
  color: #fcd34d;
  background: rgba(245, 158, 11, 0.1);
}
.caliber-footnote .el-icon {
  flex-shrink: 0;
  margin-top: 2px;
}
.caliber-dialog-footer {
  display: flex;
  justify-content: flex-end;
}

/* ============================== Responsive ============================== */
@media (max-width: 1320px) {
  .metric-grid,
  .skeleton-metrics {
    grid-template-columns: repeat(3, minmax(0, 1fr));
  }
}
@media (max-width: 1180px) {
  .charts-row.row-top,
  .charts-row.row-bottom {
    grid-template-columns: minmax(0, 1fr);
  }
  .skeleton-charts {
    grid-template-columns: minmax(0, 1fr);
  }
  .module-chart-scroll,
  .tester-chart-scroll {
    max-height: none;
  }
}
@media (max-width: 900px) {
  .metric-grid,
  .skeleton-metrics {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
  .hero-title {
    font-size: 22px;
  }
  .filter-meta {
    margin-left: 0;
  }
}
@media (max-width: 720px) {
  .report-hero {
    flex-direction: column;
    padding: 16px;
  }
  .hero-actions {
    width: 100%;
    justify-content: flex-start;
  }
  .ring-layout {
    flex-direction: column;
    align-items: stretch;
  }
  .ring-chart-wrap {
    margin: 0 auto;
  }
  .ring-side {
    width: 100%;
  }
  .inc-grid {
    grid-template-columns: repeat(3, minmax(0, 1fr));
  }
  .filter-controls {
    gap: 10px;
    width: 100%;
  }
  .filter-field {
    flex-wrap: wrap;
  }
  .module-select {
    width: 184px;
  }
  .tester-select {
    width: 148px;
  }
  .card-head {
    flex-wrap: wrap;
  }
  .card-head-right {
    justify-content: flex-start;
  }
  .status-item-grid {
    grid-template-columns: minmax(0, 1fr);
  }
  .team-strip {
    gap: 8px 12px;
  }
  .caliber-strip {
    flex-wrap: wrap;
  }
  .caliber-more {
    margin-left: auto;
  }
  .caliber-name {
    flex-basis: 96px;
  }
  .empty-banner {
    flex-wrap: wrap;
  }
  .empty-banner-actions {
    width: 100%;
  }
}
@media (max-width: 480px) {
  .metric-grid,
  .skeleton-metrics {
    grid-template-columns: minmax(0, 1fr);
  }
  .filter-field {
    width: 100%;
  }
  .module-select,
  .tester-select {
    flex: 1;
    width: auto;
    min-width: 0;
  }
  .date-stepper {
    flex: 1;
    flex-wrap: nowrap;
    gap: 4px;
  }
  .date-stepper :deep(.date-picker) {
    --el-date-editor-width: 136px;
    width: 136px;
    flex: 0 0 136px;
  }
  .section-label {
    letter-spacing: 0.04em;
  }
  .caliber-name {
    flex-basis: 78px;
  }
}
</style>
