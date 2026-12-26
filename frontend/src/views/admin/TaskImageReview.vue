<template>
    <v-main class="fill-height">
        <v-container fluid class="pa-6">
            <!-- 页面标题和导航 -->
            <v-row class="mb-4">
                <v-col cols="12">
                    <v-btn 
                        @click="$router.go(-1)" 
                        variant="text" 
                        prepend-icon="mdi-arrow-left"
                        class="mb-2"
                    >
                        返回
                    </v-btn>
                    <h2 class="text-h4 mb-2">图片标注审核</h2>
                    <v-breadcrumbs 
                        :items="breadcrumbs"
                        divider=">"
                        class="pa-0"
                    ></v-breadcrumbs>
                </v-col>
            </v-row>

            <!-- 任务和图片信息 -->
            <v-row class="mb-4">
                <v-col cols="12" md="6">
                    <v-card>
                        <v-card-title>任务信息</v-card-title>
                        <v-card-text>
                            <div><strong>任务名称:</strong> {{ taskInfo.name }}</div>
                            <div><strong>数据集:</strong> {{ taskInfo.dataset_name }}</div>
                            <div><strong>分类:</strong> {{ taskInfo.category_name }}</div>
                        </v-card-text>
                    </v-card>
                </v-col>
                <v-col cols="12" md="6">
                    <v-card>
                        <v-card-title>图片信息</v-card-title>
                        <v-card-text>
                            <div><strong>图片ID:</strong> {{ imageInfo.id }}</div>
                            <div><strong>文件名:</strong> {{ imageInfo.filename }}</div>
                            <div><strong>标注状态:</strong> 
                                <v-chip 
                                    :color="getStatusColor(imageInfo.annotation_status)"
                                    size="small"
                                >
                                    {{ getStatusText(imageInfo.annotation_status) }}
                                </v-chip>
                            </div>
                        </v-card-text>
                    </v-card>
                </v-col>
            </v-row>

            <!-- 图片显示和标注信息 -->
            <v-row>
                <v-col cols="12" md="8">
                    <v-card>
                        <v-card-title>图片预览</v-card-title>
                        <v-card-text>
                            <div class="image-container">
                                <img 
                                    :src="imageInfo.url" 
                                    :alt="imageInfo.filename"
                                    class="review-image"
                                    @load="onImageLoad"
                                />
                                <!-- 标注框显示 -->
                                <div 
                                    v-for="annotation in annotations" 
                                    :key="annotation.id"
                                    class="annotation-box"
                                    :style="getAnnotationStyle(annotation)"
                                >
                                    <div class="annotation-label">
                                        {{ annotation.label }}
                                    </div>
                                </div>
                            </div>
                        </v-card-text>
                    </v-card>
                </v-col>
                
                <v-col cols="12" md="4">
                    <v-card>
                        <v-card-title>标注详情</v-card-title>
                        <v-card-text>
                            <div v-if="annotations.length === 0" class="text-center text-grey">
                                暂无标注信息
                            </div>
                            <div v-else>
                                <v-list>
                                    <v-list-item 
                                        v-for="annotation in annotations" 
                                        :key="annotation.id"
                                        class="mb-2"
                                    >
                                        <v-list-item-content>
                                            <v-list-item-title>{{ annotation.label }}</v-list-item-title>
                                            <v-list-item-subtitle>
                                                标注者: {{ annotation.annotator_name }}<br>
                                                时间: {{ formatDate(annotation.created_at) }}<br>
                                                坐标: ({{ annotation.x }}, {{ annotation.y }}, {{ annotation.width }}, {{ annotation.height }})
                                            </v-list-item-subtitle>
                                        </v-list-item-content>
                                        <v-list-item-action>
                                            <v-btn 
                                                icon 
                                                size="small" 
                                                @click="reviewAnnotation(annotation)"
                                            >
                                                <v-icon>mdi-eye</v-icon>
                                            </v-btn>
                                        </v-list-item-action>
                                    </v-list-item>
                                </v-list>
                            </div>
                        </v-card-text>
                    </v-card>

                    <!-- 审核操作 -->
                    <v-card class="mt-4">
                        <v-card-title>审核操作</v-card-title>
                        <v-card-text>
                            <v-btn 
                                color="success" 
                                block 
                                class="mb-2"
                                @click="approveAnnotations"
                                :disabled="annotations.length === 0"
                            >
                                <v-icon left>mdi-check</v-icon>
                                通过审核
                            </v-btn>
                            <v-btn 
                                color="warning" 
                                block 
                                class="mb-2"
                                @click="rejectAnnotations"
                                :disabled="annotations.length === 0"
                            >
                                <v-icon left>mdi-close</v-icon>
                                驳回重做
                            </v-btn>
                            <v-textarea
                                v-model="reviewComment"
                                label="审核意见"
                                rows="3"
                                variant="outlined"
                                class="mt-2"
                            ></v-textarea>
                        </v-card-text>
                    </v-card>
                </v-col>
            </v-row>
        </v-container>

        <!-- 成功提示 -->
        <v-snackbar v-model="successSnackbar" color="success" timeout="3000">
            {{ successMessage }}
        </v-snackbar>

        <!-- 错误提示 -->
        <v-snackbar v-model="errorSnackbar" color="error" timeout="5000">
            {{ errorMessage }}
        </v-snackbar>
    </v-main>
</template>

<script>
import { useAdminStore } from '@/stores/admin.js'

export default {
    name: 'TaskImageReview',
    props: {
        taskId: {
            type: [String, Number],
            required: true
        },
        imageId: {
            type: [String, Number],
            required: true
        }
    },
    data() {
        return {
            taskInfo: {},
            imageInfo: {},
            annotations: [],
            reviewComment: '',
            successSnackbar: false,
            successMessage: '',
            errorSnackbar: false,
            errorMessage: '',
            imageLoaded: false
        }
    },
    computed: {
        breadcrumbs() {
            return [
                { title: '任务管理', to: '/admin/taskManage' },
                { title: this.taskInfo.name || '任务详情', to: `/admin/taskProgress/${this.taskId}` },
                { title: '图片审核', disabled: true }
            ]
        }
    },
    mounted() {
        this.loadData()
    },
    methods: {
        // 加载数据
        async loadData() {
            try {
                const adminStore = useAdminStore()
                
                // 优先从store获取任务数据
                const storeTaskData = adminStore.getCurrentTaskData()
                if (storeTaskData) {
                    this.taskInfo = storeTaskData
                    // 使用完后清除store中的数据
                    adminStore.clearCurrentTaskData()
                } else if (this.$route.query.taskData) {
                    // 向后兼容：从query参数获取序列化的任务数据
                    try {
                        this.taskInfo = JSON.parse(this.$route.query.taskData)
                    } catch (error) {
                        console.error('解析任务数据失败:', error)
                        this.showError('任务数据格式错误，请从任务管理页面重新进入')
                        return
                    }
                } else if (this.$route.params.taskData) {
                    // 从路由参数获取任务数据（向后兼容）
                    this.taskInfo = this.$route.params.taskData
                } else {
                    this.showError('任务数据不存在，请从任务管理页面重新进入')
                    return
                }
                
                // 加载图片标注信息
                await adminStore.getTaskImageAnnotations(
                    this.taskId,
                    this.imageId,
                    (data) => {
                        this.imageInfo = data.image
                        this.annotations = data.annotations || []
                    },
                    (error) => {
                        console.error('加载图片标注信息失败:', error)
                        this.showError('加载图片标注信息失败')
                    }
                )
            } catch (error) {
                console.error('加载数据失败:', error)
                this.showError('加载数据失败')
            }
        },

        // 图片加载完成
        onImageLoad() {
            this.imageLoaded = true
        },

        // 获取标注框样式
        getAnnotationStyle(annotation) {
            if (!this.imageLoaded) return {}
            
            return {
                position: 'absolute',
                left: `${annotation.x}px`,
                top: `${annotation.y}px`,
                width: `${annotation.width}px`,
                height: `${annotation.height}px`,
                border: '2px solid #ff5722',
                backgroundColor: 'rgba(255, 87, 34, 0.1)',
                pointerEvents: 'none'
            }
        },

        // 获取状态颜色
        getStatusColor(status) {
            const colors = {
                'PENDING': 'grey',
                'IN_PROGRESS': 'blue',
                'COMPLETED': 'green',
                'REVIEWED': 'purple',
                'REJECTED': 'red'
            }
            return colors[status] || 'grey'
        },

        // 获取状态文本
        getStatusText(status) {
            const texts = {
                'PENDING': '待标注',
                'IN_PROGRESS': '标注中',
                'COMPLETED': '已完成',
                'REVIEWED': '已审核',
                'REJECTED': '已驳回'
            }
            return texts[status] || '未知'
        },

        // 审核标注
        reviewAnnotation(annotation) {
            // 高亮显示选中的标注
            console.log('审核标注:', annotation)
        },

        // 通过审核
        async approveAnnotations() {
            try {
                const adminStore = useAdminStore()
                await adminStore.reviewImageAnnotations(
                    this.taskId,
                    this.imageId,
                    {
                        status: 'APPROVED',
                        comment: this.reviewComment
                    },
                    (data) => {
                        this.showSuccess('审核通过成功')
                        this.loadData() // 重新加载数据
                    },
                    (error) => {
                        console.error('审核失败:', error)
                        this.showError('审核失败，请重试')
                    }
                )
            } catch (error) {
                console.error('审核失败:', error)
                this.showError('审核失败，请重试')
            }
        },

        // 驳回标注
        async rejectAnnotations() {
            if (!this.reviewComment.trim()) {
                this.showError('驳回时必须填写审核意见')
                return
            }

            try {
                const adminStore = useAdminStore()
                await adminStore.reviewImageAnnotations(
                    this.taskId,
                    this.imageId,
                    {
                        status: 'REJECTED',
                        comment: this.reviewComment
                    },
                    (data) => {
                        this.showSuccess('已驳回，标注者需要重新标注')
                        this.loadData() // 重新加载数据
                    },
                    (error) => {
                        console.error('驳回失败:', error)
                        this.showError('驳回失败，请重试')
                    }
                )
            } catch (error) {
                console.error('驳回失败:', error)
                this.showError('驳回失败，请重试')
            }
        },

        // 格式化日期
        formatDate(dateString) {
            if (!dateString) return ''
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
        }
    }
}
</script>

<style scoped>
.image-container {
    position: relative;
    display: inline-block;
    max-width: 100%;
}

.review-image {
    max-width: 100%;
    height: auto;
    border: 1px solid #ddd;
    border-radius: 4px;
}

.annotation-box {
    border: 2px solid #ff5722;
    background-color: rgba(255, 87, 34, 0.1);
    pointer-events: none;
}

.annotation-label {
    position: absolute;
    top: -25px;
    left: 0;
    background-color: #ff5722;
    color: white;
    padding: 2px 6px;
    border-radius: 3px;
    font-size: 12px;
    white-space: nowrap;
}

.v-main {
    min-height: calc(100vh - 64px);
}
</style>