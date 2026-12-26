import { createRouter, createWebHistory } from 'vue-router'
import admin from './modules/admin.js'
import user from './modules/user.js'
import { useMemberStore } from '@/stores/member.js'
import { notify } from '@/utils/appFeedback'
const router = createRouter({
    history: createWebHistory(import.meta.env.BASE_URL),
    scrollBehavior(to, from, savedPosition) {
        if (savedPosition) return savedPosition
        if (to.path === from.path) return false
        return { top: 0 }
    },
    routes: [
        {
            path: '/',
            redirect: '/login',
        },
        {
            path: '/login',
            name: 'login',
            component: () => import('../views/LoginView.vue'),
        },
        {
            path: '/sign-up',
            name: 'sign-up',
            component: () => import('../views/SignUpView.vue'),
        },
        admin,
        user,
    ],
})

const publicPages = ['login', 'sign-up']

export function loginTarget(redirect, isStaff) {
    if (typeof redirect === 'string' && redirect.startsWith('/') && !redirect.startsWith('//')) {
        const destination = router.resolve(redirect)
        if (destination.matched.length && !publicPages.includes(destination.name)) {
            return { path: destination.path, query: destination.query, hash: destination.hash, replace: true }
        }
    }
    return { name: isStaff ? 'userManage' : 'task', replace: true }
}

router.beforeEach(async (to) => {
    const member = useMemberStore()
    if (!member.is_load) await member.initialize()

    if (publicPages.includes(to.name)) {
        return member.is_auth ? loginTarget(to.query.redirect, member.is_staff) : true
    }
    if (!member.is_auth) {
        return { name: 'login', query: to.matched.length ? { redirect: to.fullPath } : {}, replace: true }
    }
    if (to.meta.staffOnly && !member.is_staff) {
        notify('此页面需要管理员账号。', 'info')
        return { name: 'task', replace: true }
    }
    if (!to.matched.length) return { name: member.is_staff ? 'taskManage' : 'task', replace: true }
})

export default router
