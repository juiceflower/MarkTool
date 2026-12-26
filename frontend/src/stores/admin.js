import { defineStore } from 'pinia'
import { useBoxStore } from './box.js'
import axios from 'axios'

export const useAdminStore = defineStore('admin', {
    state: () => {
        return {
            taskList: [], // 缓存任务列表
            currentTaskData: null, // 临时存储当前操作的任务数据
        }
    },
    actions: {
        getUsers(page_size, page, key_username, key_email, callback) {
            axios
                .get('api/user/user-list-get/', {
                    headers: {},
                    params: {
                        page_size: page_size,
                        page: page,
                        key_username: key_username,
                        key_email: key_email,
                    },
                })
                .then((response) => {
                    // console.log(response.data)
                    callback(response.data)
                })
                .catch((error) => {
                    console.log(error)
                })
        },
        statusChange(user_id, callback) {
            axios
                .put('/api/user/user-active-change/', {
                    user_id: user_id,
                })
                .then((response) => {
                    // console.log(response.data);
                    callback(response.data)
                })
                .catch((error) => {
                    console.log(error)
                })
        },
        // 用户身份变更 - 管理员功能
        changeUserRole(user_id, callback, errorCallback) {
            axios
                .put('/api/user/user-role-change/', {
                    user_id: user_id,
                })
                .then((response) => {
                    callback(response.data)
                })
                .catch((error) => {
                    console.log('用户身份变更失败:', error)
                    if (errorCallback) {
                        errorCallback(error.response?.data || error.message)
                    }
                })
        },
        // 获取用户详情
        getUserProfile(user_id, callback) {
            const Box = useBoxStore()
            axios
                .get('api/user/user-info-get-by-id/', {
                    headers: {},
                    params: {
                        user_id: user_id,
                    },
                })
                .then((response) => {
                    callback(response.data)
                })
                .catch(() => {
                    Box.alert(
                        'error',
                        'Get profile Infomation',
                        'get profile fail! Please try again!',
                    )
                })
        },
        // 获取标注者详细信息
        getAnnotatorProfile(user_id, callback, errorCallback) {
            axios
                .get('api/annotation/annotator-profile/', {
                    headers: {},
                    params: {
                        user_id: user_id,
                    },
                })
                .then((response) => {
                    callback(response.data)
                })
                .catch((error) => {
                    console.log('获取标注者信息失败:', error)
                    if (errorCallback) {
                        errorCallback(error)
                    }
                })
        },
        // 批量获取全部成员/标注者统计信息（单次请求，避免 N+1）
        getAnnotatorProfilesBatch(search, callback, errorCallback, includeStaff = false) {
            const params = { batch: 1 }
            if (search) params.search = search
            if (includeStaff) params.include_staff = 1
            axios
                .get('/api/annotation/annotator-profile/', { params })
                .then((response) => {
                    callback(response.data)
                })
                .catch((error) => {
                    console.log('批量获取标注者信息失败:', error)
                    if (errorCallback) {
                        errorCallback(error)
                    }
                })
        },
        // 获取所有数据集
        getDatasets(callback, errorCallback) {
            axios
                .get('api/image/image-dataset/', {
                    headers: {},
                })
                .then((response) => {
                    callback(response.data)
                })
                .catch((error) => {
                    console.log(error)
                    if (errorCallback) {
                        errorCallback(error)
                    }
                })
        },
        // 获取所有分类
        getCategories(callback, errorCallback) {
            axios
                .get('/api/image/image-category/', {
                    headers: {},
                })
                .then((response) => {
                    callback(response.data)
                })
                .catch((error) => {
                    console.log(error)
                    if (errorCallback) {
                        errorCallback(error)
                    }
                })
        },
        // 为标注者添加数据集或类别
        addAnnotatorDatasetOrCategory(user_id, dataset_id, category_id, callback, errorCallback) {
            const data = { user_id }
            if (dataset_id) {
                data.dataset_id = dataset_id
            }
            if (category_id) {
                data.category_id = category_id
            }

            axios
                .post('api/annotation/annotator-profile/', data, {
                    headers: {},
                })
                .then((response) => {
                    callback(response.data)
                })
                .catch((error) => {
                    console.log(error)
                    if (errorCallback) {
                        errorCallback(error)
                    }
                })
        },
        // 从标注者移除数据集或类别
        removeAnnotatorDatasetOrCategory(
            user_id,
            dataset_id,
            category_id,
            callback,
            errorCallback,
        ) {
            const data = { user_id }
            if (dataset_id) {
                data.dataset_id = dataset_id
            }
            if (category_id) {
                data.category_id = category_id
            }

            axios
                .delete('api/annotation/annotator-profile/', {
                    headers: {},
                    data: data,
                })
                .then((response) => {
                    callback(response.data)
                })
                .catch((error) => {
                    console.log(error)
                    if (errorCallback) {
                        errorCallback(error)
                    }
                })
        },

        // ==================== 标注任务管理 API ====================

        // 2.1 创建标注任务
        createAnnotationTask(taskData, callback, errorCallback) {
            axios
                .post('/api/annotation/annotation-task/', taskData)
                .then((response) => {
                    callback(response.data)
                })
                .catch((error) => {
                    console.log('创建标注任务失败:', error)
                    if (errorCallback) {
                        errorCallback(error)
                    }
                })
        },

        // 2.2 获取标注任务列表
        getAnnotationTaskList(params, callback, errorCallback) {
            axios
                .get('/api/annotation/annotation-task/', {
                    headers: {},
                    params: params,
                })
                .then((response) => {
                    // 如果没有特定的过滤参数，更新缓存
                    if (!params || Object.keys(params).length === 0) {
                        const tasks = response.data.results || response.data
                        if (Array.isArray(tasks)) {
                            this.taskList = tasks
                        }
                    }
                    callback(response.data)
                })
                .catch((error) => {
                    console.log('获取标注任务列表失败:', error)
                    if (errorCallback) {
                        errorCallback(error)
                    }
                })
        },

        // 2.3 更新标注任务（设置分类、图片数、标注人数）
        updateAnnotationTask(updateData, callback, errorCallback) {
            return axios
                .put('/api/annotation/annotation-task/', updateData)
                .then((response) => {
                    callback(response.data)
                })
                .catch((error) => {
                    console.log('更新标注任务失败:', error)
                    if (errorCallback) {
                        errorCallback(error)
                    }
                })
        },

        // 2.4 为任务分配图片
        assignTaskImages(task_id, callback, errorCallback, pairs) {
            axios
                .post('/api/annotation/task-target-image/', {
                    task_id,
                    ...(pairs ? { pairs } : {}),
                })
                .then((response) => {
                    callback(response.data)
                })
                .catch((error) => {
                    console.log('分配任务图片失败:', error)
                    if (errorCallback) {
                        errorCallback(error)
                    }
                })
        },

        // 2.5 获取任务的图片
        getTaskImages(task_id, callback, errorCallback) {
            axios
                .get('/api/annotation/task-target-image/', {
                    headers: {},
                    params: {
                        task_id: task_id,
                    },
                })
                .then((response) => {
                    callback(response.data)
                })
                .catch((error) => {
                    console.log('获取任务图片失败:', error)
                    if (errorCallback) {
                        errorCallback(error)
                    }
                })
        },

        // 2.6 为任务分配标注者
        assignTaskAnnotators(task_id, callback, errorCallback) {
            axios
                .post('/api/annotation/user-task/', {
                    task_id: task_id,
                })
                .then((response) => {
                    console.log('分配任务标注者成功:', response)
                    callback(response.data)
                })
                .catch((error) => {
                    console.log('分配任务标注者失败:', error)
                    if (errorCallback) {
                        errorCallback(error)
                    }
                })
        },

        // 2.7 获取任务的标注进度
        getTaskProgress(task_id, callback, errorCallback) {
            axios
                .get('/api/annotation/user-task/', {
                    headers: {},
                    params: {
                        task_id: task_id,
                    },
                })
                .then((response) => {
                    console.log(response.data);
                    
                    callback(response.data)
                })
                .catch((error) => {
                    console.log('获取任务进度失败:', error)
                    if (errorCallback) {
                        errorCallback(error)
                    }
                })
        },

        // 2.8 获取任务的某图片的标注信息
        getTaskImageAnnotations(task_id, image_id, callback, errorCallback, isPair = false) {
            axios
                .get('/api/annotation/annotation-task-review/', {
                    headers: {},
                    params: {
                        task_id: task_id,
                        [isPair ? 'pair_id' : 'image_id']: image_id,
                    },
                })
                .then((response) => {
                    callback(response.data)
                })
                .catch((error) => {
                    console.log('获取图片标注信息失败:', error)
                    if (errorCallback) {
                        errorCallback(error)
                    }
                })
        },

        // 3.1 为数据集增加需要标注项
        createAnnotationTemplate(
            dataset_id,
            annotation_type,
            question,
            options,
            callback,
            errorCallback,
            config = {},
        ) {
            axios
                .post('/api/annotation/annotation-template/', {
                    dataset_id: dataset_id,
                    annotation_type: annotation_type,
                    question: question,
                    options,
                    config,
                })
                .then((response) => {
                    callback(response.data)
                })
                .catch((error) => {
                    console.log('创建标注模板失败:', error)
                    if (errorCallback) {
                        errorCallback(error)
                    }
                })
        },

        // 3.2 获取数据集的所有需要标注项
        getAnnotationTemplates(dataset_id, callback, errorCallback) {
            axios
                .get('/api/annotation/annotation-template/', {
                    params: {
                        dataset_id: dataset_id,
                    },
                })
                .then((response) => {
                    callback(response.data)
                })
                .catch((error) => {
                    console.log('获取标注模板失败:', error)
                    if (errorCallback) {
                        errorCallback(error)
                    }
                })
        },

        // 3.3 修改数据集的某一标注项内容
        updateAnnotationTemplate(template_id, question, options, callback, errorCallback, config) {
            axios
                .put('/api/annotation/annotation-template/', {
                    template_id: template_id,
                    question: question,
                    options,
                    config,
                })
                .then((response) => {
                    callback(response.data)
                })
                .catch((error) => {
                    console.log('更新标注模板失败:', error)
                    if (errorCallback) {
                        errorCallback(error)
                    }
                })
        },

        // 3.4 移除数据集的某一标注项
        deleteAnnotationTemplate(template_id, callback, errorCallback) {
            axios
                .delete(`/api/annotation/annotation-template/${template_id}/`)
                .then((response) => {
                    callback(response.data)
                })
                .catch((error) => {
                    console.error('删除标注模板失败:', error)
                    if (errorCallback) {
                        errorCallback(error.response?.data || error)
                    }
                })
        },

        // 单图片审核不通过
        rejectSingleImageAnnotation(task_id, image_id, callback, errorCallback, isPair = false) {
            axios
                .delete('/api/annotation/annotation-task-review/', {
                    data: {
                        task_id: task_id,
                        [isPair ? 'pair_id' : 'image_id']: image_id,
                    }
                })
                .then((response) => {
                    callback(response.data)
                })
                .catch((error) => {
                    console.error('单张照片审核出现问题:', error)
                    if (errorCallback) {
                        errorCallback(error.response?.data || error)
                    }
                })
        },

        // 全图片自动审核
        autoReviewTask(task_id, confirm_delete, callback, errorCallback) {
            const data = { task_id: task_id }
            if (confirm_delete) {
                data.confirm_delete = confirm_delete
            }

            axios
                .post('/api/annotation/annotation-task-autoreview/', data)
                .then((response) => {
                    callback(response.data)
                })
                .catch((error) => {
                    console.error('全图片自动审核失败:', error)
                    if (errorCallback) {
                        errorCallback(error.response?.data || error)
                    }
                })
        },

        // 标注任务提交
        submitAnnotationTask(task_id, callback, errorCallback) {
            axios
                .post('/api/annotation/annotation-task-review/', {
                    task_id: task_id,
                })
                .then((response) => {
                    callback(response.data)
                })
                .catch((error) => {
                    console.error('标注任务提交失败:', error)
                    if (errorCallback) {
                        errorCallback(error.response?.data || error)
                    }
                })
        },

        // 设置当前任务数据（用于页面间传递数据）
        setCurrentTaskData(taskData) {
            this.currentTaskData = taskData
        },

        // 获取当前任务数据
        getCurrentTaskData() {
            return this.currentTaskData
        },

        // 清除当前任务数据
        clearCurrentTaskData() {
            this.currentTaskData = null
        },

        // 5.1 导出图片
        exportDatasetImages(dataset_id, category_id = null, callback, errorCallback) {
            const params = new URLSearchParams({ dataset_id })
            if (category_id) {
                params.append('category_id', category_id)
            }
            
            axios
                .get(`/api/annotation/dataset-images-export/?${params.toString()}`, {
                    responseType: 'blob'
                })
                .then((response) => {
                    // 创建下载链接
                    const url = window.URL.createObjectURL(new Blob([response.data]))
                    const link = document.createElement('a')
                    link.href = url
                    link.setAttribute('download', `dataset_${dataset_id}_images.zip`)
                    document.body.appendChild(link)
                    link.click()
                    link.remove()
                    window.URL.revokeObjectURL(url)
                    
                    if (callback) {
                        callback({ message: '图片导出成功' })
                    }
                })
                .catch(async (error) => {
                    console.error('导出图片失败:', error)
                    if (errorCallback) {
                        // 处理blob类型的错误响应
                        if (error.response && error.response.data instanceof Blob) {
                            try {
                                const errorText = await error.response.data.text()
                                const errorData = JSON.parse(errorText)
                                errorCallback({
                                    response: {
                                        status: error.response.status,
                                        data: errorData
                                    }
                                })
                            } catch (parseError) {
                                errorCallback(error)
                            }
                        } else {
                            errorCallback(error)
                        }
                    }
                })
        },

        // 5.2 导出预处理信息
        exportDatasetImagesMeta(dataset_id, category_id = null, callback, errorCallback) {
            const params = new URLSearchParams({ dataset_id })
            if (category_id) {
                params.append('category_id', category_id)
            }
            
            axios
                .get(`/api/annotation/dataset-images-meta-export/?${params.toString()}`, {
                    responseType: 'blob'
                })
                .then((response) => {
                    // 创建下载链接
                    const url = window.URL.createObjectURL(new Blob([response.data]))
                    const link = document.createElement('a')
                    link.href = url
                    link.setAttribute('download', `dataset_${dataset_id}_meta.zip`)
                    document.body.appendChild(link)
                    link.click()
                    link.remove()
                    window.URL.revokeObjectURL(url)
                    
                    if (callback) {
                        callback({ message: '预处理信息导出成功' })
                    }
                })
                .catch(async (error) => {
                    console.error('导出预处理信息失败:', error)
                    if (errorCallback) {
                        // 处理blob类型的错误响应
                        if (error.response && error.response.data instanceof Blob) {
                            try {
                                const errorText = await error.response.data.text()
                                const errorData = JSON.parse(errorText)
                                errorCallback({
                                    response: {
                                        status: error.response.status,
                                        data: errorData
                                    }
                                })
                            } catch (parseError) {
                                errorCallback(error)
                            }
                        } else {
                            errorCallback(error)
                        }
                    }
                })
        },

        // 5.3 导出标注信息
        exportDatasetImagesAnnotation(dataset_id, category_id = null, callback, errorCallback) {
            const params = new URLSearchParams({ dataset_id })
            if (category_id) {
                params.append('category_id', category_id)
            }
            
            axios
                .get(`/api/annotation/dataset-images-annotation-export/?${params.toString()}`, {
                    responseType: 'blob'
                })
                .then((response) => {
                    // 创建下载链接
                    const url = window.URL.createObjectURL(new Blob([response.data]))
                    const link = document.createElement('a')
                    link.href = url
                    link.setAttribute('download', `dataset_${dataset_id}_annotations.zip`)
                    document.body.appendChild(link)
                    link.click()
                    link.remove()
                    window.URL.revokeObjectURL(url)
                    
                    if (callback) {
                        callback({ message: '标注信息导出成功' })
                    }
                })
                .catch(async (error) => {
                    console.error('导出标注信息失败:', error)
                    if (errorCallback) {
                        // 处理blob类型的错误响应
                        if (error.response && error.response.data instanceof Blob) {
                            try {
                                const errorText = await error.response.data.text()
                                const errorData = JSON.parse(errorText)
                                errorCallback({
                                    response: {
                                        status: error.response.status,
                                        data: errorData
                                    }
                                })
                            } catch (parseError) {
                                errorCallback(error)
                            }
                        } else {
                            errorCallback(error)
                        }
                    }
                })
        },
    },
})
