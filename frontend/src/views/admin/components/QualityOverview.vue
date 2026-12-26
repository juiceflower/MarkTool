<template>
  <div class="overview-wrap">
    <!-- 4 张核心质检 KPI 卡片 -->
    <div class="kpi-grid">
      <div class="workspace-panel kpi-card">
        <span class="kpi-icon kpi-icon--success"><v-icon size="20">mdi-check-decagram-outline</v-icon></span>
        <div>
          <div class="kpi-val">{{ passedCount }} <span class="kpi-sub">/ {{ samples.length }}</span></div>
          <div class="kpi-label">达标样本 · {{ passRate }}%</div>
        </div>
      </div>

      <button type="button" class="workspace-panel kpi-card kpi-card--interactive"
        :class="{ 'kpi-card--active': filter === 'attention' }"
        @click="filter = filter === 'attention' ? 'all' : 'attention'">
        <span class="kpi-icon kpi-icon--warning"><v-icon size="20">mdi-alert-circle-outline</v-icon></span>
        <div>
          <div class="kpi-val">{{ attentionCount }}</div>
          <div class="kpi-label">需复标 / 待关注样本</div>
        </div>
      </button>

      <div class="workspace-panel kpi-card">
        <span class="kpi-icon kpi-icon--primary"><v-icon size="20">mdi-chart-arc</v-icon></span>
        <div>
          <div class="kpi-val">{{ avgAgreementText }}</div>
          <div class="kpi-label">平均一致性（阈值 {{ percent(run.rules.agreement_threshold) }}）</div>
        </div>
      </div>

      <div class="workspace-panel kpi-card">
        <span class="kpi-icon kpi-icon--purple"><v-icon size="20">mdi-gavel</v-icon></span>
        <div>
          <div class="kpi-val">{{ adjudicatedCount }} <span class="kpi-sub">/ {{ samples.length }}</span></div>
          <div class="kpi-label">已终审裁定</div>
        </div>
      </div>
    </div>

    <!-- 分布条 + 批次演化对比 -->
    <div class="overview-grid">
      <v-card flat class="workspace-panel quality-panel">
        <div class="panel-head">
          <div>
            <h3>样本质检分布</h3>
            <p>批次 #{{ run.id }} · 共 {{ samples.length }} 个样本（点击分类可快速筛选下表）</p>
          </div>
          <v-btn v-if="filter !== 'all'" size="x-small" variant="tonal" color="primary" @click="filter = 'all'">
            重置筛选
          </v-btn>
        </div>
        <div class="panel-body">
          <div class="distribution" role="img" :aria-label="distributionLabel">
            <span
              v-for="group in groups.filter(item => item.count)"
              :key="group.key"
              class="dist-seg"
              :class="group.key"
              :style="{ flex: group.count }"
              :title="`${group.label}：${group.count} 个`"
            />
          </div>
          <div class="distribution-buttons">
            <button
              v-for="group in groups"
              :key="group.key"
              type="button"
              :aria-pressed="filter === group.key"
              :disabled="!group.count"
              @click="filter = filter === group.key ? 'all' : group.key"
            >
              <span class="legend-dot" :class="group.key" aria-hidden="true" />
              <span class="btn-label">{{ group.label }}</span>
              <strong>{{ group.count }}</strong>
              <span class="btn-pct">
                {{ samples.length ? Math.round(group.count / samples.length * 100) : 0 }}%
              </span>
            </button>
          </div>
        </div>
      </v-card>

      <v-card flat class="workspace-panel quality-panel">
        <div class="panel-head">
          <div>
            <h3>批次演化对比</h3>
            <p>直观查看追加复标前后，单样本票数与一致性的变化</p>
          </div>
        </div>
        <div class="panel-body">
          <div v-if="!otherRuns.length" class="empty-compare">
            <v-icon size="28" color="grey-lighten-1">mdi-compare-horizontal</v-icon>
            <span>运行第二次质检后，即可对比同一样本跨批次的一致性变化。</span>
          </div>
          <div v-else>
            <div class="comparison-selects">
              <v-select
                v-model="baselineId"
                :items="otherRuns"
                :item-title="item => `对照批次 #${item.id}`"
                item-value="id"
                label="对照批次"
                variant="outlined"
                density="compact"
                hide-details
              />
              <v-autocomplete
                v-model="sampleId"
                :items="comparableSamples"
                item-title="label"
                item-value="sample_id"
                label="选择对比样本"
                variant="outlined"
                density="compact"
                hide-details
                :disabled="!comparableSamples.length"
              />
            </div>

            <v-progress-linear v-if="loading" indeterminate color="primary" class="mt-3" />
            <v-alert v-else-if="error" type="error" variant="tonal" density="compact" class="mt-3">{{ error }}</v-alert>
            <p v-else-if="baseline && !compareRows.length" class="text-body-2 text-medium-emphasis mt-3">
              两个批次没有可对照的相同样本。
            </p>
            <template v-else-if="compareRows.length">
              <p v-if="rulesChanged" class="text-caption text-warning mt-2">
                提示：两个批次的判定规则不同，建议状态可能存在差异。
              </p>
              <div class="comparison-key text-caption mt-3">
                <span><i class="legend-dot before" aria-hidden="true" /> 对照 #{{ baselineId }}</span>
                <span><i class="legend-dot current" aria-hidden="true" /> 当前 #{{ run.id }}</span>
              </div>
              <div v-for="row in compareRows" :key="row.label" class="comparison-metric">
                <div class="d-flex align-center justify-space-between ga-2">
                  <span class="text-body-2 font-weight-bold">{{ row.label }}</span>
                  <span v-if="row.change" class="delta-pill" :class="row.deltaTone">{{ row.change }}</span>
                </div>
                <div v-for="(point, index) in row.points" :key="index" class="comparison-bar">
                  <div class="bar-track" aria-hidden="true">
                    <span
                      v-if="point.ratio !== null"
                      :class="index === 0 ? 'before' : 'current'"
                      :style="{ width: `${Math.min(100, Math.max(0, point.ratio * 100))}%` }"
                    />
                  </div>
                  <span>{{ point.label }}</span>
                </div>
              </div>
            </template>
          </div>
        </div>
      </v-card>
    </div>
  </div>
</template>

<script setup>
import { computed, ref, watch } from 'vue'
import axios from 'axios'

const props = defineProps({
  samples: { type: Array, required: true },
  runs: { type: Array, required: true },
  run: { type: Object, required: true },
  rounds: { type: Array, required: true },
  endpoint: { type: String, required: true },
  groups: { type: Array, required: true },
  adjudications: { type: Object, default: () => ({}) },
})
const filter = defineModel({ type: String, required: true })
const baselineId = ref(null)
const baseline = ref(null)
const sampleId = ref(null)
const loading = ref(false)
const error = ref('')

const percent = value => value == null ? '未判定' : `${(value * 100).toFixed(1)}%`
const distributionLabel = computed(() => props.groups.map(group => `${group.label} ${group.count} 个`).join('，'))
const otherRuns = computed(() => props.runs.filter(run => run.id !== props.run.id))
const baselineSamples = computed(() => new Map((baseline.value?.samples ?? []).map(sample => [sample.sample_id, sample])))
const comparableSamples = computed(() => props.samples.filter(sample => baselineSamples.value.has(sample.sample_id)))

const passedCount = computed(() => props.samples.filter(s => !s.suggestion).length)
const attentionCount = computed(() => props.samples.filter(s => Boolean(s.suggestion)).length)
const passRate = computed(() => props.samples.length ? Math.round((passedCount.value / props.samples.length) * 100) : 0)
const adjudicatedCount = computed(() => props.samples.filter(s => Boolean(props.adjudications?.[String(s.sample_id)])).length)
const avgAgreementText = computed(() => {
  const vals = props.samples.map(s => s.agreement).filter(v => v != null)
  if (!vals.length) return '—'
  return percent(vals.reduce((a, b) => a + b, 0) / vals.length)
})

watch(() => props.run.id, () => {
  baselineId.value = otherRuns.value.find(run => run.id < props.run.id)?.id ?? otherRuns.value[0]?.id ?? null
}, { immediate: true })

watch([() => props.endpoint, () => props.run.id, baselineId], async ([endpoint, currentId, id], _, onCleanup) => {
  baseline.value = null
  error.value = ''
  loading.value = false
  if (!id || currentId === id) return
  const controller = new AbortController()
  onCleanup(() => controller.abort())
  loading.value = true
  try {
    const { data } = await axios.get(endpoint + '/quality/', { params: { run_id: id }, signal: controller.signal })
    if (!controller.signal.aborted) baseline.value = data.result
  } catch {
    if (!controller.signal.aborted) error.value = '无法加载对照批次，请切换批次重试。'
  } finally {
    if (!controller.signal.aborted) loading.value = false
  }
}, { immediate: true })

watch(comparableSamples, list => {
  if (list.some(sample => sample.sample_id === sampleId.value)) return
  if (!list.length) return
  const changed = list.find(sample => {
    const earlier = baselineSamples.value.get(sample.sample_id)
    return earlier.votes !== sample.votes || earlier.agreement !== sample.agreement
  })
  const reviewed = list.find(sample => props.rounds.some(round => round.reannotation_sample_id === sample.sample_id))
  sampleId.value = (changed ?? reviewed ?? list[0]).sample_id
})

const rulesChanged = computed(() => {
  const prior = props.runs.find(run => run.id === baselineId.value)?.rules
  const current = props.run.rules
  return prior && (prior.min_votes !== current.min_votes
    || prior.agreement_threshold !== current.agreement_threshold || prior.version !== current.version)
})

function comparisonRow(label, earlier, current, scale, format, deltaScale, unit, higherIsBetter = true) {
  const difference = earlier == null || current == null ? null : (current - earlier) * deltaScale
  const rounded = difference == null ? null : Math.round(difference * 10) / 10
  let change = ''
  let deltaTone = 'delta-pill--flat'
  if (rounded != null) {
    if (rounded === 0) {
      change = '持平'
    } else {
      const improved = higherIsBetter ? rounded > 0 : rounded < 0
      change = `${rounded > 0 ? '↑ +' : '↓ '}${rounded} ${unit}`
      deltaTone = improved ? 'delta-pill--up' : 'delta-pill--down'
    }
  }
  return {
    label,
    points: [earlier, current].map(value => ({ label: format(value), ratio: value == null ? null : value / scale })),
    change,
    deltaTone,
  }
}

const compareRows = computed(() => {
  const earlier = baselineSamples.value.get(sampleId.value)
  const current = comparableSamples.value.find(sample => sample.sample_id === sampleId.value)
  if (!earlier || !current) return []
  const voteScale = Math.max(1, props.run.rules.min_votes, earlier.votes, current.votes)
  return [
    comparisonRow('有效票数', earlier.votes, current.votes, voteScale, value => `${value} 票`, 1, '票', true),
    comparisonRow('最低一致性', earlier.agreement, current.agreement, 1, percent, 100, '%', true),
  ]
})
</script>

<style scoped>
.overview-wrap {
  display: grid;
  gap: var(--workspace-gap);
}

.kpi-grid {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 14px;
}

.kpi-card {
  display: flex;
  align-items: center;
  gap: 14px;
  padding: 16px 18px;
  text-align: left;
  transition: transform 0.16s ease, border-color 0.16s ease, box-shadow 0.16s ease;
}

.kpi-card--interactive {
  cursor: pointer;
}

.kpi-card--interactive:hover {
  transform: translateY(-1px);
  border-color: var(--workspace-border-strong);
  box-shadow: var(--workspace-shadow-hover) !important;
}

.kpi-card--active {
  border-color: #d97706 !important;
  background: #fffdf7 !important;
}

.kpi-icon {
  flex: none;
  display: grid;
  place-items: center;
  width: 42px;
  height: 42px;
  border-radius: 12px;
}

.kpi-icon--success { background: #ecfdf3; color: #15803d; }
.kpi-icon--warning { background: #fffbeb; color: #d97706; }
.kpi-icon--primary { background: #eef3ff; color: #2553b8; }
.kpi-icon--purple { background: #f5f3ff; color: #7c3aed; }

.kpi-val {
  font-size: clamp(1.3rem, 2vw, 1.65rem);
  font-weight: 750;
  line-height: 1.15;
  color: var(--workspace-ink);
  font-variant-numeric: tabular-nums;
}

.kpi-sub {
  font-size: 0.9rem;
  font-weight: 600;
  color: var(--workspace-muted);
}

.kpi-label {
  font-size: 0.79rem;
  color: var(--workspace-muted);
  margin-top: 3px;
}

.overview-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: var(--workspace-gap);
  align-items: stretch;
}

.quality-panel {
  min-width: 0;
  display: flex;
  flex-direction: column;
}

.panel-head {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 12px;
  padding: 16px 18px 12px;
  border-bottom: 1px solid var(--workspace-border);
}

.panel-head h3 {
  font-size: 0.98rem;
  font-weight: 700;
  color: var(--workspace-ink);
}

.panel-head p {
  font-size: 0.78rem;
  color: var(--workspace-muted);
  margin-top: 2px;
}

.panel-body {
  padding: 16px 18px 18px;
}

.distribution {
  display: flex;
  height: 18px;
  gap: 3px;
  border-radius: 999px;
  overflow: hidden;
  background: #e2e8f0;
}

.dist-seg { min-width: 6px; }

.distribution-buttons {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 8px;
  margin-top: 14px;
}

.distribution-buttons button {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 9px 11px;
  border: 1px solid var(--workspace-border);
  border-radius: 10px;
  background: #f8fafd;
  text-align: left;
  font-size: 0.84rem;
  color: var(--workspace-ink);
  cursor: pointer;
  transition: border-color 0.15s ease, background-color 0.15s ease;
}

.distribution-buttons .btn-label {
  font-weight: 600;
}

.distribution-buttons strong {
  margin-inline-start: auto;
  font-weight: 750;
  font-variant-numeric: tabular-nums;
}

.distribution-buttons .btn-pct {
  font-size: 0.74rem;
  color: var(--workspace-muted);
  font-variant-numeric: tabular-nums;
  min-width: 30px;
  text-align: right;
}

.distribution-buttons button[aria-pressed="true"] {
  border-color: var(--workspace-accent);
  background: var(--workspace-accent-soft);
}

.distribution-buttons button:enabled:hover {
  border-color: var(--workspace-border-strong);
  background: #ffffff;
}

.distribution-buttons button:disabled {
  opacity: 0.52;
  cursor: default;
}

.legend-dot {
  display: inline-block;
  flex: 0 0 10px;
  width: 10px;
  height: 10px;
  border-radius: 3px;
}

.clear { background: #16a34a; }
.insufficient { background: #d97706; }
.low { background: #dc2626; }
.both { background: #7c3aed; }
.before { background: #94a3b8; }
.current { background: #2553b8; }

.empty-compare {
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 18px 14px;
  border-radius: 10px;
  background: #f8fafc;
  color: var(--workspace-muted);
  font-size: 0.84rem;
}

.comparison-selects {
  display: grid;
  grid-template-columns: minmax(120px, 0.7fr) minmax(0, 1.3fr);
  gap: 10px;
}

.comparison-key {
  display: flex;
  flex-wrap: wrap;
  gap: 14px;
  color: var(--workspace-muted);
}

.comparison-key > span {
  display: inline-flex;
  align-items: center;
  gap: 5px;
}

.comparison-metric {
  display: grid;
  gap: 5px;
  margin-top: 12px;
  padding: 10px 12px;
  border-radius: 10px;
  background: #f8fafd;
  border: 1px solid var(--workspace-border);
}

.delta-pill {
  font-size: 0.72rem;
  font-weight: 700;
  padding: 1px 7px;
  border-radius: 999px;
}

.delta-pill--up { background: #ecfdf3; color: #15803d; }
.delta-pill--down { background: #fef2f2; color: #dc2626; }
.delta-pill--flat { background: #f1f5f9; color: #64748b; }

.comparison-bar {
  display: grid;
  grid-template-columns: minmax(0, 1fr) 54px;
  gap: 10px;
  align-items: center;
  font-size: 0.76rem;
  font-weight: 600;
  color: var(--workspace-ink);
}

.comparison-bar > span {
  text-align: right;
  font-variant-numeric: tabular-nums;
}

.bar-track {
  height: 7px;
  background: #e2e8f0;
  border-radius: 999px;
  overflow: hidden;
}

.bar-track span {
  display: block;
  height: 100%;
  border-radius: inherit;
}

@media (max-width: 960px) {
  .kpi-grid { grid-template-columns: repeat(2, minmax(0, 1fr)); }
  .overview-grid { grid-template-columns: 1fr; }
}

@media (max-width: 480px) {
  .comparison-selects,
  .distribution-buttons { grid-template-columns: 1fr; }
}
</style>
