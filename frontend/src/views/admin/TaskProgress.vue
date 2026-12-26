<template>
    <div :class="embedded ? 'progress-page progress-page--embedded' : 'workspace-page progress-page'">
        <header v-if="!embedded" class="workspace-heading">
            <div>
                <v-btn class="ml-n4 mb-1" prepend-icon="mdi-arrow-left" variant="text" @click="goBack">标注任务</v-btn>
                <h1>{{ taskInfo.name || '任务详情' }}</h1>
                <p v-if="taskInfo.id">
                    {{ [taskInfo.dataset?.name, taskInfo.category?.name, formatDate(taskInfo.created_at)].filter(Boolean).join(' · ') }}
                </p>
            </div>
            <div v-if="taskInfo.id" class="progress-links">
                <v-chip :color="getStatusColor(taskInfo.status)" variant="tonal">{{ getStatusText(taskInfo.status) }}</v-chip>
                <v-chip v-if="taskInfo.round_number" color="primary" variant="tonal">第 {{ taskInfo.round_number }} 轮复标</v-chip>
                <v-btn v-if="taskInfo.parent_task_id || ['COMPLETED', 'REVIEWED'].includes(taskInfo.status)"
                    :to="{ name: 'taskQuality', params: { id: taskInfo.parent_task_id || taskInfo.id } }"
                    color="primary" prepend-icon="mdi-chart-box-outline">
                    {{ taskInfo.parent_task_id ? '查看原任务质检' : '按题型质检' }}
                </v-btn>
            </div>
        </header>

        <div v-if="taskInfo.status !== 'REVIEWED'" class="progress-metrics">
            <div v-for="metric in [
                { label: '总样本数', value: progressData.total_images, icon: 'mdi-image-multiple-outline' },
                { label: '已完成样本', value: progressData.completed_images, icon: 'mdi-check-circle-outline' },
                { label: '标注者数量', value: annotatorProgress.length, icon: 'mdi-account-group-outline' },
                { label: '总体进度', value: overallProgress + '%', icon: 'mdi-chart-line' }
            ]" :key="metric.label" class="workspace-panel progress-metric">
                <span><v-icon size="17" :icon="metric.icon" />{{ metric.label }}</span>
                <strong>{{ metric.value }}</strong>
                <v-progress-linear v-if="metric.label === '总体进度'" :model-value="overallProgress"
                    color="primary" height="5" rounded />
            </div>
        </div>

        <div class="progress-container">
            <!-- 用户进度详情 - 只在非已审核状态下显示 -->
            <v-card v-if="annotatorProgress.length > 0 && taskInfo.status !== 'REVIEWED'" class="mb-5 workspace-panel" flat>
                <v-card-title class="progress-section-title">
                    <v-icon class="mr-2">mdi-account-group</v-icon>
                    用户进度详情
                </v-card-title>
                <v-card-text class="pa-0">
                    <v-data-table
                        :headers="userProgressHeaders"
                        :items="formattedUserProgress"
                        :items-per-page="10"
                        class="elevation-0"
                    >
                        <template v-slot:item.user.username="{ item }">
                            <div class="d-flex align-center">
                                <v-avatar size="32" color="primary" class="mr-3">
                                    <span class="text-white text-caption">{{ item.user.username.charAt(0).toUpperCase() }}</span>
                                </v-avatar>
                                <span class="font-weight-medium">{{ item.user.username }}</span>
                            </div>
                        </template>
                        
                        <template v-slot:item.status="{ item }">
                            <v-chip
                                :color="getUserTaskStatusColor(item.status)"
                                size="small"
                                variant="flat"
                            >
                                {{ getUserTaskStatusText(item.status) }}
                            </v-chip>
                        </template>
                        
                        <template v-slot:item.progress="{ item }">
                            <div class="d-flex align-center">
                                <v-progress-linear
                                    :model-value="item.progress_percentage"
                                    height="8"
                                    :color="item.progress_percentage === 100 ? 'success' : 'primary'"
                                    rounded
                                    class="mr-3"
                                    style="min-width: 100px;"
                                ></v-progress-linear>
                                <span class="text-caption font-weight-medium">{{ item.progress_percentage }}%</span>
                            </div>
                        </template>
                        
                        <template v-slot:item.images="{ item }">
                            <span class="font-weight-medium">{{ item.completed_images }}/{{ item.total_images }}</span>
                        </template>

                        <template v-slot:item.gold_qc="{ item }">
                            <div class="d-flex align-center ga-1 flex-wrap">
                                <v-chip
                                    v-if="item.gold_qc?.gold_total > 0"
                                    size="x-small"
                                    :color="item.gold_qc.status === 'PASS' ? 'success' : item.gold_qc.status === 'WARN' ? 'warning' : item.gold_qc.status === 'FAIL' ? 'error' : 'secondary'"
                                    variant="tonal"
                                >
                                    {{ item.gold_qc.pass_rate != null ? `${Math.round(item.gold_qc.pass_rate * 100)}% (${item.gold_qc.gold_passed}/${item.gold_qc.gold_answered})` : `待作答 (0/${item.gold_qc.gold_total})` }}
                                </v-chip>
                                <span v-else class="text-caption text-medium-emphasis">—</span>
                                <v-chip v-if="item.is_excluded" size="x-small" color="error" variant="flat">已屏蔽</v-chip>
                            </div>
                        </template>
                        
                        <template v-slot:item.assigned_at="{ item }">
                            <span class="text-caption">{{ formatDate(item.assigned_at) }}</span>
                        </template>
                    </v-data-table>
                </v-card-text>
            </v-card>

            <!-- 自动审核结果 - 如果有审核结果则显示 -->
            <AutoReviewResult 
                v-if="persistentAutoReviewResult"
                :review-result="persistentAutoReviewResult"
                @close="closePersistentAutoReviewResult"
            />

            <!-- 任务图片详细列表 - 只在已完成或已审核状态下显示 -->
            <v-card v-if="taskInfo.status === 'COMPLETED' || taskInfo.status === 'REVIEWED'" class="mb-5 workspace-panel" flat>
                <v-card-title class="progress-section-title review-heading">
                    <span ref="sampleListHeading" tabindex="-1"><v-icon class="mr-2">mdi-image-multiple</v-icon>任务样本</span>
                    <div class="review-controls">
                        <v-chip color="secondary" variant="tonal" size="small">
                            共 {{ taskImages.length }} {{ taskInfo.sample_type === 'PAIR' ? '个图片对' : '张图片' }}
                        </v-chip>
                        <!-- 操作按钮 - 只在非已审核状态下显示 -->
                        <div v-if="taskInfo.status !== 'REVIEWED'" class="review-controls">
                            <v-btn
                                color="primary"
                                variant="tonal"
                                size="small"
                                prepend-icon="mdi-auto-fix"
                                v-if="taskInfo.sample_type !== 'PAIR'"
                                @click="showAutoReviewDialog = true"
                                :disabled="loading"
                            >
                                自动审核
                            </v-btn>
                            <v-btn
                                color="primary"
                                variant="flat"
                                size="small"
                                prepend-icon="mdi-check-circle"
                                @click="showSubmitDialog = true"
                                :disabled="loading"
                            >
                                完成审核
                            </v-btn>
                        </div>
                    </div>
                </v-card-title>
                <v-card-text class="pa-0">
                    <!-- 空状态提示 -->
                    <div v-if="taskImages.length === 0 && !loadingImages" class="text-center pa-8">
                        <v-icon size="80" color="grey-lighten-1" class="mb-4">mdi-image-off</v-icon>
                        <div class="text-h6 text-grey-darken-1 mb-2">任务图片均不符合审核</div>
                        <div class="text-body-2 text-grey">所有图片都已在审核过程中被移除</div>
                    </div>
                    
                    <!-- 图片列表 -->
                    <v-data-table
                        v-else
                        :headers="imageHeaders"
                        :mobile-breakpoint="600"
                        density="comfortable"
                        :items="taskImages"
                        :loading="loadingImages"
                        item-value="id"
                        class="sample-table elevation-0"
                    >
                        <template #item.file="{ item }">
                            <div class="sample-summary">
                                <PairImages v-if="item.sides" :sides="item.sides" :height="60" class="sample-pair" />
                                <v-avatar v-else size="60">
                                    <v-img
                                        :src="getImageUrl(item.file_url) || '/placeholder-image.jpg'"
                                        :alt="item.original_name || '未知图片'"
                                        cover
                                    ></v-img>
                                </v-avatar>
                                <div>
                                    <div class="font-weight-medium sample-filename">{{ item.original_name || '未知图片' }}</div>
                                    <div class="text-caption text-grey">{{ item.rejected ? '已排除' : item.sides ? '' : formatFileSize(item.size_bytes) }}</div>
                                </div>
                            </div>
                        </template>
                        
                        <template #item.dimensions="{ item }">
                            <span v-if="!item.sides" class="font-weight-medium">{{ item.width }} × {{ item.height }}</span>
                            <span v-else>—</span>
                        </template>
                        
                        <template #item.annotations_count="{ item }">
                            <div v-if="item.loading" class="d-flex align-center">
                                <v-progress-circular
                                    size="16"
                                    width="2"
                                    indeterminate
                                    color="primary"
                                ></v-progress-circular>
                                <span class="ml-2 text-caption">加载中...</span>
                            </div>
                            <v-chip
                                v-else
                                :color="getAnnotationCountColor(item.annotationCount || item.annotations_count)"
                                size="small"
                                variant="flat"
                            >
                                {{ item.annotationCount || item.annotations_count || 0 }} 个标注
                            </v-chip>
                        </template>
                        
                        <template #item.actions="{ item }">
                            <div class="row-actions">
                                <v-btn
                                    :color="selectedImageAnnotations?.originalImage?.id === item.id ? 'success' : 'primary'"
                                    :variant="selectedImageAnnotations?.originalImage?.id === item.id ? 'flat' : 'tonal'"
                                    size="small"
                                    :prepend-icon="selectedImageAnnotations?.originalImage?.id === item.id ? 'mdi-eye-check-outline' : 'mdi-eye-outline'"
                                    :loading="loadingAnnotationId === item.id"
                                    :disabled="loadingAnnotationId !== null && loadingAnnotationId !== item.id"
                                    @click="viewImageAnnotations(item)">
                                    {{ selectedImageAnnotations?.originalImage?.id === item.id ? '正在查看' : '查看标注' }}
                                </v-btn>
                                <v-menu v-if="taskInfo.status !== 'REVIEWED'">
                                    <template #activator="{ props }">
                                        <v-btn v-bind="props" icon="mdi-dots-horizontal" variant="text"
                                            size="small" :aria-label="'样本 #' + item.id + ' 的更多操作'" />
                                    </template>
                                    <v-list density="compact">
                                        <v-list-item v-if="item.rejected" title="恢复图片对"
                                            prepend-icon="mdi-restore" @click="restorePair(item)" />
                                        <v-list-item v-else title="审核不通过" base-color="error"
                                            prepend-icon="mdi-close-circle-outline" @click="rejectImageAnnotation(item)" />
                                    </v-list>
                                </v-menu>
                            </div>
                        </template>
                    </v-data-table>
                </v-card-text>
            </v-card>

            <SampleAnnotationInspector
                v-if="selectedImageAnnotations"
                ref="annotationInspectorRef"
                :data="selectedImageAnnotations"
                :sample-index="selectedSampleIndex"
                :total-samples="taskImages.length"
                :loading="loadingAnnotationId !== null"
                @prev="viewImageAnnotations(taskImages[selectedSampleIndex - 1])"
                @next="viewImageAnnotations(taskImages[selectedSampleIndex + 1])"
                @close="closeAnnotationInspector"
            />

            </div>

        <!-- 成功提示 -->
        <v-snackbar
            v-model="successSnackbar"
            color="success"
            timeout="3000"
            top
        >
            {{ successMessage }}
            <template v-slot:actions>
                <v-btn
                    color="white"
                    variant="text"
                    @click="successSnackbar = false"
                >
                    关闭
                </v-btn>
            </template>
        </v-snackbar>

        <!-- 错误提示 -->
        <v-snackbar
            v-model="errorSnackbar"
            color="error"
            timeout="5000"
            top
        >
            {{ errorMessage }}
            <template v-slot:actions>
                <v-btn
                    color="white"
                    variant="text"
                    @click="errorSnackbar = false"
                >
                    关闭
                </v-btn>
            </template>
        </v-snackbar>

        <!-- 自动审核对话框 -->
        <ActionDialog v-model="showAutoReviewDialog" title="运行单选自动审核？"
            description="按单选题的现有一致性规则检查样本。"
            confirm-label="开始审核" :busy="autoReviewLoading" @confirm="performAutoReview">
            <v-checkbox v-model="autoReviewDeleteUnqualified" label="从任务中移除未通过的样本"
                density="compact" hide-details :disabled="autoReviewLoading" />
        </ActionDialog>

        <ActionDialog v-model="showSubmitDialog" title="完成任务审核？"
            description="确认后，保留的样本会进入已审核结果，并更新标注者统计。"
            confirm-label="确认完成" :busy="submitLoading" @confirm="submitTask" />

        <ActionDialog v-model="showRejectDialog" title="排除此样本？"
            :description="`将「${currentRejectImage?.original_name || currentRejectImage?.filename || '当前样本'}」从审核通过的样本中排除，已提交答案会保留。`"
            confirm-label="确认排除" tone="error" :busy="rejectLoading" @confirm="confirmRejectImage" />

        <!-- 自动审核结果对话框 -->


        <!-- 图片标注详情对话框 -->


    </div>
</template>

<script>
import { useAdminStore } from '@/stores/admin'
import { getStatusText, getStatusColor } from '@/utils/taskStatus'
import ActionDialog from '@/components/ActionDialog.vue'
import AutoReviewResult from './components/AutoReviewResult.vue'
import PairImages from '@/components/PairImages.vue'
import SampleAnnotationInspector from './components/SampleAnnotationInspector.vue'
import axios from 'axios'
import { displayedPoint } from '@/utils/imageCoordinates'

export default {
    name: 'TaskProgress',
    props: {
        embedded: {
            type: Boolean,
            default: false,
        },
    },
    components: {
        ActionDialog, AutoReviewResult, PairImages, SampleAnnotationInspector
    },
    data() {
        return {
            // 加载状态
            loadingProgress: false,
            loadingImages: false,
            reviewing: false,
            
            // 提示信息
            successSnackbar: false,
            successMessage: '',
            errorSnackbar: false,
            errorMessage: '',
            

            
            // 任务信息
            taskInfo: {},
            
            // 进度数据
            progressData: {
                total_images: 0,
                completed_images: 0,
                pending_images: 0
            },
            
            // 标注者进度数据
            annotatorProgress: [],
            annotatorOptions: [],
            

            
            // 用户进度表格头部
            userProgressHeaders: [
                { title: '用户', key: 'user.username', width: '180px' },
                { title: '状态', key: 'status', width: '110px' },
                { title: '进度', key: 'progress', width: '190px', sortable: false },
                { title: '包内样本', key: 'images', width: '110px' },
                { title: '黄金题 (L1)', key: 'gold_qc', width: '150px', sortable: false },
                { title: '分配时间', key: 'assigned_at', width: '140px' }
            ],

            // 审核相关数据
            taskImages: [],
            showAutoReviewDialog: false,
            showSubmitDialog: false,
            showAutoReviewResultDialog: false,
            loadingAnnotationId: null,
            expandedAnnotators: [],
            annotationResizeObserver: null,
            annotationGeometry: 0,
            showRejectDialog: false,
            autoReviewDeleteUnqualified: true,
            autoReviewLoading: false,
            submitLoading: false,
            rejectLoading: false,
            autoReviewResult: null,
            persistentAutoReviewResult: null, // 持久化的自动审核结果
            selectedImageAnnotations: null,
            currentRejectImage: null,

            // 图片列表表格头部
            imageHeaders: [
                { title: '图片', key: 'file', width: '300px', sortable: false },
                { title: '尺寸', key: 'dimensions', width: '120px' },
                { title: '标注数量', key: 'annotations_count', width: '120px' },
                { title: '操作', key: 'actions', width: '150px', sortable: false }
            ]
        }
    },
    computed: {
        // 总体进度
        overallProgress() {
            if (this.progressData.total_images === 0) return 0
            return Math.round((this.progressData.completed_images / this.progressData.total_images) * 100)
        },
        
        // 已完成进度
        completedProgress() {
            if (this.progressData.total_images === 0) return 0
            return Math.round((this.progressData.completed_images / this.progressData.total_images) * 100)
        },
        
        // 格式化用户进度数据
        formattedUserProgress() {
            return this.annotatorProgress.map(userTask => ({
                ...userTask,
                progress_percentage: userTask.total_images > 0 ? 
                    Math.round((userTask.completed_images / userTask.total_images) * 100) : 0
            }))
        },
        
        selectedSampleIndex() {
            return this.taskImages.findIndex(image => image.id === this.selectedImageAnnotations?.originalImage.id)
        },

        // 计算图片上显示的点标注
        displayImagePoints() {
            void this.annotationGeometry
            if (!this.selectedImageAnnotations || 
                !this.selectedImageAnnotations.image || 
                !this.selectedImageAnnotations.image.annotations_by_user_task) {
                console.log('No annotation data available')
                return []
            }
            
            const points = []
            const image = this.selectedImageAnnotations.image
            
            console.log('Processing annotations:', this.selectedImageAnnotations)
            
            // 遍历所有用户的标注
            image.annotations_by_user_task.forEach(userAnnotation => {
                console.log('Processing user annotation:', userAnnotation)
                if (userAnnotation.records) {
                    userAnnotation.records.forEach(record => {
                        console.log('Processing record:', record)
                        
                        // 直接检查答案格式来判断是否为点标注
                        // 点标注的答案应该是包含两个数字的数组 ["x", "y"]
                        if (this.getTemplateType(record.template_id) === 'POINT' && record.answers?.length === 2) {
                            const x = parseFloat(record.answers[0])
                            const y = parseFloat(record.answers[1])
                            
                            console.log('Point coordinates:', x, y)
                            
                            // 确保坐标是有效数字且在合理范围内
                            if (!isNaN(x) && !isNaN(y) && x >= 0 && y >= 0) {
                                // 计算相对于当前图片显示尺寸的坐标
                                const displayCoords = this.calculateDisplayCoordinates(x, y, image, record.coordinate_space)
                                if (!displayCoords) return
                                
                                points.push({
                                    x: displayCoords ? displayCoords.x : x,
                                    y: displayCoords ? displayCoords.y : y,
                                    originalX: x,
                                    originalY: y,
                                    annotator: userAnnotation.annotator_user_id || userAnnotation.user_id,
                                    id: `${userAnnotation.user_task_id}_${record.id}`,
                                    templateId: record.template_id
                                })
                                
                                console.log('Added point:', { 
                                    original: { x, y }, 
                                    display: displayCoords,
                                    annotator: userAnnotation.annotator_user_id 
                                })
                            }
                        }
                    })
                }
            })
            
            console.log('Final points:', points)
            return points
        }
    },
    async mounted() {
        try {
            const { data } = await axios.get('/api/annotation/annotation-task/', {
                params: { task_id: this.$route.params.id },
            })
            this.taskInfo = data
            this.loadProgress()
            this.loadTaskImages()
            this.loadPersistentAutoReviewResult()
        } catch {
            this.showError('加载任务信息失败')
        }
    },
    beforeUnmount() {
        this.annotationResizeObserver?.disconnect()
    },
    methods: {
        observeAnnotationImage() {
            this.annotationResizeObserver?.disconnect()
            this.annotationGeometry++
            const image = this.$refs.annotationImageRef?.$el
            if (!image) return
            this.annotationResizeObserver = new ResizeObserver(() => { this.annotationGeometry++ })
            this.annotationResizeObserver.observe(image)
        },

        closeAnnotationInspector() {
            if (this.loadingAnnotationId !== null) return
            this.annotationResizeObserver?.disconnect()
            this.selectedImageAnnotations = null
            this.$refs.sampleListHeading?.focus()
        },

        calculateDisplayCoordinates(x, y, image, space) {
            return displayedPoint({ x, y, space }, this.$refs.annotationImageRef, image)
        },

        // 加载进度数据
        loadProgress() {
            this.loadingProgress = true
            const adminStore = useAdminStore()
            
            adminStore.getTaskProgress(
                this.taskInfo.id,
                (data) => {
                    // 根据API文档处理返回的数据
                    // data包含: task_id, status, count, results
                    this.annotatorProgress = data.results || []
                    
                    // 更新任务状态信息
                    if (data.status) {
                        this.taskInfo.status = data.status
                    }
                    
                    // 计算总体进度数据
                    const totalImages = this.annotatorProgress.reduce((sum, userTask) => sum + (userTask.total_images || 0), 0)
                    const completedImages = this.annotatorProgress.reduce((sum, userTask) => sum + (userTask.completed_images || 0), 0)
                    
                    this.progressData = {
                        total_images: totalImages,
                        completed_images: completedImages,
                        pending_images: totalImages - completedImages
                    }
                    
                    // 构建标注者选项
                    this.annotatorOptions = this.annotatorProgress.map(userTask => ({
                        title: userTask.user.username,
                        value: userTask.user.id
                    }))
                    
                    this.loadingProgress = false
                },
                (error) => {
                    console.error('加载进度数据失败:', error)
                    this.showError('加载进度数据失败，请重试')
                    this.loadingProgress = false
                }
            )
        },
        
     // 返回上一页
        goBack() {
            this.$router.push({ name: 'taskManage' })
        },

        // 格式化日期
        formatDate(dateString) {
            if (!dateString) return '-'
            const date = new Date(dateString)
            return date.toLocaleString('zh-CN')
        },

        // 显示成功信息
        showSuccess(message) {
            this.successMessage = message
            this.successSnackbar = true
        },
        
        // 显示错误信息
        showError(message) {
            this.errorMessage = message
            this.errorSnackbar = true
        },
        
        // 获取用户任务状态文本
        getUserTaskStatusText(status) {
            const statusMap = {
                'ONGOING': '进行中',
                'COMPLETED': '已完成',
                'TIMED_OUT': '已超时',
                'PAUSED': '已暂停',
                'CANCELLED': '已取消'
            }
            return statusMap[status] || '未知'
        },
        
        // 获取用户任务状态颜色
        getUserTaskStatusColor(status) {
            const colorMap = {
                'ONGOING': 'orange',
                'COMPLETED': 'success',
                'TIMED_OUT': 'grey',
                'PAUSED': 'grey',
                'CANCELLED': 'error'
            }
            return colorMap[status] || 'grey'
        },
        
        getStatusText,
        getStatusColor,

        // 加载任务图片列表
        async loadTaskImages() {
            if (!this.taskInfo.id) return
            
            this.loadingImages = true
            const adminStore = useAdminStore()
            
            try {
                await new Promise((resolve, reject) => {
                    adminStore.getTaskImages(
                        this.taskInfo.id,
                        async (data) => {
                            // 处理API返回的数据结构
                            if (data.results && Array.isArray(data.results)) {
                                this.taskImages = data.results
                                // 为每张图片计算标注数量
                                await this.calculateAnnotationCounts()
                            } else if (Array.isArray(data)) {
                                this.taskImages = data
                                // 为每张图片计算标注数量
                                await this.calculateAnnotationCounts()
                            } else {
                                this.taskImages = []
                            }
                            resolve()
                        },
                        (error) => {
                            console.error('加载任务图片失败:', error)
                            this.showError('加载任务图片失败，请重试')
                            this.taskImages = []
                            reject(error)
                        }
                    )
                })
            } catch (error) {
                console.error('加载任务图片失败:', error)
            } finally {
                this.loadingImages = false
            }
        },

        async calculateAnnotationCounts() {
            const adminStore = useAdminStore()
            
            // 提取公共的图片更新逻辑
            const updateImageAnnotationCount = (index, count, annotationData = null) => {
                this.taskImages[index] = {
                    ...this.taskImages[index],
                    annotations_count: count,
                    annotationCount: count
                }
                
                // 如果有标注数据，保存完整的数据结构
                if (annotationData) {
                    this.taskImages[index] = {
                        ...this.taskImages[index],
                        task: annotationData.task,
                        templates: annotationData.templates,
                        annotations_by_user_task: annotationData.image?.annotations_by_user_task || []
                    }
                }
            }
            
            for (let i = 0; i < this.taskImages.length; i++) {
                const image = this.taskImages[i]
                try {
                    await new Promise((resolve) => {
                        adminStore.getTaskImageAnnotations(
                            this.taskInfo.id,
                            image.id,
                            (data) => {
                                // 计算标注数量：统计所有用户的标注记录总数
                                let totalAnnotations = 0
                                if (data.image && data.image.annotations_by_user_task) {
                                    data.image.annotations_by_user_task.forEach(userAnnotation => {
                                        totalAnnotations += userAnnotation.records ? userAnnotation.records.length : 0
                                    })
                                }
                                updateImageAnnotationCount(i, totalAnnotations, data)
                                resolve()
                            },
                            (error) => {
                                console.error(`获取图片 ${image.id} 标注信息失败:`, error)
                                updateImageAnnotationCount(i, 0)
                                resolve()
                            },
                            Boolean(image.sides),
                        )
                    })
                } catch (error) {
                    console.error(`处理图片 ${image.id} 标注数量时出错:`, error)
                    updateImageAnnotationCount(i, 0)
                }
            }
        },

        // 显示自动审核对话框
        showAutoReviewConfirm() {
            this.showAutoReviewDialog = true
        },

        // 显示提交任务对话框
        showSubmitConfirm() {
            this.showSubmitDialog = true
        },

        // 执行自动审核
        performAutoReview() {
            this.autoReviewLoading = true
            const adminStore = useAdminStore()
            
            adminStore.autoReviewTask(
                this.taskInfo.id,
                this.autoReviewDeleteUnqualified,
                (data) => {
                    this.autoReviewResult = data
                    // 设置持久化的审核结果，添加审核时间
                    this.persistentAutoReviewResult = {
                        ...data,
                        review_time: new Date().toISOString()
                    }
                    // 保存到localStorage
                    this.savePersistentAutoReviewResult()
                    this.autoReviewLoading = false
                    this.showAutoReviewDialog = false
                    
                    // 重新加载任务图片和进度数据
                    this.loadTaskImages()
                    this.loadProgress()
                    
                    this.showSuccess('自动审核完成')
                },
                (error) => {
                    console.error('自动审核失败:', error)
                    this.showError('自动审核失败，请重试')
                    this.autoReviewLoading = false
                }
            )
        },

        // 提交任务
        submitTask() {
            this.submitLoading = true
            const adminStore = useAdminStore()
            
            adminStore.submitAnnotationTask(
                this.taskInfo.id,
                (data) => {
                    this.submitLoading = false
                    this.showSubmitDialog = false
                    this.showSuccess('任务提交成功')
                    
                    // 更新任务状态
                    this.taskInfo.status = 'REVIEWED'
                    this.loadProgress()
                },
                (error) => {
                    console.error('提交任务失败:', error)
                    this.showError('提交任务失败，请重试')
                    this.submitLoading = false
                }
            )
        },

        // 关闭自动审核结果对话框
        closeAutoReviewResult() {
            this.showAutoReviewResultDialog = false
            this.autoReviewResult = null
        },

        // 关闭持久化的自动审核结果
        closePersistentAutoReviewResult() {
            this.persistentAutoReviewResult = null
            this.clearPersistentAutoReviewResult()
        },

        // 加载持久化的自动审核结果
        loadPersistentAutoReviewResult() {
            try {
                const taskId = this.$route.params.id
                const storageKey = `autoReviewResult_${taskId}`
                const savedResult = localStorage.getItem(storageKey)
                
                if (savedResult) {
                    this.persistentAutoReviewResult = JSON.parse(savedResult)
                    console.log('Loaded persistent auto review result:', this.persistentAutoReviewResult)
                }
            } catch (error) {
                console.error('Failed to load persistent auto review result:', error)
            }
        },

        // 保存持久化的自动审核结果
        savePersistentAutoReviewResult() {
            try {
                if (this.persistentAutoReviewResult) {
                    const taskId = this.$route.params.id
                    const storageKey = `autoReviewResult_${taskId}`
                    localStorage.setItem(storageKey, JSON.stringify(this.persistentAutoReviewResult))
                    console.log('Saved persistent auto review result')
                }
            } catch (error) {
                console.error('Failed to save persistent auto review result:', error)
            }
        },

        // 清除持久化的自动审核结果
        clearPersistentAutoReviewResult() {
            try {
                const taskId = this.$route.params.id
                const storageKey = `autoReviewResult_${taskId}`
                localStorage.removeItem(storageKey)
                console.log('Cleared persistent auto review result')
            } catch (error) {
                console.error('Failed to clear persistent auto review result:', error)
            }
        },

        // 查看图片标注详情
        viewImageAnnotations(image) {
            if (!image || this.loadingAnnotationId !== null) return
            this.loadingAnnotationId = image.id
            useAdminStore().getTaskImageAnnotations(
                this.taskInfo.id,
                image.id,
                data => {
                    this.annotationResizeObserver?.disconnect()
                    this.selectedImageAnnotations = { ...data, originalImage: image }
                    this.loadingAnnotationId = null
                    this.$nextTick(() => this.$refs.annotationInspectorRef?.focusHeading())
                },
                error => {
                    this.loadingAnnotationId = null
                    this.showError('加载图片标注信息失败: ' + (error.message || '未知错误'))
                },
                Boolean(image.sides),
            )
        },

        // 审核不通过单个图片
        rejectImageAnnotation(image) {
            this.currentRejectImage = image
            this.showRejectDialog = true
        },

        // 确认审核不通过
        confirmRejectImage() {
            if (!this.currentRejectImage) {
                return
            }

            this.rejectLoading = true
            const adminStore = useAdminStore()
            adminStore.rejectSingleImageAnnotation(
                this.taskInfo.id,
                this.currentRejectImage.id,
                (data) => {
                    this.rejectLoading = false
                    this.showRejectDialog = false
                    this.currentRejectImage = null
                    this.showSuccess('图片审核不通过处理完成')
                    // 重新加载任务图片和进度数据
                    this.loadTaskImages()
                    this.loadProgress()
                },
                (error) => {
                    this.rejectLoading = false
                    console.error('审核不通过处理失败:', error)
                    this.showError('审核不通过处理失败，请重试')
                },
                Boolean(this.currentRejectImage.sides),
            )
        },

        async restorePair(pair) {
            try {
                await axios.put('/api/annotation/annotation-task-review/', {
                    task_id: this.taskInfo.id, pair_id: pair.id,
                })
                this.loadTaskImages()
                this.loadProgress()
            } catch {
                this.showError('恢复图片对失败')
            }
        },

        displayAnswer(record, value) {
            if (this.getTemplateType(record.template_id) !== 'PREFERENCE') return value
            if (value === 'TIE') return '平局'
            if (value === 'SKIP') return '跳过'
            const image = this.selectedImageAnnotations.image.sides?.find(side => side.side === value)
            return image ? `偏好图片 #${image.id}` : value
        },

        // 获取图片URL
        getImageUrl(fileUrl) {
            // 直接使用文件URL，通过vite代理配置访问图片静态资源
            return fileUrl || null
        },

        // 获取图片名称
        getImageName(fileUrl) {
            if (!fileUrl) return ''
            return fileUrl.split('/').pop() || ''
        },

        // 获取模板问题
        getTemplateQuestion(templateId) {
            if (!this.selectedImageAnnotations?.templates || this.selectedImageAnnotations.templates.length === 0) return '未知问题'
            const template = this.selectedImageAnnotations.templates.find(t => t.id === templateId)
            return template?.question || '未知问题'
        },
        
        // 获取模板类型
        getTemplateType(templateId) {
            if (!this.selectedImageAnnotations?.templates || this.selectedImageAnnotations.templates.length === 0) return '未知类型'
            const template = this.selectedImageAnnotations.templates.find(t => t.id === templateId)
            return template?.annotation_type || '未知类型'
        },

        // 获取标注数量颜色
        getAnnotationCountColor(count) {
            if (!count || count === 0) return 'grey'
            if (count >= 3) return 'success'
            if (count >= 1) return 'warning'
            return 'error'
        },

        // 格式化文件大小
        formatFileSize(bytes) {
            if (!bytes) return '0 B'
            const k = 1024
            const sizes = ['B', 'KB', 'MB', 'GB']
            const i = Math.floor(Math.log(bytes) / Math.log(k))
            return parseFloat((bytes / Math.pow(k, i)).toFixed(2)) + ' ' + sizes[i]
        }
    }
}
</script>

<style scoped>
.sample-summary { display: flex; flex-wrap: wrap; align-items: center; gap: 8px; padding-block: 6px; }
.sample-pair { width: min(100%, 142px); flex: none; }
.sample-filename { overflow-wrap: anywhere; }
.sample-table :deep(.v-data-table__td-value) { min-width: 0; }
.sample-table :deep(.v-data-table__tr--mobile > td) { grid-template-columns: minmax(66px, .4fr) minmax(0, 1fr); }
.row-actions { display: flex; align-items: center; gap: 6px; }
.annotation-inspector { background: white; margin-bottom: var(--workspace-gap); }
.inspector-header { display: flex; flex-wrap: wrap; gap: 8px 16px; justify-content: space-between; align-items: center; padding: 14px 16px; border-bottom: 1px solid var(--workspace-border); }
.inspector-header p { color: var(--workspace-muted); margin-top: 3px; font-size: .875rem; }
.inspector-grid { display: grid; grid-template-columns: minmax(0, 1.2fr) minmax(0, 1fr); gap: var(--workspace-gap); padding: 14px 16px 16px; }
.inspector-media { align-self: start; min-width: 0; background: #f3f6fa; border-radius: 10px; padding: 10px; overflow-wrap: anywhere; }
.inspector-records { min-width: 0; }
.inspector-records :deep(.v-expansion-panels) { border: 1px solid var(--workspace-border); }
.annotator-summary { display: flex; align-items: center; flex-wrap: wrap; gap: 6px; overflow-wrap: anywhere; }
.annotator-summary > span { color: var(--workspace-muted); font-size: .8rem; }
.annotation-answers { display: grid; gap: 10px; }
.annotation-answers > div { padding-bottom: 8px; border-bottom: 1px solid var(--workspace-border); }
.annotation-answers dt { font-weight: 650; overflow-wrap: anywhere; }
.annotation-answers dd { display: flex; gap: 5px; flex-wrap: wrap; margin-top: 4px; }
.annotation-answers dd > span { background: #edf2fa; border-radius: 6px; padding: 3px 7px; overflow-wrap: anywhere; }
#sample-annotation-title, .review-heading [tabindex] { scroll-margin-top: 80px; }
@media (max-width: 800px) { .inspector-grid { grid-template-columns: minmax(0, 1fr); } }

.progress-links { display: flex; align-items: center; gap: 8px; flex-wrap: wrap; }
.progress-metrics { display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: var(--workspace-gap); margin-bottom: var(--workspace-gap); }
.progress-metric { background: white; display: grid; align-content: start; gap: 5px; padding: clamp(12px, 2vw, 20px); }
.progress-metric span { display: inline-flex; align-items: center; gap: 6px; font-size: .875rem; color: var(--workspace-muted); }
.progress-metric .v-icon { color: var(--workspace-accent); }
.progress-metric strong { font-size: clamp(1.35rem, 2.5vw, 2rem); line-height: 1.15; font-weight: 700; font-variant-numeric: tabular-nums; }
.progress-section-title { font-size: 1rem; font-weight: 700; }
.progress-section-title > .v-icon, .review-heading > span .v-icon { color: var(--workspace-accent); }
.review-heading, .review-controls { display: flex; align-items: center; flex-wrap: wrap; gap: 6px 10px; }
.review-heading { justify-content: space-between; }
@media (max-width: 670px) { .progress-metrics { grid-template-columns: repeat(2, minmax(0, 1fr)); } }

.v-card {
    border-radius: 12px;
}

.v-card-title {
    border-radius: 12px 12px 0 0;
}

/* 点标注样式 */
.annotation-point {
    cursor: pointer;
    transition: all 0.2s ease;
}

.annotation-point:hover {
    transform: translate(-50%, -50%) scale(1.2) !important;
}

.annotation-point .v-icon {
    filter: drop-shadow(0 0 3px rgba(0, 0, 0, 0.5));
}

.gap-3 {
    gap: 12px;
}
</style>