<template>
  <div class="workspace-page create-task">
    <header class="workspace-heading">
      <div>
        <v-btn class="ml-n4 mb-1" :to="{ name: 'taskManage' }" prepend-icon="mdi-arrow-left" variant="text">
          标注任务
        </v-btn>
        <h1>创建标注任务</h1>
        <p>设定基础信息并按需勾选或定制本次任务的标注题目，创建后自动固化题目快照</p>
      </div>
    </header>

    <v-form ref="form" v-model="valid" @submit.prevent="handleSubmit">
      <div class="create-grid">
        <!-- 左侧：任务基础参数 -->
        <v-card flat class="workspace-panel pa-6">
          <h2 class="workspace-section-title mb-4">1. 任务基础信息</h2>

          <v-text-field
            v-model="taskForm.name"
            label="任务名称 *"
            placeholder="例如：风景集美学多维评分 · 第一批"
            :rules="nameRules"
            required
            variant="outlined"
            density="comfortable"
            class="mb-3"
          />

          <v-textarea
            v-model="taskForm.description"
            label="任务描述 *"
            placeholder="简述本次任务的标注目标、口径或注意事项"
            :rules="descriptionRules"
            required
            variant="outlined"
            density="comfortable"
            rows="3"
            class="mb-3"
          />

          <v-select
            v-model="taskForm.dataset_id"
            :items="datasets"
            item-title="name"
            item-value="id"
            label="选择数据集 *"
            :rules="datasetRules"
            required
            variant="outlined"
            density="comfortable"
            class="mb-3"
            :loading="loadingDatasets"
          >
            <template #item="{ props, item }">
              <v-list-item v-bind="props" :subtitle="`${item.raw.image_count ?? 0} 张图 · ${item.raw.template_count ?? 0} 个默认模板`" />
            </template>
          </v-select>

          <div class="mb-4">
            <label class="field-lbl mb-2 d-block">样本形态 *</label>
            <v-btn-toggle v-model="taskForm.sample_type" mandatory density="comfortable" color="primary" variant="outlined">
              <v-btn value="IMAGE" prepend-icon="mdi-image-outline">单图标注（评分 / 分类 / 画框 / 坐标点）</v-btn>
              <v-btn value="PAIR" prepend-icon="mdi-compare-horizontal">成对对比（单/多维偏好 + 可选理由）</v-btn>
            </v-btn-toggle>
          </div>

          <div class="grid-2">
            <v-text-field
              v-model.number="taskForm.image_count"
              :label="taskForm.sample_type === 'PAIR' ? '图片对数量 *' : '标注图片数量 *'"
              :rules="imageCountRules"
              required
              variant="outlined"
              density="comfortable"
              type="number"
              min="1"
            />
            <v-text-field
              v-model.number="taskForm.annotator_count"
              label="每样本重叠人数（Overlap K） *"
              hint="每张图需要几位不同标注员打分，下一步可勾选更多标注员自动均分切包"
              persistent-hint
              :rules="annotatorCountRules"
              required
              variant="outlined"
              density="comfortable"
              type="number"
              min="1"
            />
          </div>
        </v-card>

        <!-- 右侧：本任务标注题目配置（两层模板机制核心！） -->
        <v-card flat class="workspace-panel pa-6">
          <div class="d-flex align-center justify-space-between flex-wrap ga-2 mb-3">
            <div>
              <h2 class="workspace-section-title">2. 本任务标注题目</h2>
              <p class="text-caption text-medium-emphasis mt-1">
                默认自动带出数据集模板，可自由勾选、排序或临时加题，不影响其他任务。
              </p>
            </div>
            <v-btn
              size="small"
              color="primary"
              variant="tonal"
              prepend-icon="mdi-plus"
              :disabled="!taskForm.dataset_id"
              @click="templateModalOpen = true"
            >
              添加新题
            </v-btn>
          </div>

          <v-alert v-if="!taskForm.dataset_id" type="info" variant="tonal" density="compact">
            请先在左侧选择一个数据集，系统会自动加载该数据集的默认标注模板。
          </v-alert>

          <v-progress-linear v-else-if="loadingTemplates" indeterminate color="primary" class="mb-3" />

          <template v-else>
            <div v-if="taskQuestions.length" class="question-picker-list">
              <div
                v-for="(q, idx) in taskQuestions"
                :key="q.key"
                class="q-picker-row"
                :class="{ 'q-picker-row--disabled': !q.selected }"
              >
                <v-checkbox v-model="q.selected" color="primary" density="compact" hide-details class="flex-grow-0" />
                <div class="min-w-0 flex-grow-1">
                  <div class="d-flex align-center flex-wrap ga-1 mb-1">
                    <v-chip size="x-small" :color="getTypeColor(q.annotation_type)" variant="tonal">
                      {{ getTypeShortLabel(q.annotation_type) }}
                    </v-chip>
                    <v-chip v-if="q.config?.required === false" size="x-small" color="secondary" variant="outlined">选填</v-chip>
                    <v-chip v-if="q.isCustom" size="x-small" color="warning" variant="tonal">
                      {{ q.save_to_dataset ? '新增并存库' : '仅本任务' }}
                    </v-chip>
                    <strong class="text-body-2">{{ q.question }}</strong>
                  </div>
                  <div class="text-caption text-medium-emphasis">{{ formatTemplateSummary(q) }}</div>
                </div>
                <div class="d-flex align-center ga-0">
                  <v-btn icon="mdi-arrow-up" size="x-small" variant="text" :disabled="idx === 0"
                    aria-label="上移" @click="moveQuestion(idx, -1)" />
                  <v-btn icon="mdi-arrow-down" size="x-small" variant="text" :disabled="idx === taskQuestions.length - 1"
                    aria-label="下移" @click="moveQuestion(idx, 1)" />
                  <v-btn v-if="q.isCustom" icon="mdi-close" size="x-small" variant="text" color="error"
                    aria-label="移除" @click="taskQuestions.splice(idx, 1)" />
                </div>
              </div>
            </div>

            <div v-else class="empty-q-box">
              <v-icon size="32" color="grey-lighten-1" class="mb-1">mdi-format-list-checks</v-icon>
              <p class="text-body-2 text-medium-emphasis mb-2">
                当前数据集暂无适用于「{{ taskForm.sample_type === 'PAIR' ? '成对对比' : '单图标注' }}」的模板
              </p>
              <v-btn size="small" color="primary" variant="tonal" prepend-icon="mdi-plus" @click="templateModalOpen = true">
                立即添加第一道题目
              </v-btn>
            </div>

            <v-alert v-if="templateValidationWarning" type="warning" variant="tonal" density="compact" class="mt-3">
              {{ templateValidationWarning }}
            </v-alert>
          </template>
        </v-card>
      </div>

      <!-- 底部提交栏 -->
      <div class="workspace-panel submit-bar mt-5">
        <span class="text-body-2 text-medium-emphasis">
          已选 <strong>{{ selectedQuestions.length }}</strong> 道标注题目
        </span>
        <div class="d-flex ga-3">
          <v-btn variant="outlined" @click="router.push({ name: 'taskManage' })">取消</v-btn>
          <v-btn
            color="primary"
            variant="flat"
            type="submit"
            rounded="lg"
            :loading="submitting"
            :disabled="!canSubmit"
          >
            创建任务
          </v-btn>
        </div>
      </div>
    </v-form>

    <!-- 添加自定义题目弹窗 -->
    <TemplateEditorModal
      v-model="templateModalOpen"
      :sample-type="taskForm.sample_type"
      show-save-to-dataset-option
      @save="addCustomQuestion"
    />

    <!-- 创建成功对话框 -->
    <v-dialog v-model="successDialog" max-width="480">
      <v-card rounded="lg">
        <v-card-title class="d-flex align-center ga-2 pa-4 border-b">
          <v-icon color="success">mdi-check-circle</v-icon>
          <span>任务创建成功</span>
        </v-card-title>
        <v-card-text class="pa-5">
          <p class="text-body-1 font-weight-medium">任务「{{ createdTaskName }}」已创建并固化了标注题目快照。</p>
          <p class="text-body-2 text-medium-emphasis mt-2">
            下一步请前往任务分配页，为该任务分配样本与标注员。
          </p>
        </v-card-text>
        <v-card-actions class="px-5 pb-4">
          <v-btn variant="text" @click="router.push({ name: 'taskManage' })">任务列表</v-btn>
          <v-btn variant="text" @click="createAnother">继续创建</v-btn>
          <v-spacer />
          <v-btn v-if="createdTaskId" color="primary" variant="flat"
            :to="{ name: 'taskAssignment', params: { id: createdTaskId } }">
            去分配样本与标注员
          </v-btn>
        </v-card-actions>
      </v-card>
    </v-dialog>
  </div>
</template>

<script setup>
import { computed, onMounted, ref, watch } from 'vue'
import { useRouter } from 'vue-router'
import axios from 'axios'
import TemplateEditorModal from '@/components/TemplateEditorModal.vue'
import { notify } from '@/utils/appFeedback'
import { formatTemplateSummary, getTypeColor, getTypeShortLabel, TEMPLATE_TYPE_MAP } from '@/utils/templateTypes'

const router = useRouter()
const form = ref(null)
const valid = ref(false)
const submitting = ref(false)
const loadingDatasets = ref(false)
const loadingTemplates = ref(false)
const datasets = ref([])
const datasetTemplates = ref([])
const taskQuestions = ref([])
const templateModalOpen = ref(false)
const successDialog = ref(false)
const createdTaskName = ref('')
const createdTaskId = ref(null)

let customSeq = 1

const taskForm = ref({
  name: '',
  description: '',
  dataset_id: null,
  sample_type: 'IMAGE',
  image_count: 10,
  annotator_count: 3,
})

const nameRules = [
  v => !!v || '任务名称不能为空',
  v => (v && v.length >= 2) || '任务名称至少 2 个字符',
  v => (v && v.length <= 100) || '任务名称不能超过 100 个字符',
]
const descriptionRules = [
  v => !!v || '任务描述不能为空',
  v => (v && v.length >= 2) || '任务描述至少 2 个字符',
  v => (v && v.length <= 500) || '任务描述不能超过 500 个字符',
]
const datasetRules = [v => !!v || '请选择数据集']
const imageCountRules = [
  v => !!v || '请输入样本数量',
  v => (v && v > 0 && v <= 10000) || '样本数量需在 1–10000 之间',
]
const annotatorCountRules = [
  v => !!v || '请输入标注人数',
  v => (v && v > 0 && v <= 100) || '标注人数需在 1–100 之间',
]

const selectedQuestions = computed(() => taskQuestions.value.filter(q => q.selected))

const templateValidationWarning = computed(() => {
  if (!taskForm.value.dataset_id) return ''
  if (!selectedQuestions.value.length) return '请至少勾选或添加一道标注题目。'
  if (taskForm.value.sample_type === 'PAIR' && !selectedQuestions.value.some(q => q.annotation_type === 'PREFERENCE')) {
    return '成对对比任务至少需要包含一道「成对偏好」题。'
  }
  return ''
})

const canSubmit = computed(() => Boolean(valid.value) && !templateValidationWarning.value && !submitting.value)

function isCompatible(kind, sampleType) {
  const meta = TEMPLATE_TYPE_MAP[kind]
  if (!meta) return false
  return sampleType === 'PAIR' ? meta.allowOnPair : meta.allowOnImage
}

function rebuildQuestionList() {
  const st = taskForm.value.sample_type
  const customKept = taskQuestions.value.filter(q => q.isCustom && isCompatible(q.annotation_type, st))
  const fromDataset = datasetTemplates.value
    .filter(t => isCompatible(t.annotation_type, st))
    .map(t => ({
      ...t,
      key: `tpl-${t.id}`,
      isCustom: false,
      selected: st === 'PAIR' ? t.annotation_type === 'PREFERENCE' : true,
    }))
  taskQuestions.value = [...fromDataset, ...customKept]
}

async function loadDatasets() {
  loadingDatasets.value = true
  try {
    const { data } = await axios.get('/api/image/image-dataset/')
    datasets.value = Array.isArray(data) ? data : (data.results || [])
  } catch {
    notify('加载数据集失败', 'error')
  } finally {
    loadingDatasets.value = false
  }
}

async function loadDatasetTemplates(datasetId) {
  if (!datasetId) {
    datasetTemplates.value = []
    taskQuestions.value = []
    return
  }
  loadingTemplates.value = true
  try {
    const { data } = await axios.get('/api/annotation/annotation-template/', { params: { dataset_id: datasetId } })
    datasetTemplates.value = Array.isArray(data) ? data : (data.results || [])
    rebuildQuestionList()
  } catch {
    notify('加载数据集默认模板失败', 'error')
  } finally {
    loadingTemplates.value = false
  }
}

watch(() => taskForm.value.dataset_id, loadDatasetTemplates)
watch(() => taskForm.value.sample_type, rebuildQuestionList)

function moveQuestion(idx, offset) {
  const target = idx + offset
  if (target < 0 || target >= taskQuestions.value.length) return
  const list = [...taskQuestions.value]
  ;[list[idx], list[target]] = [list[target], list[idx]]
  taskQuestions.value = list
}

function addCustomQuestion(payload) {
  taskQuestions.value.push({
    ...payload,
    key: `custom-${customSeq++}`,
    isCustom: true,
    selected: true,
  })
  templateModalOpen.value = false
}

async function handleSubmit() {
  if (!canSubmit.value) return
  submitting.value = true
  try {
    const existingIds = selectedQuestions.value.filter(q => !q.isCustom).map(q => q.id)
    const customList = selectedQuestions.value.filter(q => q.isCustom).map(q => ({
      annotation_type: q.annotation_type,
      question: q.question,
      options: q.options || [],
      config: q.config || {},
      save_to_dataset: Boolean(q.save_to_dataset),
    }))
    const payload = {
      ...taskForm.value,
      template_ids: existingIds,
      ...(customList.length ? { custom_templates: customList } : {}),
    }
    const { data } = await axios.post('/api/annotation/annotation-task/', payload)
    notify(`任务「${data.name}」已创建，正在进入分包与派发`, 'success')
    router.push({ name: 'taskWorkspace', params: { id: data.id }, query: { tab: 'dispatch' } })
  } catch (err) {
    const d = err.response?.data
    notify(d?.detail || (Array.isArray(d) ? d.join('，') : '创建任务失败，请重试'), 'error')
  } finally {
    submitting.value = false
  }
}

function createAnother() {
  successDialog.value = false
  taskForm.value.name = ''
  taskForm.value.description = ''
  createdTaskId.value = null
  createdTaskName.value = ''
}

onMounted(loadDatasets)
</script>

<style scoped>
.create-grid {
  display: grid;
  grid-template-columns: minmax(0, 1fr) minmax(0, 1fr);
  gap: var(--workspace-gap);
  align-items: start;
}

.field-lbl {
  font-size: 0.82rem;
  font-weight: 650;
  color: #334155;
}

.grid-2 {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 12px;
}

.question-picker-list {
  display: grid;
  gap: 10px;
}

.q-picker-row {
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 10px 12px;
  border-radius: 12px;
  background: #f8fafd;
  border: 1px solid var(--workspace-border);
  transition: opacity 0.15s ease, border-color 0.15s ease;
}

.q-picker-row--disabled {
  opacity: 0.55;
}

.empty-q-box {
  text-align: center;
  padding: 28px 16px;
  border-radius: 12px;
  background: #f8fafd;
  border: 1px dashed var(--workspace-border);
}

.submit-bar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  flex-wrap: wrap;
  gap: 12px;
  padding: 14px 20px;
}

@media (max-width: 960px) {
  .create-grid { grid-template-columns: 1fr; }
}
</style>
