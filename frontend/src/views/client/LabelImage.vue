<template>
  <div class="workspace-page workbench" :class="{ 'pair-workbench': sample?.sides }">
    <header class="workspace-heading">
      <div>
        <v-btn variant="text" prepend-icon="mdi-arrow-left" class="ml-n4 mb-2" :to="previewRoute" :disabled="saving">
          返回任务预览
        </v-btn>
        <div class="d-flex flex-wrap align-center ga-2">
          <h1>{{ taskData?.task.name || '图片标注' }}</h1>
          <v-chip v-if="isReadonly" size="small" color="secondary" variant="tonal" prepend-icon="mdi-eye-outline">
            只读回看
          </v-chip>
        </div>
        <p v-if="taskData?.task.dataset_name" class="text-body-2 text-medium-emphasis mt-2">{{ taskData.task.dataset_name }}</p>
      </div>
      <div v-if="taskData?.images.length" class="workbench-progress">
        <span>已保存 {{ savedCount }} / {{ taskData.images.length }}</span>
        <v-progress-linear :model-value="savedCount / taskData.images.length * 100" color="primary" rounded height="6" />
      </div>
    </header>

    <v-skeleton-loader v-if="loadingTask" type="card" />
    <v-alert v-else-if="taskError" type="error" variant="tonal">
      {{ taskError }}
      <v-btn variant="text" size="small" @click="loadTask">重试</v-btn>
    </v-alert>
    <v-alert v-else-if="!sample" type="info" variant="tonal">此任务暂无可标注的样本。</v-alert>

    <template v-else>
      <v-alert v-if="isReadonly" type="info" variant="tonal" density="compact" class="mb-4">
        该任务已完成或不可修改，当前为只读回看模式。
      </v-alert>

      <!-- 样本快速跳转条 -->
      <nav v-if="taskData.images.length > 1" class="sample-strip workspace-panel mb-4" aria-label="样本快速切换">
        <span class="sample-strip-label">样本导航</span>
        <div class="sample-strip-items">
          <button
            v-for="(item, idx) in taskData.images"
            :key="item.id"
            type="button"
            class="sample-pill"
            :class="{
              'sample-pill--active': idx === imageIndex,
              'sample-pill--done': item.annotation?.completed,
            }"
            :disabled="saving"
            :aria-current="idx === imageIndex ? 'step' : undefined"
            :title="`第 ${idx + 1} 项${item.annotation?.completed ? '（已保存）' : '（未保存）'}`"
            @click="jumpToSample(idx)"
          >
            <span>{{ idx + 1 }}</span>
            <v-icon v-if="item.annotation?.completed" size="13">mdi-check</v-icon>
          </button>
        </div>
      </nav>

      <div class="workbench-grid">
        <v-card flat class="workspace-panel image-panel">
          <div class="panel-heading">
            <h2>{{ sample.sides ? '图片对' : '图片' }} {{ imageIndex + 1 }} / {{ taskData.images.length }}</h2>
            <div class="d-flex align-center ga-1">
              <template v-if="sample.sides">
                <v-btn size="small" variant="text" prepend-icon="mdi-swap-horizontal"
                  @click="swapSides = !swapSides">交换左右</v-btn>
                <v-btn size="small" variant="text" prepend-icon="mdi-magnify-plus-outline"
                  @click="zoom = true">放大对比</v-btn>
              </template>
              <template v-else>
                <v-chip v-if="activeTool && !isReadonly" size="x-small" color="primary" variant="tonal" closable
                  @click:close="activeTool = null">
                  {{ activeTool.type === 'BBOX' ? '拖拽画框中' : '点击标点中' }}{{ activeTool.label ? ` · ${activeTool.label}` : '' }}
                </v-chip>
                <v-btn size="small" variant="text" prepend-icon="mdi-magnify-plus-outline"
                  @click="zoom = true">放大查看</v-btn>
              </template>
            </div>
          </div>

          <div v-if="sample.sides" class="image-stage pair-stage">
            <PairImages :sides="displayedSides" height="var(--pair-height)" clickable @select="zoom = true" />
          </div>
          <div
            v-else
            class="image-stage"
            :class="{ 'draw-mode': Boolean(activeTool && !isReadonly) }"
            @pointerdown="onStagePointerDown"
            @pointermove="onStagePointerMove"
            @pointerup="onStagePointerUp"
            @pointercancel="draftBox = null"
          >
            <v-img ref="imageRef" :src="sample.file_url" :alt="`图片 ${imageIndex + 1}`"
              height="100%" @click="onStageClick" @load="observeGeometry" eager>
              <template #placeholder>
                <div class="image-placeholder">
                  <v-progress-circular indeterminate size="28" width="2" color="primary" />
                </div>
              </template>
              <!-- 已绘制的矩形框 -->
              <div
                v-for="box in mainBoxes"
                :key="box.key"
                class="bbox-overlay"
                :style="{
                  left: box.left + 'px',
                  top: box.top + 'px',
                  width: box.width + 'px',
                  height: box.height + 'px',
                  '--box-color': box.color,
                }"
              >
                <span class="bbox-tag">
                  {{ box.label || `框 ${box.index + 1}` }}
                </span>
              </div>
              <!-- 正在拖拽的草稿框 -->
              <div
                v-if="draftBoxStyle"
                class="bbox-overlay bbox-overlay--draft"
                :style="draftBoxStyle"
              />
              <!-- 坐标点标记（兼容旧单点与新多点） -->
              <span
                v-for="point in mainPoints"
                :key="point.key"
                class="point-marker"
                :style="{ left: point.x + 'px', top: point.y + 'px', color: point.color || '#ffffff' }"
              >
                <v-icon size="22">mdi-crosshairs-gps</v-icon>
                <span v-if="point.label" class="point-tag">{{ point.label }}</span>
              </span>
              <template #error><div class="image-error">图片加载失败</div></template>
            </v-img>
          </div>

          <div v-if="!sample.sides" class="image-meta text-caption">
            <span v-if="sample.width && sample.height">{{ sample.width }} × {{ sample.height }}</span>
            <span v-if="sample.image_format">{{ sample.image_format }}</span>
            <span v-if="sample.size_bytes">{{ formatBytes(sample.size_bytes) }}</span>
            <span v-if="sample.semantics">{{ sample.semantics }}</span>
            <span v-for="[k, v] in sampleMetadataEntries" :key="k" class="meta-inline-pill">
              {{ k }}: {{ v }}
            </span>
            <span v-if="activeTool && !isReadonly" class="text-primary font-weight-medium">
              {{ activeTool.type === 'BBOX' ? '在图片上按住鼠标左键拖拽画框' : '点击图片位置放置坐标点' }}
            </span>
          </div>
        </v-card>

        <v-card flat class="workspace-panel answers-panel">
          <div class="panel-heading answer-heading">
            <h2>标注记录</h2>
            <v-chip v-if="isReadonly" size="small" color="secondary" variant="tonal">只读</v-chip>
            <v-chip v-else-if="dirty" size="small" color="warning" variant="tonal">未保存</v-chip>
            <v-chip v-else-if="sample.annotation?.completed" size="small" color="success" variant="tonal"
              prepend-icon="mdi-check">已保存</v-chip>
          </div>
          <div class="answers-body">
            <v-progress-linear v-if="loadingAnswers" indeterminate color="primary" />
            <v-alert v-if="error" type="error" density="compact" variant="tonal" class="mb-3">
              {{ error }}
              <v-btn v-if="!answersReady" size="small" variant="text" @click="loadAnswers">重试</v-btn>
            </v-alert>
            <p v-if="!templates.length" class="text-medium-emphasis">该任务暂无标注模板。</p>
            <fieldset v-else :disabled="isReadonly || saving || !answersReady" class="question-list">
              <section v-for="template in templates" :key="template.id" class="question">
                <div class="question-heading">
                  <h3 :id="`question-${template.id}`">{{ template.question }}</h3>
                  <div class="d-flex align-center ga-1 flex-shrink-0">
                    <span v-if="template.config?.required === false" class="opt-badge">选填</span>
                    <span class="type-badge">{{ typeNames[template.annotation_type] || template.annotation_type }}</span>
                  </div>
                </div>
                <p v-if="template.config?.instructions" class="text-body-2 text-medium-emphasis mb-2">
                  {{ template.config.instructions }}
                </p>

                <!-- 1. 单选分类 -->
                <v-radio-group v-if="template.annotation_type === 'SINGLE'" v-model="answers[template.id]"
                  :aria-labelledby="`question-${template.id}`" hide-details density="compact" color="primary">
                  <v-radio v-for="option in template.options" :key="option" :label="option" :value="option" />
                </v-radio-group>

                <!-- 2. 多选标签 -->
                <div v-else-if="template.annotation_type === 'MULTI'" class="multi-options">
                  <v-checkbox v-for="option in template.options" :key="option" v-model="answers[template.id]"
                    :label="option" :value="option" hide-details density="compact" color="primary" />
                </div>

                <!-- 3. 文本输入（支持单行/多行 + 字数限制 + 提示语） -->
                <template v-else-if="template.annotation_type === 'QA'">
                  <v-text-field
                    v-if="template.config?.multiline === false"
                    v-model="answers[template.id]"
                    :aria-labelledby="`question-${template.id}`"
                    :placeholder="template.config?.placeholder || '请输入内容'"
                    :maxlength="template.config?.max_length || undefined"
                    :counter="template.config?.max_length || undefined"
                    variant="outlined"
                    density="compact"
                    hide-details="auto"
                  />
                  <v-textarea
                    v-else
                    v-model="answers[template.id]"
                    :aria-labelledby="`question-${template.id}`"
                    :placeholder="template.config?.placeholder || '请输入内容'"
                    :maxlength="template.config?.max_length || undefined"
                    :counter="template.config?.max_length || undefined"
                    variant="outlined"
                    rows="3"
                    hide-details="auto"
                  />
                </template>

                <!-- 4. 数值评分（双模式：整数档位 vs 自定义连续分数） -->
                <div v-else-if="template.annotation_type === 'RATING'" class="rating-control">
                  <template v-if="isCustomRating(template)">
                    <div class="rating-slider-row">
                      <v-slider
                        :model-value="numericRating(template)"
                        :min="Number(template.config.min)"
                        :max="Number(template.config.max)"
                        :step="customSliderStep(template)"
                        :disabled="isReadonly || saving || !answersReady"
                        color="primary"
                        density="compact"
                        hide-details
                        @update:model-value="val => setRatingValue(template, val)"
                      />
                      <v-text-field
                        v-model="answers[template.id]"
                        :aria-labelledby="`question-${template.id}`"
                        type="number"
                        variant="outlined"
                        density="compact"
                        class="rating-number-input"
                        :min="template.config.min"
                        :max="template.config.max"
                        :step="customSliderStep(template)"
                        hide-details
                      />
                    </div>
                    <div class="text-caption text-medium-emphasis">
                      自定义分数 {{ template.config.min }}–{{ template.config.max }} · 最多 {{ template.config.precision ?? 2 }} 位小数
                      <span v-if="template.config.step"> · 步长 {{ template.config.step }}</span>
                    </div>
                  </template>
                  <template v-else>
                    <div v-if="ratingSteps(template).length" class="rating-pills" role="group"
                      :aria-labelledby="`question-${template.id}`">
                      <button
                        v-for="stepVal in ratingSteps(template)"
                        :key="stepVal"
                        type="button"
                        class="rating-pill"
                        :class="{ 'rating-pill--selected': isRatingSelected(template.id, stepVal) }"
                        :disabled="isReadonly || saving || !answersReady"
                        :aria-pressed="isRatingSelected(template.id, stepVal)"
                        @click="answers[template.id] = stepVal"
                      >
                        <span class="rating-pill-val">{{ stepVal }}</span>
                        <span v-if="template.config?.scale_labels?.[stepVal]" class="rating-pill-txt">
                          {{ template.config.scale_labels[stepVal] }}
                        </span>
                      </button>
                    </div>
                    <div class="rating-slider-row">
                      <v-slider
                        :model-value="numericRating(template)"
                        :min="Number(template.config.min)"
                        :max="Number(template.config.max)"
                        :step="Number(template.config.step ?? 1)"
                        :disabled="isReadonly || saving || !answersReady"
                        color="primary"
                        density="compact"
                        hide-details
                        show-ticks="always"
                        @update:model-value="val => setRatingValue(template, val)"
                      />
                      <v-text-field
                        v-model="answers[template.id]"
                        :aria-labelledby="`question-${template.id}`"
                        type="number"
                        variant="outlined"
                        density="compact"
                        class="rating-number-input"
                        :min="template.config.min"
                        :max="template.config.max"
                        :step="template.config.step ?? 1"
                        hide-details
                      />
                    </div>
                    <div class="text-caption text-medium-emphasis">
                      {{ template.config?.mode === 'integer' ? '整数档位' : '范围' }} {{ template.config.min }}–{{ template.config.max }} · 步长 {{ template.config.step ?? 1 }}
                    </div>
                  </template>
                </div>

                <!-- 5. 矩形画框（BBOX） -->
                <div v-else-if="template.annotation_type === 'BBOX'" class="spatial-control">
                  <div v-if="!isReadonly" class="d-flex flex-wrap align-center ga-2 mb-2">
                    <template v-if="template.config?.labels?.length">
                      <v-btn
                        v-for="(lbl, lIdx) in template.config.labels"
                        :key="lbl"
                        size="small"
                        :variant="isToolActive('BBOX', template.id, lbl) ? 'flat' : 'outlined'"
                        :color="isToolActive('BBOX', template.id, lbl) ? 'primary' : undefined"
                        prepend-icon="mdi-vector-rectangle"
                        @click="toggleTool('BBOX', template.id, lbl)"
                      >
                        画框：{{ lbl }}
                      </v-btn>
                    </template>
                    <v-btn
                      v-else
                      size="small"
                      :variant="isToolActive('BBOX', template.id, '') ? 'flat' : 'outlined'"
                      :color="isToolActive('BBOX', template.id, '') ? 'primary' : undefined"
                      prepend-icon="mdi-vector-rectangle"
                      @click="toggleTool('BBOX', template.id, '')"
                    >
                      {{ isToolActive('BBOX', template.id, '') ? '退出画框模式' : '开始拖拽画框' }}
                    </v-btn>
                    <v-btn v-if="answers[template.id]?.length" size="x-small" variant="text" color="error"
                      @click="answers[template.id] = []">清空</v-btn>
                  </div>
                  <div v-if="answers[template.id]?.length" class="spatial-list">
                    <div v-for="(box, bIdx) in answers[template.id]" :key="bIdx" class="spatial-item">
                      <span class="spatial-dot" :style="{ background: labelColor(box.label || String(bIdx)) }" />
                      <span class="text-caption">
                        <strong>{{ box.label || `框 ${bIdx + 1}` }}</strong>
                        ({{ Math.round(box.x * 100) }}%, {{ Math.round(box.y * 100) }}%, {{ Math.round(box.w * 100) }}%×{{ Math.round(box.h * 100) }}%)
                      </span>
                      <v-btn v-if="!isReadonly" icon="mdi-close" size="x-small" variant="text"
                        aria-label="删除该框" @click="removeSpatialItem(template.id, bIdx)" />
                    </div>
                  </div>
                  <p v-else class="text-caption text-medium-emphasis">
                    尚未画框（最多 {{ template.config?.max_boxes ?? 10 }} 个）
                  </p>
                </div>

                <!-- 6. 坐标点标记（兼容旧单点与新多点/带标签） -->
                <div v-else-if="template.annotation_type === 'POINT'" class="spatial-control">
                  <div v-if="!isReadonly" class="d-flex flex-wrap align-center ga-2 mb-2">
                    <template v-if="template.config?.labels?.length">
                      <v-btn
                        v-for="lbl in template.config.labels"
                        :key="lbl"
                        size="small"
                        :variant="isToolActive('POINT', template.id, lbl) ? 'flat' : 'outlined'"
                        :color="isToolActive('POINT', template.id, lbl) ? 'primary' : undefined"
                        prepend-icon="mdi-crosshairs-gps"
                        @click="toggleTool('POINT', template.id, lbl)"
                      >
                        标点：{{ lbl }}
                      </v-btn>
                    </template>
                    <v-btn
                      v-else
                      size="small"
                      :variant="isToolActive('POINT', template.id, '') ? 'flat' : 'outlined'"
                      :color="isToolActive('POINT', template.id, '') ? 'primary' : undefined"
                      prepend-icon="mdi-crosshairs-gps"
                      @click="toggleTool('POINT', template.id, '')"
                    >
                      {{ isToolActive('POINT', template.id, '') ? '取消标点模式' : '点击标记位置' }}
                    </v-btn>
                    <v-btn v-if="answers[template.id]?.length" size="x-small" variant="text" color="error"
                      @click="answers[template.id] = []">清空</v-btn>
                  </div>
                  <div v-if="isMultiPointTemplate(template) && answers[template.id]?.length" class="spatial-list">
                    <div v-for="(pt, pIdx) in answers[template.id]" :key="pIdx" class="spatial-item">
                      <span class="spatial-dot" :style="{ background: labelColor(pt.label || String(pIdx)) }" />
                      <span class="text-caption">
                        <strong>{{ pt.label || `点 ${pIdx + 1}` }}</strong>
                        ({{ Math.round(pt.x * 100) }}%, {{ Math.round(pt.y * 100) }}%)
                      </span>
                      <v-btn v-if="!isReadonly" icon="mdi-close" size="x-small" variant="text"
                        aria-label="删除该点" @click="removeSpatialItem(template.id, pIdx)" />
                    </div>
                  </div>
                  <div v-else-if="!isMultiPointTemplate(template) && answers[template.id]?.length" class="text-body-2">
                    坐标：({{ answers[template.id].join('，') }})
                  </div>
                  <p v-else class="text-caption text-medium-emphasis">尚未标记位置</p>
                </div>

                <!-- 7. 成对偏好（支持多维度 + allow_tie / allow_skip） -->
                <v-radio-group v-else-if="template.annotation_type === 'PREFERENCE'" v-model="answers[template.id]"
                  class="preference-options" color="primary"
                  :aria-labelledby="`question-${template.id}`" hide-details density="compact">
                  <v-radio v-for="(side, index) in displayedSides" :key="side.side" :value="side.side"
                    :label="index === 0 ? '偏好左图' : '偏好右图'" />
                  <v-radio v-if="template.config?.allow_tie !== false" label="平局" value="TIE" />
                  <v-radio v-if="template.config?.allow_skip !== false" label="跳过" value="SKIP" />
                </v-radio-group>
              </section>
            </fieldset>
          </div>
        </v-card>
      </div>

      <footer class="workspace-panel workbench-actions">
        <div class="d-flex align-center flex-wrap ga-2">
          <v-btn variant="outlined" size="small" prepend-icon="mdi-chevron-left"
            :disabled="saving || imageIndex === 0" @click="changeSample(-1)">上一个</v-btn>
          <v-btn variant="outlined" size="small" append-icon="mdi-chevron-right"
            :disabled="saving || isLast" @click="changeSample(1)">下一个</v-btn>
          <span v-if="!isReadonly" class="shortcut-hints">
            <template v-if="sample.sides">快捷键：<kbd>1</kbd>左 <kbd>2</kbd>右 <kbd>3</kbd>平局 <kbd>4</kbd>跳过 <kbd>X</kbd>交换</template>
            <template v-else>快捷键：<kbd>←</kbd><kbd>→</kbd> 切图</template>
            · <kbd>Ctrl+S</kbd> 保存 · <kbd>Ctrl+Enter</kbd> 保存并下一项
          </span>
        </div>
        <div v-if="!isReadonly" class="save-actions">
          <div v-if="savedFeedback" class="save-feedback" role="status">
            <v-icon size="17">mdi-check-circle-outline</v-icon>
            已保存
            <v-btn icon="mdi-close" variant="text" size="x-small" aria-label="关闭保存提示" @click="dismissFeedback" />
          </div>
          <v-btn v-if="allSaved && !dirty" variant="outlined" color="primary" :to="previewRoute"
            :disabled="saving">去预览提交</v-btn>
          <v-btn v-else-if="!isLast" variant="text" color="primary" :disabled="!canSave"
            @click="saveAndContinue">保存并下一项</v-btn>
          <v-btn color="primary" :disabled="!canSave" :loading="saving" @click="save">保存标注</v-btn>
        </div>
        <div v-else class="save-actions">
          <v-btn variant="outlined" color="primary" :to="previewRoute">返回任务预览</v-btn>
        </div>
      </footer>
    </template>

    <v-dialog v-model="zoom" :max-width="sample?.sides ? 1280 : 1040">
      <v-card v-if="sample" rounded="lg">
        <div class="panel-heading">
          <h2>{{ sample.sides ? '成对图片放大对比' : '图片预览' }}</h2>
          <div class="d-flex align-center ga-1">
            <v-btn v-if="sample.sides" size="small" variant="text" prepend-icon="mdi-swap-horizontal"
              @click="swapSides = !swapSides">交换左右</v-btn>
            <v-btn icon="mdi-close" variant="text" size="small" aria-label="关闭预览" @click="zoom = false" />
          </div>
        </div>
        <div v-if="sample.sides" class="zoom-stage zoom-pair-stage">
          <PairImages :sides="displayedSides" height="min(68vh, 720px)" />
        </div>
        <div v-else class="zoom-stage">
          <v-img ref="zoomRef" :src="sample.file_url" alt="放大的标注图片" height="100%" @load="observeGeometry" eager>
            <div
              v-for="box in zoomBoxes"
              :key="box.key"
              class="bbox-overlay"
              :style="{
                left: box.left + 'px',
                top: box.top + 'px',
                width: box.width + 'px',
                height: box.height + 'px',
                '--box-color': box.color,
              }"
            >
              <span class="bbox-tag">{{ box.label || `框 ${box.index + 1}` }}</span>
            </div>
            <span v-for="point in zoomPoints" :key="point.key" class="point-marker"
              :style="{ left: point.x + 'px', top: point.y + 'px', color: point.color || '#ffffff' }">
              <v-icon size="22">mdi-crosshairs-gps</v-icon>
              <span v-if="point.label" class="point-tag">{{ point.label }}</span>
            </span>
          </v-img>
        </div>
      </v-card>
    </v-dialog>
  </div>
</template>

<script setup>
import { computed, nextTick, onMounted, onUnmounted, ref, watch } from 'vue'
import { onBeforeRouteLeave, onBeforeRouteUpdate, useRoute, useRouter } from 'vue-router'
import PairImages from '@/components/PairImages.vue'
import { useMemberStore } from '@/stores/member'
import { confirmAction } from '@/utils/appFeedback'
import { containedImageBox, displayedPoint } from '@/utils/imageCoordinates'

const route = useRoute()
const router = useRouter()
const member = useMemberStore()
const assignmentId = route.params.userTaskId
const previewRoute = { name: 'TaskPreview', params: { userTaskId: assignmentId } }
const taskData = ref(null)
const loadingTask = ref(true)
const loadingAnswers = ref(false)
const taskError = ref('')
const error = ref('')
const answersReady = ref(false)
const answers = ref({})
const spaces = ref({})
const baseline = ref('')
const saving = ref(false)
const swapSides = ref(false)
const savedFeedback = ref(false)
const activeTool = ref(null) // { type: 'BBOX'|'POINT', templateId, label }
const draftBox = ref(null) // { left, top, width, height, x0, y0, x1, y1 }
const zoom = ref(false)
const imageRef = ref(null)
const zoomRef = ref(null)
const layoutVersion = ref(0)
let sampleRequest = 0
let feedbackTimer
let geometryObserver

const palette = ['#2563eb', '#e11d48', '#16a34a', '#d97706', '#7c3aed', '#0891b2']
const typeNames = { SINGLE: '单选', MULTI: '多选', QA: '文本', RATING: '评分', POINT: '坐标点', BBOX: '画框', PREFERENCE: '偏好' }
const scalarTypes = ['SINGLE', 'QA', 'RATING', 'PREFERENCE']

const templates = computed(() => taskData.value?.templates ?? [])
const isReadonly = computed(() => Boolean(taskData.value?.readonly) || taskData.value?.task.status !== 'ONGOING')
const imageIndex = computed(() => {
  const index = Number(route.query.imageIndex)
  const last = Math.max(0, (taskData.value?.images.length ?? 0) - 1)
  return Number.isInteger(index) ? Math.min(last, Math.max(0, index)) : 0
})
const sample = computed(() => taskData.value?.images[imageIndex.value])
const sampleMetadataEntries = computed(() => {
  const meta = sample.value?.metadata
  if (!meta || typeof meta !== 'object') return []
  return Object.entries(meta).filter(([, v]) => v !== null && v !== undefined && String(v).trim() !== '')
})
const isLast = computed(() => imageIndex.value + 1 >= (taskData.value?.images.length ?? 0))
const savedCount = computed(() => taskData.value?.images.filter(image => image.annotation?.completed).length ?? 0)
const allSaved = computed(() => savedCount.value > 0 && savedCount.value === taskData.value?.images.length)
const displayedSides = computed(() => {
  const sides = sample.value?.sides ?? []
  return swapSides.value ? [...sides].reverse() : sides
})
const sampleParams = computed(() => sample.value?.sides ? { pair_id: sample.value.id } : { image_id: sample.value?.id })
const signature = () => JSON.stringify([answers.value, spaces.value])
const dirty = computed(() => !isReadonly.value && answersReady.value && signature() !== baseline.value)

function isMultiPointTemplate(tpl) {
  return Number(tpl.config?.max_points || 1) > 1 || Boolean(tpl.config?.labels?.length)
}

function isCustomRating(tpl) {
  return tpl.config?.mode === 'custom'
}

function customSliderStep(tpl) {
  if (tpl.config?.step && Number(tpl.config.step) > 0) return Number(tpl.config.step)
  const prec = Number(tpl.config?.precision ?? 2)
  return Math.pow(10, -Math.min(2, Math.max(0, prec)))
}

function labelColor(key) {
  let hash = 0
  const text = String(key || '0')
  for (let i = 0; i < text.length; i++) hash = (hash * 31 + text.charCodeAt(i)) >>> 0
  return palette[hash % palette.length]
}

function isTemplateAnswered(template) {
  const value = answers.value[template.id]
  if (template.annotation_type === 'BBOX') return Array.isArray(value) && value.length > 0
  if (template.annotation_type === 'POINT') {
    if (isMultiPointTemplate(template)) return Array.isArray(value) && value.length > 0
    return Array.isArray(value) && value.length === 2
  }
  if (template.annotation_type === 'MULTI') return Array.isArray(value) && value.length > 0
  return value != null && String(value).trim().length > 0
}

const complete = computed(() => {
  if (!templates.value.length) return false
  const requiredList = templates.value.filter(t => t.config?.required !== false)
  const list = requiredList.length ? requiredList : templates.value
  return list.every(isTemplateAnswered)
})
const canSave = computed(() => !isReadonly.value && dirty.value && complete.value && !saving.value)

function decimalPlaces(value) {
  const text = String(value ?? '')
  const dot = text.indexOf('.')
  return dot === -1 ? 0 : text.length - dot - 1
}

function formatStepValue(num, precision) {
  const fixed = precision > 0 ? num.toFixed(precision) : String(Math.round(num))
  return fixed.includes('.') ? fixed.replace(/\.?0+$/, '') : fixed
}

function ratingSteps(template) {
  const min = Number(template.config?.min)
  const max = Number(template.config?.max)
  const step = Number(template.config?.step ?? 1)
  if (!Number.isFinite(min) || !Number.isFinite(max) || !Number.isFinite(step) || step <= 0 || max <= min) return []
  const count = Math.round((max - min) / step) + 1
  if (count < 2 || count > 15) return []
  const precision = Math.max(decimalPlaces(template.config.min), decimalPlaces(template.config.step ?? 1))
  return Array.from({ length: count }, (_, i) => formatStepValue(min + i * step, precision))
}

function isRatingSelected(templateId, stepVal) {
  const current = answers.value[templateId]
  if (current === '' || current === null || current === undefined) return false
  return Number(current) === Number(stepVal)
}

function numericRating(template) {
  const current = answers.value[template.id]
  const parsed = Number(current)
  return current !== '' && current !== null && current !== undefined && Number.isFinite(parsed)
    ? parsed
    : Number(template.config?.min ?? 0)
}

function setRatingValue(template, val) {
  const precision = isCustomRating(template)
    ? Number(template.config?.precision ?? 2)
    : Math.max(decimalPlaces(template.config?.min), decimalPlaces(template.config?.step ?? 1))
  answers.value[template.id] = formatStepValue(Number(val), precision)
}

function isToolActive(type, templateId, label) {
  return activeTool.value?.type === type && activeTool.value?.templateId === templateId && activeTool.value?.label === label
}

function toggleTool(type, templateId, label) {
  if (isToolActive(type, templateId, label)) {
    activeTool.value = null
  } else {
    activeTool.value = { type, templateId, label }
  }
}

function removeSpatialItem(templateId, idx) {
  const list = [...(answers.value[templateId] || [])]
  list.splice(idx, 1)
  answers.value[templateId] = list
}

function formatBytes(bytes) {
  return bytes < 1024 * 1024 ? `${Math.round(bytes / 1024)} KB` : `${(bytes / (1024 * 1024)).toFixed(1)} MB`
}

function formatError(response, fallback) {
  const detail = response?.response?.data
  return detail?.detail || (Array.isArray(detail) ? detail.join('，') : fallback)
}

function loadTask() {
  loadingTask.value = true
  taskError.value = ''
  member.getCurrentUserTask(assignmentId, ({ data }) => {
    taskData.value = data
    loadingTask.value = false
  }, requestError => {
    loadingTask.value = false
    taskError.value = formatError(requestError, '无法加载标注任务，请稍后重试。')
  })
}

function applyAnswers(records, coordinateSpaces) {
  answers.value = Object.fromEntries(templates.value.map(template => {
    const record = records[template.id] ?? []
    return [template.id, scalarTypes.includes(template.annotation_type) ? (record[0] ?? '') : record]
  }))
  spaces.value = { ...coordinateSpaces }
  baseline.value = signature()
}

function loadAnswers() {
  if (!sample.value) return
  const request = ++sampleRequest
  answersReady.value = false
  loadingAnswers.value = true
  activeTool.value = null
  draftBox.value = null
  swapSides.value = false
  answers.value = {}
  spaces.value = {}
  error.value = ''
  dismissFeedback()
  member.getAnnotationRecord(assignmentId, sampleParams.value, ({ data }) => {
    if (request !== sampleRequest) return
    applyAnswers(data.records, data.point_spaces)
    answersReady.value = true
    loadingAnswers.value = false
  }, requestError => {
    if (request !== sampleRequest) return
    loadingAnswers.value = false
    error.value = formatError(requestError, '无法读取已有标注。')
  })
}

async function save() {
  if (!canSave.value) return false
  saving.value = true
  error.value = ''
  dismissFeedback()
  const current = sample.value
  const records = Object.fromEntries(templates.value.map(template => {
    const value = answers.value[template.id]
    if (scalarTypes.includes(template.annotation_type)) {
      const cleaned = value != null && String(value).trim() !== '' ? [value] : []
      return [template.id, cleaned]
    }
    return [template.id, Array.isArray(value) ? value : []]
  }))
  const coordinateSpaces = { ...spaces.value }
  return new Promise(resolve => {
    member.saveAnnotationRecord(assignmentId, sampleParams.value, records, result => {
      applyAnswers(result, coordinateSpaces)
      if (current.annotation) current.annotation.completed = true
      savedFeedback.value = true
      feedbackTimer = window.setTimeout(dismissFeedback, 1800)
      saving.value = false
      resolve(true)
    }, requestError => {
      error.value = formatError(requestError, '保存失败，请重试。')
      saving.value = false
      resolve(false)
    }, coordinateSpaces)
  })
}

function dismissFeedback() {
  window.clearTimeout(feedbackTimer)
  savedFeedback.value = false
}

async function saveAndContinue() {
  if (await save()) changeSample(1)
}

function jumpToSample(index) {
  if (saving.value || index === imageIndex.value || index < 0 || index >= (taskData.value?.images.length ?? 0)) return
  router.replace({ query: { ...route.query, imageIndex: index } })
}

function changeSample(offset) {
  jumpToSample(imageIndex.value + offset)
}

function handleKeydown(event) {
  if (!sample.value || zoom.value) return
  const tag = event.target?.tagName
  const isTyping = tag === 'INPUT' || tag === 'TEXTAREA' || tag === 'SELECT' || event.target?.isContentEditable

  if ((event.ctrlKey || event.metaKey) && event.key.toLowerCase() === 's') {
    event.preventDefault()
    if (canSave.value) void save()
    return
  }
  if ((event.ctrlKey || event.metaKey) && event.key === 'Enter') {
    event.preventDefault()
    if (!canSave.value) return
    if (isLast.value) void save()
    else void saveAndContinue()
    return
  }
  if (isTyping || event.ctrlKey || event.metaKey || event.altKey) return

  if (event.key === 'ArrowLeft' || event.key === '[') {
    event.preventDefault()
    changeSample(-1)
    return
  }
  if (event.key === 'ArrowRight' || event.key === ']') {
    event.preventDefault()
    changeSample(1)
    return
  }
  if (isReadonly.value || !answersReady.value || saving.value) return

  if (sample.value.sides) {
    if (event.key.toLowerCase() === 'x') {
      swapSides.value = !swapSides.value
      return
    }
    const prefTemplates = templates.value.filter(t => t.annotation_type === 'PREFERENCE')
    if (prefTemplates.length === 1) {
      const prefTemplate = prefTemplates[0]
      if (event.key === '1' && displayedSides.value[0]) answers.value[prefTemplate.id] = displayedSides.value[0].side
      else if (event.key === '2' && displayedSides.value[1]) answers.value[prefTemplate.id] = displayedSides.value[1].side
      else if (event.key === '3' && prefTemplate.config?.allow_tie !== false) answers.value[prefTemplate.id] = 'TIE'
      else if (event.key === '4' && prefTemplate.config?.allow_skip !== false) answers.value[prefTemplate.id] = 'SKIP'
    }
    return
  }

  if (templates.value.length === 1 && templates.value[0].annotation_type === 'SINGLE') {
    const idx = Number(event.key) - 1
    const opts = templates.value[0].options ?? []
    if (Number.isInteger(idx) && idx >= 0 && idx < opts.length) {
      answers.value[templates.value[0].id] = opts[idx]
    }
  }
}

async function allowNavigation() {
  if (!member.is_auth || isReadonly.value) return true
  if (saving.value) return false
  if (!dirty.value) return true
  return confirmAction({
    title: '有未保存的标注',
    description: '离开当前样本会丢弃这次修改，之前保存的答案仍会保留。',
    cancelLabel: '继续编辑',
    confirmLabel: '放弃修改',
    tone: 'error',
  })
}

function preventReload(event) {
  if (!dirty.value && !saving.value) return
  event.preventDefault()
  event.returnValue = ''
}

function updateGeometry() { layoutVersion.value++ }

function observeGeometry() {
  nextTick(() => {
    if (!geometryObserver) return
    geometryObserver.disconnect()
    for (const component of [imageRef.value, zoomRef.value]) {
      const element = component?.$el
      if (!element) continue
      geometryObserver.observe(element)
      const image = element.querySelector('img')
      if (image) geometryObserver.observe(image)
    }
    updateGeometry()
  })
}

function renderBoxes(component) {
  void layoutVersion.value
  if (!sample.value || sample.value.sides) return []
  const box = containedImageBox(component)
  if (!box) return []
  const offsetLeft = box.left - box.frame.left
  const offsetTop = box.top - box.frame.top
  const result = []
  for (const template of templates.value) {
    if (template.annotation_type !== 'BBOX') continue
    const list = answers.value[template.id]
    if (!Array.isArray(list)) continue
    list.forEach((b, idx) => {
      result.push({
        key: `${template.id}-${idx}`,
        index: idx,
        label: b.label || '',
        color: labelColor(b.label || String(idx)),
        left: offsetLeft + Number(b.x) * box.width,
        top: offsetTop + Number(b.y) * box.height,
        width: Number(b.w) * box.width,
        height: Number(b.h) * box.height,
      })
    })
  }
  return result
}

function renderPoints(component) {
  void layoutVersion.value
  if (!sample.value || sample.value.sides) return []
  const box = containedImageBox(component)
  const out = []
  for (const template of templates.value) {
    if (template.annotation_type !== 'POINT') continue
    const coords = answers.value[template.id]
    if (!Array.isArray(coords) || !coords.length) continue
    if (typeof coords[0] === 'object' && coords[0] !== null) {
      if (!box) continue
      const offsetLeft = box.left - box.frame.left
      const offsetTop = box.top - box.frame.top
      coords.forEach((pt, idx) => {
        out.push({
          key: `${template.id}-${idx}`,
          x: offsetLeft + Number(pt.x) * box.width,
          y: offsetTop + Number(pt.y) * box.height,
          label: pt.label || '',
          color: labelColor(pt.label || String(idx)),
        })
      })
    } else if (coords.length === 2) {
      const pt = displayedPoint({
        id: template.id, x: Number(coords[0]), y: Number(coords[1]), space: spaces.value[template.id],
      }, component, sample.value)
      if (pt && Number.isFinite(pt.x) && Number.isFinite(pt.y)) {
        out.push({ key: `${template.id}-legacy`, x: pt.x, y: pt.y, label: '', color: '#ffffff' })
      }
    }
  }
  return out
}

const mainBoxes = computed(() => renderBoxes(imageRef.value))
const zoomBoxes = computed(() => renderBoxes(zoomRef.value))
const mainPoints = computed(() => renderPoints(imageRef.value))
const zoomPoints = computed(() => renderPoints(zoomRef.value))

const draftBoxStyle = computed(() => {
  if (!draftBox.value) return null
  return {
    left: draftBox.value.left + 'px',
    top: draftBox.value.top + 'px',
    width: draftBox.value.width + 'px',
    height: draftBox.value.height + 'px',
    '--box-color': labelColor(activeTool.value?.label || 'draft'),
  }
})

function onStagePointerDown(event) {
  if (isReadonly.value || saving.value || !answersReady.value) return
  if (activeTool.value?.type !== 'BBOX') return
  const box = containedImageBox(imageRef.value)
  if (!box) return
  const px = (event.clientX - box.left) / box.width
  const py = (event.clientY - box.top) / box.height
  if (px < 0 || px > 1 || py < 0 || py > 1) return
  event.preventDefault()
  const ox = box.left - box.frame.left
  const oy = box.top - box.frame.top
  draftBox.value = {
    x0: px, y0: py, x1: px, y1: py,
    left: ox + px * box.width, top: oy + py * box.height, width: 0, height: 0,
  }
}

function onStagePointerMove(event) {
  if (!draftBox.value) return
  const box = containedImageBox(imageRef.value)
  if (!box) return
  const px = Math.min(1, Math.max(0, (event.clientX - box.left) / box.width))
  const py = Math.min(1, Math.max(0, (event.clientY - box.top) / box.height))
  const ox = box.left - box.frame.left
  const oy = box.top - box.frame.top
  const xMin = Math.min(draftBox.value.x0, px)
  const yMin = Math.min(draftBox.value.y0, py)
  const w = Math.abs(px - draftBox.value.x0)
  const h = Math.abs(py - draftBox.value.y0)
  draftBox.value = {
    ...draftBox.value,
    x1: px, y1: py,
    left: ox + xMin * box.width,
    top: oy + yMin * box.height,
    width: w * box.width,
    height: h * box.height,
  }
}

function onStagePointerUp() {
  if (!draftBox.value || activeTool.value?.type !== 'BBOX') {
    draftBox.value = null
    return
  }
  const { x0, y0, x1, y1 } = draftBox.value
  draftBox.value = null
  const x = Math.min(x0, x1)
  const y = Math.min(y0, y1)
  const w = Math.abs(x1 - x0)
  const h = Math.abs(y1 - y0)
  if (w < 0.012 || h < 0.012) return

  const tpl = templates.value.find(t => t.id === activeTool.value.templateId)
  if (!tpl) return
  const maxBoxes = Number(tpl.config?.max_boxes ?? 10)
  const current = Array.isArray(answers.value[tpl.id]) ? [...answers.value[tpl.id]] : []
  if (current.length >= maxBoxes) {
    error.value = `最多只能标注 ${maxBoxes} 个矩形框`
    return
  }
  const entry = {
    x: Number(x.toFixed(4)),
    y: Number(y.toFixed(4)),
    w: Number(w.toFixed(4)),
    h: Number(h.toFixed(4)),
  }
  if (activeTool.value.label) entry.label = activeTool.value.label
  current.push(entry)
  answers.value[tpl.id] = current
}

function onStageClick(event) {
  if (isReadonly.value || !activeTool.value) {
    zoom.value = true
    return
  }
  if (activeTool.value.type !== 'POINT' || saving.value || !answersReady.value) return
  const box = containedImageBox(imageRef.value)
  if (!box) return
  const px = (event.clientX - box.left) / box.width
  const py = (event.clientY - box.top) / box.height
  if (px < 0 || px >= 1 || py < 0 || py >= 1) return

  const tpl = templates.value.find(t => t.id === activeTool.value.templateId)
  if (!tpl) return

  if (isMultiPointTemplate(tpl)) {
    const maxPts = Number(tpl.config?.max_points ?? 10)
    const current = Array.isArray(answers.value[tpl.id]) ? [...answers.value[tpl.id]] : []
    if (current.length >= maxPts) {
      error.value = `最多只能标记 ${maxPts} 个坐标点`
      return
    }
    const pt = { x: Number(px.toFixed(4)), y: Number(py.toFixed(4)) }
    if (activeTool.value.label) pt.label = activeTool.value.label
    current.push(pt)
    answers.value[tpl.id] = current
    delete spaces.value[tpl.id]
  } else {
    const { width, height } = sample.value
    if (width > 0 && height > 0) {
      answers.value[tpl.id] = [String(Math.floor(px * width)), String(Math.floor(py * height))]
      spaces.value[tpl.id] = 'IMAGE'
    } else {
      answers.value[tpl.id] = [String(Math.round(event.clientX - box.frame.left)), String(Math.round(event.clientY - box.frame.top))]
      delete spaces.value[tpl.id]
    }
  }
}

onBeforeRouteLeave(allowNavigation)
onBeforeRouteUpdate((to, from) => {
  if (to.params.userTaskId !== from.params.userTaskId || to.query.imageIndex !== from.query.imageIndex) return allowNavigation()
})
watch(sample, (current, previous) => {
  if (!current) return
  loadAnswers()
  if (previous && window.matchMedia('(max-width: 880px)').matches) window.scrollTo({ top: 0 })
})
watch([imageRef, zoomRef], observeGeometry, { flush: 'post' })
onMounted(() => {
  geometryObserver = new ResizeObserver(updateGeometry)
  window.addEventListener('resize', updateGeometry)
  window.addEventListener('keydown', handleKeydown)
  window.addEventListener('beforeunload', preventReload)
  loadTask()
})
onUnmounted(() => {
  sampleRequest++
  geometryObserver?.disconnect()
  geometryObserver = undefined
  window.clearTimeout(feedbackTimer)
  window.removeEventListener('resize', updateGeometry)
  window.removeEventListener('keydown', handleKeydown)
  window.removeEventListener('beforeunload', preventReload)
})
</script>

<style scoped>
.workbench { padding-top: clamp(12px, 2vw, 24px); }
.workbench-progress { min-width: min(100%, 180px); align-self: end; display: grid; gap: 8px; font-size: .875rem; }
.pair-workbench { max-width: min(100%, 1180px); }

.sample-strip {
  display: flex;
  align-items: center;
  gap: 12px;
  padding: 10px 14px;
  background: white;
}
.sample-strip-label { flex: none; font-size: 0.8rem; font-weight: 600; color: var(--workspace-muted); }
.sample-strip-items { display: flex; align-items: center; gap: 6px; overflow-x: auto; padding-block: 2px; }
.sample-pill {
  flex: none;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  gap: 3px;
  min-width: 34px;
  height: 30px;
  padding-inline: 8px;
  border-radius: 8px;
  border: 1px solid var(--workspace-border);
  background: #f7f9fc;
  color: var(--workspace-ink);
  font-size: 0.8rem;
  font-weight: 600;
  cursor: pointer;
}
.sample-pill:hover:not(:disabled) { border-color: var(--workspace-accent); }
.sample-pill--done { background: #eaf7f0; border-color: #9fd8b9; color: #196b45; }
.sample-pill--active { background: var(--workspace-accent); border-color: var(--workspace-accent); color: white; }

.workbench-grid { display: grid; grid-template-columns: minmax(0, 1.42fr) minmax(0, 1fr); gap: var(--workspace-gap); align-items: start; }
.pair-workbench .workbench-grid { grid-template-columns: minmax(0, 1fr); }
.panel-heading { display: flex; justify-content: space-between; align-items: center; gap: 10px; padding: 11px 16px; min-height: 56px; }
.panel-heading h2 { font-size: 1rem; font-weight: 700; }
.image-stage { height: clamp(185px, min(50vw, 48svh), 510px); background: #0f172a; position: relative; user-select: none; }
.image-stage.draw-mode { cursor: crosshair; touch-action: none; }
.image-stage:not(.pair-stage):not(.draw-mode) :deep(.v-img) { cursor: zoom-in; }
.pair-stage { display: grid; align-items: center; height: auto; --pair-height: clamp(132px, min(36vw, 36svh), 385px); padding: clamp(10px, 1.4vw, 18px); color: #f3f6fb; }
.image-placeholder { display: grid; height: 100%; place-items: center; background: #162238; }
.image-meta { display: flex; flex-wrap: wrap; align-items: center; gap: 10px 14px; min-height: 44px; padding: 10px 16px; }
.meta-inline-pill { padding: 2px 8px; border-radius: 6px; background: #eef3ff; color: #2553b8; font-weight: 600; }
.image-error { display: grid; height: 100%; place-items: center; color: #f3f6fb; }
.zoom-stage { height: min(74vh, 840px); background: #182539; position: relative; }
.zoom-pair-stage { height: auto; padding: 16px; color: #f3f6fb; }

.bbox-overlay {
  position: absolute;
  border: 2px solid var(--box-color, #2563eb);
  background: color-mix(in srgb, var(--box-color, #2563eb) 14%, transparent);
  border-radius: 4px;
  pointer-events: none;
  z-index: 8;
}
.bbox-overlay--draft { border-style: dashed; }
.bbox-tag {
  position: absolute;
  top: -21px;
  left: -2px;
  padding: 1px 6px;
  border-radius: 4px 4px 4px 0;
  background: var(--box-color, #2563eb);
  color: white;
  font-size: 0.7rem;
  font-weight: 700;
  white-space: nowrap;
}

.point-marker {
  position: absolute;
  transform: translate(-50%, -50%);
  filter: drop-shadow(0 1px 2px black);
  pointer-events: none;
  z-index: 10;
  display: inline-flex;
  align-items: center;
  gap: 3px;
}
.point-tag {
  padding: 1px 5px;
  border-radius: 4px;
  background: rgba(15, 23, 42, 0.82);
  color: white;
  font-size: 0.68rem;
  font-weight: 600;
}

.answer-heading { background: #f7f9fe; border-bottom: 1px solid var(--workspace-border); }
.answers-body { padding: clamp(10px, 1.3vw, 16px); }
.question-list { display: grid; gap: 12px; border: 0; min-width: 0; }
.question { padding: 13px 14px; background: white; border: 1px solid var(--workspace-border); border-radius: 10px; }
.question-heading { display: flex; align-items: baseline; justify-content: space-between; gap: 8px; margin-bottom: 9px; }
.question-heading h3 { font-weight: 650; font-size: .9375rem; overflow-wrap: anywhere; }
.type-badge { color: #52677e; font-size: .75rem; font-weight: 600; }
.opt-badge {
  font-size: 0.68rem;
  padding: 1px 6px;
  border-radius: 999px;
  background: #f1f5f9;
  color: #64748b;
  font-weight: 600;
}

.rating-control { display: grid; gap: 8px; }
.rating-pills { display: flex; flex-wrap: wrap; gap: 6px; }
.rating-pill {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  min-width: 40px;
  min-height: 34px;
  padding: 4px 10px;
  border-radius: 8px;
  border: 1px solid var(--workspace-border);
  background: #f7f9fc;
  color: var(--workspace-ink);
  font-size: 0.84rem;
  font-weight: 650;
  cursor: pointer;
  transition: background-color 0.15s, border-color 0.15s, color 0.15s;
}
.rating-pill-txt { font-size: 0.74rem; font-weight: 500; opacity: 0.85; }
.rating-pill:hover:not(:disabled) { border-color: var(--workspace-accent); background: #eef3ff; }
.rating-pill--selected { background: var(--workspace-accent); border-color: var(--workspace-accent); color: white; }
.rating-pill:disabled { opacity: 0.72; cursor: default; }
.rating-slider-row { display: grid; grid-template-columns: minmax(0, 1fr) 86px; align-items: center; gap: 12px; }

.spatial-list { display: grid; gap: 6px; }
.spatial-item {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 4px 8px;
  border-radius: 8px;
  background: #f8fafd;
  border: 1px solid var(--workspace-border);
}
.spatial-item > .v-btn { margin-inline-start: auto; }
.spatial-dot { width: 10px; height: 10px; border-radius: 3px; flex: none; }

.preference-options :deep(.v-selection-control-group) { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 5px; }
.preference-options :deep(.v-selection-control) { grid-area: auto; min-height: 40px; padding-inline: 3px; border: 1px solid var(--workspace-border); border-radius: 8px; }
.preference-options :deep(.v-selection-control--dirty) { border-color: #9badcf; background: #eef3ff; }
.preference-options :deep(.v-label) { font-size: .875rem; white-space: normal; }
.multi-options { display: flex; flex-wrap: wrap; gap: 0 12px; }
.workbench-actions { position: sticky; bottom: 10px; z-index: 2; display: flex; justify-content: space-between; align-items: center; flex-wrap: wrap; gap: 12px; margin-top: 16px; padding: 12px 16px; background: rgba(255, 255, 255, 0.92); backdrop-filter: blur(10px); box-shadow: 0 8px 24px -6px rgba(15, 23, 42, 0.14) !important; }
.pair-workbench .workbench-actions { position: static; }
.shortcut-hints { font-size: 0.76rem; color: var(--workspace-muted); margin-inline-start: 6px; }
.shortcut-hints kbd { display: inline-block; padding: 1px 5px; border-radius: 4px; border: 1px solid var(--workspace-border); background: #f4f7fb; font-family: inherit; font-size: 0.72rem; color: var(--workspace-ink); }
.save-actions { display: flex; align-items: center; flex-wrap: wrap; gap: 6px; }
.save-feedback { display: inline-flex; align-items: center; gap: 4px; color: #197358; font-size: .875rem; }
@media (min-width: 710px) {
  .preference-options :deep(.v-selection-control-group) { grid-template-columns: repeat(4, minmax(0, 1fr)); }
}
@media (max-width: 880px) {
  .workbench-grid { grid-template-columns: minmax(0, 1fr); }
  .workbench-actions { position: static; }
  .shortcut-hints { display: none; }
}
</style>
