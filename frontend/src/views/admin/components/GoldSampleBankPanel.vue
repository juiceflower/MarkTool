<template>
  <div class="tab-body gold-bank">
    <div class="d-flex align-center justify-space-between flex-wrap ga-3 mb-4">
      <div>
        <h3 class="text-subtitle-1 font-weight-bold">黄金校准样本库（L1 人员质检）</h3>
        <p class="text-caption text-medium-emphasis mt-1">
          挑选少量无争议的极端好图/废片或高确定性图片对作为标准考题；派发任务时将无感混入标注员任务包，自动拦截划水记录。
        </p>
      </div>
      <v-btn color="primary" variant="flat" prepend-icon="mdi-shield-star-outline" :disabled="!images.length"
        @click="openCreateDialog">
        新增黄金校准题
      </v-btn>
    </div>

    <v-progress-linear v-if="loading" indeterminate color="primary" class="mb-3" />

    <div v-if="goldSamples.length" class="gold-grid">
      <article v-for="gs in goldSamples" :key="gs.id" class="gold-card">
        <div class="gold-card-media">
          <template v-if="gs.sample_type === 'PAIR' && gs.media?.sides?.length === 2">
            <div class="gold-pair-thumbs">
              <v-img :src="gs.media.sides[0].file_url" height="110" cover />
              <v-img :src="gs.media.sides[1].file_url" height="110" cover />
            </div>
          </template>
          <v-img v-else :src="gs.media?.file_url" height="110" cover />
          <v-chip size="x-small" color="amber-darken-3" variant="flat" class="gold-badge">
            {{ gs.sample_type === 'PAIR' ? '成对黄金题' : '单图黄金题' }}
          </v-chip>
        </div>

        <div class="gold-card-body">
          <div class="d-flex align-center justify-space-between ga-2 mb-2">
            <strong class="text-body-2 text-truncate" :title="gs.label">{{ gs.label }}</strong>
            <v-btn icon="mdi-delete-outline" size="x-small" variant="text" color="error"
              aria-label="移除黄金题" @click="removeGold(gs)" />
          </div>

          <div class="gold-rules-list mb-2">
            <div v-for="(rule, tid) in gs.expected_answers" :key="tid" class="gold-rule-pill">
              <span class="rule-q">{{ templateName(tid) }}</span>
              <strong>{{ formatRule(tid, rule) }}</strong>
            </div>
          </div>

          <p v-if="gs.note" class="text-caption text-medium-emphasis mb-0">{{ gs.note }}</p>
        </div>
      </article>
    </div>

    <div v-else-if="!loading" class="empty-gold-box">
      <v-icon size="42" color="amber-darken-2" class="mb-2">mdi-shield-star-outline</v-icon>
      <p class="text-body-2 font-weight-medium mb-1">当前数据集还没有配置黄金校准题</p>
      <p class="text-caption text-medium-emphasis mb-3">
        建议至少标记 2～5 张明显优劣样本，或从已完成任务的「终审裁定」中一键沉淀为黄金题。
      </p>
      <v-btn color="primary" variant="tonal" prepend-icon="mdi-plus" :disabled="!images.length"
        @click="openCreateDialog">
        立即标记第一道黄金题
      </v-btn>
    </div>

    <!-- 新增黄金题弹窗 -->
    <v-dialog v-model="dialogOpen" max-width="760" scrollable>
      <v-card rounded="lg">
        <v-card-title class="d-flex align-center justify-space-between pa-4 border-b">
          <span>配置黄金校准题</span>
          <v-btn icon="mdi-close" size="small" variant="text" @click="dialogOpen = false" />
        </v-card-title>
        <v-card-text class="pa-5">
          <v-alert v-if="formError" type="error" variant="tonal" density="compact" class="mb-4">
            {{ formError }}
          </v-alert>

          <div class="mb-4">
            <div class="text-caption font-weight-bold text-medium-emphasis mb-2">1. 选择样本形态</div>
            <v-btn-toggle v-model="form.sample_type" mandatory density="compact" color="primary" variant="outlined">
              <v-btn value="IMAGE" prepend-icon="mdi-image-outline">单图校准题</v-btn>
              <v-btn value="PAIR" prepend-icon="mdi-compare-horizontal">成对偏好校准题</v-btn>
            </v-btn-toggle>
          </div>

          <div class="mb-4">
            <div class="text-caption font-weight-bold text-medium-emphasis mb-2">
              2. 选择样本图片（{{ form.sample_type === 'PAIR' ? '选择 2 张对比图' : '选择 1 张基准图' }}）
            </div>
            <div v-if="form.sample_type === 'IMAGE'">
              <v-select
                v-model="form.image_id"
                :items="images"
                :item-title="img => `#${img.id} · ${img.original_name || '未命名'}`"
                item-value="id"
                label="选择基准图片"
                variant="outlined"
                density="compact"
              />
            </div>
            <div v-else class="d-grid ga-3" style="grid-template-columns: 1fr 1fr;">
              <v-select
                v-model="form.first_image_id"
                :items="images"
                :item-title="img => `#${img.id} · ${img.original_name || '未命名'}`"
                item-value="id"
                label="左图（编号较小者为 FIRST）"
                variant="outlined"
                density="compact"
              />
              <v-select
                v-model="form.second_image_id"
                :items="images"
                :item-title="img => `#${img.id} · ${img.original_name || '未命名'}`"
                item-value="id"
                label="右图（编号较大者为 SECOND）"
                variant="outlined"
                density="compact"
              />
            </div>
          </div>

          <div class="mb-4">
            <div class="text-caption font-weight-bold text-medium-emphasis mb-2">
              3. 配置预期标准或容差区间（至少填 1 道适用题目）
            </div>
            <div v-if="matchingTemplates.length" class="d-grid ga-3">
              <div v-for="tpl in matchingTemplates" :key="tpl.id" class="rule-editor-box">
                <div class="d-flex align-center justify-space-between mb-2">
                  <strong class="text-body-2">{{ tpl.question }}</strong>
                  <v-chip size="x-small" color="primary" variant="tonal">{{ tpl.annotation_type }}</v-chip>
                </div>

                <div v-if="tpl.annotation_type === 'RATING'" class="d-grid ga-2" style="grid-template-columns: 1fr 1fr;">
                  <v-text-field
                    v-model.number="ruleDrafts[tpl.id].min"
                    label="允许最低分"
                    type="number"
                    step="0.5"
                    variant="outlined"
                    density="compact"
                    hide-details
                  />
                  <v-text-field
                    v-model.number="ruleDrafts[tpl.id].max"
                    label="允许最高分"
                    type="number"
                    step="0.5"
                    variant="outlined"
                    density="compact"
                    hide-details
                  />
                </div>

                <v-select
                  v-else-if="tpl.annotation_type === 'PREFERENCE'"
                  v-model="ruleDrafts[tpl.id].values"
                  :items="[
                    { title: '偏好左图（FIRST）', value: 'FIRST' },
                    { title: '偏好右图（SECOND）', value: 'SECOND' },
                    { title: '平局（TIE）', value: 'TIE' },
                  ]"
                  label="标准答案（可多选容错）"
                  multiple
                  chips
                  variant="outlined"
                  density="compact"
                  hide-details
                />

                <v-select
                  v-else-if="tpl.annotation_type === 'SINGLE' || tpl.annotation_type === 'MULTI'"
                  v-model="ruleDrafts[tpl.id].values"
                  :items="tpl.options || []"
                  label="允许的标准选项"
                  multiple
                  chips
                  variant="outlined"
                  density="compact"
                  hide-details
                />

                <v-text-field
                  v-else-if="tpl.annotation_type === 'QA'"
                  v-model="ruleDrafts[tpl.id].keywordsText"
                  label="期望包含关键词（逗号分隔）"
                  placeholder="例如：过曝, 模糊"
                  variant="outlined"
                  density="compact"
                  hide-details
                />

                <p v-else class="text-caption text-medium-emphasis mb-0">
                  空间坐标题建议从已完成任务的「终审裁定」中一键沉淀为黄金题。
                </p>
              </div>
            </div>
            <v-alert v-else type="warning" variant="tonal" density="compact">
              当前数据集暂无适用于「{{ form.sample_type === 'PAIR' ? '成对偏好' : '单图标注' }}」的模板，请先在「标注模板」标签页配置题目。
            </v-alert>
          </div>

          <v-text-field
            v-model="form.note"
            label="校准题说明（可选）"
            placeholder="例如：明显虚焦废片，评分应在 1.0–2.0 之间"
            variant="outlined"
            density="compact"
            hide-details
          />
        </v-card-text>
        <v-card-actions class="px-5 pb-4">
          <v-spacer />
          <v-btn variant="text" @click="dialogOpen = false">取消</v-btn>
          <v-btn color="primary" variant="flat" :loading="saving" @click="saveGold">保存黄金题</v-btn>
        </v-card-actions>
      </v-card>
    </v-dialog>
  </div>
</template>

<script setup>
import { computed, ref, watch } from 'vue'
import axios from 'axios'
import { confirmAction, notify } from '@/utils/appFeedback'

const props = defineProps({
  datasetId: { type: Number, required: true },
  images: { type: Array, default: () => [] },
  templates: { type: Array, default: () => [] },
})

const loading = ref(false)
const saving = ref(false)
const goldSamples = ref([])
const dialogOpen = ref(false)
const formError = ref('')
const form = ref({
  sample_type: 'IMAGE',
  image_id: null,
  first_image_id: null,
  second_image_id: null,
  note: '',
})
const ruleDrafts = ref({})

const matchingTemplates = computed(() =>
  props.templates.filter(t =>
    form.value.sample_type === 'PAIR' ? t.annotation_type === 'PREFERENCE' : t.annotation_type !== 'PREFERENCE',
  ),
)

function templateName(tid) {
  return props.templates.find(t => String(t.id) === String(tid))?.question || `题目 #${tid}`
}

function formatRule(tid, rule) {
  const tpl = props.templates.find(t => String(t.id) === String(tid))
  if (rule.min !== undefined || rule.max !== undefined) {
    return `区间 ${rule.min} ~ ${rule.max}`
  }
  if (rule.keywords?.length) {
    return `关键词：${rule.keywords.join(' / ')}`
  }
  if (rule.values?.length) {
    if (tpl?.annotation_type === 'PREFERENCE') {
      const map = { FIRST: '左图', SECOND: '右图', TIE: '平局', SKIP: '跳过' }
      return rule.values.map(v => map[v] || v).join(' 或 ')
    }
    return rule.values.join('、')
  }
  return '已配置'
}

function initDrafts() {
  const next = {}
  for (const tpl of props.templates) {
    if (tpl.annotation_type === 'RATING') {
      next[tpl.id] = { min: '', max: '' }
    } else if (tpl.annotation_type === 'QA') {
      next[tpl.id] = { keywordsText: '' }
    } else {
      next[tpl.id] = { values: [] }
    }
  }
  ruleDrafts.value = next
}

async function loadGoldSamples() {
  if (!props.datasetId) return
  loading.value = true
  try {
    const { data } = await axios.get('/api/annotation/gold-samples/', { params: { dataset_id: props.datasetId } })
    goldSamples.value = data.results || []
  } catch {
    goldSamples.value = []
  } finally {
    loading.value = false
  }
}

function openCreateDialog() {
  formError.value = ''
  const hasPairTpl = props.templates.some(t => t.annotation_type === 'PREFERENCE')
  const hasSingleTpl = props.templates.some(t => t.annotation_type !== 'PREFERENCE')
  form.value = {
    sample_type: (!hasSingleTpl && hasPairTpl) ? 'PAIR' : 'IMAGE',
    image_id: props.images[0]?.id || null,
    first_image_id: props.images[0]?.id || null,
    second_image_id: props.images[1]?.id || null,
    note: '',
  }
  initDrafts()
  dialogOpen.value = true
}

async function saveGold() {
  formError.value = ''
  const expected = {}
  for (const tpl of matchingTemplates.value) {
    const d = ruleDrafts.value[tpl.id] || {}
    if (tpl.annotation_type === 'RATING') {
      if (d.min !== '' && d.min !== null && d.max !== '' && d.max !== null) {
        expected[String(tpl.id)] = { min: Number(d.min), max: Number(d.max) }
      }
    } else if (tpl.annotation_type === 'QA') {
      const kws = String(d.keywordsText || '').replaceAll('，', ',').split(',').map(s => s.trim()).filter(Boolean)
      if (kws.length) expected[String(tpl.id)] = { keywords: kws }
    } else if (Array.isArray(d.values) && d.values.length) {
      expected[String(tpl.id)] = { values: d.values }
    }
  }

  if (!Object.keys(expected).length) {
    formError.value = '请至少为一道题目填写预期标准或评分容差区间'
    return
  }

  const payload = {
    dataset_id: props.datasetId,
    sample_type: form.value.sample_type,
    expected_answers: expected,
    note: form.value.note,
  }
  if (form.value.sample_type === 'PAIR') {
    payload.first_image_id = form.value.first_image_id
    payload.second_image_id = form.value.second_image_id
  } else {
    payload.image_id = form.value.image_id
  }

  saving.value = true
  try {
    await axios.post('/api/annotation/gold-samples/', payload)
    notify('黄金校准题已保存')
    dialogOpen.value = false
    await loadGoldSamples()
  } catch (err) {
    const d = err.response?.data
    formError.value = d?.detail || (Array.isArray(d) ? d.join('；') : '保存失败')
  } finally {
    saving.value = false
  }
}

async function removeGold(gs) {
  const ok = await confirmAction({
    title: '移除这条黄金校准题？',
    description: `移除「${gs.label}」后，新派发的任务将不再暗埋该校准题（不影响历史任务记录）。`,
    confirmLabel: '确认移除',
    tone: 'error',
  })
  if (!ok) return
  try {
    await axios.delete(`/api/annotation/gold-samples/${gs.id}/`)
    notify('已移除黄金校准题')
    await loadGoldSamples()
  } catch (err) {
    notify(err.response?.data?.detail || '移除失败', 'error')
  }
}

watch(() => props.datasetId, loadGoldSamples, { immediate: true })
watch(() => props.templates, initDrafts, { deep: true })
</script>

<style scoped>
.gold-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(260px, 1fr));
  gap: 14px;
}

.gold-card {
  border: 1px solid #fde68a;
  background: #fffdf5;
  border-radius: 12px;
  overflow: hidden;
  display: flex;
  flex-direction: column;
}

.gold-card-media {
  position: relative;
  background: #f1f5f9;
}

.gold-pair-thumbs {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 2px;
}

.gold-badge {
  position: absolute;
  top: 8px;
  left: 8px;
}

.gold-card-body {
  padding: 12px;
}

.gold-rules-list {
  display: flex;
  flex-direction: column;
  gap: 4px;
}

.gold-rule-pill {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  padding: 4px 8px;
  border-radius: 6px;
  background: #fef3c7;
  font-size: 0.76rem;
  color: #78350f;
}

.rule-q {
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.empty-gold-box {
  text-align: center;
  padding: 36px 16px;
  border-radius: 12px;
  border: 1px dashed #fcd34d;
  background: #fffbeb;
}

.rule-editor-box {
  padding: 12px;
  border-radius: 10px;
  border: 1px solid var(--workspace-border);
  background: #f8fafd;
}
</style>
