<template>
  <div class="workspace-page">
    <header class="workspace-heading">
      <div>
        <v-btn :to="{ name: 'task' }" variant="text" prepend-icon="mdi-arrow-left" class="ml-n4 mb-2">我的任务</v-btn>
        <div class="d-flex flex-wrap align-center ga-2">
          <h1>{{ taskData?.task.name || '任务预览' }}</h1>
          <v-chip v-if="isReadonly" size="small" color="secondary" variant="tonal" prepend-icon="mdi-eye-outline">
            只读回看
          </v-chip>
        </div>
        <p v-if="taskData?.task.dataset_name" class="mt-2 text-body-2 text-medium-emphasis">{{ taskData.task.dataset_name }}</p>
      </div>
    </header>

    <v-skeleton-loader v-if="loading" type="card" />
    <v-alert v-else-if="loadError" type="error" variant="tonal">
      {{ loadError }} <v-btn variant="text" size="small" @click="load">重试</v-btn>
    </v-alert>
    <template v-else-if="taskData">
      <v-alert v-if="isReadonly" type="info" variant="tonal" density="compact" class="mb-4">
        该任务已结束（{{ getStatusShortText(taskData.user_task?.status || taskData.task.status) }}），当前为只读回看模式，点击任意样本可查看已提交的标注记录。
      </v-alert>
      <v-card flat class="workspace-panel progress-card mb-5">
        <div class="progress-summary">
          <p v-if="taskData.task.description" class="mb-3">{{ taskData.task.description }}</p>
          <div class="d-flex align-center justify-space-between ga-3 text-body-2 mb-2">
            <span>已保存 {{ completed }} / {{ total }} 个样本</span>
            <strong>{{ progress }}%</strong>
          </div>
          <v-progress-linear :model-value="progress" :color="completed === total && total > 0 ? 'success' : 'primary'" height="7" rounded />
        </div>
        <div class="preview-actions">
          <template v-if="isReadonly">
            <v-btn v-if="taskData.images.length" color="primary" variant="tonal" prepend-icon="mdi-eye-outline" :to="labelRoute(0)">
              查看标注记录
            </v-btn>
          </template>
          <template v-else>
            <v-btn v-if="nextUnfinished >= 0" color="primary" :to="labelRoute(nextUnfinished)">继续标注</v-btn>
            <v-btn color="primary" :variant="canSubmit ? 'flat' : 'outlined'"
              :disabled="!canSubmit" @click="confirming = true">提交任务</v-btn>
          </template>
        </div>
      </v-card>
      <div v-if="taskData.images.length" class="sample-grid">
        <v-card v-for="(image, index) in taskData.images" :key="image.id" flat
          :to="labelRoute(index)" class="workspace-panel sample-card"
          :aria-label="`${image.sides ? '图片对' : '图片'} ${index + 1}，${image.annotation?.completed ? '已保存' : '待标注'}`">
          <div class="sample-image">
            <PairImages v-if="image.sides" :sides="image.sides" height="calc(var(--thumbnail-height) - 24px)" />
            <v-img v-else :src="image.file_url" :alt="`图片 ${index + 1}`" height="var(--thumbnail-height)" eager>
              <template #placeholder>
                <div class="d-flex h-100 align-center justify-center">
                  <v-progress-circular indeterminate size="22" width="2" color="primary" />
                </div>
              </template>
              <template #error><div class="d-flex h-100 align-center justify-center">图片加载失败</div></template>
            </v-img>
          </div>
          <v-card-text class="sample-details">
            <div class="d-flex align-center justify-space-between ga-2">
              <strong>{{ image.sides ? '图片对' : '图片' }} {{ index + 1 }}</strong>
              <v-chip size="small" :color="image.annotation?.completed ? 'success' : 'default'" variant="tonal">
                {{ image.annotation?.completed ? '已保存' : (isReadonly ? '未标注' : '待标注') }}
              </v-chip>
            </div>
            <div v-if="!image.sides" class="d-flex flex-wrap ga-2 text-caption text-medium-emphasis mt-2">
              <span v-if="image.width && image.height">{{ image.width }} × {{ image.height }}</span>
              <span v-if="image.image_format">{{ image.image_format }}</span>
              <span v-if="image.size_bytes">{{ Math.round(image.size_bytes / 1024) }} KB</span>
              <span v-if="image.semantics">{{ image.semantics }}</span>
            </div>
          </v-card-text>
        </v-card>
      </div>
      <v-alert v-else type="info" variant="tonal">此任务暂无样本。</v-alert>
    </template>
    <ActionDialog v-model="confirming" title="提交标注任务？"
      :description="`已保存全部 ${total} 个样本。提交后答案会进入审核，无法在此任务中继续修改。`"
      confirm-label="确认提交" :busy="submitting" @confirm="submit">
      <v-alert v-if="submitError" type="error" variant="tonal" density="compact" class="mt-3">{{ submitError }}</v-alert>
    </ActionDialog>
  </div>
</template>

<script setup>
import { computed, onMounted, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import ActionDialog from '@/components/ActionDialog.vue'
import PairImages from '@/components/PairImages.vue'
import { useMemberStore } from '@/stores/member'
import { notify } from '@/utils/appFeedback'
import { getStatusShortText } from '@/utils/taskStatus'

const route = useRoute()
const router = useRouter()
const member = useMemberStore()
const assignmentId = route.params.userTaskId
const taskData = ref(null)
const loading = ref(true)
const loadError = ref('')
const submitError = ref('')
const confirming = ref(false)
const submitting = ref(false)
const isReadonly = computed(() => Boolean(taskData.value?.readonly) || taskData.value?.task.status !== 'ONGOING')
const completed = computed(() => taskData.value?.summary?.completed_images ?? 0)
const total = computed(() => taskData.value?.summary?.total_images ?? 0)
const progress = computed(() => total.value ? Math.floor(completed.value / total.value * 100) : 0)
const canSubmit = computed(() => !isReadonly.value && total.value > 0 && completed.value === total.value)
const nextUnfinished = computed(() => taskData.value?.images.findIndex(sample => !sample.annotation?.completed) ?? -1)

function labelRoute(index) {
  return { name: 'LabelImage', params: { userTaskId: assignmentId }, query: { imageIndex: index } }
}
function errorMessage(error, fallback) {
  const data = error?.response?.data
  return data?.detail || (Array.isArray(data) ? data.join('，') : fallback)
}
function load() {
  loading.value = true
  loadError.value = ''
  member.getCurrentUserTask(assignmentId, ({ data }) => {
    taskData.value = data
    loading.value = false
  }, error => {
    loadError.value = errorMessage(error, '无法加载任务，请稍后重试。')
    loading.value = false
  })
}
function submit() {
  if (!canSubmit.value || submitting.value) return
  submitting.value = true
  submitError.value = ''
  member.submitCurrentUserTask(assignmentId, () => {
    submitting.value = false
    confirming.value = false
    notify('任务已提交，可在历史任务中查看状态。')
    router.replace({ name: 'task' })
  }, error => {
    submitting.value = false
    submitError.value = errorMessage(error, '提交失败，请重试。')
  })
}
onMounted(load)
</script>

<style scoped>
.progress-card { display: flex; align-items: end; justify-content: space-between; flex-wrap: wrap; gap: 20px; padding: 18px; }
.progress-summary { flex: 1 1 250px; max-width: 700px; }
.preview-actions { display: flex; flex-wrap: wrap; gap: 8px; }
.sample-grid { --thumbnail-height: clamp(132px, 22vw, 180px); display: grid; grid-template-columns: repeat(auto-fill, minmax(min(100%, 235px), 1fr)); gap: var(--workspace-gap); }
.sample-card { overflow: hidden; transition: transform 0.2s ease, border-color 0.2s ease, box-shadow 0.2s ease; }
.sample-card:hover { transform: translateY(-2px); border-color: var(--workspace-border-strong); box-shadow: var(--workspace-shadow-hover) !important; }
.sample-image { display: grid; align-items: center; min-height: calc(var(--thumbnail-height) + 12px); background: #edf2f9; padding: 6px; overflow: hidden; }
.sample-details { padding: 12px 14px; }
</style>
