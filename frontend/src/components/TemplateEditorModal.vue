<template>
  <v-dialog :model-value="modelValue" max-width="620" scrollable
    @update:model-value="v => { if (!busy) $emit('update:modelValue', v) }">
    <v-card rounded="lg">
      <v-card-title class="modal-head">
        <span>{{ editing ? '编辑标注题目' : '添加标注题目' }}</span>
        <v-btn icon="mdi-close" variant="text" size="small" aria-label="关闭"
          :disabled="busy" @click="$emit('update:modelValue', false)" />
      </v-card-title>

      <v-card-text class="pa-5 d-grid ga-4">
        <!-- 题型选择 -->
        <div>
          <label class="field-lbl mb-2 d-block">标注题型 *</label>
          <div class="type-grid">
            <button
              v-for="item in availableTypes"
              :key="item.value"
              type="button"
              class="type-tile"
              :class="{ 'type-tile--active': form.annotation_type === item.value }"
              :disabled="Boolean(editing)"
              @click="form.annotation_type = item.value"
            >
              <v-icon size="18" :color="form.annotation_type === item.value ? 'primary' : 'secondary'">
                {{ item.icon }}
              </v-icon>
              <span>{{ item.label }}</span>
            </button>
          </div>
          <p v-if="activeTypeMeta" class="text-caption text-medium-emphasis mt-2">
            {{ activeTypeMeta.description }}
          </p>
        </div>

        <!-- 题目内容 -->
        <v-text-field
          v-model="form.question"
          label="题目名称 / 提问 *"
          placeholder="例如：请评价图片的整体美感 / 框选画面主体区域"
          variant="outlined"
          density="compact"
          hide-details="auto"
        />

        <!-- 1. 单选 / 多选配置 -->
        <div v-if="['SINGLE', 'MULTI'].includes(form.annotation_type)" class="cfg-box">
          <v-text-field
            v-model="form.optionsText"
            label="候选项（用逗号分隔，至少 2 项）*"
            placeholder="例如：极佳, 良好, 一般, 较差"
            variant="outlined"
            density="compact"
            hide-details="auto"
          />
          <div v-if="parsedOptions.length" class="d-flex flex-wrap ga-1 mt-2">
            <v-chip v-for="opt in parsedOptions" :key="opt" size="x-small" color="primary" variant="tonal">
              {{ opt }}
            </v-chip>
          </div>
        </div>

        <!-- 2. 评分双模式配置（整数档位 vs 自定义连续分数） -->
        <div v-if="form.annotation_type === 'RATING'" class="cfg-box d-grid ga-3">
          <div>
            <label class="field-lbl mb-2 d-block">评分模式</label>
            <v-btn-toggle v-model="form.ratingMode" mandatory density="compact" color="primary" variant="outlined">
              <v-btn value="integer" prepend-icon="mdi-numeric-5-box-outline">整数档位（类似分类）</v-btn>
              <v-btn value="custom" prepend-icon="mdi-tune-vertical">自定义连续分数（限区间）</v-btn>
            </v-btn-toggle>
          </div>

          <div class="grid-3">
            <v-text-field v-model="form.min" label="最低分 *" type="number" variant="outlined" density="compact" hide-details />
            <v-text-field v-model="form.max" label="最高分 *" type="number" variant="outlined" density="compact" hide-details />
            <v-text-field
              v-if="form.ratingMode === 'integer'"
              v-model="form.step"
              label="整数步长"
              type="number"
              min="1"
              step="1"
              variant="outlined"
              density="compact"
              hide-details
            />
            <v-select
              v-else
              v-model="form.precision"
              :items="[
                { title: '整数 (0 位小数)', value: 0 },
                { title: '1 位小数 (如 7.5)', value: 1 },
                { title: '2 位小数 (如 8.35)', value: 2 },
                { title: '3 位小数', value: 3 },
              ]"
              label="小数精度"
              variant="outlined"
              density="compact"
              hide-details
            />
          </div>

          <v-text-field
            v-if="form.ratingMode === 'integer'"
            v-model="form.scaleLabelsText"
            label="档位文案（可选，格式：1=很差, 3=一般, 5=极佳）"
            placeholder="1=很差, 2=较差, 3=一般, 4=较好, 5=极佳"
            variant="outlined"
            density="compact"
            hide-details
          />
          <v-text-field
            v-else
            v-model="form.customStep"
            label="固定步长（留空表示范围内任意自定义小数）"
            placeholder="留空自由输入，或填 0.5 / 0.1"
            type="number"
            step="0.05"
            variant="outlined"
            density="compact"
            hide-details
          />
        </div>

        <!-- 3. 成对偏好配置 -->
        <div v-if="form.annotation_type === 'PREFERENCE'" class="cfg-box">
          <div class="d-flex flex-wrap ga-4">
            <v-switch v-model="form.allowTie" label="允许选择「平局」" color="primary" density="compact" hide-details />
            <v-switch v-model="form.allowSkip" label="允许选择「跳过」" color="primary" density="compact" hide-details />
          </div>
          <p class="text-caption text-medium-emphasis mt-1">
            提示：为同一任务添加多道「成对偏好」题（如整体美感、构图、色彩），即自动组成多维度偏好标注。
          </p>
        </div>

        <!-- 4. 矩形画框配置 -->
        <div v-if="form.annotation_type === 'BBOX'" class="cfg-box d-grid ga-3">
          <v-text-field
            v-model="form.bboxLabelsText"
            label="画框类别标签（用逗号分隔，可选）"
            placeholder="例如：主体, 局部瑕疵, 文字水印"
            variant="outlined"
            density="compact"
            hide-details="auto"
          />
          <v-text-field
            v-model.number="form.maxBoxes"
            label="单图最多可画框数量"
            type="number"
            min="1"
            max="50"
            variant="outlined"
            density="compact"
            hide-details
          />
        </div>

        <!-- 5. 坐标点标记配置 -->
        <div v-if="form.annotation_type === 'POINT'" class="cfg-box d-grid ga-3">
          <v-text-field
            v-model="form.pointLabelsText"
            label="坐标点类别标签（用逗号分隔，可选）"
            placeholder="例如：视觉中心, 瑕疵点"
            variant="outlined"
            density="compact"
            hide-details="auto"
          />
          <v-text-field
            v-model.number="form.maxPoints"
            label="单图最多标记点数（1 为单点，>1 支持多点标记）"
            type="number"
            min="1"
            max="50"
            variant="outlined"
            density="compact"
            hide-details
          />
        </div>

        <!-- 6. 文本输入配置 -->
        <div v-if="form.annotation_type === 'QA'" class="cfg-box d-grid ga-3">
          <div class="grid-2">
            <v-switch v-model="form.multiline" label="多行文本框" color="primary" density="compact" hide-details />
            <v-text-field
              v-model.number="form.maxLength"
              label="最大字数限制"
              type="number"
              min="10"
              max="5000"
              variant="outlined"
              density="compact"
              hide-details
            />
          </div>
          <v-text-field
            v-model="form.placeholder"
            label="输入框提示占位语（可选）"
            placeholder="例如：请简要说明你的评分理由..."
            variant="outlined"
            density="compact"
            hide-details
          />
        </div>

        <!-- 通用：标注说明 + 是否必填 -->
        <v-textarea
          v-model="form.instructions"
          label="标注指南 / 说明（可选）"
          placeholder="展示给标注员的打分口径或画框标准"
          variant="outlined"
          density="compact"
          rows="2"
          hide-details
        />

        <div class="d-flex flex-wrap align-center justify-space-between ga-3">
          <v-switch v-model="form.required" label="必填题（关闭后标注员可留空跳过此题）" color="primary" density="compact" hide-details />
          <v-checkbox
            v-if="showSaveToDatasetOption && !editing"
            v-model="form.saveToDataset"
            label="同时保存到数据集默认模板库"
            color="primary"
            density="compact"
            hide-details
          />
        </div>

        <v-alert v-if="localError" type="error" variant="tonal" density="compact">{{ localError }}</v-alert>
      </v-card-text>

      <v-card-actions class="px-5 pb-4 border-t pt-3">
        <v-spacer />
        <v-btn variant="text" :disabled="busy" @click="$emit('update:modelValue', false)">取消</v-btn>
        <v-btn color="primary" variant="flat" :loading="busy" @click="submit">
          {{ editing ? '保存修改' : '确认添加' }}
        </v-btn>
      </v-card-actions>
    </v-card>
  </v-dialog>
</template>

<script setup>
import { computed, ref, watch } from 'vue'
import { TEMPLATE_TYPES, TEMPLATE_TYPE_MAP } from '@/utils/templateTypes'

const props = defineProps({
  modelValue: Boolean,
  editing: { type: Object, default: null },
  sampleType: { type: String, default: '' }, // '', 'IMAGE', 'PAIR'
  busy: Boolean,
  showSaveToDatasetOption: Boolean,
})
const emit = defineEmits(['update:modelValue', 'save'])

const localError = ref('')

const availableTypes = computed(() => {
  if (props.sampleType === 'PAIR') return TEMPLATE_TYPES.filter(t => t.allowOnPair)
  if (props.sampleType === 'IMAGE') return TEMPLATE_TYPES.filter(t => t.allowOnImage)
  return TEMPLATE_TYPES
})

function defaultForm() {
  const firstType = props.sampleType === 'PAIR' ? 'PREFERENCE' : 'RATING'
  return {
    annotation_type: firstType,
    question: '',
    optionsText: '',
    ratingMode: 'integer',
    min: '1',
    max: '5',
    step: '1',
    precision: 1,
    customStep: '',
    scaleLabelsText: '',
    allowTie: true,
    allowSkip: true,
    bboxLabelsText: '主体, 瑕疵',
    maxBoxes: 10,
    pointLabelsText: '',
    maxPoints: 1,
    multiline: true,
    maxLength: 500,
    placeholder: '',
    instructions: '',
    required: true,
    saveToDataset: false,
  }
}

const form = ref(defaultForm())
const activeTypeMeta = computed(() => TEMPLATE_TYPE_MAP[form.value.annotation_type])
const parsedOptions = computed(() =>
  form.value.optionsText.replace(/，/g, ',').split(',').map(s => s.trim()).filter(Boolean)
)

function parseScaleLabels(text) {
  const out = {}
  const entries = text.replace(/，/g, ',').split(',').map(s => s.trim()).filter(Boolean)
  for (const item of entries) {
    const idx = item.search(/[=：:]/)
    if (idx > 0) {
      const k = item.slice(0, idx).trim()
      const v = item.slice(idx + 1).trim()
      if (k && v) out[k] = v
    }
  }
  return out
}

watch(() => props.modelValue, (open) => {
  if (!open) return
  localError.value = ''
  if (props.editing) {
    const tpl = props.editing
    const cfg = tpl.config || {}
    const mode = cfg.mode || (Number(cfg.step) && Number(cfg.step) % 1 !== 0 ? 'custom' : 'integer')
    const scaleLabelsText = cfg.scale_labels
      ? Object.entries(cfg.scale_labels).map(([k, v]) => `${k}=${v}`).join(', ')
      : ''
    form.value = {
      ...defaultForm(),
      annotation_type: tpl.annotation_type,
      question: tpl.question || '',
      optionsText: (tpl.options || []).join(', '),
      ratingMode: mode,
      min: String(cfg.min ?? '1'),
      max: String(cfg.max ?? '5'),
      step: String(cfg.step ?? '1'),
      precision: Number(cfg.precision ?? 1),
      customStep: mode === 'custom' && cfg.step ? String(cfg.step) : '',
      scaleLabelsText,
      allowTie: cfg.allow_tie !== false,
      allowSkip: cfg.allow_skip !== false,
      bboxLabelsText: (cfg.labels || []).join(', '),
      maxBoxes: Number(cfg.max_boxes ?? 10),
      pointLabelsText: (cfg.labels || []).join(', '),
      maxPoints: Number(cfg.max_points ?? 1),
      multiline: cfg.multiline !== false,
      maxLength: Number(cfg.max_length ?? 500),
      placeholder: cfg.placeholder || '',
      instructions: cfg.instructions || '',
      required: cfg.required !== false,
    }
  } else {
    form.value = defaultForm()
  }
})

function submit() {
  localError.value = ''
  const question = form.value.question.trim()
  if (!question) {
    localError.value = '请填写题目名称'
    return
  }

  const kind = form.value.annotation_type
  const config = {}
  if (form.value.instructions.trim()) config.instructions = form.value.instructions.trim()
  if (!form.value.required) config.required = false

  let options = []
  if (['SINGLE', 'MULTI'].includes(kind)) {
    options = parsedOptions.value
    if (options.length < 2) {
      localError.value = '单选/多选题至少需要 2 个不同的选项'
      return
    }
  } else if (kind === 'RATING') {
    const min = Number(form.value.min)
    const max = Number(form.value.max)
    if (!Number.isFinite(min) || !Number.isFinite(max) || max <= min) {
      localError.value = '最高分必须大于最低分'
      return
    }
    config.mode = form.value.ratingMode
    config.min = String(form.value.min)
    config.max = String(form.value.max)
    if (form.value.ratingMode === 'integer') {
      config.step = String(form.value.step || '1')
      const labels = parseScaleLabels(form.value.scaleLabelsText)
      if (Object.keys(labels).length) config.scale_labels = labels
    } else {
      config.precision = Number(form.value.precision)
      if (form.value.customStep !== '' && Number(form.value.customStep) > 0) {
        config.step = String(form.value.customStep)
      }
    }
  } else if (kind === 'PREFERENCE') {
    if (!form.value.allowTie) config.allow_tie = false
    if (!form.value.allowSkip) config.allow_skip = false
  } else if (kind === 'BBOX') {
    const labels = form.value.bboxLabelsText.replace(/，/g, ',').split(',').map(s => s.trim()).filter(Boolean)
    if (labels.length) config.labels = labels
    config.max_boxes = Math.max(1, Math.min(50, Number(form.value.maxBoxes) || 10))
  } else if (kind === 'POINT') {
    const labels = form.value.pointLabelsText.replace(/，/g, ',').split(',').map(s => s.trim()).filter(Boolean)
    if (labels.length) config.labels = labels
    const maxPts = Math.max(1, Math.min(50, Number(form.value.maxPoints) || 1))
    if (maxPts > 1) config.max_points = maxPts
  } else if (kind === 'QA') {
    if (!form.value.multiline) config.multiline = false
    if (form.value.maxLength) config.max_length = Number(form.value.maxLength)
    if (form.value.placeholder.trim()) config.placeholder = form.value.placeholder.trim()
  }

  emit('save', {
    annotation_type: kind,
    question,
    options,
    config,
    save_to_dataset: Boolean(form.value.saveToDataset),
  })
}
</script>

<style scoped>
.modal-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 14px 20px;
  border-bottom: 1px solid var(--workspace-border);
  font-size: 1.05rem;
  font-weight: 700;
}

.field-lbl {
  font-size: 0.82rem;
  font-weight: 650;
  color: #334155;
}

.type-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(112px, 1fr));
  gap: 8px;
}

.type-tile {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 5px;
  padding: 10px 8px;
  border-radius: 10px;
  border: 1px solid var(--workspace-border);
  background: #f8fafd;
  font-size: 0.8rem;
  font-weight: 600;
  color: var(--workspace-ink);
  cursor: pointer;
  transition: border-color 0.15s ease, background-color 0.15s ease;
}

.type-tile:hover:not(:disabled) {
  border-color: var(--workspace-border-strong);
  background: #ffffff;
}

.type-tile--active {
  border-color: var(--workspace-accent);
  background: var(--workspace-accent-soft);
  color: var(--workspace-accent);
}

.type-tile:disabled {
  opacity: 0.65;
  cursor: default;
}

.cfg-box {
  padding: 14px;
  border-radius: 12px;
  background: #f8fafd;
  border: 1px solid var(--workspace-border);
}

.grid-3 {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 10px;
}

.grid-2 {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 10px;
  align-items: center;
}

@media (max-width: 560px) {
  .grid-3, .grid-2 { grid-template-columns: 1fr; }
}
</style>
