import { defineStore } from 'pinia'
import { useBoxStore } from './box.js'
import axios from 'axios'

export const useMemberStore = defineStore('member', {
    state: () => {
        return {
            id: -1,
            is_staff: false,
            is_load: false,
            is_auth: false,
        }
    },
    getters: {
        isAdmin: (state) => state.is_staff,
    },
    actions: {
        login(username, password, callback, errorCallback) {
            return axios
                .post('/api/user/login/', { username, password }, {
                    headers: { Authorization: null },
                    skipAuthRefresh: true,
                })
                .then((response) => {
                    const refresh_token = response.data.refresh_token
                    const access_token = response.data.access_token
                    axios.defaults.headers.common['Authorization'] = 'Bearer ' + access_token
                    this.$state.is_load = true
                    this.$state.is_auth = true
                    this.$state.is_staff = response.data.is_staff
                    this.$state.id = response.data.id || -1
                    // store both tokens and user state
                    localStorage.setItem('refresh_token', refresh_token)
                    localStorage.setItem('access_token', access_token)
                    localStorage.setItem('is_staff', response.data.is_staff.toString())
                    callback?.()
                })
                .catch((error) => {
                    console.log('登录请求失败:', error.response?.status)
                    
                    // 如果提供了错误回调，使用它；否则使用默认的Box alert
                    if (errorCallback) {
                        errorCallback(error)
                    } else {
                        const Box = useBoxStore()
                        Box.alert('error', 'Login Infomation', 'Invalid email or password!')
                    }
                })
        },
        signUp(username, email, password) {
            return axios.post('/api/user/register/', { username, email, password }, {
                headers: { Authorization: null },
                skipAuthRefresh: true,
            })
        },
        logout(refresh_token, callback, errorCallback) {
            return axios
                .post('/api/user/logout/', JSON.stringify({ refresh_token }))
                .then(() => {
                    this.clearAuthState()
                    const Box = useBoxStore()
                    Box.alert('success', 'Logout Infomation', 'successfully logout')
                    callback()
                })
                .catch(error => {
                    if (errorCallback) {
                        errorCallback(error)
                        return
                    }
                    const Box = useBoxStore()
                    Box.alert('error', 'Logout Infomation', 'logout fail, please retry')
                })
        },
        async initialize() {
            const refreshToken = localStorage.getItem('refresh_token')
            if (!refreshToken) {
                this.clearAuthState()
                this.is_load = true
                return
            }

            const accessToken = localStorage.getItem('access_token')
            if (accessToken) {
                axios.defaults.headers.common.Authorization = 'Bearer ' + accessToken
            }

            try {
                const { data } = await axios.get('/api/user/user-info-get-by-self/')
                if (localStorage.getItem('refresh_token') !== refreshToken) return

                this.is_auth = true
                this.is_staff = data.user.is_staff
                this.id = data.user.id
                localStorage.setItem('is_staff', this.is_staff.toString())
            } catch {
                // An unavailable API leaves the session unverified until login or reload.
            } finally {
                this.is_load = true
            }
        },

        clearAuthState() {
            this.is_auth = false
            this.is_staff = false
            this.id = -1
            localStorage.removeItem('access_token')
            localStorage.removeItem('refresh_token')
            localStorage.removeItem('is_staff')
            delete axios.defaults.headers.common.Authorization
        },

        // 获取用户自己的信息
        getUserInfoBySelf(callback, errorCallback) {
            const Box = useBoxStore()
            axios
                .get('/api/user/user-info-get-by-self/', {
                    headers: {
                        'Authorization': axios.defaults.headers.common['Authorization']
                    }
                })
                .then((response) => {
                    if (callback) {
                        callback(response.data)
                    }
                })
                .catch((error) => {
                    console.log('获取用户信息失败:', error)
                    // 依赖main.js中的全局拦截器处理401错误和token刷新
                    // 如果到达这里说明全局拦截器也无法处理（比如refresh_token过期）
                    if (error.response?.status === 401) {
                        Box.alert(
                            'error',
                            '获取用户信息',
                            '权限错误，请重新登录！'
                        )
                    } else {
                        Box.alert(
                            'error',
                            '获取用户信息',
                            '获取失败，请重试！'
                        )
                    }
                    
                    if (errorCallback) {
                        errorCallback(error.response?.data || error.message)
                    }
                })
        },
        // 用户修改自己的信息
        updateUserInfo(userInfo, callback, errorCallback) {
            const Box = useBoxStore()
            axios
                .put('/api/user/user-info-get-by-self/', userInfo, {
                    headers: {
                        'Content-Type': 'application/json',
                    },
                })
                .then((response) => {
                    Box.alert(
                        'success',
                        '更新用户信息',
                        '用户信息更新成功！',
                    )
                    if (callback) {
                        callback(response.data)
                    }
                })
                .catch((error) => {
                    console.log('更新用户信息失败:', error)
                    Box.alert(
                        'error',
                        '更新用户信息',
                        '更新失败，请重试！',
                    )
                    if (errorCallback) {
                        errorCallback(error.response?.data || error.message)
                    }
                })
        },

        // 获取标注员的个人信息
        getAnnotatorProfile(callback, errorCallback) {
            axios
                .get('/api/annotation/annotator-profile-get/', {
                    headers: {
                        'Authorization': axios.defaults.headers.common['Authorization']
                    }
                })
                .then((response) => {
                    if (callback) {
                        callback(response.data)
                    }
                })
                .catch((error) => {
                    console.log('获取标注员信息失败:', error)
                    if (errorCallback) {
                        errorCallback(error)
                    }
                })
        },

        // 获取用户的标注任务
        getUserTaskSelf(callback, errorCallback) {
            axios
                .get('/api/annotation/user-task-self/', {
                    headers: {
                        'Authorization': axios.defaults.headers.common['Authorization']
                    }
                })
                .then((response) => {
                    if (callback) {
                        callback(response.data)
                    }
                })
                .catch((error) => {
                    console.log('获取用户任务失败:', error)
                    if (errorCallback) {
                        errorCallback(error)
                    }
                })
        },

        // 获取当前任务的详细信息
        getCurrentUserTask(userTaskId, callback, errorCallback) {
            axios
                .get('/api/annotation/current-user-task/', {
                    params: {
                        user_task_id: userTaskId
                    },
                    headers: {
                        'Authorization': axios.defaults.headers.common['Authorization']
                    }
                })
                .then((response) => {
                    if (callback) {
                        callback(response)
                    }
                })
                .catch((error) => {
                    console.log('获取当前任务信息失败:', error)
                    if (errorCallback) {
                        errorCallback(error)
                    }
                })
        },

        // 获取某图片的标注记录
        getAnnotationRecord(userTaskId, sample, callback, errorCallback) {
            axios
                .get('/api/annotation/annotation-record/', {
                    params: {
                        user_task_id: userTaskId,
                        ...sample,
                        metadata: 1,
                    },
                    headers: {
                        'Authorization': axios.defaults.headers.common['Authorization']
                    }
                })
                .then((response) => {
                    if (callback) {
                        callback(response)
                    }
                })
                .catch((error) => {
                    console.log('获取标注记录失败:', error)
                    if (errorCallback) {
                        errorCallback(error)
                    }
                })
        },

        // 保存/修改图片的标注记录
        saveAnnotationRecord(userTaskId, sample, records, callback, errorCallback, pointSpaces = {}) {
            axios
                .post('/api/annotation/annotation-record/', {
                    user_task_id: userTaskId,
                    ...sample,
                    records,
                    point_spaces: pointSpaces
                }, {
                    headers: {
                        'Authorization': axios.defaults.headers.common['Authorization']
                    }
                })
                .then((response) => {
                    if (callback) {
                        callback(response.data)
                    }
                })
                .catch((error) => {
                    console.log('保存标注记录失败:', error.detail || error.message)
                    if (errorCallback) {
                        errorCallback(error)
                    }
                })
        },

        // 提交当前任务
        submitCurrentUserTask(userTaskId, callback, errorCallback) {
            axios
                .post('/api/annotation/current-user-task/', {
                    user_task_id: userTaskId
                }, {
                    headers: {
                        'Authorization': axios.defaults.headers.common['Authorization']
                    }
                })
                .then((response) => {
                    if (callback) {
                        callback(response.data)
                    }
                })
                .catch((error) => {
                    console.log('提交任务失败:', error)
                    if (errorCallback) {
                        errorCallback(error)
                    }
                })
        },
    },
})
