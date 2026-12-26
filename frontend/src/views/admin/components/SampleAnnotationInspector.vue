<template>
  <section class="workspace-panel inspector-shell" aria-labelledby="sample-annotation-title">
    <!-- 顶部栏：样本定位、共识状态、快捷翻页 -->
    <header class="inspector-topbar">
      <div class="topbar-left">
        <span class="sample-index-pill">
          第 {{ sampleIndex + 1 }} / {{ totalSamples }} 项
        </span>
        <div>
          <div class="d-flex align-center flex-wrap ga-2">
            <h2 id="sample-annotation-title" ref="headingRef" tabindex="-1" class="workspace-section-title">
              {{ isPair ? '图片对' : '图片' }} #{{ originalImage.id }} 的标注详情
            </h2>
            <v-chip size="x-small" color="primary" variant="tonal">
              {{ annotators.length }} 位标注者
            </v-chip>
            <v-chip v-if="overallConsensusBadge" size="x-small" :color="overallConsensusBadge.color" variant="tonal">
              {{ overallConsensusBadge.label }}
            </v-chip>
          </div>
          <p class="sample-subname">
            {{ originalImage.original_name || imageData.original_name || (isPair ? '成对偏好样本' : `图片 #${originalImage.id}`) }}
          </p>
        </div>
      </div>

      <div class="topbar-actions">
        <v-btn variant="outlined" size="small" prepend-icon="mdi-magnify-plus-outline" @click="zoomOpen = true">
          {{ isPair ? '放大对比' : '放大原图' }}
        </v-btn>
        <div class="nav-btn-group">
          <v-btn icon="mdi-chevron-left" size="small" variant="text" aria-label="上一个样本"
            :disabled="loading || sampleIndex <= 0" @click="$emit('prev')" />
          <v-btn icon="mdi-chevron-right" size="small" variant="text" aria-label="下一个样本"
            :disabled="loading || sampleIndex < 0 || sampleIndex >= totalSamples - 1" @click="$emit('next')" />
        </div>
        <v-btn variant="text" size="small" prepend-icon="mdi-close" @click="$emit('close')">
          收起
        </v-btn>
      </div>
    </header>

    <!-- 管理员终审裁定横幅（若已裁定） -->
    <div v-if="adjudication" class="adjudication-banner">
      <div class="d-flex align-center flex-wrap ga-2">
        <v-chip size="small" color="success" variant="flat" prepend-icon="mdi-gavel">终审裁定</v-chip>
        <strong class="text-body-2">{{ adjudicationSummary }}</strong>
        <span v-if="adjudication.adjudicator" class="text-caption text-medium-emphasis">
          · 裁定人：{{ adjudication.adjudicator }}
        </span>
      </div>
      <p v-if="adjudication.note" class="text-caption text-medium-emphasis mt-1 mb-0">
        说明：{{ adjudication.note }}
      </p>
    </div>

    <!-- 主体双栏：左图视窗 + 右侧直观汇总/明细 -->
    <div class="inspector-body" :class="{ 'inspector-body--pair': isPair }">
      <!-- 左侧：视觉展示舞台 -->
      <div class="media-column">
        <!-- 成对偏好：带得票高亮框与投票人徽标 -->
        <div v-if="isPair" class="pair-visual-stage">
          <div class="pair-cards">
            <div
              v-for="(side, idx) in imageData.sides"
              :key="side.side"
              class="pair-side-card"
              :class="{
                'pair-side-card--winner': pairVoteSummary && pairVoteSummary.winnerSide === side.side,
                'pair-side-card--hovered': hoveredChoice === side.side,
              }"
              @click="zoomOpen = true"
            >
              <div class="pair-side-header">
                <span class="side-position">{{ idx === 0 ? '左图' : '右图' }} · #{{ side.id }}</span>
                <span
                  v-if="pairVoteSummary"
                  class="vote-badge"
                  :class="{ 'vote-badge--winner': pairVoteSummary.winnerSide === side.side }"
                >
                  <v-icon v-if="pairVoteSummary.winnerSide === side.side" size="13" class="mr-1">mdi-trophy-outline</v-icon>
                  {{ pairVoteSummary.counts[side.side] }} 票
                  <template v-if="pairVoteSummary.validTotal">
                    ({{ Math.round(pairVoteSummary.counts[side.side] / pairVoteSummary.validTotal * 100) }}%)
                  </template>
                </span>
              </div>

              <div class="pair-img-wrap">
                <v-img :src="side.file_url" :alt="`${idx === 0 ? '左图' : '右图'} #${side.id}`" height="250" contain eager>
                  <template #placeholder>
                    <div class="stage-placeholder"><v-progress-circular indeterminate size="22" width="2" color="primary" /></div>
                  </template>
                </v-img>
              </div>

              <div class="pair-side-footer">
                <div class="side-specs">
                  <span v-if="side.width && side.height">{{ side.width }}×{{ side.height }}</span>
                  <span v-if="side.image_format">{{ side.image_format }}</span>
                  <span v-if="side.size_bytes">{{ formatFileSize(side.size_bytes) }}</span>
                </div>
                <div v-if="pairVoteSummary?.voters[side.side]?.length" class="voter-pills">
                  <span v-for="name in pairVoteSummary.voters[side.side]" :key="name" class="voter-pill">
                    {{ name }}
                  </span>
                </div>
              </div>
            </div>
          </div>

          <!-- 成对整体投票比例条 -->
          <div v-if="pairVoteSummary && pairVoteSummary.total > 0" class="pair-bar-box">
            <div class="pair-bar-labels">
              <span class="bar-label bar-label--left">
                左图 #{{ imageData.sides[0]?.id }} · {{ pairVoteSummary.counts.FIRST }} 票
              </span>
              <span v-if="pairVoteSummary.counts.TIE" class="bar-label bar-label--tie">
                平局 · {{ pairVoteSummary.counts.TIE }} 票
              </span>
              <span v-if="pairVoteSummary.counts.SKIP" class="bar-label bar-label--skip">
                跳过 · {{ pairVoteSummary.counts.SKIP }}
              </span>
              <span class="bar-label bar-label--right">
                右图 #{{ imageData.sides[1]?.id }} · {{ pairVoteSummary.counts.SECOND }} 票
              </span>
            </div>
            <div class="stacked-bar">
              <span
                v-if="pairVoteSummary.counts.FIRST"
                class="stacked-seg stacked-seg--left"
                :style="{ width: `${pairVoteSummary.counts.FIRST / pairVoteSummary.total * 100}%` }"
              />
              <span
                v-if="pairVoteSummary.counts.TIE"
                class="stacked-seg stacked-seg--tie"
                :style="{ width: `${pairVoteSummary.counts.TIE / pairVoteSummary.total * 100}%` }"
              />
              <span
                v-if="pairVoteSummary.counts.SECOND"
                class="stacked-seg stacked-seg--right"
                :style="{ width: `${pairVoteSummary.counts.SECOND / pairVoteSummary.total * 100}%` }"
              />
              <span
                v-if="pairVoteSummary.counts.SKIP"
                class="stacked-seg stacked-seg--skip"
                :style="{ width: `${pairVoteSummary.counts.SKIP / pairVoteSummary.total * 100}%` }"
              />
            </div>
          </div>
        </div>

        <!-- 单图：带点位彩色高亮与元数据 -->
        <div v-else class="single-visual-stage">
          <div class="single-img-frame" @click="zoomOpen = true">
            <v-img
              ref="singleImgRef"
              :src="singleImageUrl"
              :alt="originalImage.original_name || `图片 #${originalImage.id}`"
              max-height="420"
              contain
              eager
              @load="observeSingleImage"
            >
              <template #placeholder>
                <div class="stage-placeholder"><v-progress-circular indeterminate size="24" width="2" color="primary" /></div>
              </template>
              <!-- 矩形画框叠加显示 -->
              <div
                v-for="(box, idx) in displayBoxes"
                :key="box.key || idx"
                class="box-overlay"
                :class="{ 'box-overlay--active': hoveredAnnotator === box.annotator }"
                :style="{
                  left: box.left + 'px',
                  top: box.top + 'px',
                  width: box.width + 'px',
                  height: box.height + 'px',
                  '--box-color': box.color,
                }"
                @click.stop
              >
                <span class="box-overlay-tag">{{ box.annotator }}{{ box.label ? ` · ${box.label}` : '' }}</span>
              </div>
              <div
                v-for="(pt, idx) in displayPoints"
                :key="pt.id || idx"
                class="point-pin"
                :class="{ 'point-pin--active': hoveredAnnotator === pt.annotator }"
                :style="{ left: pt.x + 'px', top: pt.y + 'px', '--pin-color': pt.color }"
                @click.stop
              >
                <v-icon size="22" :color="pt.color">mdi-crosshairs-gps</v-icon>
                <v-tooltip activator="parent" location="top">
                  {{ pt.annotator }}：({{ Math.round(pt.originalX) }}, {{ Math.round(pt.originalY) }})
                </v-tooltip>
              </div>
            </v-img>
          </div>
          <div class="single-meta-bar">
            <span v-if="imageData.width && imageData.height">
              <v-icon size="14">mdi-aspect-ratio</v-icon>{{ imageData.width }} × {{ imageData.height }}
            </span>
            <span v-if="imageData.image_format">{{ imageData.image_format }}</span>
            <span v-if="imageData.size_bytes">{{ formatFileSize(imageData.size_bytes) }}</span>
            <span v-for="[k, v] in singleMetaEntries" :key="k" class="single-meta-chip">
              {{ k }}: {{ v }}
            </span>
          </div>
        </div>
      </div>

      <!-- 右侧：双视图切换（按题汇总 vs 按标注员对比） -->
      <div class="records-column">
        <div class="records-toolbar">
          <span class="records-title">标注内容分析</span>
          <v-btn-toggle v-model="viewMode" mandatory density="compact" variant="outlined" color="primary">
            <v-btn value="byQuestion" size="small" prepend-icon="mdi-chart-bar">按题汇总</v-btn>
            <v-btn value="byAnnotator" size="small" prepend-icon="mdi-account-multiple-outline">按标注员对比</v-btn>
          </v-btn-toggle>
        </div>

        <v-alert v-if="!annotators.length" type="info" variant="tonal" density="compact">
          该样本暂无已提交的标注记录
        </v-alert>

        <!-- 视图 1：按题汇总（默认，全展开直观可视化） -->
        <div v-else-if="viewMode === 'byQuestion'" class="question-cards">
          <article v-for="block in questionSummaries" :key="block.template.id" class="q-card">
            <header class="q-card-head">
              <div>
                <span class="q-type-tag">{{ typeLabels[block.template.annotation_type] || block.template.annotation_type }}</span>
                <h3>{{ block.template.question }}</h3>
              </div>
              <v-chip v-if="block.badge" size="x-small" :color="block.badge.color" variant="tonal">
                {{ block.badge.text }}
              </v-chip>
            </header>

            <!-- 评分题：均分大字 + 刻度进度条 + 个人打分芯片 -->
            <div v-if="block.template.annotation_type === 'RATING'" class="rating-summary">
              <div class="rating-headline">
                <div class="rating-avg">
                  <strong>{{ block.stats.avg != null ? block.stats.avg.toFixed(2) : '—' }}</strong>
                  <span>/ {{ block.template.config?.max ?? 5 }}</span>
                </div>
                <div v-if="block.stats.count > 1" class="rating-spread">
                  区间 {{ block.stats.min }} – {{ block.stats.max }} · 极差 {{ (block.stats.max - block.stats.min).toFixed(1) }}
                </div>
              </div>
              <div class="rating-meter">
                <div class="rating-meter-fill" :style="{ width: `${block.stats.percent}%` }" />
              </div>
              <div class="annotator-answer-list">
                <div v-for="entry in block.entries" :key="entry.user_task_id" class="ans-row">
                  <span class="ans-user">
                    <span class="mini-avatar" :style="{ background: entry.color }">{{ entry.username.slice(0, 1).toUpperCase() }}</span>
                    {{ entry.username }}
                  </span>
                  <span class="ans-score-pill">{{ entry.display }}</span>
                </div>
              </div>
            </div>

            <!-- 成对偏好 / 单选 / 多选：选项分布柱状条 + 投票人列表 -->
            <div v-else-if="['PREFERENCE', 'SINGLE', 'MULTI'].includes(block.template.annotation_type)" class="choice-summary">
              <div v-for="opt in block.distribution" :key="opt.key" class="dist-row"
                @mouseenter="hoveredChoice = opt.rawKey" @mouseleave="hoveredChoice = null">
                <div class="dist-top">
                  <span class="dist-label">{{ opt.label }}</span>
                  <span class="dist-count">{{ opt.count }} 票 ({{ opt.percent }}%)</span>
                </div>
                <div class="dist-track">
                  <span class="dist-fill" :class="{ 'dist-fill--top': opt.isTop }" :style="{ width: `${opt.percent}%` }" />
                </div>
                <div v-if="opt.voters.length" class="dist-voters">
                  <span v-for="voter in opt.voters" :key="voter" class="voter-tag">{{ voter }}</span>
                </div>
              </div>
            </div>

            <!-- 坐标点 / 画框题：彩色图例 + 悬停定位 -->
            <div v-else-if="['POINT', 'BBOX'].includes(block.template.annotation_type)" class="annotator-answer-list">
              <div
                v-for="entry in block.entries"
                :key="entry.user_task_id"
                class="ans-row ans-row--hoverable"
                @mouseenter="hoveredAnnotator = entry.username"
                @mouseleave="hoveredAnnotator = null"
              >
                <span class="ans-user">
                  <span class="mini-avatar" :style="{ background: entry.color }">{{ entry.username.slice(0, 1).toUpperCase() }}</span>
                  {{ entry.username }}
                </span>
                <span class="ans-pill">{{ entry.display }}</span>
              </div>
            </div>

            <!-- 问答文本题 -->
            <div v-else class="qa-list">
              <div v-for="entry in block.entries" :key="entry.user_task_id" class="qa-item">
                <div class="qa-user">
                  <span class="mini-avatar" :style="{ background: entry.color }">{{ entry.username.slice(0, 1).toUpperCase() }}</span>
                  <strong>{{ entry.username }}</strong>
                </div>
                <p>{{ entry.display }}</p>
              </div>
            </div>
          </article>
        </div>

        <!-- 视图 2：按标注员对比（全部展开卡片，无需逐个点手风琴） -->
        <div v-else class="annotator-cards">
          <article
            v-for="(ann, idx) in annotators"
            :key="ann.user_task_id"
            class="ann-card"
            @mouseenter="hoveredAnnotator = ann.annotator_user_name"
            @mouseleave="hoveredAnnotator = null"
          >
            <header class="ann-card-head">
              <div class="d-flex align-center ga-2">
                <span class="mini-avatar mini-avatar--lg" :style="{ background: palette[idx % palette.length] }">
                  {{ (ann.annotator_user_name || '?').slice(0, 1).toUpperCase() }}
                </span>
                <div>
                  <strong class="text-body-2">{{ ann.annotator_user_name }}</strong>
                  <div class="text-caption text-medium-emphasis">
                    {{ ann.records.length }} 项作答
                    <template v-if="latestTime(ann.records)"> · {{ formatTime(latestTime(ann.records)) }}</template>
                  </div>
                </div>
              </div>
            </header>
            <dl class="ann-answers-grid">
              <div v-for="rec in ann.records" :key="rec.id" class="ann-answer-cell">
                <dt>{{ templateQuestion(rec.template_id) }}</dt>
                <dd>
                  <v-chip size="small" :color="answerChipColor(rec)" variant="tonal">
                    {{ formatRecordAnswers(rec) }}
                  </v-chip>
                </dd>
              </div>
            </dl>
          </article>
        </div>
      </div>
    </div>

    <!-- 放大对比/原图预览弹窗 -->
    <v-dialog v-model="zoomOpen" :max-width="isPair ? 1280 : 1040">
      <v-card rounded="lg">
        <v-card-title class="d-flex align-center justify-space-between pa-4 border-b">
          <span class="text-subtitle-1 font-weight-bold">
            {{ isPair ? `成对图片放大对比 · #${originalImage.id}` : `原图预览 · #${originalImage.id}` }}
          </span>
          <v-btn icon="mdi-close" variant="text" size="small" aria-label="关闭预览" @click="zoomOpen = false" />
        </v-card-title>
        <div class="zoom-body">
          <PairImages v-if="isPair" :sides="imageData.sides" height="min(68vh, 720px)" />
          <v-img v-else :src="singleImageUrl" max-height="76vh" contain eager />
        </div>
      </v-card>
    </v-dialog>
  </section>
</template>

<script setup>
import { computed, nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import PairImages from '@/components/PairImages.vue'
import { containedImageBox, displayedPoint } from '@/utils/imageCoordinates'

const props = defineProps({
  data: { type: Object, required: true },
  sampleIndex: { type: Number, default: 0 },
  totalSamples: { type: Number, default: 1 },
  loading: { type: Boolean, default: false },
})

defineEmits(['prev', 'next', 'close'])

const viewMode = ref('byQuestion')
const zoomOpen = ref(false)
const hoveredChoice = ref(null)
const hoveredAnnotator = ref(null)
const headingRef = ref(null)
const singleImgRef = ref(null)
const layoutVersion = ref(0)
let resizeObserver = null

const palette = ['#2553b8', '#0d9488', '#d97706', '#7c3aed', '#e11d48', '#0284c7']
const typeLabels = {
  SINGLE: '单选', MULTI: '多选', QA: '文本', RATING: '评分', POINT: '坐标点', BBOX: '画框', PREFERENCE: '成对偏好',
}

const imageData = computed(() => props.data.image || {})
const originalImage = computed(() => props.data.originalImage || imageData.value)
const templates = computed(() => props.data.templates || [])
const annotators = computed(() => imageData.value.annotations_by_user_task || [])
const adjudication = computed(() => props.data.adjudication || null)
const isPair = computed(() => Boolean(imageData.value.sides?.length))
const singleImageUrl = computed(() => imageData.value.file_url || imageData.value.file || imageData.value.url || '')

const singleMetaEntries = computed(() => {
  const meta = imageData.value.metadata || originalImage.value.metadata
  if (!meta || typeof meta !== 'object') return []
  return Object.entries(meta).filter(([, v]) => v !== null && v !== undefined && String(v).trim() !== '')
})

function templateById(id) {
  return templates.value.find(t => String(t.id) === String(id))
}

function templateQuestion(id) {
  return templateById(id)?.question || `题目 #${id}`
}

function formatSingleValue(template, value) {
  if (template?.annotation_type === 'PREFERENCE') {
    if (value === 'TIE') return '平局'
    if (value === 'SKIP') return '跳过'
    const idx = (imageData.value.sides || []).findIndex(s => s.side === value)
    const side = idx >= 0 ? imageData.value.sides[idx] : null
    if (side) return `${idx === 0 ? '偏好左图' : '偏好右图'} (#${side.id})`
  }
  return String(value)
}

function formatRecordAnswers(record) {
  if (!record.answers?.length) return '未作答'
  const tpl = templateById(record.template_id)
  if (tpl?.annotation_type === 'BBOX') {
    return record.answers.map((b, i) => `${b.label || `框${i + 1}`} (${Math.round(b.w * 100)}%×${Math.round(b.h * 100)}%)`).join('、')
  }
  if (tpl?.annotation_type === 'POINT') {
    if (typeof record.answers[0] === 'object' && record.answers[0] !== null) {
      return record.answers.map((p, i) => `${p.label || `点${i + 1}`} (${Math.round(p.x * 100)}%, ${Math.round(p.y * 100)}%)`).join('、')
    }
    return `(${record.answers.join(', ')})`
  }
  return record.answers.map(v => formatSingleValue(tpl, v)).join('、')
}

function answerChipColor(record) {
  const tpl = templateById(record.template_id)
  if (tpl?.annotation_type === 'PREFERENCE') {
    const v = record.answers?.[0]
    if (v === 'FIRST') return 'primary'
    if (v === 'SECOND') return 'teal'
    if (v === 'TIE') return 'warning'
    return 'secondary'
  }
  return 'primary'
}

const adjudicationSummary = computed(() => {
  if (!adjudication.value?.decisions) return ''
  return Object.entries(adjudication.value.decisions).map(([tid, vals]) => {
    const tpl = templateById(tid)
    const text = (vals || []).map(v => formatSingleValue(tpl, v)).join('、')
    return `${tpl?.question || `题目 #${tid}`}：${text}`
  }).join(' ｜ ')
})

const pairVoteSummary = computed(() => {
  if (!isPair.value) return null
  const prefTpl = templates.value.find(t => t.annotation_type === 'PREFERENCE')
  if (!prefTpl) return null
  const counts = { FIRST: 0, SECOND: 0, TIE: 0, SKIP: 0 }
  const voters = { FIRST: [], SECOND: [], TIE: [], SKIP: [] }
  for (const ann of annotators.value) {
    const rec = ann.records.find(r => r.template_id === prefTpl.id)
    const val = rec?.answers?.[0]
    if (val && counts[val] !== undefined) {
      counts[val]++
      voters[val].push(ann.annotator_user_name)
    }
  }
  const total = counts.FIRST + counts.SECOND + counts.TIE + counts.SKIP
  const validTotal = counts.FIRST + counts.SECOND + counts.TIE
  let winnerSide = null
  if (counts.FIRST > counts.SECOND && counts.FIRST > counts.TIE) winnerSide = 'FIRST'
  else if (counts.SECOND > counts.FIRST && counts.SECOND > counts.TIE) winnerSide = 'SECOND'
  return { counts, voters, total, validTotal, winnerSide }
})

const questionSummaries = computed(() => {
  return templates.value.map((tpl) => {
    const entries = annotators.value.map((ann, idx) => {
      const rec = ann.records.find(r => r.template_id === tpl.id)
      const raw = rec?.answers || []
      return {
        user_task_id: ann.user_task_id,
        username: ann.annotator_user_name,
        color: palette[idx % palette.length],
        raw,
        display: rec ? formatRecordAnswers(rec) : '未作答',
      }
    })

    if (tpl.annotation_type === 'RATING') {
      const nums = entries.map(e => Number(e.raw[0])).filter(n => Number.isFinite(n))
      const minCfg = Number(tpl.config?.min ?? 0)
      const maxCfg = Number(tpl.config?.max ?? 5)
      const avg = nums.length ? nums.reduce((a, b) => a + b, 0) / nums.length : null
      const min = nums.length ? Math.min(...nums) : null
      const max = nums.length ? Math.max(...nums) : null
      const percent = avg != null && maxCfg > minCfg ? Math.min(100, Math.max(0, ((avg - minCfg) / (maxCfg - minCfg)) * 100)) : 0
      const spread = min != null && max != null ? max - min : 0
      const badge = nums.length > 1
        ? (spread <= (maxCfg - minCfg) * 0.2 ? { color: 'success', text: '评分接近' } : { color: 'warning', text: '分差较大' })
        : null
      return { template: tpl, entries, stats: { avg, min, max, count: nums.length, percent }, badge }
    }

    if (['PREFERENCE', 'SINGLE', 'MULTI'].includes(tpl.annotation_type)) {
      const buckets = new Map()
      if (tpl.annotation_type === 'PREFERENCE') {
        const sides = imageData.value.sides || []
        buckets.set('FIRST', { key: 'FIRST', rawKey: 'FIRST', label: `偏好左图${sides[0] ? ` (#${sides[0].id})` : ''}`, voters: [] })
        buckets.set('SECOND', { key: 'SECOND', rawKey: 'SECOND', label: `偏好右图${sides[1] ? ` (#${sides[1].id})` : ''}`, voters: [] })
        buckets.set('TIE', { key: 'TIE', rawKey: 'TIE', label: '平局', voters: [] })
        buckets.set('SKIP', { key: 'SKIP', rawKey: 'SKIP', label: '跳过', voters: [] })
      } else {
        for (const opt of tpl.options || []) {
          buckets.set(opt, { key: opt, rawKey: opt, label: opt, voters: [] })
        }
      }
      let totalVotes = 0
      for (const entry of entries) {
        for (const val of entry.raw) {
          if (!buckets.has(val)) {
            buckets.set(val, { key: val, rawKey: val, label: formatSingleValue(tpl, val), voters: [] })
          }
          buckets.get(val).voters.push(entry.username)
          totalVotes++
        }
      }
      const list = [...buckets.values()].map(b => ({
        ...b,
        count: b.voters.length,
        percent: totalVotes ? Math.round((b.voters.length / totalVotes) * 100) : 0,
      })).filter(b => b.count > 0 || tpl.annotation_type !== 'PREFERENCE' || b.key !== 'SKIP')
      const maxVotes = Math.max(0, ...list.map(b => b.count))
      list.forEach(b => { b.isTop = maxVotes > 0 && b.count === maxVotes })
      const topRatio = totalVotes ? maxVotes / totalVotes : 0
      const badge = entries.length > 1
        ? (topRatio === 1 ? { color: 'success', text: '完全一致' }
          : topRatio >= 0.6 ? { color: 'info', text: '多数一致' }
            : { color: 'warning', text: '意见分歧' })
        : null
      return { template: tpl, entries, distribution: list, badge }
    }

    return { template: tpl, entries, badge: null }
  })
})

const overallConsensusBadge = computed(() => {
  if (annotators.value.length <= 1) return null
  const badges = questionSummaries.value.map(q => q.badge).filter(Boolean)
  if (!badges.length) return null
  if (badges.some(b => b.color === 'warning')) return { color: 'warning', label: '存在分歧' }
  if (badges.every(b => b.color === 'success')) return { color: 'success', label: '高度一致' }
  return { color: 'info', label: '基本一致' }
})

const displayBoxes = computed(() => {
  void layoutVersion.value
  if (isPair.value || !singleImgRef.value) return []
  const box = containedImageBox(singleImgRef.value)
  if (!box) return []
  const ox = box.left - box.frame.left
  const oy = box.top - box.frame.top
  const boxes = []
  annotators.value.forEach((ann, idx) => {
    const color = palette[idx % palette.length]
    for (const rec of ann.records) {
      if (templateById(rec.template_id)?.annotation_type !== 'BBOX') continue
      ;(rec.answers || []).forEach((b, bIdx) => {
        boxes.push({
          key: `${rec.id}-${bIdx}`,
          annotator: ann.annotator_user_name,
          label: b.label || '',
          color,
          left: ox + Number(b.x) * box.width,
          top: oy + Number(b.y) * box.height,
          width: Number(b.w) * box.width,
          height: Number(b.h) * box.height,
        })
      })
    }
  })
  return boxes
})

const displayPoints = computed(() => {
  void layoutVersion.value
  if (isPair.value || !singleImgRef.value) return []
  const box = containedImageBox(singleImgRef.value)
  const points = []
  annotators.value.forEach((ann, idx) => {
    const color = palette[idx % palette.length]
    for (const rec of ann.records) {
      if (templateById(rec.template_id)?.annotation_type !== 'POINT') continue
      if (!rec.answers?.length) continue
      if (typeof rec.answers[0] === 'object' && rec.answers[0] !== null) {
        if (!box) continue
        const ox = box.left - box.frame.left
        const oy = box.top - box.frame.top
        rec.answers.forEach((p, pIdx) => {
          points.push({
            id: `${rec.id}-${pIdx}`,
            x: ox + Number(p.x) * box.width,
            y: oy + Number(p.y) * box.height,
            originalX: Math.round(Number(p.x) * (imageData.value.width || 100)),
            originalY: Math.round(Number(p.y) * (imageData.value.height || 100)),
            annotator: ann.annotator_user_name,
            color,
          })
        })
        continue
      }
      if (rec.answers.length < 2) continue
      const ox = Number(rec.answers[0])
      const oy = Number(rec.answers[1])
      if (!Number.isFinite(ox) || !Number.isFinite(oy)) continue
      const pt = displayedPoint(
        { id: rec.id, x: ox, y: oy, space: rec.coordinate_space },
        singleImgRef.value,
        imageData.value,
      )
      if (pt) {
        points.push({
          ...pt,
          originalX: ox,
          originalY: oy,
          annotator: ann.annotator_user_name,
          color,
        })
      }
    }
  })
  return points
})

function observeSingleImage() {
  nextTick(() => {
    resizeObserver?.disconnect()
    const el = singleImgRef.value?.$el
    if (!el) return
    resizeObserver = new ResizeObserver(() => { layoutVersion.value++ })
    resizeObserver.observe(el)
    const img = el.querySelector('img')
    if (img) resizeObserver.observe(img)
    layoutVersion.value++
  })
}

function latestTime(records) {
  const times = records.map(r => r.updated_at).filter(Boolean).sort()
  return times.length ? times[times.length - 1] : null
}

function formatTime(val) {
  if (!val) return ''
  return new Date(val).toLocaleString('zh-CN', { month: '2-digit', day: '2-digit', hour: '2-digit', minute: '2-digit' })
}

function formatFileSize(bytes) {
  if (!bytes) return '0 B'
  if (bytes < 1024) return `${bytes} B`
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`
  return `${(bytes / (1024 * 1024)).toFixed(2)} MB`
}

function focusHeading() {
  nextTick(() => {
    headingRef.value?.focus({ preventScroll: false })
    headingRef.value?.scrollIntoView({ behavior: 'smooth', block: 'start' })
  })
}

defineExpose({ focusHeading })

watch(() => props.data, () => {
  hoveredChoice.value = null
  hoveredAnnotator.value = null
  observeSingleImage()
})

onMounted(observeSingleImage)
onBeforeUnmount(() => resizeObserver?.disconnect())
</script>

<style scoped>
.inspector-shell {
  margin-bottom: var(--workspace-gap);
  overflow: hidden;
  scroll-margin-top: 76px;
}

.inspector-topbar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  flex-wrap: wrap;
  gap: 12px 16px;
  padding: 16px 20px;
  border-bottom: 1px solid var(--workspace-border);
  background: #fafcff;
}

.topbar-left {
  display: flex;
  align-items: center;
  gap: 12px;
  min-width: 0;
}

.sample-index-pill {
  flex: none;
  padding: 4px 10px;
  border-radius: 999px;
  background: var(--workspace-accent-soft);
  color: var(--workspace-accent);
  font-size: 0.78rem;
  font-weight: 700;
  font-variant-numeric: tabular-nums;
}

.sample-subname {
  font-size: 0.82rem;
  color: var(--workspace-muted);
  margin-top: 2px;
  overflow-wrap: anywhere;
}

.topbar-actions {
  display: flex;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
}

.nav-btn-group {
  display: inline-flex;
  border: 1px solid var(--workspace-border);
  border-radius: 8px;
  background: #ffffff;
}

.adjudication-banner {
  padding: 12px 20px;
  background: #ecfdf5;
  border-bottom: 1px solid #bbf7d0;
  color: #14532d;
}

.inspector-body {
  display: grid;
  grid-template-columns: minmax(0, 1.15fr) minmax(0, 1fr);
  gap: 20px;
  padding: 20px;
  align-items: start;
}

.inspector-body--pair {
  grid-template-columns: minmax(0, 1.32fr) minmax(0, 1fr);
}

.pair-visual-stage,
.single-visual-stage {
  display: grid;
  gap: 12px;
}

.pair-cards {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 12px;
}

.pair-side-card {
  border-radius: 14px;
  background: #0f172a;
  color: #f8fafc;
  border: 2px solid transparent;
  overflow: hidden;
  cursor: zoom-in;
  transition: border-color 0.18s ease, box-shadow 0.18s ease;
}

.pair-side-card--winner {
  border-color: #22c55e;
  box-shadow: 0 0 0 3px rgba(34, 197, 94, 0.16);
}

.pair-side-card--hovered {
  border-color: #60a5fa;
}

.pair-side-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 6px;
  padding: 9px 12px;
  background: rgba(255, 255, 255, 0.05);
  font-size: 0.78rem;
}

.side-position {
  font-weight: 650;
  color: #e2e8f0;
}

.vote-badge {
  display: inline-flex;
  align-items: center;
  padding: 2px 8px;
  border-radius: 999px;
  background: rgba(148, 163, 184, 0.22);
  color: #e2e8f0;
  font-size: 0.74rem;
  font-weight: 700;
  font-variant-numeric: tabular-nums;
}

.vote-badge--winner {
  background: rgba(34, 197, 94, 0.24);
  color: #86efac;
}

.pair-img-wrap {
  padding: 8px;
  background: #0b1220;
}

.pair-side-footer {
  padding: 9px 12px;
  display: grid;
  gap: 6px;
}

.side-specs {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
  font-size: 0.72rem;
  color: rgba(203, 213, 225, 0.78);
}

.voter-pills {
  display: flex;
  flex-wrap: wrap;
  gap: 4px;
}

.voter-pill {
  padding: 2px 7px;
  border-radius: 6px;
  background: rgba(59, 130, 246, 0.22);
  color: #bfdbfe;
  font-size: 0.7rem;
  font-weight: 600;
}

.pair-bar-box {
  padding: 12px 14px;
  border-radius: 12px;
  background: #f8fafd;
  border: 1px solid var(--workspace-border);
}

.pair-bar-labels {
  display: flex;
  align-items: center;
  justify-content: space-between;
  flex-wrap: wrap;
  gap: 8px;
  font-size: 0.78rem;
  font-weight: 650;
  margin-bottom: 8px;
}

.bar-label--left { color: #2553b8; }
.bar-label--tie { color: #d97706; }
.bar-label--right { color: #0d9488; }
.bar-label--skip { color: #64748b; }

.stacked-bar {
  display: flex;
  height: 10px;
  border-radius: 999px;
  overflow: hidden;
  background: #e2e8f0;
  gap: 2px;
}

.stacked-seg { height: 100%; }
.stacked-seg--left { background: #2553b8; }
.stacked-seg--tie { background: #f59e0b; }
.stacked-seg--right { background: #14b8a6; }
.stacked-seg--skip { background: #94a3b8; }

.single-img-frame {
  position: relative;
  border-radius: 14px;
  overflow: hidden;
  background: #0f172a;
  padding: 10px;
  cursor: zoom-in;
}

.stage-placeholder {
  display: grid;
  place-items: center;
  height: 100%;
  background: #162238;
}

.box-overlay {
  position: absolute;
  border: 2px solid var(--box-color, #2563eb);
  background: color-mix(in srgb, var(--box-color, #2563eb) 14%, transparent);
  border-radius: 4px;
  z-index: 8;
  transition: box-shadow 0.16s ease, border-width 0.16s ease;
}
.box-overlay--active {
  z-index: 14;
  border-width: 3px;
  box-shadow: 0 0 0 3px color-mix(in srgb, var(--box-color, #2563eb) 35%, transparent);
}
.box-overlay-tag {
  position: absolute;
  top: -20px;
  left: -2px;
  padding: 1px 6px;
  border-radius: 4px 4px 4px 0;
  background: var(--box-color, #2563eb);
  color: white;
  font-size: 0.68rem;
  font-weight: 700;
  white-space: nowrap;
}

.point-pin {
  position: absolute;
  transform: translate(-50%, -50%);
  z-index: 10;
  transition: transform 0.16s ease;
  filter: drop-shadow(0 1px 3px rgba(0, 0, 0, 0.6));
}

.point-pin--active {
  transform: translate(-50%, -50%) scale(1.35);
  z-index: 15;
}

.single-meta-bar {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 8px 12px;
  padding: 10px 14px;
  border-radius: 10px;
  background: #f8fafd;
  border: 1px solid var(--workspace-border);
  font-size: 0.78rem;
  color: var(--workspace-muted);
}

.single-meta-bar span {
  display: inline-flex;
  align-items: center;
  gap: 4px;
}

.single-meta-chip {
  padding: 2px 8px;
  border-radius: 6px;
  background: var(--workspace-accent-soft);
  color: var(--workspace-accent);
  font-weight: 600;
}

.records-column {
  min-width: 0;
  display: grid;
  gap: 12px;
}

.records-toolbar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  flex-wrap: wrap;
  gap: 8px;
}

.records-title {
  font-size: 0.92rem;
  font-weight: 700;
  color: var(--workspace-ink);
}

.question-cards,
.annotator-cards {
  display: grid;
  gap: 12px;
}

.q-card,
.ann-card {
  padding: 14px 16px;
  border-radius: 12px;
  background: #f8fafd;
  border: 1px solid var(--workspace-border);
}

.q-card-head {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 10px;
  margin-bottom: 12px;
}

.q-type-tag {
  display: inline-block;
  font-size: 0.7rem;
  font-weight: 650;
  color: var(--workspace-accent);
  background: var(--workspace-accent-soft);
  padding: 1px 7px;
  border-radius: 999px;
  margin-bottom: 4px;
}

.q-card-head h3 {
  font-size: 0.94rem;
  font-weight: 700;
  color: var(--workspace-ink);
  line-height: 1.35;
}

.rating-headline {
  display: flex;
  align-items: baseline;
  justify-content: space-between;
  flex-wrap: wrap;
  gap: 8px;
  margin-bottom: 8px;
}

.rating-avg {
  display: inline-flex;
  align-items: baseline;
  gap: 4px;
  font-variant-numeric: tabular-nums;
}

.rating-avg strong {
  font-size: 1.5rem;
  font-weight: 750;
  color: var(--workspace-accent);
}

.rating-avg span {
  font-size: 0.85rem;
  color: var(--workspace-muted);
}

.rating-spread {
  font-size: 0.76rem;
  color: var(--workspace-muted);
}

.rating-meter {
  height: 8px;
  border-radius: 999px;
  background: #e2e8f0;
  overflow: hidden;
  margin-bottom: 12px;
}

.rating-meter-fill {
  height: 100%;
  border-radius: 999px;
  background: linear-gradient(90deg, #3b82f6, #2553b8);
}

.annotator-answer-list {
  display: grid;
  gap: 6px;
}

.ans-row {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
  padding: 6px 10px;
  border-radius: 8px;
  background: #ffffff;
  border: 1px solid var(--workspace-border);
  font-size: 0.84rem;
}

.ans-row--hoverable:hover {
  border-color: var(--workspace-border-strong);
}

.ans-user {
  display: inline-flex;
  align-items: center;
  gap: 7px;
  font-weight: 600;
  color: var(--workspace-ink);
}

.mini-avatar {
  display: inline-grid;
  place-items: center;
  width: 22px;
  height: 22px;
  border-radius: 50%;
  color: white;
  font-size: 0.72rem;
  font-weight: 700;
  flex: none;
}

.mini-avatar--lg {
  width: 30px;
  height: 30px;
  font-size: 0.82rem;
}

.ans-score-pill,
.ans-pill {
  padding: 2px 9px;
  border-radius: 999px;
  background: var(--workspace-accent-soft);
  color: var(--workspace-accent);
  font-weight: 700;
  font-variant-numeric: tabular-nums;
}

.choice-summary {
  display: grid;
  gap: 10px;
}

.dist-row {
  padding: 8px 10px;
  border-radius: 8px;
  background: #ffffff;
  border: 1px solid var(--workspace-border);
  transition: border-color 0.15s ease;
}

.dist-row:hover {
  border-color: var(--workspace-border-strong);
}

.dist-top {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  font-size: 0.84rem;
  margin-bottom: 5px;
}

.dist-label {
  font-weight: 650;
  color: var(--workspace-ink);
}

.dist-count {
  font-size: 0.78rem;
  font-weight: 650;
  color: var(--workspace-muted);
  font-variant-numeric: tabular-nums;
}

.dist-track {
  height: 7px;
  border-radius: 999px;
  background: #e2e8f0;
  overflow: hidden;
}

.dist-fill {
  display: block;
  height: 100%;
  border-radius: 999px;
  background: #94a3b8;
}

.dist-fill--top {
  background: #2553b8;
}

.dist-voters {
  display: flex;
  flex-wrap: wrap;
  gap: 4px;
  margin-top: 6px;
}

.voter-tag {
  font-size: 0.72rem;
  padding: 1px 7px;
  border-radius: 6px;
  background: #f1f5f9;
  color: #475569;
}

.qa-list {
  display: grid;
  gap: 8px;
}

.qa-item {
  padding: 10px 12px;
  border-radius: 8px;
  background: #ffffff;
  border: 1px solid var(--workspace-border);
}

.qa-user {
  display: flex;
  align-items: center;
  gap: 7px;
  font-size: 0.82rem;
  margin-bottom: 5px;
}

.qa-item p {
  font-size: 0.86rem;
  color: var(--workspace-ink);
  line-height: 1.55;
  margin: 0;
}

.ann-card-head {
  padding-bottom: 10px;
  margin-bottom: 10px;
  border-bottom: 1px solid var(--workspace-border);
}

.ann-answers-grid {
  display: grid;
  gap: 8px;
}

.ann-answer-cell {
  display: flex;
  align-items: center;
  justify-content: space-between;
  flex-wrap: wrap;
  gap: 6px 12px;
  padding: 6px 10px;
  border-radius: 8px;
  background: #ffffff;
  border: 1px solid var(--workspace-border);
}

.ann-answer-cell dt {
  font-size: 0.82rem;
  font-weight: 600;
  color: #334155;
}

.zoom-body {
  padding: 16px;
  background: #0f172a;
  color: #f8fafc;
}

@media (max-width: 960px) {
  .inspector-body,
  .inspector-body--pair {
    grid-template-columns: minmax(0, 1fr);
  }
}

@media (max-width: 600px) {
  .pair-cards {
    grid-template-columns: minmax(0, 1fr);
  }
}
</style>
