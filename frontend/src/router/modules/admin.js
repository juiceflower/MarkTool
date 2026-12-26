export default {
    path: '/admin',
    meta: { staffOnly: true },
    redirect: '/admin/userManage',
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
            path: 'taskDetail/:id',
            name: 'taskDetail',
            redirect: to => ({ name: 'taskProgress', params: { id: to.params.id } }),
        },
        {
            path: 'createTask',
            name: 'createTask',
            component: () => import('../../views/admin/CreateTask.vue'),
        },
        {
            path: 'taskConfig/:id',
            name: 'taskConfig',
            component: () => import('../../views/admin/TaskConfig.vue'),
            props: true,
        },
        {
            path: 'taskQuality/:id',
            name: 'taskQuality',
            component: () => import('../../views/admin/TaskQuality.vue'),
        },
        {
            path: 'taskProgress/:id',
            name: 'taskProgress',
            component: () => import('../../views/admin/TaskProgress.vue'),
            props: true,
        },
        {
            path: 'taskAssignment/:id',
            name: 'taskAssignment',
            component: () => import('../../views/admin/TaskAssignment.vue'),
            props: true,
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
            redirect: to => ({ name: 'taskProgress', params: { id: to.params.taskId } }),
        },
    ],
}
