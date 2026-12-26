export default {
    path: '/admin',
    meta: { staffOnly: true },
    redirect: '/admin/taskManage',
    children: [
        {
            path: 'userManage',
            name: 'userManage',
            component: () => import('../../views/admin/UserManage.vue'),
        },
        {
            path: 'annotator-stats',
            name: 'annotator-stats',
            redirect: { name: 'userManage' },
        },
        {
            path: 'photoManage',
            name: 'photoManage',
            component: () => import('../../views/admin/PhotoManage.vue'),
        },
        {
            path: 'taskManage',
            name: 'taskManage',
            component: () => import('../../views/admin/TaskManage.vue'),
        },
        {
            path: 'datasetExport',
            name: 'datasetExport',
            redirect: { name: 'photoManage' },
        },
        {
            path: 'tasks/new',
            alias: 'createTask',
            name: 'createTask',
            component: () => import('../../views/admin/CreateTask.vue'),
        },
        {
            path: 'tasks/:id',
            name: 'taskWorkspace',
            component: () => import('../../views/admin/TaskWorkspace.vue'),
            props: true,
        },
        // 旧版碎片化路由平滑重定向至统一任务工作台对应标签页，保证历史书签与链接零断链
        {
            path: 'taskDetail/:id',
            name: 'taskDetail',
            redirect: to => ({ name: 'taskWorkspace', params: { id: to.params.id } }),
        },
        {
            path: 'taskConfig/:id',
            name: 'taskConfig',
            redirect: to => ({ name: 'taskWorkspace', params: { id: to.params.id }, query: { tab: 'dispatch' } }),
        },
        {
            path: 'taskAssignment/:id',
            name: 'taskAssignment',
            redirect: to => ({ name: 'taskWorkspace', params: { id: to.params.id }, query: { tab: 'dispatch' } }),
        },
        {
            path: 'taskProgress/:id',
            name: 'taskProgress',
            redirect: to => ({ name: 'taskWorkspace', params: { id: to.params.id }, query: { tab: 'progress' } }),
        },
        {
            path: 'taskQuality/:id',
            name: 'taskQuality',
            redirect: to => ({ name: 'taskWorkspace', params: { id: to.params.id }, query: { tab: 'quality' } }),
        },
        {
            path: 'imageDetail/:id',
            name: 'imageDetail',
            component: () => import('../../views/admin/ImageDetail.vue'),
            props: true,
        },
        {
            path: 'taskImageReview/:taskId/:imageId?',
            name: 'taskImageReview',
            redirect: to => ({ name: 'taskWorkspace', params: { id: to.params.taskId }, query: { tab: 'progress' } }),
        },
    ],
}
