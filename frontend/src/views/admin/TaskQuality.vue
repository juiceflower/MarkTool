<template>
  <div :class="embedded ? 'quality-page quality-page--embedded' : 'workspace-page quality-page'">
    <header v-if="!embedded" class="workspace-heading quality-heading">
      <div>
        <v-btn v-if="task" :to="{ name: 'taskWorkspace', params: { id: task.id }, query: { tab: 'progress' } }" variant="text"
          prepend-icon="mdi-arrow-left" class="ml-n4 mb-1">返回任务进度</v-btn>
        <h1>任务质检与终审</h1>
        <p v-if="task">{{ task.name }} · L1 黄金题拦截、L2 多人一致性评估、L3 AI 视觉分歧审计与终审裁定</p>
      </div>
      <div v-if="runs.length" class="batch-picker">
        <v-select
          :model-value="selectedRunId"
          :items="runs"
          :item-title="runTitle"
          item-value="id"
          label="当前质检批次"
          variant="outlined"
          density="compact"
          hide-details
          @update:model-value="load"
        >
          <template #selection="{ item }">批次 #{{ item.value }}</template>
        </v-select>
      </div>
    </header>

    <v-alert v-if="error" type="error" variant="tonal" class="mb-4" closable @click:close="error = ''">{{ error }}</v-alert>
    <v-alert v-if="success" type="success" variant="tonal" class="mb-4" closable @click:close="success = ''">{{ success }}</v-alert>

    <!-- L1 人员质检栏：黄金校准题通过率与一键屏蔽划水标注员 -->
    <v-card v-if="goldQc.length" flat class="workspace-panel pa-5 mb-4 l1-gold-panel">
      <div class="d-flex align-center justify-space-between flex-wrap ga-2 mb-3">
        <div>
          <div class="d-flex align-center ga-2">
            <v-chip size="x-small" color="amber-darken-3" variant="flat">L1 人员质检</v-chip>
            <h2 class="workspace-section-title">黄金校准题与异常人员过滤</h2>
          </div>
          <p class="text-caption text-medium-emphasis mt-1">
            屏蔽未通过黄金题的异常人员后，点击下方「运行新质检」即可用干净票重算 L2 一致率，原始记录始终安全保留。
          </p>
        </div>
        <v-chip v-if="excludedCount" size="small" color="error" variant="tonal">
          已屏蔽 {{ excludedCount }} 人
        </v-chip>
      </div>

      <div class="l1-annotator-grid">
        <div
          v-for="item in goldQc"
          :key="item.user_task_id"
          class="l1-user-card"
          :class="{
            'l1-user-card--excluded': item.is_excluded,
            'l1-user-card--warn': !item.is_excluded && (item.status === 'FAIL' || item.status === 'WARN'),
          }"
        >
          <div class="d-flex align-center justify-space-between ga-2 mb-1">
            <div class="d-flex align-center ga-2 min-w-0">
              <strong class="text-body-2 text-truncate">{{ item.username }}</strong>
              <v-chip
                v-if="item.gold_total > 0"
                size="x-small"
                :color="item.status === 'PASS' ? 'success' : item.status === 'WARN' ? 'warning' : item.status === 'FAIL' ? 'error' : 'secondary'"
                variant="tonal"
              >
                {{ item.pass_rate != null ? `黄金 ${Math.round(item.pass_rate * 100)}% (${item.gold_passed}/${item.gold_answered})` : '待作答' }}
              </v-chip>
              <v-chip v-else size="x-small" color="secondary" variant="outlined">无黄金题</v-chip>
            </div>
            <v-btn
              size="x-small"
              :color="item.is_excluded ? 'success' : 'error'"
              :variant="item.is_excluded ? 'tonal' : 'outlined'"
              :loading="togglingExcludeId === item.user_task_id"
              @click="toggleExclude(item)"
            >
              {{ item.is_excluded ? '恢复计入' : '屏蔽记录' }}
            </v-btn>
          </div>
          <div class="text-caption text-medium-emphasis">
            常规 {{ item.regular_count }} 题
            <span v-if="item.is_excluded" class="text-error ml-2">· 已屏蔽（{{ item.exclude_reason || 'L1 异常' }}）</span>
          </div>
        </div>
      </div>
    </v-card>

    <!-- L2 规则与运行条 -->
    <div v-if="task" class="workspace-panel quality-controls">
      <div class="rules-copy">
        <div class="d-flex align-center ga-2">
          <v-chip size="x-small" color="primary" variant="flat">L2 样本质检</v-chip>
          <h2 class="workspace-section-title">质检判定规则</h2>
        </div>
        <p>合并原任务与已完成复标轮次计算（自动过滤 L1 屏蔽人员与隐藏黄金题）；平局计入有效票，跳过不计票。</p>
      </div>
      <v-form class="quality-form" @submit.prevent="runQuality">
        <v-select
          v-if="embedded && runs.length"
          :model-value="selectedRunId"
          :items="runs"
          :item-title="runTitle"
          item-value="id"
          label="质检批次"
          variant="outlined"
          density="compact"
          hide-details
          style="min-width: 140px;"
          @update:model-value="load"
        >
          <template #selection="{ item }">批次 #{{ item.value }}</template>
        </v-select>
        <v-text-field v-model="minVotes" label="最低有效票数" type="number" :min="2" :max="20"
          variant="outlined" density="compact" hide-details />
        <v-text-field v-model="threshold" label="一致性阈值 (0–1)" type="number" :min="0" :max="1" step="0.05"
          variant="outlined" density="compact" hide-details />
        <v-btn color="primary" rounded="lg" prepend-icon="mdi-play-outline" type="submit"
          :loading="running" :disabled="!finished">
          运行新质检
        </v-btn>
      </v-form>
    </div>

    <!-- L3 多模态 AI 任务级根因诊断与规范补丁面板 -->
    <v-card v-if="result" flat class="workspace-panel pa-5 mt-4 l3-ai-panel">
      <div class="d-flex align-center justify-space-between flex-wrap ga-3 mb-3">
        <div>
          <div class="d-flex align-center flex-wrap ga-2">
            <v-chip size="x-small" color="deep-purple" variant="flat" prepend-icon="mdi-sparkles">L3 AI 视觉质检</v-chip>
            <h2 class="workspace-section-title">争议样本根因诊断与复标规范建议</h2>
            <v-chip size="x-small" :color="aiTelemetry?.configured ? 'success' : 'secondary'" variant="tonal">
              {{ aiTelemetry?.configured ? `VLM: ${aiTelemetry.vision_model}` : '本地演示模式（配置 AI_API_KEY 切换真实 VLM）' }}
            </v-chip>
          </div>
          <p class="text-caption text-medium-emphasis mt-1">
            仅针对 L2 脚本筛出的 Top 低一致争议样本看图归因，提炼可附入下一轮复标的规范补丁，并追踪终审采纳率。
          </p>
        </div>
        <div class="d-flex align-center flex-wrap ga-2">
          <v-chip v-if="aiTelemetry?.direct_adoption_rate != null" size="x-small" color="success" variant="tonal">
            AI 终审直接采纳率 {{ percent(aiTelemetry.direct_adoption_rate) }}
          </v-chip>
          <v-chip v-if="aiTelemetry?.total_tokens" size="x-small" color="secondary" variant="outlined">
            累计 {{ aiTelemetry.total_tokens }} tokens
          </v-chip>
          <v-btn
            color="deep-purple"
            variant="flat"
            size="small"
            rounded="lg"
            prepend-icon="mdi-auto-fix"
            :loading="runningTaskDiagnosis"
            @click="runTaskDiagnosis"
          >
            {{ taskDiagnosis ? '重新运行任务诊断' : '运行任务级 AI 诊断' }}
          </v-btn>
        </div>
      </div>

      <div v-if="taskDiagnosis?.result" class="ai-diagnosis-body">
        <p class="text-body-2 mb-3">{{ taskDiagnosis.result.executive_summary }}</p>

        <div class="diagnosis-grid">
          <div class="diag-box">
            <div class="text-caption font-weight-bold text-medium-emphasis mb-2">优先处理建议</div>
            <ul class="diag-list">
              <li v-for="(act, idx) in (taskDiagnosis.result.priority_actions || [])" :key="idx">{{ act }}</li>
            </ul>
          </div>

          <div class="diag-box">
            <div class="d-flex align-center justify-space-between mb-2">
              <span class="text-caption font-weight-bold text-medium-emphasis">复标规范补丁（可带入复标任务描述）</span>
              <v-btn
                v-if="combinedGuidelinePatch"
                size="x-small"
                variant="tonal"
                color="primary"
                prepend-icon="mdi-content-copy"
                @click="copyGuidelinePatch"
              >
                复制规范
              </v-btn>
            </div>
            <div v-if="taskDiagnosis.result.guideline_patches?.length" class="d-grid ga-2">
              <div v-for="(p, idx) in taskDiagnosis.result.guideline_patches" :key="idx" class="patch-item">
                <strong class="text-caption">{{ p.question }}</strong>
                <div class="text-caption text-medium-emphasis">{{ p.suggested_addition }}</div>
              </div>
            </div>
            <p v-else class="text-caption text-medium-emphasis mb-0">当前各题目口径整体清晰，无需额外补充规范。</p>
          </div>
        </div>
      </div>
    </v-card>

    <v-progress-linear v-if="loading" indeterminate color="primary" class="mt-3" />

    <v-alert v-if="pendingRounds" type="info" variant="tonal" density="compact" class="mt-4">
      有 {{ pendingRounds }} 轮复标已提交但尚未纳入当前批次。点击上方「运行新质检」即可合并重算。
    </v-alert>

    <!-- KPI + 样本分布 + 批次对比 -->
    <section v-if="result && selectedRun" aria-label="质检概览" class="quality-results">
      <QualityOverview
        v-model="sampleFilter"
        :samples="result.samples"
        :runs="runs"
        :run="selectedRun"
        :rounds="rounds"
        :endpoint="endpoint"
        :groups="sampleGroups"
        :adjudications="adjudications"
      />
    </section>

    <!-- 三视角明细表（带缩略图、直观一致性条、彩色答案胶囊） -->
    <v-card v-if="result" flat class="workspace-panel quality-results detail-tabs-card">
      <div class="tabs-header">
        <v-tabs v-model="tab" show-arrows color="primary">
          <v-tab value="samples" prepend-icon="mdi-image-search-outline">
            样本质检 ({{ filteredSamples.length }})
          </v-tab>
          <v-tab value="records" prepend-icon="mdi-format-list-bulleted">
            记录明细 ({{ result.records.length }})
          </v-tab>
          <v-tab value="annotators" prepend-icon="mdi-account-check-outline">
            标注者表现 ({{ result.annotators.length }})
          </v-tab>
        </v-tabs>
      </div>

      <!-- 1. 样本质检表 -->
      <div v-show="tab === 'samples'">
        <v-data-table
          :mobile-breakpoint="640"
          density="comfortable"
          :headers="sampleHeaders"
          :items="filteredSamples"
          item-value="sample_id"
          :items-per-page="10"
          hover
        >
          <!-- 样本缩略图 + 名称 + 轮次徽标 -->
          <template #item.label="{ item }">
            <div class="sample-cell py-2">
              <div class="sample-thumb-wrap" @click="sampleDetail = item">
                <template v-if="sampleMedia[String(item.sample_id)]?.sides">
                  <div class="mini-pair-thumbs">
                    <v-img
                      v-for="side in sampleMedia[String(item.sample_id)].sides"
                      :key="side.side"
                      :src="side.file_url"
                      width="52"
                      height="44"
                      cover
                      rounded="md"
                    />
                  </div>
                </template>
                <v-avatar v-else-if="sampleMedia[String(item.sample_id)]?.file_url" size="50" rounded="lg">
                  <v-img :src="sampleMedia[String(item.sample_id)].file_url" cover />
                </v-avatar>
                <v-avatar v-else size="44" rounded="lg" color="primary" variant="tonal">
                  <v-icon size="20">mdi-image-outline</v-icon>
                </v-avatar>
              </div>
              <div class="min-w-0">
                <div class="sample-cell-title" @click="sampleDetail = item">{{ item.label }}</div>
                <div class="d-flex align-center flex-wrap ga-1 mt-1">
                  <v-chip size="x-small" variant="tonal" color="secondary">
                    {{ item.rounds?.length > 1 ? `已含 ${item.rounds.length - 1} 轮复标` : '原始轮次' }}
                  </v-chip>
                  <v-chip size="x-small" :color="item.votes >= selectedRun.rules.min_votes ? 'success' : 'warning'" variant="tonal">
                    {{ item.votes }} / {{ selectedRun.rules.min_votes }} 票
                  </v-chip>
                </div>
              </div>
            </div>
          </template>

          <!-- 一致性可视化进度条（带阈值刻线） -->
          <template #item.agreement="{ item }">
            <div v-if="item.agreement != null && selectedRun" class="agreement-cell">
              <div class="d-flex align-center justify-space-between ga-2">
                <strong :class="agreementToneClass(item.agreement)">{{ percent(item.agreement) }}</strong>
                <span class="text-caption text-medium-emphasis">
                  {{ item.agreement >= selectedRun.rules.agreement_threshold ? '达标' : '偏低' }}
                </span>
              </div>
              <div class="agreement-track" aria-hidden="true">
                <span
                  class="agreement-fill"
                  :class="agreementToneClass(item.agreement)"
                  :style="{ width: `${item.agreement * 100}%` }"
                />
                <span
                  class="threshold-mark"
                  :title="`阈值 ${percent(selectedRun.rules.agreement_threshold)}`"
                  :style="{ left: `${selectedRun.rules.agreement_threshold * 100}%` }"
                />
              </div>
            </div>
            <v-chip v-else size="small" color="secondary" variant="tonal">票数不足未判定</v-chip>
          </template>

          <!-- 质检状态与复标建议 -->
          <template #item.suggestion="{ item }">
            <div v-if="!item.suggestion">
              <v-chip size="small" color="success" variant="tonal" prepend-icon="mdi-check-circle-outline">
                已达标
              </v-chip>
            </div>
            <div v-else class="d-grid ga-1">
              <div class="d-flex flex-wrap ga-1">
                <v-chip
                  v-for="code in item.suggestion.reasons"
                  :key="code"
                  size="x-small"
                  :color="code === 'LOW_AGREEMENT' ? 'error' : 'warning'"
                  variant="tonal"
                >
                  {{ reasons[code] }}
                </v-chip>
              </div>
              <span class="text-caption text-medium-emphasis">{{ suggestionStatus(item) }}</span>
            </div>
          </template>

          <!-- 终审裁定 -->
          <template #item.adjudication="{ item }">
            <div v-if="adjudications[String(item.sample_id)]">
              <v-chip size="small" color="success" variant="tonal" prepend-icon="mdi-gavel">
                已裁定
              </v-chip>
              <div class="text-caption text-medium-emphasis mt-1">
                {{ formatAdjudicationSummary(adjudications[String(item.sample_id)]) }}
              </div>
            </div>
            <span v-else class="text-caption text-medium-emphasis">未裁定</span>
          </template>

          <!-- 操作按钮 -->
          <template #item.actions="{ item }">
            <div class="d-flex flex-wrap ga-1">
              <v-btn variant="tonal" color="secondary" size="small" prepend-icon="mdi-eye-outline"
                @click="sampleDetail = item">
                详情
              </v-btn>
              <v-btn color="deep-purple" variant="tonal" size="small" prepend-icon="mdi-sparkles"
                :loading="auditingSampleId === item.sample_id"
                @click="openAdjudicationWithAI(item)">
                AI 审阅
              </v-btn>
              <v-btn color="success" variant="tonal" size="small" prepend-icon="mdi-gavel"
                @click="openAdjudication(item)">
                {{ adjudications[String(item.sample_id)] ? '改裁定' : '终审' }}
              </v-btn>
              <v-btn v-if="item.suggestion" color="primary" variant="outlined" size="small"
                :disabled="!canConfirm(item)" @click="openConfirmation(item)">
                复标
              </v-btn>
            </div>
          </template>
        </v-data-table>
      </div>

      <!-- 2. 记录明细表（可读答案 + 状态色标） -->
      <div v-show="tab === 'records'">
        <v-data-table
          :mobile-breakpoint="640"
          density="comfortable"
          :headers="recordHeaders"
          :items="result.records"
          :item-value="recordKey"
          :items-per-page="12"
          hover
        >
          <template #item.sample_id="{ item }">
            <strong>#{{ item.sample_id }}</strong>
          </template>
          <template #item.template_id="{ item }">
            <span class="text-body-2">{{ templateQuestion(item.template_id) }}</span>
          </template>
          <template #item.round_number="{ item }">
            <v-chip size="x-small" :color="item.round_number ? 'primary' : 'secondary'" variant="tonal">
              {{ item.round_number === 0 ? '原始轮次' : `第 ${item.round_number} 轮` }}
            </v-chip>
          </template>
          <template #item.status="{ item }">
            <v-chip size="x-small" :color="statusColors[item.status] || 'secondary'" variant="tonal">
              {{ statuses[item.status] || item.status }}
            </v-chip>
          </template>
          <template #item.answers="{ item }">
            <v-chip v-if="item.answers?.length" size="small" color="primary" variant="tonal">
              {{ formatAnswerDisplay(item.template_id, item.answers) }}
            </v-chip>
            <span v-else class="text-medium-emphasis">—</span>
          </template>
          <template #item.agreement="{ item }">
            <div v-if="item.agreement != null" class="mini-bar-cell">
              <strong :class="agreementToneClass(item.agreement)">{{ percent(item.agreement) }}</strong>
              <div class="mini-bar-track">
                <span class="agreement-fill" :class="agreementToneClass(item.agreement)" :style="{ width: `${item.agreement * 100}%` }" />
              </div>
            </div>
            <span v-else class="text-medium-emphasis">—</span>
          </template>
        </v-data-table>
      </div>

      <!-- 3. 标注者表现表 -->
      <div v-show="tab === 'annotators'">
        <v-data-table
          :mobile-breakpoint="640"
          density="comfortable"
          :headers="annotatorHeaders"
          :items="result.annotators"
          item-value="user_id"
          :items-per-page="10"
          hover
        >
          <template #item.username="{ item }">
            <div class="d-flex align-center ga-2 py-1">
              <v-avatar size="32" color="primary" variant="tonal">
                <span class="text-caption font-weight-bold">{{ (item.username || '?').slice(0, 1).toUpperCase() }}</span>
              </v-avatar>
              <strong>{{ item.username }}</strong>
            </div>
          </template>
          <template #item.counts="{ item }">
            <div class="d-flex flex-wrap ga-1">
              <v-chip
                v-for="(count, key) in item.counts"
                :key="key"
                size="x-small"
                :color="statusColors[key] || 'secondary'"
                variant="tonal"
              >
                {{ statuses[key] || key }} {{ count }}
              </v-chip>
            </div>
          </template>
          <template #item.agreement="{ item }">
            <div v-if="item.agreement != null" class="mini-bar-cell">
              <strong :class="agreementToneClass(item.agreement)">{{ percent(item.agreement) }}</strong>
              <div class="mini-bar-track">
                <span class="agreement-fill" :class="agreementToneClass(item.agreement)" :style="{ width: `${item.agreement * 100}%` }" />
              </div>
            </div>
            <span v-else class="text-medium-emphasis">—</span>
          </template>
        </v-data-table>
      </div>
    </v-card>

    <!-- 复标轮次追踪卡片 -->
    <v-card v-if="rounds.length" flat class="workspace-panel quality-results">
      <div class="rounds-head">
        <h3 class="workspace-section-title">追加复标轮次</h3>
        <v-chip size="x-small" color="primary" variant="tonal">共 {{ rounds.length }} 轮</v-chip>
      </div>
      <div class="rounds-list">
        <router-link
          v-for="round in rounds"
          :key="round.id"
          :to="{ name: 'taskWorkspace', params: { id: round.id }, query: { tab: 'progress' } }"
          class="round-row"
        >
          <div class="d-flex align-center ga-3 flex-wrap">
            <v-chip size="small" color="primary" variant="tonal">第 {{ round.round_number }} 轮</v-chip>
            <div>
              <div class="font-weight-bold text-body-2">样本 #{{ round.reannotation_sample_id }}</div>
              <div class="text-caption text-medium-emphasis">
                新增 {{ round.annotator_count }} 位标注者 · 来自质检批次 #{{ round.quality_run_id }}
              </div>
            </div>
          </div>
          <div class="d-flex align-center ga-2">
            <v-chip size="small" :color="getStatusColor(round.status)" variant="tonal">
              {{ getStatusText(round.status) }}
            </v-chip>
            <v-icon size="18" color="secondary">mdi-chevron-right</v-icon>
          </div>
        </router-link>
      </div>
    </v-card>

    <!-- 可视化样本质检详情弹窗（图片 + 题型指标 + 轮次演化 + 快捷进入终审裁定） -->
    <v-dialog :model-value="Boolean(sampleDetail)" max-width="860" scrollable
      @update:model-value="visible => { if (!visible) sampleDetail = null }">
      <v-card v-if="sampleDetail" rounded="lg">
        <v-card-title class="d-flex align-center justify-space-between pa-4 border-b">
          <div>
            <div class="text-subtitle-1 font-weight-bold">{{ sampleDetail.label }}</div>
            <div class="text-caption text-medium-emphasis">
              最少有效票数 {{ sampleDetail.votes }} 票 · 最低一致性 {{ percent(sampleDetail.agreement) }}
            </div>
          </div>
          <v-btn icon="mdi-close" variant="text" size="small" aria-label="关闭弹窗" @click="sampleDetail = null" />
        </v-card-title>
        <v-card-text class="pa-5">
          <div class="detail-modal-grid">
            <!-- 左侧样本图预览 -->
            <div>
              <div v-if="sampleMedia[String(sampleDetail.sample_id)]" class="adj-media mb-4">
                <PairImages v-if="sampleMedia[String(sampleDetail.sample_id)].sides"
                  :sides="sampleMedia[String(sampleDetail.sample_id)].sides" :height="210" />
                <v-img v-else :src="sampleMedia[String(sampleDetail.sample_id)].file_url" max-height="260" contain />
              </div>
              <div class="text-caption font-weight-bold text-medium-emphasis mb-2">全部标注记录</div>
              <div v-if="recordsForSample(sampleDetail.sample_id).length" class="adj-votes">
                <div v-for="rec in recordsForSample(sampleDetail.sample_id)" :key="recordKey(rec)" class="adj-vote-item">
                  <div>
                    <strong class="text-body-2">{{ rec.username }}</strong>
                    <span class="text-caption text-medium-emphasis ml-2">
                      {{ rec.round_number === 0 ? '原始轮次' : `第 ${rec.round_number} 轮` }}
                    </span>
                  </div>
                  <v-chip size="x-small" :color="rec.status === 'VALID' ? 'primary' : 'warning'" variant="tonal">
                    {{ rec.answers?.length ? formatAnswerDisplay(rec.template_id, rec.answers) : statuses[rec.status] }}
                  </v-chip>
                </div>
              </div>
            </div>

            <!-- 右侧逐题一致性与轮次演化 -->
            <div class="d-grid ga-3">
              <div v-for="metric in sampleDetail.templates" :key="metric.template_id" class="metric-card">
                <div class="d-flex align-center justify-space-between ga-2 mb-2">
                  <strong class="text-body-2">{{ metric.question }}</strong>
                  <v-chip size="x-small" color="primary" variant="tonal">{{ metrics[metric.metric] }}</v-chip>
                </div>
                <div class="d-flex align-center justify-space-between text-caption mb-1">
                  <span>有效票数：<strong>{{ metric.votes }}</strong></span>
                  <span>一致性：<strong :class="agreementToneClass(metric.agreement)">{{ percent(metric.agreement) }}</strong></span>
                </div>
                <div class="agreement-track mb-3">
                  <span
                    v-if="metric.agreement != null"
                    class="agreement-fill"
                    :class="agreementToneClass(metric.agreement)"
                    :style="{ width: `${metric.agreement * 100}%` }"
                  />
                  <span v-if="selectedRun" class="threshold-mark"
                    :style="{ left: `${selectedRun.rules.agreement_threshold * 100}%` }" />
                </div>
                <div class="round-timeline">
                  <div v-for="(detail, number) in metric.round_metrics" :key="number" class="timeline-step">
                    <span class="timeline-label">{{ Number(number) === 0 ? '原始轮次' : `第 ${number} 轮` }}</span>
                    <span class="text-caption text-medium-emphasis">{{ formatCounts(detail.counts) }}</span>
                    <strong class="timeline-score">{{ percent(detail.agreement) }}</strong>
                  </div>
                </div>
              </div>
            </div>
          </div>
        </v-card-text>
        <v-card-actions class="px-5 pb-4">
          <v-btn color="success" variant="tonal" prepend-icon="mdi-gavel"
            @click="() => { const target = sampleDetail; sampleDetail = null; openAdjudication(target) }">
            {{ adjudications[String(sampleDetail.sample_id)] ? '修改终审裁定' : '去终审裁定' }}
          </v-btn>
          <v-spacer />
          <v-btn variant="text" @click="sampleDetail = null">关闭</v-btn>
        </v-card-actions>
      </v-card>
    </v-dialog>

    <ActionDialog :model-value="Boolean(confirmSample)" title="追加复标？"
      :description="confirmSample ? `${confirmSample.label}将分配给未参与过该样本的空闲标注者。` : ''"
      confirm-label="创建并分配" :busy="confirming"
      @update:model-value="visible => { if (!visible) confirmSample = null }" @confirm="confirmRound">
      <v-text-field v-if="confirmSample" v-model="additionalCount" label="新增标注者人数" type="number"
        :min="1" :max="confirmSample.suggestion.additional_votes" :disabled="confirming" variant="outlined" density="compact" class="mt-3" />
      <v-textarea v-if="confirmSample" v-model="reannotationGuidelineNote" label="本轮复标规范补充（可选，可自动带入 AI 诊断建议）"
        rows="2" variant="outlined" density="compact" class="mt-2" hide-details />
      <v-alert v-if="confirmError" type="error" variant="tonal" density="compact" class="mt-2">{{ confirmError }}</v-alert>
    </ActionDialog>

    <!-- 管理员终审裁定弹窗（集成 L3 单样本 AI 视觉分析 + 一键预填 + 一键转黄金题） -->
    <v-dialog :model-value="Boolean(adjudicateSample)" max-width="920" scrollable
      @update:model-value="visible => { if (!visible && !adjudicating) adjudicateSample = null }">
      <v-card v-if="adjudicateSample" rounded="lg">
        <v-card-title class="d-flex align-center justify-space-between pa-4 border-b">
          <div>
            <div class="text-subtitle-1 font-weight-bold">终审裁定 · {{ adjudicateSample.label }}</div>
            <div class="text-caption text-medium-emphasis">管理员直接拍板最终真值（Ground Truth），可借助 AI 视觉拆解分歧并一键沉淀为黄金校准题</div>
          </div>
          <v-btn icon="mdi-close" variant="text" size="small" aria-label="关闭弹窗"
            :disabled="adjudicating" @click="adjudicateSample = null" />
        </v-card-title>
        <v-card-text class="pa-5">
          <!-- L3 单样本 AI 视觉分歧拆解卡片 -->
          <div class="ai-sample-box mb-4">
            <div class="d-flex align-center justify-space-between flex-wrap ga-2 mb-2">
              <div class="d-flex align-center ga-2">
                <v-chip size="x-small" color="deep-purple" variant="flat" prepend-icon="mdi-sparkles">L3 AI 视觉分歧分析</v-chip>
                <v-chip v-if="activeSampleAudit?.result?.root_cause_label" size="x-small" color="warning" variant="tonal">
                  {{ activeSampleAudit.result.root_cause_label }}
                </v-chip>
                <v-chip v-if="activeSampleAudit?.result?.confidence" size="x-small" color="secondary" variant="outlined">
                  置信度 {{ Math.round(activeSampleAudit.result.confidence * 100) }}%
                </v-chip>
              </div>
              <div class="d-flex ga-2">
                <v-btn
                  v-if="activeSampleAudit?.result?.suggested_decisions && Object.keys(activeSampleAudit.result.suggested_decisions).length"
                  size="x-small"
                  color="success"
                  variant="tonal"
                  prepend-icon="mdi-check-all"
                  @click="applyAISuggestedDecisions"
                >
                  一键填入推荐终审
                </v-btn>
                <v-btn
                  size="x-small"
                  color="deep-purple"
                  variant="tonal"
                  prepend-icon="mdi-auto-fix"
                  :loading="auditingSampleId === adjudicateSample.sample_id"
                  @click="runSampleAudit(adjudicateSample.sample_id)"
                >
                  {{ activeSampleAudit ? '重新分析' : 'AI 看图分析分歧' }}
                </v-btn>
              </div>
            </div>

            <div v-if="activeSampleAudit?.result" class="text-body-2">
              <p class="mb-2">{{ activeSampleAudit.result.root_cause_summary }}</p>
              <ul v-if="activeSampleAudit.result.visual_observations?.length" class="diag-list mb-2">
                <li v-for="(obs, idx) in activeSampleAudit.result.visual_observations" :key="idx">{{ obs }}</li>
              </ul>
              <div class="d-flex flex-wrap align-center ga-2 text-caption text-medium-emphasis">
                <strong class="text-deep-purple">{{ activeSampleAudit.result.recommended_action_label }}</strong>
                <span v-if="activeSampleAudit.result.guideline_tip">· 规范提示：{{ activeSampleAudit.result.guideline_tip }}</span>
              </div>
            </div>
            <p v-else class="text-caption text-medium-emphasis mb-0">
              点击右上角「AI 看图分析分歧」，系统将结合原图与标注员投票拆解视觉差异，并给出可一键填入的参考终审答案。
            </p>
          </div>

          <div class="adj-grid">
            <div>
              <div v-if="activeSampleMedia" class="adj-media mb-4">
                <PairImages v-if="activeSampleMedia.sides" :sides="activeSampleMedia.sides" :height="220" />
                <v-img v-else :src="activeSampleMedia.file_url" max-height="260" contain />
              </div>
              <div class="text-caption font-weight-bold text-medium-emphasis mb-2">各标注员历史作答参考</div>
              <div v-if="sampleRecordsForAdjudication.length" class="adj-votes">
                <div v-for="rec in sampleRecordsForAdjudication" :key="recordKey(rec)" class="adj-vote-item">
                  <span class="font-weight-medium">{{ rec.username }}</span>
                  <span class="text-caption text-medium-emphasis">
                    {{ rec.round_number === 0 ? '原始轮次' : `第 ${rec.round_number} 轮` }}
                  </span>
                  <v-chip size="x-small" color="primary" variant="tonal">
                    {{ formatAnswerDisplay(rec.template_id, rec.answers) }}
                  </v-chip>
                </div>
              </div>
              <p v-else class="text-caption text-medium-emphasis">暂无历史作答</p>
            </div>

            <div class="d-grid ga-3">
              <div v-for="tpl in taskTemplates" :key="tpl.id" class="adj-question-box">
                <div class="font-weight-bold text-body-2 mb-2">{{ tpl.question }}</div>
                <v-radio-group v-if="tpl.annotation_type === 'PREFERENCE'" v-model="adjForm[tpl.id]" density="compact" hide-details color="primary">
                  <v-radio label="偏好左图（FIRST）" value="FIRST" />
                  <v-radio label="偏好右图（SECOND）" value="SECOND" />
                  <v-radio label="平局（TIE）" value="TIE" />
                  <v-radio label="跳过（SKIP）" value="SKIP" />
                </v-radio-group>
                <v-radio-group v-else-if="tpl.annotation_type === 'SINGLE'" v-model="adjForm[tpl.id]" density="compact" hide-details color="primary">
                  <v-radio v-for="opt in tpl.options" :key="opt" :label="opt" :value="opt" />
                </v-radio-group>
                <div v-else-if="tpl.annotation_type === 'MULTI'" class="d-flex flex-wrap ga-2">
                  <v-checkbox v-for="opt in tpl.options" :key="opt" v-model="adjForm[tpl.id]" :label="opt" :value="opt" density="compact" hide-details />
                </div>
                <v-text-field v-else-if="tpl.annotation_type === 'RATING'" v-model="adjForm[tpl.id]"
                  type="number" :min="tpl.config?.min" :max="tpl.config?.max" :step="tpl.config?.step"
                  :hint="`范围 ${tpl.config?.min}–${tpl.config?.max}，步长 ${tpl.config?.step}`" persistent-hint
                  variant="outlined" density="compact" />
                <v-textarea v-else v-model="adjForm[tpl.id]" variant="outlined" density="compact" rows="2" hide-details />
              </div>

              <v-textarea v-model="adjNote" label="裁定说明（可选）" placeholder="记录最终拍板理由，方便后续复盘"
                variant="outlined" density="compact" rows="2" hide-details />
              <v-alert v-if="adjError" type="error" variant="tonal" density="compact">{{ adjError }}</v-alert>
            </div>
          </div>
        </v-card-text>
        <v-card-actions class="px-5 pb-4">
          <v-btn v-if="adjudications[String(adjudicateSample.sample_id)]" color="error" variant="text"
            :disabled="adjudicating" @click="clearAdjudication">
            撤销裁定
          </v-btn>
          <v-btn v-if="adjudications[String(adjudicateSample.sample_id)]" color="amber-darken-3" variant="tonal"
            prepend-icon="mdi-shield-star-outline" :loading="promotingGold" @click="promoteToGold">
            一键设为黄金题
          </v-btn>
          <v-spacer />
          <v-btn variant="text" :disabled="adjudicating" @click="adjudicateSample = null">取消</v-btn>
          <v-btn color="primary" variant="flat" :loading="adjudicating" @click="saveAdjudication">
            保存终审裁定
          </v-btn>
        </v-card-actions>
      </v-card>
    </v-dialog>
  </div>
</template>

<script setup>
import { computed, ref, watch } from 'vue'
import { useRoute } from 'vue-router'
import axios from 'axios'
import { getStatusColor, getStatusText } from '@/utils/taskStatus'
import ActionDialog from '@/components/ActionDialog.vue'
import PairImages from '@/components/PairImages.vue'
import QualityOverview from './components/QualityOverview.vue'

const props = defineProps({
  embedded: { type: Boolean, default: false },
})

const route = useRoute()
const task = ref(null)
const taskTemplates = ref([])
const adjudications = ref({})
const sampleMedia = ref({})
const goldQc = ref([])
const sampleAudits = ref({})
const taskDiagnosis = ref(null)
const aiTelemetry = ref(null)
const togglingExcludeId = ref(null)
const auditingSampleId = ref(null)
const runningTaskDiagnosis = ref(false)
const promotingGold = ref(false)
const reannotationGuidelineNote = ref('')
const result = ref(null)
const runs = ref([])
const rounds = ref([])
const selectedRunId = ref(null)
const loading = ref(false)
const running = ref(false)
const confirming = ref(false)
const error = ref('')
const success = ref('')
const confirmError = ref('')
const confirmSample = ref(null)
const sampleDetail = ref(null)
const adjudicateSample = ref(null)
const adjForm = ref({})
const adjNote = ref('')
const adjError = ref('')
const adjudicating = ref(false)
const minVotes = ref(3)
const threshold = ref(0.6)
const additionalCount = ref(1)
const tab = ref('samples')
const endpoint = computed(() => `/api/annotation/tasks/${route.params.id}`)
const finished = computed(() => ['COMPLETED', 'REVIEWED'].includes(task.value?.status))
const sampleFilter = ref('all')
const selectedRun = computed(() => runs.value.find(run => run.id === selectedRunId.value))
const sampleCategories = [
  { key: 'clear', label: '已达标' },
  { key: 'insufficient', label: '票数不足' },
  { key: 'low', label: '一致性低' },
  { key: 'both', label: '两项均有' },
]

function sampleCategory(sample) {
  const codes = sample.suggestion?.reasons
  if (!codes?.length) return 'clear'
  if (codes.includes('INSUFFICIENT_VOTES')) return codes.includes('LOW_AGREEMENT') ? 'both' : 'insufficient'
  return 'low'
}

const sampleGroups = computed(() => {
  const counts = { clear: 0, insufficient: 0, low: 0, both: 0 }
  for (const sample of result.value?.samples ?? []) counts[sampleCategory(sample)]++
  return sampleCategories.map(group => ({ ...group, count: counts[group.key] }))
})

const filteredSamples = computed(() => {
  const items = result.value?.samples ?? []
  if (sampleFilter.value === 'all') return items
  if (sampleFilter.value === 'attention') return items.filter(sample => Boolean(sample.suggestion))
  return items.filter(sample => sampleCategory(sample) === sampleFilter.value)
})

const pendingRounds = computed(() => {
  if (!result.value || selectedRunId.value !== runs.value[0]?.id) return 0
  const finishedRound = status => ['COMPLETED', 'REVIEWED'].includes(status)
  const samples = new Map(result.value.samples.map(sample => [sample.sample_id, sample]))
  return rounds.value.filter(round => {
    const sample = samples.get(round.reannotation_sample_id)
    if (!sample || !finishedRound(round.status)) return false
    return !sample.rounds.some(saved => saved.task_id === round.id && finishedRound(saved.status))
  }).length
})

watch(selectedRunId, () => { sampleFilter.value = 'all' })
watch(sampleFilter, value => { if (value !== 'all') tab.value = 'samples' })

const sampleHeaders = [
  { key: 'label', title: '样本', minWidth: '250px' },
  { key: 'agreement', title: '最低一致性', minWidth: '150px' },
  { key: 'suggestion', title: '质检状态与建议', sortable: false, minWidth: '170px' },
  { key: 'adjudication', title: '终审裁定', sortable: false, minWidth: '130px' },
  { key: 'actions', title: '操作', sortable: false, minWidth: '235px' },
]
const recordHeaders = [
  { key: 'sample_id', title: '样本', minWidth: '80px' },
  { key: 'template_id', title: '题目', minWidth: '160px' },
  { key: 'username', title: '标注者', minWidth: '130px' },
  { key: 'round_number', title: '轮次', minWidth: '96px' },
  { key: 'status', title: '状态', minWidth: '90px' },
  { key: 'answers', title: '标注答案', sortable: false, minWidth: '140px' },
  { key: 'agreement', title: '与群体一致度', minWidth: '130px' },
]
const annotatorHeaders = [
  { key: 'username', title: '标注者', minWidth: '160px' },
  { key: 'counts', title: '作答分布', sortable: false, minWidth: '180px' },
  { key: 'compared_records', title: '可比较记录', minWidth: '110px' },
  { key: 'agreement', title: '平均一致性', minWidth: '150px' },
]

const reasons = { INSUFFICIENT_VOTES: '票数不足', LOW_AGREEMENT: '一致性低' }
const statuses = {
  VALID: '有效', INVALID: '答案不合规', MISSING: '缺答', SKIPPED: '跳过',
  UNSCORED: '坐标未计分', DUPLICATE: '重复提交',
}
const statusColors = {
  VALID: 'success', SKIPPED: 'secondary', MISSING: 'warning', INVALID: 'error', UNSCORED: 'warning', DUPLICATE: 'warning',
}
const metrics = {
  modal_share: '最高票占比', normalized_exact_match: '文本精确匹配', mean_jaccard: '选项集合重合度',
  normalized_score_closeness: '评分接近度', normalized_point_closeness: '坐标接近度',
  mean_box_iou: '画框交并比 (IoU)',
}
const percent = value => value == null ? '—' : `${(value * 100).toFixed(1)}%`
const recordKey = record => `${record.user_task_id}:${record.sample_id}:${record.template_id}`
const formatCounts = counts => Object.entries(counts).map(([key, count]) => `${statuses[key] || key} ${count}`).join(' · ')
const runTitle = run => `批次 #${run.id} · ${new Date(run.created_at).toLocaleString()} · ≥${run.rules.min_votes}票 / ${percent(run.rules.agreement_threshold)}`

function agreementToneClass(val) {
  if (val == null) return ''
  const limit = selectedRun.value?.rules?.agreement_threshold ?? 0.6
  if (val < limit) return 'tone-low'
  if (val >= 0.85) return 'tone-high'
  return 'tone-mid'
}

function templateQuestion(id) {
  return taskTemplates.value.find(t => String(t.id) === String(id))?.question || `题目 #${id}`
}

function recordsForSample(sampleId) {
  return (result.value?.records || []).filter(r => r.sample_id === sampleId)
}

function message(err, fallback) {
  const data = err.response?.data
  if (Array.isArray(data)) return data.join('，')
  if (typeof data?.detail === 'string') return data.detail
  if (data && typeof data === 'object') return Object.values(data).flat().join('，') || fallback
  return fallback
}

function suggestionStatus(sample) {
  const matching = rounds.value.filter(round => round.reannotation_sample_id === sample.sample_id)
  if (matching.some(round => round.quality_run_id === selectedRunId.value)) return '本批次已发起复标'
  if (matching.some(round => round.status === 'ONGOING')) return '复标进行中'
  if (sample.suggestion.blocked === 'ROUND_LIMIT') return '已达复标上限，建议终审裁定'
  if (sample.suggestion.blocked) return '需重新运行质检'
  return `建议追加 ${sample.suggestion.additional_votes} 人`
}

function canConfirm(sample) {
  return selectedRunId.value === runs.value[0]?.id && !sample.suggestion.blocked && !rounds.value.some(
    round => round.reannotation_sample_id === sample.sample_id &&
      (round.quality_run_id === selectedRunId.value || round.status === 'ONGOING'),
  )
}

async function load(runId) {
  loading.value = true
  error.value = ''
  try {
    const { data } = await axios.get(endpoint.value + '/quality/', {
      params: runId ? { run_id: runId } : {},
    })
    task.value = data.task
    taskTemplates.value = data.templates || []
    adjudications.value = data.adjudications || {}
    sampleMedia.value = data.sample_media || {}
    goldQc.value = data.gold_qc || []
    sampleAudits.value = data.sample_audits || {}
    taskDiagnosis.value = data.task_diagnosis || null
    aiTelemetry.value = data.ai_telemetry || null
    result.value = data.result
    selectedRunId.value = data.selected_run_id
    rounds.value = data.rounds
    runs.value = data.runs
    const rules = runs.value.find(run => run.id === selectedRunId.value)?.rules
    if (rules) {
      minVotes.value = rules.min_votes
      threshold.value = rules.agreement_threshold
    }
  } catch (err) {
    error.value = message(err, '质检加载失败')
  } finally {
    loading.value = false
  }
}

async function runQuality() {
  running.value = true
  success.value = ''
  error.value = ''
  try {
    const { data } = await axios.post(endpoint.value + '/quality/', {
      min_votes: minVotes.value, agreement_threshold: threshold.value,
    })
    await load(data.id)
    success.value = `已生成质检批次 #${data.id}`
  } catch (err) {
    error.value = message(err, '运行质检失败')
  } finally {
    running.value = false
  }
}

function openConfirmation(sample) {
  confirmSample.value = sample
  additionalCount.value = sample.suggestion.additional_votes
  reannotationGuidelineNote.value = combinedGuidelinePatch.value
  confirmError.value = ''
}

async function confirmRound() {
  confirming.value = true
  confirmError.value = ''
  try {
    const { data } = await axios.post(endpoint.value + '/reannotation/', {
      run_id: selectedRunId.value,
      sample_id: confirmSample.value.sample_id,
      annotator_count: additionalCount.value,
      ...(reannotationGuidelineNote.value.trim() ? { guideline_note: reannotationGuidelineNote.value.trim() } : {}),
    })
    confirmSample.value = null
    success.value = `已创建并分配第 ${data.round_number} 轮复标任务`
    await load(selectedRunId.value)
  } catch (err) {
    confirmError.value = message(err, '创建复标任务失败')
  } finally {
    confirming.value = false
  }
}

const excludedCount = computed(() => goldQc.value.filter(item => item.is_excluded).length)
const activeSampleAudit = computed(() =>
  adjudicateSample.value ? sampleAudits.value[String(adjudicateSample.value.sample_id)] || null : null,
)
const combinedGuidelinePatch = computed(() => {
  const patches = taskDiagnosis.value?.result?.guideline_patches || []
  return patches.map(p => `【${p.question}】${p.suggested_addition}`).join('\n')
})

async function toggleExclude(item) {
  togglingExcludeId.value = item.user_task_id
  error.value = ''
  try {
    const { data } = await axios.post(
      `${endpoint.value}/annotators/${item.user_task_id}/exclude/`,
      { is_excluded: !item.is_excluded },
    )
    success.value = `${data.detail}。点击「运行新质检」即可用最新干净样本重算一致率。`
    await load(selectedRunId.value)
  } catch (err) {
    error.value = message(err, '更新屏蔽状态失败')
  } finally {
    togglingExcludeId.value = null
  }
}

async function runSampleAudit(sampleId) {
  auditingSampleId.value = sampleId
  error.value = ''
  try {
    const { data } = await axios.post(`${endpoint.value}/ai-audit/`, { scope: 'SAMPLE', sample_id: sampleId })
    sampleAudits.value = { ...sampleAudits.value, [String(sampleId)]: data }
  } catch (err) {
    error.value = message(err, 'AI 视觉分析失败')
  } finally {
    auditingSampleId.value = null
  }
}

async function openAdjudicationWithAI(sample) {
  openAdjudication(sample)
  if (!sampleAudits.value[String(sample.sample_id)]) {
    await runSampleAudit(sample.sample_id)
  }
}

function applyAISuggestedDecisions() {
  const suggested = activeSampleAudit.value?.result?.suggested_decisions
  if (!suggested) return
  const nextForm = { ...adjForm.value }
  for (const tpl of taskTemplates.value) {
    const vals = suggested[String(tpl.id)]
    if (!vals?.length) continue
    nextForm[tpl.id] = tpl.annotation_type === 'MULTI' ? [...vals] : vals[0]
  }
  adjForm.value = nextForm
  if (!adjNote.value && activeSampleAudit.value?.result?.root_cause_summary) {
    adjNote.value = `参考 AI 视觉分析：${activeSampleAudit.value.result.root_cause_summary}`
  }
}

async function runTaskDiagnosis() {
  runningTaskDiagnosis.value = true
  error.value = ''
  try {
    const { data } = await axios.post(`${endpoint.value}/ai-audit/`, { scope: 'TASK' })
    taskDiagnosis.value = data
    success.value = '已完成 L3 任务级 AI 根因诊断'
  } catch (err) {
    error.value = message(err, 'AI 任务诊断失败')
  } finally {
    runningTaskDiagnosis.value = false
  }
}

async function copyGuidelinePatch() {
  if (!combinedGuidelinePatch.value) return
  try {
    await navigator.clipboard.writeText(combinedGuidelinePatch.value)
    success.value = '已复制《复标规范补丁》到剪贴板'
  } catch {
    error.value = '复制失败，请手动选中复制'
  }
}

async function promoteToGold() {
  if (!adjudicateSample.value) return
  promotingGold.value = true
  adjError.value = ''
  try {
    await axios.post(`${endpoint.value}/adjudication/to-gold/`, {
      sample_id: adjudicateSample.value.sample_id,
      rating_tolerance: 0.5,
    })
    success.value = `已将「${adjudicateSample.value.label}」沉淀为数据集黄金校准题`
  } catch (err) {
    adjError.value = message(err, '设为黄金题失败')
  } finally {
    promotingGold.value = false
  }
}

const activeSampleMedia = computed(() =>
  adjudicateSample.value ? sampleMedia.value[String(adjudicateSample.value.sample_id)] || null : null
)
const sampleRecordsForAdjudication = computed(() => {
  if (!adjudicateSample.value || !result.value?.records) return []
  return result.value.records.filter(r => r.sample_id === adjudicateSample.value.sample_id && r.status === 'VALID')
})

function formatAnswerDisplay(templateId, answers) {
  if (!answers?.length) return '—'
  const tpl = taskTemplates.value.find(t => String(t.id) === String(templateId))
  if (tpl?.annotation_type === 'PREFERENCE') {
    const map = { FIRST: '偏好左图', SECOND: '偏好右图', TIE: '平局', SKIP: '跳过' }
    return answers.map(v => map[v] || v).join('、')
  }
  if (tpl?.annotation_type === 'BBOX') {
    return answers.map((b, i) => `${b.label || `框${i + 1}`} (${Math.round(b.w * 100)}%×${Math.round(b.h * 100)}%)`).join('、')
  }
  if (tpl?.annotation_type === 'POINT' && typeof answers[0] === 'object' && answers[0] !== null) {
    return answers.map((p, i) => `${p.label || `点${i + 1}`} (${Math.round(p.x * 100)}%,${Math.round(p.y * 100)}%)`).join('、')
  }
  return answers.join('、')
}

function formatAdjudicationSummary(adj) {
  if (!adj?.decisions) return ''
  return Object.entries(adj.decisions)
    .map(([tid, vals]) => formatAnswerDisplay(tid, vals))
    .join(' / ')
}

function openAdjudication(sample) {
  adjudicateSample.value = sample
  adjError.value = ''
  const existing = adjudications.value[String(sample.sample_id)]
  adjNote.value = existing?.note || ''
  const nextForm = {}
  for (const tpl of taskTemplates.value) {
    const saved = existing?.decisions?.[String(tpl.id)] ?? []
    nextForm[tpl.id] = tpl.annotation_type === 'MULTI' ? [...saved] : (saved[0] ?? '')
  }
  adjForm.value = nextForm
}

async function saveAdjudication() {
  if (!adjudicateSample.value) return
  adjudicating.value = true
  adjError.value = ''
  try {
    const decisions = {}
    for (const tpl of taskTemplates.value) {
      const val = adjForm.value[tpl.id]
      if (tpl.annotation_type === 'MULTI') {
        if (Array.isArray(val) && val.length) decisions[String(tpl.id)] = val
      } else if (val !== '' && val !== null && val !== undefined) {
        decisions[String(tpl.id)] = [String(val)]
      }
    }
    const { data } = await axios.post(endpoint.value + '/adjudication/', {
      sample_id: adjudicateSample.value.sample_id,
      decisions,
      note: adjNote.value,
    })
    adjudications.value = { ...adjudications.value, [String(data.sample_id)]: data }
    success.value = `已保存「${adjudicateSample.value.label}」的终审裁定`
    adjudicateSample.value = null
    await load(selectedRunId.value)
  } catch (err) {
    adjError.value = message(err, '保存终审裁定失败')
  } finally {
    adjudicating.value = false
  }
}

async function clearAdjudication() {
  if (!adjudicateSample.value) return
  adjudicating.value = true
  adjError.value = ''
  try {
    await axios.delete(endpoint.value + '/adjudication/', {
      data: { sample_id: adjudicateSample.value.sample_id },
    })
    const copy = { ...adjudications.value }
    delete copy[String(adjudicateSample.value.sample_id)]
    adjudications.value = copy
    success.value = '已撤销该样本的终审裁定'
    adjudicateSample.value = null
  } catch (err) {
    adjError.value = message(err, '撤销裁定失败')
  } finally {
    adjudicating.value = false
  }
}

watch(() => route.params.id, () => load(), { immediate: true })
</script>

<style scoped>
.quality-heading { align-items: flex-end; }
.batch-picker { width: min(100%, 240px); background: white; border-radius: 10px; }

.quality-controls {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 14px 24px;
  padding: 16px 20px;
}

.rules-copy { flex: 1 1 220px; }
.rules-copy p { font-size: 0.85rem; color: var(--workspace-muted); margin-top: 3px; }
.quality-form {
  flex: 0 1 520px;
  display: grid;
  grid-template-columns: minmax(0, 1fr) minmax(0, 1fr) auto;
  align-items: center;
  gap: 10px;
}

.quality-results { margin-top: var(--workspace-gap); min-width: 0; }
.detail-tabs-card { overflow: hidden; }
.tabs-header { border-bottom: 1px solid var(--workspace-border); padding-inline: 8px; }

.sample-cell {
  display: flex;
  align-items: center;
  gap: 12px;
}

.sample-thumb-wrap {
  flex: none;
  cursor: pointer;
}

.mini-pair-thumbs {
  display: inline-flex;
  gap: 4px;
  padding: 3px;
  border-radius: 8px;
  background: #0f172a;
}

.sample-cell-title {
  font-weight: 650;
  font-size: 0.88rem;
  color: var(--workspace-ink);
  cursor: pointer;
  overflow-wrap: anywhere;
}

.sample-cell-title:hover {
  color: var(--workspace-accent);
}

.agreement-cell {
  min-width: 124px;
  font-variant-numeric: tabular-nums;
}

.agreement-track,
.mini-bar-track {
  position: relative;
  height: 7px;
  margin-top: 4px;
  background: #e2e8f0;
  border-radius: 999px;
}

.agreement-fill {
  display: block;
  height: 100%;
  border-radius: inherit;
  background: #2553b8;
}

.tone-high { color: #15803d; }
.agreement-fill.tone-high { background: #16a34a; }
.tone-mid { color: #2553b8; }
.agreement-fill.tone-mid { background: #2553b8; }
.tone-low { color: #dc2626; }
.agreement-fill.tone-low { background: #dc2626; }

.threshold-mark {
  position: absolute;
  top: -3px;
  height: 13px;
  width: 2px;
  border-radius: 2px;
  transform: translateX(-50%);
  background: #0f172a;
}

.mini-bar-cell {
  min-width: 96px;
  font-variant-numeric: tabular-nums;
}

.rounds-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 16px 20px;
  border-bottom: 1px solid var(--workspace-border);
}

.rounds-list {
  display: grid;
}

.round-row {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  padding: 14px 20px;
  text-decoration: none;
  color: inherit;
  border-bottom: 1px solid var(--workspace-border);
  transition: background-color 0.14s ease;
}

.round-row:last-child { border-bottom: 0; }
.round-row:hover { background: #f8faff; }

.detail-modal-grid,
.adj-grid {
  display: grid;
  grid-template-columns: minmax(0, 1fr) minmax(0, 1fr);
  gap: 20px;
  align-items: start;
}

.adj-media {
  padding: 10px;
  border-radius: 12px;
  background: #0f172a;
  color: #f8fafc;
}

.adj-votes {
  display: grid;
  gap: 6px;
}

.adj-vote-item {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  padding: 7px 10px;
  border-radius: 8px;
  background: #f8fafc;
  border: 1px solid var(--workspace-border);
  font-size: 0.84rem;
}

.metric-card,
.adj-question-box {
  padding: 13px 15px;
  border-radius: 12px;
  background: #f8fafd;
  border: 1px solid var(--workspace-border);
}

.round-timeline {
  display: grid;
  gap: 6px;
}

.timeline-step {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  padding: 6px 10px;
  border-radius: 8px;
  background: #ffffff;
  border: 1px solid var(--workspace-border);
  font-size: 0.8rem;
}

.timeline-label {
  font-weight: 650;
  color: var(--workspace-ink);
}

.timeline-score {
  font-variant-numeric: tabular-nums;
  color: var(--workspace-accent);
}

.l1-annotator-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(250px, 1fr));
  gap: 10px;
}

.l1-user-card {
  padding: 10px 12px;
  border-radius: 10px;
  background: #f8fafd;
  border: 1px solid var(--workspace-border);
}

.l1-user-card--warn {
  background: #fffbeb;
  border-color: #fde68a;
}

.l1-user-card--excluded {
  background: #fef2f2;
  border-color: #fecaca;
}

.l3-ai-panel {
  border-color: #ddd6fe;
  background: linear-gradient(180deg, #faf8ff 0%, #ffffff 100%);
}

.ai-diagnosis-body {
  padding-top: 12px;
  border-top: 1px solid #ede9fe;
}

.diagnosis-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 14px;
}

.diag-box {
  padding: 12px 14px;
  border-radius: 10px;
  background: #ffffff;
  border: 1px solid #e5e7eb;
}

.diag-list {
  margin: 0;
  padding-left: 18px;
  font-size: 0.84rem;
  color: #334155;
  display: grid;
  gap: 6px;
}

.patch-item {
  padding: 8px 10px;
  border-radius: 8px;
  background: #f8fafc;
  border-left: 3px solid #7c3aed;
}

.ai-sample-box {
  padding: 14px 16px;
  border-radius: 12px;
  background: #f5f3ff;
  border: 1px solid #ddd6fe;
}

@media (max-width: 760px) {
  .detail-modal-grid,
  .adj-grid,
  .diagnosis-grid { grid-template-columns: minmax(0, 1fr); }
}

@media (max-width: 520px) {
  .quality-form { grid-template-columns: repeat(2, minmax(0, 1fr)); }
  .quality-form .v-btn { grid-column: 1 / -1; justify-self: start; }
}
</style>
