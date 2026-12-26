<template>
    <div class="workspace-page dataset-export">
        <header class="workspace-heading">
            <div>
                <h1>数据导出</h1>
                <p>按数据集与分类一键打包导出原图、预处理元数据及审核通过的标注结果</p>
            </div>
        </header>

        <!-- 导出配置卡片 -->
        <v-card class="workspace-panel mb-5" flat>
            <v-card-title class="card-title">
                <v-icon class="mr-2" color="primary">mdi-cog</v-icon>
                导出配置
            </v-card-title>
            <v-card-text>
                <!-- 数据集选择 -->
                <v-row>
                    <v-col cols="12" sm="6">
                        <v-select
                            v-model="selectedDataset"
                            :items="datasets"
                            item-title="name"
                            item-value="id"
                            label="选择数据集"
                            variant="outlined"
                            density="compact"
                            prepend-inner-icon="mdi-database"
                            @update:model-value="onDatasetChange"
                            required
                        ></v-select>
                    </v-col>

                    <!-- 类别选择 -->
                    <v-col cols="12" sm="6">
                        <v-select
                            v-model="selectedCategory"
                            :items="categories"
                            item-title="name"
                            item-value="id"
                            label="选择类别（可选）"
                            variant="outlined"
                            density="compact"
                            prepend-inner-icon="mdi-tag"
                            :disabled="!selectedDataset"
                            clearable
                        ></v-select>
                    </v-col>
                </v-row>
            </v-card-text>
        </v-card>

        <!-- 导出选项卡片 -->
        <v-card class="workspace-panel" flat>
            <v-card-title class="card-title">
                <v-icon class="mr-2" color="primary">mdi-file-export</v-icon>
                导出选项
            </v-card-title>
            <v-card-text>
                <v-row>
                    <!-- 导出图片 -->
                    <v-col cols="12">
                        <v-card variant="outlined" class="export-option">
                            <v-card-text class="export-option-content">
                                <div class="d-flex align-center">
                                    <v-icon size="32" color="primary" class="mr-4">mdi-image-multiple</v-icon>
                                    <div>
                                        <h3 class="option-title">导出图片</h3>
                                        <p class="option-description">导出数据集中的原始图片文件（ZIP格式）</p>
                                    </div>
                                </div>
                                <v-btn
                                    color="primary"
                                    variant="elevated"
                                    :disabled="!selectedDataset || exportLoading.images"
                                    :loading="exportLoading.images"
                                    @click="exportImages"
                                >
                                    <v-icon class="mr-2">mdi-download</v-icon>
                                    {{ exportLoading.images ? '导出中...' : '导出图片' }}
                                </v-btn>
                            </v-card-text>
                        </v-card>
                    </v-col>

                    <!-- 导出预处理信息 -->
                    <v-col cols="12">
                        <v-card variant="outlined" class="export-option">
                            <v-card-text class="export-option-content">
                                <div class="d-flex align-center">
                                    <v-icon size="32" color="primary" class="mr-4">mdi-file-code</v-icon>
                                    <div>
                                        <h3 class="option-title">导出预处理信息</h3>
                                        <p class="option-description">导出图片的元数据和预处理信息（ZIP格式）</p>
                                    </div>
                                </div>
                                <v-btn
                                    color="primary"
                                    variant="elevated"
                                    :disabled="!selectedDataset || exportLoading.meta"
                                    :loading="exportLoading.meta"
                                    @click="exportMeta"
                                >
                                    <v-icon class="mr-2">mdi-download</v-icon>
                                    {{ exportLoading.meta ? '导出中...' : '导出预处理信息' }}
                                </v-btn>
                            </v-card-text>
                        </v-card>
                    </v-col>

                    <!-- 导出标注信息 -->
                    <v-col cols="12">
                        <v-card variant="outlined" class="export-option">
                            <v-card-text class="export-option-content">
                                <div class="d-flex align-center">
                                    <v-icon size="32" color="primary" class="mr-4">mdi-tag-multiple</v-icon>
                                    <div>
                                        <h3 class="option-title">导出标注信息</h3>
                                        <p class="option-description">导出所有标注数据和结果（ZIP格式）</p>
                                    </div>
                                </div>
                                <v-btn
                                    color="primary"
                                    variant="elevated"
                                    :disabled="!selectedDataset || exportLoading.annotations"
                                    :loading="exportLoading.annotations"
                                    @click="exportAnnotations"
                                >
                                    <v-icon class="mr-2">mdi-download</v-icon>
                                    {{ exportLoading.annotations ? '导出中...' : '导出标注信息' }}
                                </v-btn>
                            </v-card-text>
                        </v-card>
                    </v-col>
                </v-row>
            </v-card-text>
        </v-card>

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
    </div>
</template>

<script>
import { useAdminStore } from '@/stores/admin.js'

export default {
    name: 'DatasetExport',
    data() {
        return {
            adminStore: useAdminStore(),
            datasets: [],
            categories: [],
            selectedDataset: '',
            selectedCategory: '',
            exportLoading: {
                images: false,
                meta: false,
                annotations: false,
            },
            // 消息提示
            successSnackbar: false,
            successMessage: '',
            errorSnackbar: false,
            errorMessage: '',
        }
    },
    mounted() {
        this.loadDatasets()
    },
    methods: {
        // 加载数据集列表
        loadDatasets() {
            this.adminStore.getDatasets(
                (data) => {
                    this.datasets = data
                },
                (error) => {
                    this.showMessage('加载数据集失败', 'error')
                    console.error('加载数据集失败:', error)
                },
            )
        },

        // 数据集变化时加载对应的类别
        onDatasetChange() {
            this.selectedCategory = ''
            this.categories = []

            if (this.selectedDataset) {
                this.adminStore.getCategories(
                    (data) => {
                        // 过滤出属于当前数据集的类别
                        this.categories = data.filter(
                            (category) => category.dataset_id === this.selectedDataset,
                        )
                    },
                    (error) => {
                        this.showMessage('加载类别失败', 'error')
                        console.error('加载类别失败:', error)
                    },
                )
            }
        },

        // 导出图片
        exportImages() {
            if (!this.selectedDataset) {
                this.showMessage('请先选择数据集', 'error')
                return
            }

            this.exportLoading.images = true
            this.adminStore.exportDatasetImages(
                this.selectedDataset,
                this.selectedCategory || null,
                (response) => {
                    this.exportLoading.images = false
                    this.showMessage(response.data?.detail || '图片导出成功', 'success')
                },
                (error) => {
                    this.exportLoading.images = false
                    this.handleExportError(error)
                },
            )
        },

        // 导出预处理信息
        exportMeta() {
            if (!this.selectedDataset) {
                this.showMessage('请先选择数据集', 'error')
                return
            }

            this.exportLoading.meta = true
            this.adminStore.exportDatasetImagesMeta(
                this.selectedDataset,
                this.selectedCategory || null,
                (response) => {
                    this.exportLoading.meta = false
                    this.showMessage(response.data?.detail || '预处理信息导出成功', 'success')
                },
                (error) => {
                    this.exportLoading.meta = false
                    this.handleExportError(error)
                },
            )
        },

        // 导出标注信息
        exportAnnotations() {
            if (!this.selectedDataset) {
                this.showMessage('请先选择数据集', 'error')
                return
            }

            this.exportLoading.annotations = true
            this.adminStore.exportDatasetImagesAnnotation(
                this.selectedDataset,
                this.selectedCategory || null,
                (response) => {
                    this.exportLoading.annotations = false
                    this.showMessage(response.data?.detail || '标注信息导出成功', 'success')
                },
                (error) => {
                    this.exportLoading.annotations = false
                    this.handleExportError(error)
                },
            )
        },

        // 显示消息
        showMessage(text, type = 'success') {
            if (type === 'success') {
                this.successMessage = text
                this.successSnackbar = true
            } else {
                this.errorMessage = text
                this.errorSnackbar = true
            }
        },

        // 处理导出错误
        handleExportError(error) {
            let errorMessage = ''
            
            // 检查是否有响应数据
            if (error.response && error.response.data) {
                const errorData = error.response.data
                const status = error.response.status
                
                // 统一显示 response.data.detail
                if (errorData.detail) {
                    errorMessage = errorData.detail
                } else {
                    // 根据状态码设置默认错误信息
                    if (status === 400) {
                        errorMessage = '请求参数错误'
                    } else if (status === 404) {
                        errorMessage = '资源未找到'
                    } else if (status === 500) {
                        errorMessage = '服务器内部错误，请稍后重试'
                    } else {
                        errorMessage = '导出失败'
                    }
                }
            } else {
                // 网络错误或其他错误
                errorMessage = '网络错误，导出失败，请检查网络连接后重试'
            }
            
            this.showMessage(errorMessage, 'error')
            console.error('导出失败:', error)
        },
    },
}
</script>

<style scoped>
.dataset-export { max-width: min(100%, 1060px); }
.card-title { font-size: 1.04rem; font-weight: 700; padding: 14px 20px; border-bottom: 1px solid var(--workspace-border); }
.export-option {
    border-color: var(--workspace-border);
    border-radius: 12px;
    background: #f8fafd;
    transition: border-color 0.18s ease, background-color 0.18s ease, box-shadow 0.18s ease;
}
.export-option:hover {
    border-color: var(--workspace-border-strong);
    background: #ffffff;
    box-shadow: 0 6px 18px -10px rgba(37, 83, 184, 0.16);
}
.export-option-content { display: flex; align-items: center; justify-content: space-between; flex-wrap: wrap; gap: 14px; padding: 16px 18px; }
.option-title { font-size: 0.98rem; font-weight: 700; color: var(--workspace-ink); }
.option-description { font-size: .855rem; color: var(--workspace-muted); margin-top: 3px; }
</style>
