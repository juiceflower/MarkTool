<template>
  <div class="workspace-page dataset-workspace">
    <header class="workspace-heading align-center">
      <div>
        <h1>数据集</h1>
        <p>以数据集为单位管理图片样本、导入 images/ + metadata.csv、配置标注模板与导出结果</p>
      </div>
      <v-btn color="primary" rounded="lg" prepend-icon="mdi-plus" class="primary-cta" @click="openCreateDataset">
        新建数据集
      </v-btn>
    </header>

    <!-- 数据集选择栏 -->
    <section class="mb-5" aria-label="数据集列表">
      <v-skeleton-loader v-if="loadingDatasets && !datasets.length" type="card" />
      <div v-else-if="datasets.length" class="dataset-rail">
        <article
          v-for="ds in datasets"
          :key="ds.id"
          class="workspace-panel dataset-card"
          :class="{ 'dataset-card--active': selectedDatasetId === ds.id }"
          tabindex="0"
          role="button"
          :aria-pressed="selectedDatasetId === ds.id"
          @click="selectDataset(ds.id)"
          @keydown.enter.prevent="selectDataset(ds.id)"
        >
          <div class="dataset-card-top">
            <span class="dataset-icon">
              <v-icon size="18">mdi-database-outline</v-icon>
            </span>
            <v-btn
              icon="mdi-delete-outline"
              size="x-small"
              variant="text"
              color="secondary"
              :aria-label="`删除数据集 ${ds.name}`"
              @click.stop="deleteDataset(ds)"
            />
          </div>
          <h2 class="dataset-name">{{ ds.name }}</h2>
          <p v-if="ds.description" class="dataset-desc">{{ ds.description }}</p>
          <div class="dataset-meta">
            <span><v-icon size="14">mdi-image-outline</v-icon>{{ ds.image_count ?? 0 }} 张图</span>
            <span><v-icon size="14">mdi-format-list-checks</v-icon>{{ ds.template_count ?? 0 }} 模板</span>
          </div>
        </article>
      </div>
      <div v-else class="workspace-panel workspace-empty">
        暂无数据集，点击右上角「新建数据集」开始导入图片。
      </div>
    </section>

    <!-- 选中数据集后的 4 合 1 工作面板 -->
    <v-card v-if="selectedDataset" flat class="workspace-panel dataset-detail-panel">
      <div class="dataset-detail-header">
        <div>
          <div class="d-flex align-center flex-wrap ga-2">
            <h2>{{ selectedDataset.name }}</h2>
            <v-chip size="x-small" color="primary" variant="tonal">ID #{{ selectedDataset.id }}</v-chip>
          </div>
          <p v-if="selectedDataset.description" class="text-body-2 text-medium-emphasis mt-1">
            {{ selectedDataset.description }}
          </p>
        </div>
        <v-tabs v-model="activeTab" color="primary" density="comfortable" show-arrows>
          <v-tab value="samples" prepend-icon="mdi-image-multiple-outline">样本列表</v-tab>
          <v-tab value="import" prepend-icon="mdi-folder-zip-outline">导入数据</v-tab>
          <v-tab value="templates" prepend-icon="mdi-format-list-checks">标注模板</v-tab>
          <v-tab value="gold" prepend-icon="mdi-shield-star-outline">黄金题库</v-tab>
          <v-tab value="export" prepend-icon="mdi-export-variant">导出数据</v-tab>
        </v-tabs>
      </div>

      <div class="dataset-tab-panels">
        <!-- 1. 样本列表 -->
        <div v-show="activeTab === 'samples'">
          <div class="tab-body">
            <div class="samples-toolbar">
              <span class="text-body-2 text-medium-emphasis font-weight-medium">
                共 {{ imageTotal }} 张样本
              </span>
              <div class="samples-toolbar-actions">
                <v-text-field
                  v-model="imageSearch"
                  placeholder="搜索文件名或自定义元数据"
                  prepend-inner-icon="mdi-magnify"
                  density="compact"
                  variant="outlined"
                  clearable
                  hide-details
                  class="samples-search"
                  @update:model-value="scheduleImageSearch"
                  @keyup.enter="loadImages(1)"
                />
                <v-btn variant="outlined" color="primary" size="small" prepend-icon="mdi-refresh"
                  :loading="loadingImages" @click="loadImages(imagePage)">
                  刷新
                </v-btn>
              </div>
            </div>

            <v-progress-linear v-if="loadingImages" indeterminate color="primary" class="mb-3" />

            <div v-if="images.length" class="sample-grid">
              <article
                v-for="img in images"
                :key="img.id"
                class="sample-tile"
                tabindex="0"
                @click="openSampleDetail(img)"
                @keydown.enter.prevent="openSampleDetail(img)"
              >
                <div class="sample-thumb">
                  <v-img :src="img.file_url" :alt="img.original_name || `图片 #${img.id}`" height="168" cover eager>
                    <template #placeholder>
                      <div class="thumb-placeholder">
                        <v-progress-circular indeterminate size="22" width="2" color="primary" />
                      </div>
                    </template>
                    <template #error>
                      <div class="thumb-placeholder text-caption">加载失败</div>
                    </template>
                  </v-img>
                  <span class="sample-id-badge">#{{ img.id }}</span>
                </div>
                <div class="sample-info">
                  <div class="sample-name" :title="img.original_name">{{ img.original_name || `image_${img.id}` }}</div>
                  <div class="sample-specs">
                    <span v-if="img.width && img.height">{{ img.width }}×{{ img.height }}</span>
                    <span v-if="img.image_format">{{ img.image_format }}</span>
                    <span v-if="img.size_bytes">{{ formatBytes(img.size_bytes) }}</span>
                  </div>
                  <div v-if="metaEntries(img.metadata).length" class="sample-meta-chips">
                    <span
                      v-for="[k, v] in metaEntries(img.metadata).slice(0, 3)"
                      :key="k"
                      class="meta-chip"
                      :title="`${k}: ${v}`"
                    >
                      <strong>{{ k }}</strong>: {{ v }}
                    </span>
                    <span v-if="metaEntries(img.metadata).length > 3" class="meta-chip meta-chip--more">
                      +{{ metaEntries(img.metadata).length - 3 }}
                    </span>
                  </div>
                </div>
              </article>
            </div>
            <div v-else-if="!loadingImages" class="empty-tab-state">
              <v-icon size="48" color="grey-lighten-1" class="mb-2">mdi-image-off-outline</v-icon>
              <p class="mb-3">当前数据集还没有样本图片</p>
              <v-btn color="primary" variant="tonal" prepend-icon="mdi-upload" @click="activeTab = 'import'">
                立即导入数据
              </v-btn>
            </div>

            <div v-if="imageTotalPages > 1" class="d-flex justify-center mt-5">
              <v-pagination v-model="imagePage" :length="imageTotalPages" :total-visible="5"
                @update:model-value="loadImages" />
            </div>
          </div>
        </div>

        <!-- 2. 导入数据（标准 images/ + metadata.csv） -->
        <div v-show="activeTab === 'import'">
          <div class="tab-body import-layout">
            <div class="import-main">
              <div class="d-flex align-center justify-space-between flex-wrap ga-3 mb-4">
                <div>
                  <h3 class="workspace-section-title">导入样本到「{{ selectedDataset.name }}」</h3>
                  <p class="text-body-2 text-medium-emphasis mt-1">
                    上传后自动归入当前数据集；重复图片自动按 SHA-256 去重并复用归入，不计为失败。
                  </p>
                </div>
                <v-btn variant="outlined" size="small" prepend-icon="mdi-file-delimited-outline" @click="downloadCsvTemplate">
                  下载 metadata.csv 模板
                </v-btn>
              </div>

              <v-btn-toggle v-model="importMode" mandatory density="comfortable" color="primary" variant="outlined" class="mb-4">
                <v-btn value="zip" prepend-icon="mdi-folder-zip-outline">数据集 ZIP 包（推荐）</v-btn>
                <v-btn value="files" prepend-icon="mdi-image-multiple-outline">多图直接上传</v-btn>
              </v-btn-toggle>

              <!-- ZIP 导入表单 -->
              <div v-if="importMode === 'zip'" class="import-box">
                <v-file-input
                  v-model="zipFile"
                  label="选择数据集 ZIP 文件"
                  placeholder="包含 images/ 文件夹与可选 metadata.csv"
                  accept=".zip"
                  prepend-icon=""
                  prepend-inner-icon="mdi-folder-zip-outline"
                  variant="outlined"
                  density="comfortable"
                  :disabled="importing"
                  hide-details="auto"
                  @update:model-value="resetImportState"
                />
                <div class="d-flex flex-wrap ga-2 mt-4">
                  <v-btn variant="outlined" color="primary" prepend-icon="mdi-eye-outline"
                    :loading="previewing" :disabled="!zipFile || importing" @click="runImport(true)">
                    预览解析结果
                  </v-btn>
                  <v-btn color="primary" variant="flat" prepend-icon="mdi-upload"
                    :loading="importing" :disabled="!zipFile || previewing" @click="runImport(false)">
                    确认导入数据集
                  </v-btn>
                </div>
              </div>

              <!-- 多图直传表单 -->
              <div v-else class="import-box">
                <v-file-input
                  v-model="directFiles"
                  label="选择多张图片"
                  accept="image/*"
                  multiple
                  chips
                  counter
                  prepend-icon=""
                  prepend-inner-icon="mdi-image-plus-outline"
                  variant="outlined"
                  density="comfortable"
                  :disabled="importing"
                  hide-details="auto"
                  @update:model-value="resetImportState"
                />
                <v-file-input
                  v-model="csvFile"
                  label="配套 metadata.csv（可选）"
                  accept=".csv"
                  prepend-icon=""
                  prepend-inner-icon="mdi-file-delimited-outline"
                  variant="outlined"
                  density="compact"
                  class="mt-3"
                  :disabled="importing"
                  hide-details="auto"
                  @update:model-value="resetImportState"
                />
                <div class="d-flex flex-wrap ga-2 mt-4">
                  <v-btn variant="outlined" color="primary" prepend-icon="mdi-eye-outline"
                    :loading="previewing" :disabled="!directFiles?.length || importing" @click="runImport(true)">
                    预览解析结果
                  </v-btn>
                  <v-btn color="primary" variant="flat" prepend-icon="mdi-upload"
                    :loading="importing" :disabled="!directFiles?.length || previewing" @click="runImport(false)">
                    立即上传入库
                  </v-btn>
                </div>
              </div>

              <v-alert v-if="importError" type="error" variant="tonal" density="compact" class="mt-4" closable @click:close="importError = ''">
                {{ importError }}
              </v-alert>

              <!-- 预解析预览结果 -->
              <div v-if="importPreview" class="result-panel mt-4">
                <div class="d-flex align-center justify-space-between flex-wrap ga-2 mb-2">
                  <strong>预解析预览（未写入）</strong>
                  <div class="d-flex flex-wrap ga-2">
                    <v-chip size="small" color="primary" variant="tonal">识别图片 {{ importPreview.total_images }} 张</v-chip>
                    <v-chip v-if="importPreview.csv_rows" size="small" color="success" variant="tonal">
                      匹配 CSV {{ importPreview.matched_metadata }} / {{ importPreview.total_images }}
                    </v-chip>
                  </div>
                </div>
                <div v-if="importPreview.metadata_keys?.length" class="text-caption text-medium-emphasis mb-2">
                  检测到自定义字段：{{ importPreview.metadata_keys.join('、') }}
                </div>
                <div v-if="importPreview.preview?.length" class="preview-table-wrap">
                  <table class="mini-preview-table">
                    <thead>
                      <tr>
                        <th>文件名</th>
                        <th>自定义元数据</th>
                      </tr>
                    </thead>
                    <tbody>
                      <tr v-for="row in importPreview.preview" :key="row.file_name">
                        <td>{{ row.file_name }}</td>
                        <td>
                          <span v-if="metaEntries(row.metadata).length">
                            {{ metaEntries(row.metadata).map(([k, v]) => `${k}=${v}`).join(' · ') }}
                          </span>
                          <span v-else class="text-medium-emphasis">—</span>
                        </td>
                      </tr>
                    </tbody>
                  </table>
                </div>
              </div>

              <!-- 正式导入结果 -->
              <v-alert v-if="importResult" :type="importResult.failed_count ? 'warning' : 'success'" variant="tonal" class="mt-4">
                <div class="font-weight-bold mb-1">
                  导入完成：新增 {{ importResult.created_count }} 张 · 复用归入 {{ importResult.reused_count }} 张 · 失败 {{ importResult.failed_count }} 张
                </div>
                <div v-if="importResult.metadata_keys?.length" class="text-caption">
                  已导入自定义字段：{{ importResult.metadata_keys.join('、') }}
                </div>
                <ul v-if="importResult.errors?.length" class="text-caption mt-2 pl-4">
                  <li v-for="(err, idx) in importResult.errors.slice(0, 8)" :key="idx">
                    {{ err.file }}：{{ err.reason }}
                  </li>
                </ul>
              </v-alert>
            </div>

            <!-- 固定规范说明卡片 -->
            <aside class="format-guide">
              <h4><v-icon size="17" color="primary" class="mr-1">mdi-information-outline</v-icon>标准数据集目录规范</h4>
              <pre class="format-tree">dataset.zip
├── images/
│   ├── 0001.jpg
│   ├── 0002.png
│   └── ...
└── metadata.csv  (可选)</pre>
              <ul class="guide-list">
                <li><strong>图片目录</strong>：支持 <code>jpg / png / webp / bmp / tiff</code>，放根目录或 <code>images/</code> 下均可自动识别。</li>
                <li><strong>metadata.csv</strong>：首列或名为 <code>file_name</code> / <code>image</code> 的列对应图片名，其余所有列自动保存为自定义元数据。</li>
                <li><strong>智能去重</strong>：已存在的相同图片不会重复存储，自动关联到当前数据集并合并新元数据。</li>
              </ul>
            </aside>
          </div>
        </div>

        <!-- 3. 标注模板 -->
        <div v-show="activeTab === 'templates'">
          <div class="tab-body">
            <div class="d-flex align-center justify-space-between flex-wrap ga-3 mb-4">
              <div>
                <h3 class="workspace-section-title">默认标注模板库（支持 7 大题型）</h3>
                <p class="text-body-2 text-medium-emphasis mt-1">
                  创建任务时自动带出此处模板，并可在创建任务时按需勾选、排序或临时加题。
                </p>
              </div>
              <div class="d-flex flex-wrap ga-2">
                <v-menu>
                  <template #activator="{ props }">
                    <v-btn v-bind="props" variant="outlined" color="primary" size="small"
                      prepend-icon="mdi-lightning-bolt-outline" :loading="applyingPreset">
                      一键套用预设
                    </v-btn>
                  </template>
                  <v-list density="compact" rounded="lg" max-width="340" class="pa-1">
                    <v-list-item
                      v-for="preset in TEMPLATE_PRESETS"
                      :key="preset.key"
                      rounded="md"
                      :title="preset.title"
                      :subtitle="preset.description"
                      @click="applyPreset(preset)"
                    />
                  </v-list>
                </v-menu>
                <v-btn color="primary" variant="flat" size="small" prepend-icon="mdi-plus" @click="openTemplateDialog()">
                  添加题目
                </v-btn>
              </div>
            </div>

            <v-progress-linear v-if="loadingTemplates" indeterminate color="primary" class="mb-3" />

            <div v-if="templates.length" class="template-grid">
              <div v-for="(tpl, idx) in templates" :key="tpl.id" class="template-card">
                <div class="d-flex align-start justify-space-between ga-2">
                  <div>
                    <div class="d-flex align-center flex-wrap ga-1 mb-2">
                      <v-chip size="x-small" :color="getTypeColor(tpl.annotation_type)" variant="tonal" :prepend-icon="getTypeIcon(tpl.annotation_type)">
                        {{ getTypeLabel(tpl.annotation_type) }}
                      </v-chip>
                      <v-chip v-if="tpl.config?.required === false" size="x-small" color="secondary" variant="outlined">选填</v-chip>
                    </div>
                    <h4 class="template-question">{{ idx + 1 }}. {{ tpl.question }}</h4>
                  </div>
                  <div class="d-flex ga-1">
                    <v-btn icon="mdi-pencil-outline" size="x-small" variant="text" aria-label="编辑模板"
                      @click="openTemplateDialog(tpl)" />
                    <v-btn icon="mdi-delete-outline" size="x-small" variant="text" color="error" aria-label="删除模板"
                      @click="deleteTemplate(tpl)" />
                  </div>
                </div>
                <p v-if="tpl.config?.instructions" class="text-body-2 text-medium-emphasis mt-1">
                  {{ tpl.config.instructions }}
                </p>
                <div v-if="tpl.options?.length" class="d-flex flex-wrap ga-1 mt-3">
                  <v-chip v-for="opt in tpl.options" :key="opt" size="x-small" variant="outlined">{{ opt }}</v-chip>
                </div>
                <div v-else class="text-caption text-medium-emphasis mt-3">
                  {{ formatTemplateSummary(tpl) }}
                </div>
              </div>
            </div>
            <div v-else-if="!loadingTemplates" class="empty-tab-state">
              <v-icon size="44" color="grey-lighten-1" class="mb-2">mdi-format-list-checks</v-icon>
              <p class="mb-3">该数据集尚未配置默认标注模板</p>
              <v-btn color="primary" variant="tonal" prepend-icon="mdi-plus" @click="openTemplateDialog()">
                添加第一道题目
              </v-btn>
            </div>
          </div>
        </div>

        <!-- 4. 黄金校准题库（L1 人员质检基准） -->
        <div v-if="activeTab === 'gold'">
          <GoldSampleBankPanel
            :dataset-id="selectedDataset.id"
            :images="images"
            :templates="templates"
          />
        </div>

        <!-- 5. 导出数据 -->
        <div v-show="activeTab === 'export'">
          <div class="tab-body">
            <h3 class="workspace-section-title mb-1">导出「{{ selectedDataset.name }}」数据</h3>
            <p class="text-body-2 text-medium-emphasis mb-4">
              标注结果导出包含每位标注员的完整答案、样本自定义元数据以及管理员终审裁定结果。
            </p>
            <div class="export-cards">
              <div class="export-row">
                <div class="d-flex align-center ga-3">
                  <span class="export-icon"><v-icon size="22" color="primary">mdi-code-json</v-icon></span>
                  <div>
                    <strong>导出标注结果（ZIP JSON）</strong>
                    <p class="text-caption text-medium-emphasis">包含已审核样本的人工记录、终审裁定与自定义元数据</p>
                  </div>
                </div>
                <v-btn color="primary" variant="flat" prepend-icon="mdi-download"
                  :loading="exporting.annotations" @click="exportDataset('annotations')">
                  导出标注结果
                </v-btn>
              </div>
              <div class="export-row">
                <div class="d-flex align-center ga-3">
                  <span class="export-icon"><v-icon size="22" color="primary">mdi-image-multiple-outline</v-icon></span>
                  <div>
                    <strong>导出原图文件（ZIP）</strong>
                    <p class="text-caption text-medium-emphasis">打包下载当前数据集内的全部原始图片文件</p>
                  </div>
                </div>
                <v-btn color="primary" variant="outlined" prepend-icon="mdi-download"
                  :loading="exporting.images" @click="exportDataset('images')">
                  导出原图
                </v-btn>
              </div>
            </div>
          </div>
        </div>
      </div>
    </v-card>

    <!-- 新建数据集弹窗 -->
    <v-dialog v-model="createDatasetDialog" max-width="460">
      <v-card rounded="lg">
        <v-card-title class="dialog-title">新建数据集</v-card-title>
        <v-card-text class="pt-4">
          <v-text-field v-model="newDataset.name" label="数据集名称 *" variant="outlined" density="compact"
            placeholder="例如：人像美学评测集 v1" autofocus class="mb-3" />
          <v-textarea v-model="newDataset.description" label="描述（可选）" variant="outlined" density="compact"
            rows="3" placeholder="简述图片来源、标注目标或使用说明" hide-details />
        </v-card-text>
        <v-card-actions class="px-5 pb-4">
          <v-spacer />
          <v-btn variant="text" @click="createDatasetDialog = false">取消</v-btn>
          <v-btn color="primary" variant="flat" :loading="creatingDataset" :disabled="!newDataset.name.trim()"
            @click="createDataset">
            创建
          </v-btn>
        </v-card-actions>
      </v-card>
    </v-dialog>

    <!-- 样本详情弹窗 -->
    <v-dialog v-model="sampleDialog" max-width="860">
      <v-card v-if="activeSample" rounded="lg">
        <v-card-title class="dialog-title d-flex align-center justify-space-between">
          <span>样本详情 · #{{ activeSample.id }}</span>
          <v-btn icon="mdi-close" variant="text" size="small" aria-label="关闭弹窗" @click="sampleDialog = false" />
        </v-card-title>
        <v-card-text class="pa-5">
          <div class="sample-modal-grid">
            <div class="sample-modal-img">
              <v-img :src="activeSample.file_url" :alt="activeSample.original_name" max-height="420" contain />
            </div>
            <div>
              <dl class="detail-kv">
                <div><dt>文件名</dt><dd>{{ activeSample.original_name || '—' }}</dd></div>
                <div><dt>尺寸与格式</dt><dd>{{ activeSample.width }} × {{ activeSample.height }} · {{ activeSample.image_format || '—' }}</dd></div>
                <div><dt>文件大小</dt><dd>{{ formatBytes(activeSample.size_bytes) }}</dd></div>
                <div><dt>上传时间</dt><dd>{{ formatDate(activeSample.uploaded_at) }}</dd></div>
              </dl>
              <div class="mt-4">
                <div class="text-caption text-medium-emphasis font-weight-bold mb-2">自定义元数据（metadata.csv）</div>
                <dl v-if="metaEntries(activeSample.metadata).length" class="detail-kv">
                  <div v-for="[k, v] in metaEntries(activeSample.metadata)" :key="k">
                    <dt>{{ k }}</dt>
                    <dd>{{ v }}</dd>
                  </div>
                </dl>
                <p v-else class="text-caption text-medium-emphasis">无自定义元数据</p>
              </div>
              <div class="d-flex flex-wrap ga-2 mt-5">
                <v-btn size="small" variant="outlined" color="primary"
                  :to="{ name: 'imageDetail', params: { id: activeSample.id } }">
                  完整详情页
                </v-btn>
                <v-btn size="small" variant="outlined" color="warning" @click="removeSampleFromDataset(activeSample)">
                  移出当前数据集
                </v-btn>
              </div>
            </div>
          </div>
        </v-card-text>
      </v-card>
    </v-dialog>

    <!-- 新增/编辑 7 大题型模板弹窗 -->
    <TemplateEditorModal
      v-model="templateDialog"
      :editing="editingTemplate"
      :busy="savingTemplate"
      @save="saveTemplate"
    />
  </div>
</template>

<script setup>
import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { useRoute } from 'vue-router'
import axios from 'axios'
import TemplateEditorModal from '@/components/TemplateEditorModal.vue'
import GoldSampleBankPanel from './components/GoldSampleBankPanel.vue'
import { useAdminStore } from '@/stores/admin'
import { confirmAction, notify } from '@/utils/appFeedback'
import { formatTemplateSummary, getTypeColor, getTypeIcon, getTypeLabel, TEMPLATE_PRESETS } from '@/utils/templateTypes'

const route = useRoute()
const adminStore = useAdminStore()
const datasets = ref([])
const loadingDatasets = ref(false)
const selectedDatasetId = ref(null)
const activeTab = ref(['samples', 'import', 'templates', 'gold', 'export'].includes(String(route.query.tab)) ? String(route.query.tab) : 'samples')

const selectedDataset = computed(() => datasets.value.find(d => d.id === selectedDatasetId.value) || null)

// Samples state
const images = ref([])
const loadingImages = ref(false)
const imagePage = ref(1)
const imagePageSize = 16
const imageTotal = ref(0)
const imageTotalPages = computed(() => Math.max(1, Math.ceil(imageTotal.value / imagePageSize)))
const imageSearch = ref('')
let searchTimer = null

const sampleDialog = ref(false)
const activeSample = ref(null)

// Import state
const importMode = ref('zip')
const zipFile = ref(null)
const directFiles = ref([])
const csvFile = ref(null)
const previewing = ref(false)
const importing = ref(false)
const importPreview = ref(null)
const importResult = ref(null)
const importError = ref('')

// Templates state
const templates = ref([])
const loadingTemplates = ref(false)
const templateDialog = ref(false)
const editingTemplate = ref(null)
const savingTemplate = ref(false)
const applyingPreset = ref(false)

// Create dataset dialog
const createDatasetDialog = ref(false)
const creatingDataset = ref(false)
const newDataset = ref({ name: '', description: '' })

// Export state
const exporting = ref({ annotations: false, images: false })

function metaEntries(meta) {
  if (!meta || typeof meta !== 'object') return []
  return Object.entries(meta).filter(([, v]) => v !== null && v !== undefined && String(v).trim() !== '')
}

function formatBytes(bytes) {
  if (!bytes) return '0 B'
  if (bytes < 1024) return `${bytes} B`
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`
  return `${(bytes / (1024 * 1024)).toFixed(2)} MB`
}

function formatDate(val) {
  if (!val) return '—'
  return new Date(val).toLocaleString('zh-CN', { dateStyle: 'medium', timeStyle: 'short' })
}

async function loadDatasets(keepSelection = true) {
  loadingDatasets.value = true
  try {
    const { data } = await axios.get('/api/image/image-dataset/')
    datasets.value = Array.isArray(data) ? data : (data.results || [])
    const queryDsId = Number(route.query.datasetId)
    if (!selectedDatasetId.value && queryDsId && datasets.value.some(d => d.id === queryDsId)) {
      selectedDatasetId.value = queryDsId
    } else if (!keepSelection || !datasets.value.some(d => d.id === selectedDatasetId.value)) {
      selectedDatasetId.value = datasets.value[0]?.id ?? null
    }
  } catch {
    notify('加载数据集列表失败', 'error')
  } finally {
    loadingDatasets.value = false
  }
}

function selectDataset(id) {
  if (selectedDatasetId.value === id) return
  selectedDatasetId.value = id
  imageSearch.value = ''
  resetImportState()
}

async function loadImages(page = 1) {
  if (!selectedDatasetId.value) return
  imagePage.value = page
  loadingImages.value = true
  try {
    const params = {
      dataset_id: selectedDatasetId.value,
      page,
      page_size: imagePageSize,
    }
    if (imageSearch.value?.trim()) params.search = imageSearch.value.trim()
    const { data } = await axios.get('/api/image/image-list-get/', { params })
    images.value = data.results || []
    imageTotal.value = data.count || 0
  } catch {
    notify('加载样本列表失败', 'error')
  } finally {
    loadingImages.value = false
  }
}

function scheduleImageSearch() {
  window.clearTimeout(searchTimer)
  searchTimer = window.setTimeout(() => loadImages(1), 250)
}

async function loadTemplates() {
  if (!selectedDatasetId.value) return
  loadingTemplates.value = true
  try {
    const { data } = await axios.get('/api/annotation/annotation-template/', {
      params: { dataset_id: selectedDatasetId.value },
    })
    templates.value = Array.isArray(data) ? data : (data.results || [])
  } catch {
    notify('加载标注模板失败', 'error')
  } finally {
    loadingTemplates.value = false
  }
}

watch(selectedDatasetId, (id) => {
  if (!id) return
  loadImages(1)
  loadTemplates()
})

function openCreateDataset() {
  newDataset.value = { name: '', description: '' }
  createDatasetDialog.value = true
}

async function createDataset() {
  if (!newDataset.value.name.trim()) return
  creatingDataset.value = true
  try {
    const { data } = await axios.post('/api/image/image-dataset/', {
      name: newDataset.value.name.trim(),
      description: newDataset.value.description.trim(),
    })
    createDatasetDialog.value = false
    notify(`数据集「${data.name}」已创建`)
    await loadDatasets(true)
    selectedDatasetId.value = data.id
    activeTab.value = 'import'
  } catch (err) {
    notify(err.response?.data?.detail || '创建数据集失败', 'error')
  } finally {
    creatingDataset.value = false
  }
}

async function deleteDataset(ds) {
  const ok = await confirmAction({
    title: `删除数据集「${ds.name}」？`,
    description: '删除后该数据集的关联将被解除；若存在受保护的质检或成对任务记录则无法删除。',
    confirmLabel: '确认删除',
    tone: 'error',
  })
  if (!ok) return
  try {
    await axios.delete('/api/image/image-dataset/', { data: { id: ds.id } })
    notify('数据集已删除')
    await loadDatasets(false)
  } catch (err) {
    notify(err.response?.data?.detail || '删除失败', 'error')
  }
}

function openSampleDetail(img) {
  activeSample.value = img
  sampleDialog.value = true
}

async function removeSampleFromDataset(img) {
  if (!selectedDatasetId.value) return
  try {
    await axios.post('/api/image/image-remove-dataset/', {
      image_id: img.id,
      dataset_id: selectedDatasetId.value,
    })
    sampleDialog.value = false
    notify('已从当前数据集移除该样本')
    await Promise.all([loadDatasets(true), loadImages(imagePage.value)])
  } catch (err) {
    notify(err.response?.data?.detail || '移除失败', 'error')
  }
}

function resetImportState() {
  importPreview.value = null
  importResult.value = null
  importError.value = ''
}

function downloadCsvTemplate() {
  const content = '\uFEFFfile_name,scene,prompt,source\n0001.jpg,风景,夕阳下的海面,自采\n0002.png,建筑,极简几何现代美术馆,公开集\n'
  const blob = new Blob([content], { type: 'text/csv;charset=utf-8;' })
  const url = URL.createObjectURL(blob)
  const link = document.createElement('a')
  link.href = url
  link.download = 'metadata.csv'
  link.click()
  URL.revokeObjectURL(url)
}

function pickSingleFile(val) {
  return Array.isArray(val) ? val[0] : val
}

async function runImport(dryRun) {
  if (!selectedDatasetId.value) return
  importError.value = ''
  if (dryRun) {
    previewing.value = true
    importResult.value = null
  } else {
    importing.value = true
  }

  try {
    const form = new FormData()
    form.append('dataset_id', String(selectedDatasetId.value))
    if (dryRun) form.append('dry_run', '1')

    if (importMode.value === 'zip') {
      const f = pickSingleFile(zipFile.value)
      if (!f) throw new Error('请选择 ZIP 文件')
      form.append('archive', f)
    } else {
      const list = Array.isArray(directFiles.value) ? directFiles.value : (directFiles.value ? [directFiles.value] : [])
      if (!list.length) throw new Error('请选择至少一张图片')
      list.forEach(file => form.append('files', file))
      const meta = pickSingleFile(csvFile.value)
      if (meta) form.append('metadata_file', meta)
    }

    const { data } = await axios.post('/api/image/dataset-import/', form, {
      headers: { 'Content-Type': 'multipart/form-data' },
    })

    if (dryRun) {
      importPreview.value = data
    } else {
      importPreview.value = null
      importResult.value = data
      zipFile.value = null
      directFiles.value = []
      csvFile.value = null
      notify(`导入完成：新增 ${data.created_count} 张，复用 ${data.reused_count} 张`)
      await Promise.all([loadDatasets(true), loadImages(1)])
    }
  } catch (err) {
    importError.value = err.response?.data?.detail || err.message || '导入失败，请检查文件格式'
  } finally {
    previewing.value = false
    importing.value = false
  }
}

function openTemplateDialog(tpl = null) {
  editingTemplate.value = tpl
  templateDialog.value = true
}

async function saveTemplate(payload) {
  if (!selectedDatasetId.value) return
  savingTemplate.value = true
  try {
    if (editingTemplate.value) {
      await axios.put('/api/annotation/annotation-template/', {
        template_id: editingTemplate.value.id,
        question: payload.question,
        options: payload.options,
        config: payload.config,
      })
      notify('标注模板已更新')
    } else {
      await axios.post('/api/annotation/annotation-template/', {
        dataset_id: selectedDatasetId.value,
        annotation_type: payload.annotation_type,
        question: payload.question,
        options: payload.options,
        config: payload.config,
      })
      notify('标注模板已添加')
    }
    templateDialog.value = false
    await Promise.all([loadDatasets(true), loadTemplates()])
  } catch (err) {
    const d = err.response?.data
    notify(d?.detail || (Array.isArray(d) ? d.join('，') : '保存模板失败'), 'error')
  } finally {
    savingTemplate.value = false
  }
}

async function applyPreset(preset) {
  if (!selectedDatasetId.value || applyingPreset.value) return
  applyingPreset.value = true
  try {
    for (const item of preset.templates) {
      await axios.post('/api/annotation/annotation-template/', {
        dataset_id: selectedDatasetId.value,
        annotation_type: item.annotation_type,
        question: item.question,
        options: item.options || [],
        config: item.config || {},
      })
    }
    notify(`已套用预设「${preset.title}」（共添加 ${preset.templates.length} 题）`)
    await Promise.all([loadDatasets(true), loadTemplates()])
  } catch (err) {
    const d = err.response?.data
    notify(d?.detail || (Array.isArray(d) ? d.join('，') : '套用预设失败'), 'error')
  } finally {
    applyingPreset.value = false
  }
}

async function deleteTemplate(tpl) {
  const ok = await confirmAction({
    title: '停用此标注模板？',
    description: `题目「${tpl.question}」停用后不再用于新任务，已发布的历史任务不受影响。`,
    confirmLabel: '确认停用',
    tone: 'error',
  })
  if (!ok) return
  try {
    await axios.delete(`/api/annotation/annotation-template/${tpl.id}/`)
    notify('模板已停用')
    await Promise.all([loadDatasets(true), loadTemplates()])
  } catch (err) {
    notify(err.response?.data?.detail || '停用模板失败', 'error')
  }
}

function exportDataset(kind) {
  if (!selectedDatasetId.value) return
  exporting.value[kind] = true
  const onDone = () => {
    exporting.value[kind] = false
    notify(kind === 'annotations' ? '标注结果导出已开始' : '原图打包导出已开始')
  }
  const onErr = (err) => {
    exporting.value[kind] = false
    notify(err?.response?.data?.detail || '暂无可导出的数据', 'error')
  }
  if (kind === 'annotations') {
    adminStore.exportDatasetImagesAnnotation(selectedDatasetId.value, null, onDone, onErr)
  } else {
    adminStore.exportDatasetImages(selectedDatasetId.value, null, onDone, onErr)
  }
}

onMounted(() => loadDatasets(false))
onBeforeUnmount(() => window.clearTimeout(searchTimer))
</script>

<style scoped>
.primary-cta {
  box-shadow: 0 6px 16px -6px rgba(37, 83, 184, 0.45);
}

.dataset-rail {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(min(100%, 250px), 1fr));
  gap: 14px;
}

.dataset-card {
  padding: 16px;
  cursor: pointer;
  display: flex;
  flex-direction: column;
  gap: 6px;
  transition: transform 0.18s ease, border-color 0.18s ease, box-shadow 0.18s ease;
}

.dataset-card:hover {
  transform: translateY(-2px);
  border-color: var(--workspace-border-strong);
  box-shadow: var(--workspace-shadow-hover) !important;
}

.dataset-card--active {
  border-color: var(--workspace-accent) !important;
  background: linear-gradient(180deg, #f7faff 0%, #ffffff 100%) !important;
  box-shadow: 0 0 0 2px rgba(37, 83, 184, 0.14), var(--workspace-shadow) !important;
}

.dataset-card-top {
  display: flex;
  align-items: center;
  justify-content: space-between;
}

.dataset-icon {
  display: grid;
  place-items: center;
  width: 34px;
  height: 34px;
  border-radius: 10px;
  background: var(--workspace-accent-soft);
  color: var(--workspace-accent);
}

.dataset-name {
  font-size: 0.98rem;
  font-weight: 700;
  color: var(--workspace-ink);
  margin-top: 4px;
  overflow-wrap: anywhere;
}

.dataset-desc {
  font-size: 0.8rem;
  color: var(--workspace-muted);
  display: -webkit-box;
  -webkit-line-clamp: 2;
  -webkit-box-orient: vertical;
  overflow: hidden;
}

.dataset-meta {
  display: flex;
  gap: 14px;
  margin-top: auto;
  padding-top: 8px;
  font-size: 0.78rem;
  color: var(--workspace-muted);
  font-variant-numeric: tabular-nums;
}

.dataset-meta span {
  display: inline-flex;
  align-items: center;
  gap: 4px;
}

.dataset-detail-header {
  display: flex;
  align-items: flex-end;
  justify-content: space-between;
  flex-wrap: wrap;
  gap: 12px 20px;
  padding: 18px 22px 0;
  border-bottom: 1px solid var(--workspace-border);
}

.dataset-detail-header h2 {
  font-size: 1.15rem;
  font-weight: 700;
  color: var(--workspace-ink);
}

.tab-body {
  padding: clamp(16px, 2.2vw, 24px);
}

.samples-toolbar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  flex-wrap: wrap;
  gap: 12px;
  margin-bottom: 16px;
}

.samples-toolbar-actions {
  display: flex;
  align-items: center;
  gap: 10px;
  flex: 0 1 360px;
  min-width: 0;
  justify-content: flex-end;
}

.samples-search {
  flex: 1 1 220px;
  min-width: 0;
}

.sample-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(min(100%, 220px), 1fr));
  gap: 14px;
}

.sample-tile {
  border: 1px solid var(--workspace-border);
  border-radius: 12px;
  overflow: hidden;
  background: #ffffff;
  cursor: pointer;
  transition: transform 0.18s ease, border-color 0.18s ease, box-shadow 0.18s ease;
}

.sample-tile:hover {
  transform: translateY(-2px);
  border-color: var(--workspace-border-strong);
  box-shadow: var(--workspace-shadow-hover);
}

.sample-thumb {
  position: relative;
  background: #edf2f9;
}

.thumb-placeholder {
  display: grid;
  place-items: center;
  height: 100%;
  background: #edf2f9;
  color: var(--workspace-muted);
}

.sample-id-badge {
  position: absolute;
  top: 8px;
  left: 8px;
  padding: 2px 7px;
  border-radius: 6px;
  background: rgba(15, 23, 42, 0.7);
  color: white;
  font-size: 0.72rem;
  font-weight: 600;
}

.sample-info {
  padding: 10px 12px;
}

.sample-name {
  font-size: 0.85rem;
  font-weight: 650;
  color: var(--workspace-ink);
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.sample-specs {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
  margin-top: 4px;
  font-size: 0.74rem;
  color: var(--workspace-muted);
}

.sample-meta-chips {
  display: flex;
  flex-wrap: wrap;
  gap: 4px;
  margin-top: 8px;
}

.meta-chip {
  font-size: 0.7rem;
  padding: 2px 6px;
  border-radius: 6px;
  background: #f1f5f9;
  color: #334155;
  max-width: 100%;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.meta-chip--more {
  background: var(--workspace-accent-soft);
  color: var(--workspace-accent);
  font-weight: 600;
}

.empty-tab-state {
  text-align: center;
  padding: 40px 16px;
  color: var(--workspace-muted);
}

.import-layout {
  display: grid;
  grid-template-columns: minmax(0, 1.35fr) minmax(260px, 0.85fr);
  gap: 22px;
  align-items: start;
}

.import-box {
  padding: 18px;
  border-radius: 12px;
  background: #f8fafd;
  border: 1px dashed rgba(37, 83, 184, 0.28);
}

.format-guide {
  padding: 18px;
  border-radius: 14px;
  background: #f8fafc;
  border: 1px solid var(--workspace-border);
}

.format-guide h4 {
  display: flex;
  align-items: center;
  font-size: 0.92rem;
  font-weight: 700;
  color: var(--workspace-ink);
  margin-bottom: 10px;
}

.format-tree {
  padding: 12px;
  border-radius: 10px;
  background: #0f172a;
  color: #e2e8f0;
  font-size: 0.78rem;
  line-height: 1.55;
  overflow-x: auto;
  margin-bottom: 12px;
}

.guide-list {
  padding-left: 16px;
  display: grid;
  gap: 8px;
  font-size: 0.82rem;
  color: #475569;
  line-height: 1.55;
}

.result-panel {
  padding: 14px 16px;
  border-radius: 12px;
  background: #f8fafd;
  border: 1px solid var(--workspace-border);
}

.preview-table-wrap {
  overflow-x: auto;
}

.mini-preview-table {
  width: 100%;
  border-collapse: collapse;
  font-size: 0.8rem;
}

.mini-preview-table th,
.mini-preview-table td {
  text-align: left;
  padding: 6px 8px;
  border-bottom: 1px solid var(--workspace-border);
}

.template-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(min(100%, 320px), 1fr));
  gap: 14px;
}

.template-card {
  padding: 16px;
  border-radius: 12px;
  background: #f8fafd;
  border: 1px solid var(--workspace-border);
}

.template-question {
  font-size: 0.95rem;
  font-weight: 700;
  color: var(--workspace-ink);
}

.export-cards {
  display: grid;
  gap: 12px;
}

.export-row {
  display: flex;
  align-items: center;
  justify-content: space-between;
  flex-wrap: wrap;
  gap: 14px;
  padding: 16px 18px;
  border-radius: 12px;
  background: #f8fafd;
  border: 1px solid var(--workspace-border);
}

.export-icon {
  display: grid;
  place-items: center;
  width: 42px;
  height: 42px;
  border-radius: 10px;
  background: var(--workspace-accent-soft);
}

.dialog-title {
  font-size: 1.05rem;
  font-weight: 700;
  padding: 16px 20px;
  border-bottom: 1px solid var(--workspace-border);
}

.sample-modal-grid {
  display: grid;
  grid-template-columns: minmax(0, 1.2fr) minmax(0, 1fr);
  gap: 20px;
  align-items: start;
}

.sample-modal-img {
  background: #0f172a;
  border-radius: 12px;
  padding: 10px;
}

.detail-kv {
  display: grid;
  gap: 8px;
}

.detail-kv > div {
  padding: 8px 12px;
  border-radius: 8px;
  background: #f8fafc;
  border: 1px solid var(--workspace-border);
}

.detail-kv dt {
  font-size: 0.74rem;
  color: var(--workspace-muted);
}

.detail-kv dd {
  font-size: 0.88rem;
  font-weight: 600;
  color: var(--workspace-ink);
  overflow-wrap: anywhere;
}

.rating-cfg-grid {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 10px;
}

@media (max-width: 860px) {
  .import-layout,
  .sample-modal-grid {
    grid-template-columns: minmax(0, 1fr);
  }
}
</style>
