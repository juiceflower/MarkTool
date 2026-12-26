<template>
  <div class="dispatch-panel">
    <v-alert v-if="error" type="error" variant="tonal" class="mb-4" closable @click:close="error = ''">
      {{ error }}
    </v-alert>
    <v-alert v-if="success" type="success" variant="tonal" class="mb-4" closable @click:close="success = ''">
      {{ success }}
    </v-alert>

    <v-progress-linear v-if="loading" indeterminate color="primary" class="mb-4" />

    <!-- 已派发状态：展示只读分包快照 + 每人包体与黄金题状态 -->
    <template v-if="!loading && isDispatched">
      <v-card flat class="workspace-panel pa-5 mb-5">
        <div class="d-flex align-center justify-space-between flex-wrap ga-3 mb-4">
          <div>
            <h2 class="workspace-section-title">已完成自动切包并派发</h2>
            <p class="text-caption text-medium-emphasis mt-1">
              以下为本次任务的切包策略与每人专属任务包快照，可切换至「进度与样本」或「质检与终审」持续追踪。
            </p>
          </div>
          <v-btn color="primary" variant="tonal" prepend-icon="mdi-chart-timeline-variant"
            @click="$emit('switch-tab', 'progress')">
            查看标注进度
          </v-btn>
        </div>

        <div class="snapshot-kpis mb-4">
          <div class="snap-kpi">
            <span>常规样本数</span>
            <strong>{{ taskData?.image_count || targetSamples.length }}</strong>
          </div>
          <div class="snap-kpi">
            <span>每样本重叠度（Overlap）</span>
            <strong>{{ batchConfig.overlap || taskData?.annotator_count || 1 }} 人</strong>
          </div>
          <div class="snap-kpi">
            <span>每人暗埋黄金题</span>
            <strong>{{ batchConfig.gold_per_user ?? 0 }} 道</strong>
          </div>
          <div class="snap-kpi">
            <span>每人独立随机打乱</span>
            <strong>{{ batchConfig.shuffle_per_user === false ? '未开启' : '已开启（防锚定）' }}</strong>
          </div>
        </div>

        <v-table density="comfortable" class="dispatch-table">
          <thead>
            <tr>
              <th>标注员</th>
              <th>常规样本</th>
              <th>隐藏黄金题</th>
              <th>黄金题通过率（L1）</th>
              <th>任务状态</th>
              <th>质检状态</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="pkt in dispatchedPackets" :key="pkt.user_task_id">
              <td>
                <div class="d-flex align-center ga-2">
                  <v-avatar size="26" color="primary" variant="tonal">
                    <span class="text-caption font-weight-bold">{{ pkt.username.charAt(0).toUpperCase() }}</span>
                  </v-avatar>
                  <strong class="text-body-2">{{ pkt.username }}</strong>
                </div>
              </td>
              <td>{{ pkt.regular_count }} 题</td>
              <td>{{ pkt.gold_total }} 道</td>
              <td>
                <v-chip
                  v-if="pkt.gold_total > 0"
                  size="x-small"
                  :color="goldStatusColor(pkt.status)"
                  variant="tonal"
                >
                  {{ pkt.pass_rate != null ? `${Math.round(pkt.pass_rate * 100)}% (${pkt.gold_passed}/${pkt.gold_answered})` : '待作答' }}
                </v-chip>
                <span v-else class="text-caption text-medium-emphasis">未配置</span>
              </td>
              <td>
                <v-chip size="x-small" :color="pkt.task_status === 'COMPLETED' ? 'success' : 'primary'" variant="tonal">
                  {{ pkt.task_status === 'COMPLETED' ? '已完成' : pkt.task_status === 'TIMED_OUT' ? '已超时' : '进行中' }}
                </v-chip>
              </td>
              <td>
                <v-chip v-if="pkt.is_excluded" size="x-small" color="error" variant="flat">已屏蔽</v-chip>
                <v-chip v-else size="x-small" color="success" variant="outlined">正常计入</v-chip>
              </td>
            </tr>
          </tbody>
        </v-table>
      </v-card>
    </template>

    <!-- 未派发状态（PENDING / READY）：完整分包配置 + 预览矩阵 + 一键派发 -->
    <template v-else-if="!loading && taskData">
      <div class="dispatch-grid">
        <!-- 左栏：样本确认 + 标注员勾选 -->
        <div class="d-grid ga-5">
          <!-- 步骤 1：样本确认 -->
          <v-card flat class="workspace-panel pa-5">
            <div class="d-flex align-center justify-space-between flex-wrap ga-2 mb-3">
              <div>
                <h2 class="workspace-section-title">1. 确认待标注样本</h2>
                <p class="text-caption text-medium-emphasis mt-1">
                  {{ isPair ? '成对偏好样本支持自动随机配对或手动挑选图片对' : '系统自动从数据集抽取未占用的常规图片（并优先避开黄金题）' }}
                </p>
              </div>
              <v-chip size="small" color="primary" variant="tonal">
                目标 {{ targetCountDisplay }} {{ isPair ? '对' : '张' }} · 数据集共 {{ datasetImageCount }} 张图
              </v-chip>
            </div>

            <template v-if="targetSamples.length">
              <v-alert type="success" variant="tonal" density="compact" class="mb-3">
                已锁定 {{ targetSamples.length }} {{ isPair ? '个图片对' : '张图片' }}，可直接进行下方人员勾选与自动切包。
              </v-alert>
              <div class="thumb-strip">
                <div v-for="s in targetSamples.slice(0, 8)" :key="s.id" class="mini-thumb">
                  <v-img :src="s.sides ? s.sides[0].file_url : s.file_url" height="54" width="72" cover rounded="md" />
                </div>
                <div v-if="targetSamples.length > 8" class="mini-thumb mini-thumb--more">
                  +{{ targetSamples.length - 8 }}
                </div>
              </div>
            </template>

            <template v-else-if="isPair">
              <v-btn-toggle v-model="pairMode" mandatory density="compact" color="primary" variant="outlined" class="mb-3">
                <v-btn value="auto" prepend-icon="mdi-auto-fix">自动生成不重复图片对</v-btn>
                <v-btn value="manual" prepend-icon="mdi-hand-pointing-up">手动挑选图片对</v-btn>
              </v-btn-toggle>
              <v-alert v-if="pairMode === 'auto'" type="info" variant="tonal" density="compact">
                派发时自动从「{{ taskData.dataset?.name }}」中无重复抽取 {{ taskData.image_count }} 对图片（并自动避开已设黄金对）。
              </v-alert>
              <PairPicker
                v-else
                v-model="draftPairs"
                :dataset-id="taskData.dataset?.id"
                :count="taskData.image_count"
              />
            </template>

            <template v-else>
              <v-alert type="info" variant="tonal" density="compact">
                派发时自动从「{{ taskData.dataset?.name }}」抽取 {{ taskData.image_count }} 张常规图片（优先避开已标注及黄金校准样本）。
              </v-alert>
            </template>
          </v-card>

          <!-- 步骤 2：勾选标注员 -->
          <v-card flat class="workspace-panel pa-5">
            <div class="d-flex align-center justify-space-between flex-wrap ga-2 mb-3">
              <div>
                <h2 class="workspace-section-title">2. 勾选参与标注员</h2>
                <p class="text-caption text-medium-emphasis mt-1">
                  已勾选 <strong>{{ selectedUserIds.length }}</strong> 人（需 ≥ 重叠度 {{ overlap }} 人）
                </p>
              </div>
              <div class="d-flex ga-2">
                <v-btn size="x-small" variant="tonal" color="primary" @click="selectIdleAnnotators">
                  全选空闲
                </v-btn>
                <v-btn size="x-small" variant="text" @click="selectedUserIds = []">清空</v-btn>
              </div>
            </div>

            <v-text-field
              v-model="annotatorSearch"
              placeholder="按用户名搜索标注员"
              prepend-inner-icon="mdi-magnify"
              variant="outlined"
              density="compact"
              clearable
              hide-details
              class="mb-3"
            />

            <div v-if="filteredAnnotators.length" class="annotator-list">
              <label
                v-for="u in filteredAnnotators"
                :key="u.user_id"
                class="annotator-row"
                :class="{ 'annotator-row--selected': selectedUserIds.includes(u.user_id) }"
              >
                <v-checkbox
                  v-model="selectedUserIds"
                  :value="u.user_id"
                  color="primary"
                  density="compact"
                  hide-details
                  class="flex-grow-0"
                />
                <div class="min-w-0 flex-grow-1">
                  <div class="d-flex align-center flex-wrap ga-1">
                    <strong class="text-body-2">{{ u.username }}</strong>
                    <v-chip v-if="u.dataset_bound" size="x-small" color="primary" variant="tonal">本集成员</v-chip>
                    <v-chip v-if="u.active_tasks > 0" size="x-small" color="warning" variant="tonal">
                      在手 {{ u.active_tasks }} 任务 ({{ u.active_samples }} 题)
                    </v-chip>
                    <v-chip v-else size="x-small" color="success" variant="tonal">空闲</v-chip>
                  </div>
                  <div class="text-caption text-medium-emphasis mt-1">
                    已完成 {{ u.completed_tasks }} 任务 · 超时 {{ u.timeout_tasks }} 次
                  </div>
                </div>
                <div class="text-right">
                  <v-chip
                    v-if="u.gold_pass_rate != null"
                    size="x-small"
                    :color="u.gold_pass_rate >= 0.8 ? 'success' : u.gold_pass_rate >= 0.6 ? 'warning' : 'error'"
                    variant="tonal"
                  >
                    黄金 {{ Math.round(u.gold_pass_rate * 100) }}%
                  </v-chip>
                  <span v-else class="text-caption text-medium-emphasis">无黄金记录</span>
                </div>
              </label>
            </div>
            <div v-else class="text-center py-6 text-body-2 text-medium-emphasis">
              暂无可用标注员账号，请先在「成员管理」中添加或启用标注员。
            </div>
          </v-card>
        </div>

        <!-- 右栏：切包策略 + 黄金题注入 + 分包预览矩阵 -->
        <div class="d-grid ga-5">
          <v-card flat class="workspace-panel pa-5">
            <h2 class="workspace-section-title mb-1">3. 切包、重叠与防偏策略</h2>
            <p class="text-caption text-medium-emphasis mb-4">
              系统将按负载均衡算法把「样本 × 重叠度」均匀切分给所选标注员，确保同人绝不重复拿到同一样本。
            </p>

            <div class="strategy-fields">
              <v-text-field
                v-model.number="overlap"
                label="每样本标注人数（重叠度 Overlap K）"
                type="number"
                :min="1"
                :max="Math.max(1, selectedUserIds.length)"
                variant="outlined"
                density="comfortable"
                hint="美学评估建议 3～5 人，便于量化多人一致率"
                persistent-hint
              />

              <div class="gold-config-box">
                <div class="d-flex align-center justify-space-between mb-1">
                  <span class="text-body-2 font-weight-bold">暗埋黄金校准题（每人）</span>
                  <v-chip size="x-small" :color="eligibleGoldCount > 0 ? 'amber-darken-3' : 'secondary'" variant="tonal">
                    本数据集可用 {{ eligibleGoldCount }} 道
                  </v-chip>
                </div>
                <v-text-field
                  v-model.number="goldPerUser"
                  type="number"
                  :min="0"
                  :max="eligibleGoldCount"
                  :disabled="eligibleGoldCount === 0"
                  variant="outlined"
                  density="compact"
                  hide-details
                  class="mt-2"
                />
                <div class="d-flex align-center justify-space-between mt-2">
                  <span class="text-caption text-medium-emphasis">
                    标注员无感混排，提交后自动算 L1 黄金题通过率。
                  </span>
                  <v-btn
                    v-if="eligibleGoldCount === 0"
                    size="x-small"
                    variant="text"
                    color="primary"
                    :to="{ name: 'photoManage', query: { datasetId: taskData.dataset?.id, tab: 'gold' } }"
                  >
                    去配置黄金题 →
                  </v-btn>
                </div>
              </div>

              <v-switch
                v-model="shufflePerUser"
                color="primary"
                density="compact"
                hide-details
                label="每人独立随机打乱看图顺序（消除美学顺序锚定效应）"
              />
            </div>

            <div class="mt-4 d-flex ga-2">
              <v-btn
                color="primary"
                variant="tonal"
                prepend-icon="mdi-table-eye"
                :loading="previewing"
                :disabled="!canPreview"
                @click="runPreview"
              >
                生成分包预览
              </v-btn>
            </div>
          </v-card>

          <!-- 步骤 4：实时分包预览矩阵 -->
          <v-card flat class="workspace-panel pa-5">
            <div class="d-flex align-center justify-space-between mb-3">
              <h2 class="workspace-section-title">4. 分包预览与派发</h2>
              <v-chip v-if="previewPlan" size="x-small" color="success" variant="tonal">
                种子 #{{ previewPlan.summary.seed }}
              </v-chip>
            </div>

            <template v-if="previewPlan">
              <div class="preview-kpis mb-4">
                <div class="p-kpi">
                  <span>总常规槽位</span>
                  <strong>{{ previewPlan.summary.total_regular_slots }}</strong>
                </div>
                <div class="p-kpi">
                  <span>每人常规题</span>
                  <strong>
                    {{ previewPlan.summary.min_regular_per_user === previewPlan.summary.max_regular_per_user
                      ? previewPlan.summary.min_regular_per_user
                      : `${previewPlan.summary.min_regular_per_user}–${previewPlan.summary.max_regular_per_user}` }}
                  </strong>
                </div>
                <div class="p-kpi">
                  <span>每人隐藏黄金题</span>
                  <strong>{{ previewPlan.summary.gold_per_user }}</strong>
                </div>
              </div>

              <v-table density="compact" class="dispatch-table mb-4">
                <thead>
                  <tr>
                    <th>标注员</th>
                    <th>常规样本</th>
                    <th>暗埋黄金题</th>
                    <th>个人包总量</th>
                  </tr>
                </thead>
                <tbody>
                  <tr v-for="pkt in previewPlan.packets" :key="pkt.user_id">
                    <td class="font-weight-medium">{{ pkt.username }}</td>
                    <td>{{ pkt.regular_count }} 题</td>
                    <td>{{ pkt.gold_count }} 道</td>
                    <td><strong>{{ pkt.total_count }} 题</strong></td>
                  </tr>
                </tbody>
              </v-table>

              <v-btn
                block
                size="large"
                color="primary"
                variant="flat"
                rounded="lg"
                prepend-icon="mdi-send-check-outline"
                :loading="dispatching"
                @click="confirmDispatch"
              >
                确认切包并正式派发（{{ previewPlan.packets.length }} 人）
              </v-btn>
            </template>

            <div v-else class="preview-empty">
              <v-icon size="36" color="grey-lighten-1" class="mb-2">mdi-package-variant-closed</v-icon>
              <p class="text-body-2 text-medium-emphasis mb-1">
                勾选标注员并设定重叠度后，点击「生成分包预览」
              </p>
              <p class="text-caption text-medium-emphasis">
                系统将展示每人分到的常规样本数与隐藏黄金题数，确认无误后再派发。
              </p>
            </div>
          </v-card>
        </div>
      </div>
    </template>
  </div>
</template>

<script setup>
import { computed, ref, watch } from 'vue'
import axios from 'axios'
import PairPicker from './PairPicker.vue'

const props = defineProps({
  taskId: { type: [String, Number], required: true },
})
const emit = defineEmits(['dispatched', 'switch-tab'])

const loading = ref(false)
const previewing = ref(false)
const dispatching = ref(false)
const error = ref('')
const success = ref('')

const taskData = ref(null)
const datasetImageCount = ref(0)
const targetSamples = ref([])
const availableAnnotators = ref([])
const eligibleGoldCount = ref(0)
const dispatchedPackets = ref([])

const pairMode = ref('auto')
const draftPairs = ref([])
const annotatorSearch = ref('')
const selectedUserIds = ref([])
const overlap = ref(3)
const goldPerUser = ref(0)
const shufflePerUser = ref(true)
const previewPlan = ref(null)

const isPair = computed(() => taskData.value?.sample_type === 'PAIR')
const isDispatched = computed(() =>
  ['ONGOING', 'COMPLETED', 'REVIEWED'].includes(taskData.value?.status) || dispatchedPackets.value.length > 0,
)
const batchConfig = computed(() => taskData.value?.batch_config || {})
const targetCountDisplay = computed(() =>
  targetSamples.value.length || (isPair.value && pairMode.value === 'manual' ? draftPairs.value.length : taskData.value?.image_count || 0),
)

const filteredAnnotators = computed(() => {
  const q = (annotatorSearch.value || '').trim().toLowerCase()
  if (!q) return availableAnnotators.value
  return availableAnnotators.value.filter(u => u.username.toLowerCase().includes(q))
})

const canPreview = computed(() => {
  if (!selectedUserIds.value.length) return false
  if (overlap.value < 1 || overlap.value > selectedUserIds.value.length) return false
  if (isPair.value && !targetSamples.value.length && pairMode.value === 'manual' && !draftPairs.value.length) return false
  return true
})

function goldStatusColor(status) {
  if (status === 'PASS') return 'success'
  if (status === 'WARN') return 'warning'
  if (status === 'FAIL') return 'error'
  return 'secondary'
}

function selectIdleAnnotators() {
  const idle = availableAnnotators.value.filter(u => u.active_tasks === 0).map(u => u.user_id)
  selectedUserIds.value = idle.length ? idle : availableAnnotators.value.map(u => u.user_id)
}

async function load() {
  loading.value = true
  error.value = ''
  previewPlan.value = null
  try {
    const { data } = await axios.get(`/api/annotation/tasks/${props.taskId}/dispatch/`)
    taskData.value = data.task
    datasetImageCount.value = data.dataset_image_count || 0
    targetSamples.value = data.target_samples || []
    availableAnnotators.value = data.available_annotators || []
    eligibleGoldCount.value = data.eligible_gold_count || 0
    dispatchedPackets.value = data.dispatched_packets || []

    // 默认预选可用标注员并设置合理的初始重叠度与黄金题数
    if (!isDispatched.value) {
      const preferred = availableAnnotators.value.filter(u => u.dataset_bound || u.active_tasks === 0)
      const desiredOverlap = Math.max(1, Number(data.task?.annotator_count || 1))
      const initialUsers = (preferred.length >= desiredOverlap ? preferred : availableAnnotators.value).map(u => u.user_id)
      selectedUserIds.value = initialUsers
      overlap.value = Math.min(desiredOverlap, Math.max(1, initialUsers.length))
      goldPerUser.value = eligibleGoldCount.value > 0 ? Math.min(2, eligibleGoldCount.value) : 0
    }
  } catch (err) {
    error.value = err.response?.data?.detail || '加载分包派发信息失败'
  } finally {
    loading.value = false
  }
}

function buildPayload(preview) {
  const payload = {
    preview,
    user_ids: selectedUserIds.value,
    overlap: Number(overlap.value),
    gold_per_user: Number(goldPerUser.value || 0),
    shuffle_per_user: shufflePerUser.value,
  }
  if (previewPlan.value?.summary?.seed && !preview) {
    payload.seed = previewPlan.value.summary.seed
  }
  if (isPair.value && !targetSamples.value.length && pairMode.value === 'manual') {
    payload.pairs = draftPairs.value
  }
  return payload
}

async function runPreview() {
  error.value = ''
  previewing.value = true
  try {
    const { data } = await axios.post(`/api/annotation/tasks/${props.taskId}/dispatch/`, buildPayload(true))
    previewPlan.value = data
  } catch (err) {
    const d = err.response?.data
    error.value = d?.detail || (Array.isArray(d) ? d.join('；') : '生成分包预览失败')
  } finally {
    previewing.value = false
  }
}

async function confirmDispatch() {
  error.value = ''
  success.value = ''
  dispatching.value = true
  try {
    const { data } = await axios.post(`/api/annotation/tasks/${props.taskId}/dispatch/`, buildPayload(false))
    success.value = data.detail || '任务切包派发成功'
    await load()
    emit('dispatched', data.task)
  } catch (err) {
    const d = err.response?.data
    error.value = d?.detail || (Array.isArray(d) ? d.join('；') : '派发任务失败')
  } finally {
    dispatching.value = false
  }
}

watch([selectedUserIds, overlap, goldPerUser, shufflePerUser, pairMode, draftPairs], () => {
  previewPlan.value = null
}, { deep: true })

watch(() => props.taskId, load, { immediate: true })
</script>

<style scoped>
.dispatch-grid {
  display: grid;
  grid-template-columns: minmax(0, 1.15fr) minmax(0, 0.85fr);
  gap: var(--workspace-gap);
  align-items: start;
}

.thumb-strip {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
}

.mini-thumb {
  border-radius: 8px;
  overflow: hidden;
  border: 1px solid var(--workspace-border);
}

.mini-thumb--more {
  width: 72px;
  height: 54px;
  display: grid;
  place-items: center;
  background: #f1f5f9;
  color: #475569;
  font-size: 0.82rem;
  font-weight: 700;
}

.annotator-list {
  display: grid;
  gap: 8px;
  max-height: 360px;
  overflow-y: auto;
  padding-right: 4px;
}

.annotator-row {
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 10px 12px;
  border-radius: 12px;
  border: 1px solid var(--workspace-border);
  background: #f8fafd;
  cursor: pointer;
  transition: border-color 0.15s ease, background 0.15s ease;
}

.annotator-row--selected {
  border-color: var(--workspace-accent);
  background: #f0f5ff;
}

.strategy-fields {
  display: grid;
  gap: 14px;
}

.gold-config-box {
  padding: 12px 14px;
  border-radius: 12px;
  background: #fffbeb;
  border: 1px solid #fde68a;
}

.preview-kpis,
.snapshot-kpis {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(120px, 1fr));
  gap: 10px;
}

.p-kpi,
.snap-kpi {
  padding: 12px 14px;
  border-radius: 12px;
  background: #f8fafd;
  border: 1px solid var(--workspace-border);
}

.p-kpi span,
.snap-kpi span {
  display: block;
  font-size: 0.76rem;
  color: var(--workspace-muted);
}

.p-kpi strong,
.snap-kpi strong {
  display: block;
  margin-top: 4px;
  font-size: 1.15rem;
  color: var(--workspace-ink);
}

.dispatch-table {
  border: 1px solid var(--workspace-border);
  border-radius: 12px;
  overflow: hidden;
}

.preview-empty {
  text-align: center;
  padding: 34px 16px;
  border-radius: 12px;
  background: #f8fafd;
  border: 1px dashed var(--workspace-border);
}

@media (max-width: 1020px) {
  .dispatch-grid { grid-template-columns: 1fr; }
}
</style>
