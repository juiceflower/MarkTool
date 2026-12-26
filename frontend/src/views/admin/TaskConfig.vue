<template>
    <div class="workspace-page task-config">
        <v-breadcrumbs :items="breadcrumbs" class="pa-0 mb-4">
            <template #divider>
                <v-icon>mdi-chevron-right</v-icon>
            </template>
        </v-breadcrumbs>

        <div class="workspace-heading align-center">
            <div>
                <h1>任务配置</h1>
                <p v-if="taskInfo.name">{{ taskInfo.name }}</p>
            </div>
            <v-btn variant="outlined" prepend-icon="mdi-arrow-left" @click="goBack">
                返回
            </v-btn>
        </div>

        <!-- 任务基本信息（只读） -->
        <v-card flat class="workspace-panel mb-5">
            <v-card-title class="config-card-title">
                <v-icon size="20" color="primary">mdi-information-outline</v-icon>
                任务基本信息
            </v-card-title>
            <v-card-text class="pa-5">
                <dl class="meta-grid">
                    <div class="meta-item">
                        <dt>任务名称</dt>
                        <dd>{{ taskInfo.name || '—' }}</dd>
                    </div>
                    <div class="meta-item">
                        <dt>数据集</dt>
                        <dd>{{ taskInfo.dataset?.name || '未设置' }}</dd>
                    </div>
                    <div class="meta-item">
                        <dt>样本类型</dt>
                        <dd>
                            <v-chip size="small" color="primary" variant="tonal">
                                {{ isPairTask ? '成对偏好比较' : '单图标注' }}
                            </v-chip>
                        </dd>
                    </div>
                    <div class="meta-item">
                        <dt>任务状态</dt>
                        <dd>
                            <v-chip size="small" :color="getStatusColor(taskInfo.status)" variant="tonal">
                                {{ getStatusText(taskInfo.status) }}
                            </v-chip>
                        </dd>
                    </div>
                    <div class="meta-item">
                        <dt>创建时间</dt>
                        <dd>{{ formatDate(taskInfo.created_at) }}</dd>
                    </div>
                    <div class="meta-item meta-item--full">
                        <dt>任务描述</dt>
                        <dd>{{ taskInfo.description || '无描述' }}</dd>
                    </div>
                </dl>
            </v-card-text>
        </v-card>

        <!-- 可配置参数 -->
        <v-card flat class="workspace-panel mb-5">
            <v-card-title class="config-card-title">
                <v-icon size="20" color="primary">mdi-cog-outline</v-icon>
                配置参数
            </v-card-title>
            <v-card-text class="pa-5">
                <v-form ref="configForm" v-model="formValid">
                    <v-row>
                        <v-col cols="12" md="4">
                            <v-select
                                v-model="configData.category_id"
                                :items="categories"
                                item-title="name"
                                item-value="id"
                                label="任务分类"
                                variant="outlined"
                                density="compact"
                                :disabled="!canEditCategory"
                                :rules="categoryRules"
                                clearable
                                hide-details="auto"
                            >
                                <template #item="{ props, item }">
                                    <v-list-item v-bind="props">
                                        <template #prepend>
                                            <v-icon>{{ item.raw.icon || 'mdi-tag' }}</v-icon>
                                        </template>
                                    </v-list-item>
                                </template>
                            </v-select>
                            <v-chip v-if="!canEditCategory" size="x-small" color="warning" variant="tonal" class="mt-2">
                                仅 PENDING 状态可修改
                            </v-chip>
                        </v-col>

                        <v-col cols="12" md="4">
                            <v-text-field
                                v-model.number="configData.image_count"
                                :label="sampleCountLabel"
                                type="number"
                                variant="outlined"
                                density="compact"
                                :disabled="!canEditImageCount"
                                :rules="imageCountRules"
                                min="1"
                                hide-details="auto"
                            />
                            <v-chip v-if="!canEditImageCount" size="x-small" color="warning" variant="tonal" class="mt-2">
                                仅 PENDING 状态可修改
                            </v-chip>
                        </v-col>

                        <v-col cols="12" md="4">
                            <v-text-field
                                v-model.number="configData.annotator_count"
                                label="标注人数"
                                type="number"
                                variant="outlined"
                                density="compact"
                                :disabled="!canEditAnnotatorCount"
                                :rules="annotatorCountRules"
                                min="1"
                                hide-details="auto"
                            />
                            <v-chip v-if="!canEditAnnotatorCount" size="x-small" color="info" variant="tonal" class="mt-2">
                                PENDING / READY 状态可修改
                            </v-chip>
                        </v-col>
                    </v-row>

                    <v-alert type="info" variant="tonal" density="compact" class="mt-4">
                        <strong>配置说明：</strong>
                        <ul class="mt-1 pl-4">
                            <li>分类、{{ sampleCountLabel }}、标注人数三个参数至少需要设置一个</li>
                            <li>分类和{{ sampleCountLabel }}只能在 PENDING 状态时修改</li>
                            <li>标注人数可以在 PENDING 或 READY 状态时修改</li>
                        </ul>
                    </v-alert>

                    <div class="d-flex justify-end ga-3 mt-5">
                        <v-btn variant="outlined" @click="goBack">取消</v-btn>
                        <v-btn
                            color="primary"
                            variant="flat"
                            :loading="saving"
                            :disabled="!formValid || !hasChanges"
                            @click="saveConfig"
                        >
                            保存配置
                        </v-btn>
                    </div>
                </v-form>
            </v-card-text>
        </v-card>

        <!-- 标注模板预览 -->
        <v-card flat class="workspace-panel">
            <v-card-title class="config-card-title">
                <v-icon size="20" color="primary">mdi-format-list-checks</v-icon>
                标注模板预览
                <v-chip size="x-small" color="secondary" variant="tonal" class="ml-2">
                    共 {{ taskTemplates.length }} 题
                </v-chip>
            </v-card-title>
            <v-card-text class="pa-5">
                <div v-if="taskTemplates.length" class="template-preview-list">
                    <div v-for="(tpl, idx) in taskTemplates" :key="tpl.id || idx" class="template-preview-item">
                        <div class="d-flex align-center justify-space-between ga-2 flex-wrap">
                            <strong>{{ idx + 1 }}. {{ tpl.question }}</strong>
                            <v-chip size="x-small" color="primary" variant="tonal">
                                {{ templateTypeName(tpl.annotation_type) }}
                            </v-chip>
                        </div>
                        <p v-if="tpl.config?.instructions" class="text-body-2 text-medium-emphasis mt-1">
                            {{ tpl.config.instructions }}
                        </p>
                        <div v-if="tpl.options?.length" class="d-flex flex-wrap ga-1 mt-2">
                            <v-chip v-for="opt in tpl.options" :key="opt" size="x-small" variant="outlined">
                                {{ opt }}
                            </v-chip>
                        </div>
                        <div v-else-if="tpl.annotation_type === 'RATING' && tpl.config" class="text-caption text-medium-emphasis mt-2">
                            <template v-if="tpl.config.mode === 'custom'">
                                自定义连续分数：{{ tpl.config.min }} – {{ tpl.config.max }}（最多 {{ tpl.config.precision ?? 2 }} 位小数{{ tpl.config.step ? ` · 步长 ${tpl.config.step}` : '' }}）
                            </template>
                            <template v-else-if="tpl.config.mode === 'integer'">
                                整数档位：{{ tpl.config.min }} – {{ tpl.config.max }}（步长 {{ tpl.config.step ?? 1 }}）
                            </template>
                            <template v-else>
                                评分范围：{{ tpl.config.min }} – {{ tpl.config.max }}（步长 {{ tpl.config.step }}）
                            </template>
                        </div>
                        <div v-else-if="tpl.annotation_type === 'BBOX'" class="text-caption text-medium-emphasis mt-2">
                            矩形画框 · {{ tpl.config?.labels?.length ? `类别：${tpl.config.labels.join('、')}` : '通用框' }} · 最多 {{ tpl.config?.max_boxes ?? 10 }} 框
                        </div>
                        <div v-else-if="tpl.annotation_type === 'PREFERENCE'" class="text-caption text-medium-emphasis mt-2">
                            固定选项：偏好左图 / 偏好右图{{ tpl.config?.allow_tie === false ? '' : ' / 平局' }}{{ tpl.config?.allow_skip === false ? '' : ' / 跳过' }}
                        </div>
                    </div>
                </div>
                <div v-else class="text-medium-emphasis text-body-2">
                    当前数据集尚未配置适用于该任务类型的标注模板，可前往「图片与数据集 → 数据集管理」中配置。
                </div>
            </v-card-text>
        </v-card>

        <v-snackbar v-model="successSnackbar" color="success" :timeout="3000">
            {{ successMessage }}
        </v-snackbar>

        <v-snackbar v-model="errorSnackbar" color="error" :timeout="5000">
            {{ errorMessage }}
        </v-snackbar>
    </div>
</template>

<script>
import axios from 'axios'
import { useAdminStore } from '@/stores/admin.js'
import { getStatusText, getStatusColor } from '@/utils/taskStatus'

const TEMPLATE_TYPE_NAMES = {
    SINGLE: '单选分类',
    MULTI: '多选标签',
    QA: '文本输入',
    RATING: '数值评分',
    POINT: '坐标点标记',
    BBOX: '矩形画框',
    PREFERENCE: '成对偏好',
}

export default {
    name: 'TaskConfig',
    props: {
        id: {
            type: String,
            required: true,
        },
        taskData: {
            type: Object,
            default: null,
        },
    },
    data() {
        return {
            taskInfo: {},
            configData: {
                category_id: null,
                image_count: null,
                annotator_count: null,
            },
            originalConfig: {},
            categories: [],
            formValid: false,
            saving: false,
            successSnackbar: false,
            successMessage: '',
            errorSnackbar: false,
            errorMessage: '',
            categoryRules: [],
            annotatorCountRules: [
                v => {
                    if (v === null || v === undefined || v === '') return true
                    return (Number.isInteger(v) && v > 0) || '标注人数必须是大于 0 的整数'
                },
            ],
        }
    },
    computed: {
        isPairTask() {
            return this.taskInfo.sample_type === 'PAIR'
        },
        sampleCountLabel() {
            return this.isPairTask ? '图片对数' : '标注图片数'
        },
        imageCountRules() {
            const label = this.sampleCountLabel
            return [
                v => {
                    if (v === null || v === undefined || v === '') return true
                    return (Number.isInteger(v) && v > 0) || `${label}必须是大于 0 的整数`
                },
            ]
        },
        taskTemplates() {
            return Array.isArray(this.taskInfo.templates) ? this.taskInfo.templates : []
        },
        breadcrumbs() {
            return [
                { title: '任务管理', to: '/admin/taskManage' },
                { title: this.taskInfo.name || '任务配置', disabled: true },
            ]
        },
        canEditCategory() {
            return this.taskInfo.status === 'PENDING'
        },
        canEditImageCount() {
            return this.taskInfo.status === 'PENDING'
        },
        canEditAnnotatorCount() {
            return this.taskInfo.status === 'PENDING' || this.taskInfo.status === 'READY'
        },
        hasChanges() {
            return JSON.stringify(this.configData) !== JSON.stringify(this.originalConfig)
        },
    },
    mounted() {
        this.initializeTaskInfo()
        this.loadCategories()
    },
    methods: {
        async initializeTaskInfo() {
            try {
                const { data } = await axios.get('/api/annotation/annotation-task/', {
                    params: { task_id: this.$route.params.id },
                })
                this.taskInfo = data
                this.configData = {
                    category_id: data.category?.id ?? null,
                    image_count: data.image_count ?? null,
                    annotator_count: data.annotator_count ?? null,
                }
                this.originalConfig = { ...this.configData }
            } catch {
                this.showError('任务信息加载失败，请重试。')
            }
        },
        loadCategories() {
            const adminStore = useAdminStore()
            adminStore.getCategories(
                (data) => {
                    this.categories = data
                },
                (error) => {
                    console.error('加载分类失败:', error)
                    this.showError('加载分类列表失败')
                }
            )
        },
        async saveConfig() {
            if (!this.$refs.configForm.validate()) return
            const { category_id, image_count, annotator_count } = this.configData
            if (!category_id && !image_count && !annotator_count) {
                this.showError(`分类、${this.sampleCountLabel}、标注人数至少需要设置一个`)
                return
            }
            this.saving = true
            try {
                const adminStore = useAdminStore()
                const params = { task_id: this.taskInfo.id }
                if (category_id) params.category_id = category_id
                if (image_count) params.image_count = image_count
                if (annotator_count) params.annotator_count = annotator_count

                await adminStore.updateAnnotationTask(
                    params,
                    () => {
                        this.originalConfig = { ...this.configData }
                        this.showSuccess('任务配置已保存')
                        this.initializeTaskInfo()
                    },
                    (error) => {
                        console.error('保存配置失败:', error)
                        this.showError('保存配置失败：' + (error.message || '未知错误'))
                    }
                )
            } catch (error) {
                console.error('保存配置失败:', error)
                this.showError('保存配置失败')
            } finally {
                this.saving = false
            }
        },
        goBack() {
            this.$router.push({ name: 'taskManage' })
        },
        formatDate(dateString) {
            if (!dateString) return '未知'
            return new Date(dateString).toLocaleString('zh-CN')
        },
        templateTypeName(type) {
            return TEMPLATE_TYPE_NAMES[type] || type
        },
        showSuccess(message) {
            this.successMessage = message
            this.successSnackbar = true
        },
        showError(message) {
            this.errorMessage = message
            this.errorSnackbar = true
        },
        getStatusText,
        getStatusColor,
    },
}
</script>

<style scoped>
.task-config :deep(.v-breadcrumbs) { flex-wrap: wrap; }
.task-config { max-width: min(100%, 1120px); }

.config-card-title {
    display: flex;
    align-items: center;
    gap: 8px;
    padding: 14px 20px;
    border-bottom: 1px solid var(--workspace-border);
    font-size: 1rem;
    font-weight: 700;
    color: var(--workspace-ink);
}

.meta-grid {
    display: grid;
    grid-template-columns: repeat(auto-fill, minmax(min(100%, 220px), 1fr));
    gap: 12px 16px;
}

.meta-item {
    padding: 10px 14px;
    border-radius: 10px;
    background: #f7f9fc;
    border: 1px solid var(--workspace-border);
}

.meta-item--full {
    grid-column: 1 / -1;
}

.meta-item dt {
    font-size: 0.78rem;
    color: var(--workspace-muted);
    margin-bottom: 4px;
}

.meta-item dd {
    font-size: 0.94rem;
    font-weight: 600;
    color: var(--workspace-ink);
    overflow-wrap: anywhere;
}

.template-preview-list {
    display: grid;
    gap: 10px;
}

.template-preview-item {
    padding: 12px 14px;
    border-radius: 10px;
    background: #f7f9fc;
    border: 1px solid var(--workspace-border);
}
</style>
