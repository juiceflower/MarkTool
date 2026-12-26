export default {
    path: '/user',
    children: [
        {
            path: 'task',
            name: 'task',
            component: () => import('../../views/client/TaskListView.vue'),
        },
        {
            path: 'task-preview/:userTaskId',
            name: 'TaskPreview',
            component: () => import('../../views/client/TaskPreview.vue'),
            props: route => ({ userTaskId: route.params.userTaskId }),
        },
        {
            path: 'profile/:user_id',
            name: 'profile',
            component: () => import('../../views/client/Profile.vue'),
            props: route => ({ user_id: Number(route.params.user_id) }),
        },
        {
            path: 'label/:userTaskId',
            name: 'LabelImage',
            component: () => import('../../views/client/LabelImage.vue'),
            props: route => ({ userTaskId: route.params.userTaskId }),
        },
    ]
}