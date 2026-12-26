import { fileURLToPath, URL } from 'node:url'

import { defineConfig } from 'vite'
import vue from '@vitejs/plugin-vue'
import vueJsx from '@vitejs/plugin-vue-jsx'
import vueDevTools from 'vite-plugin-vue-devtools'
import vuetify from 'vite-plugin-vuetify'

const devTools = process.env.MARKTOOL_DEVTOOLS === '1'
const apiTarget = process.env.MARKTOOL_API_TARGET || 'http://127.0.0.1:8000'

// https://vite.dev/config/
export default defineConfig({
    plugins: [vue(), vueJsx(), vuetify({ autoImport: true }), ...(devTools ? [vueDevTools()] : [])],
    resolve: {
        alias: {
            '@': fileURLToPath(new URL('./src', import.meta.url)),
        },
    },
    server: {
        proxy: {
            '/api': {
                target: apiTarget,
                changeOrigin: true,
                secure: false,
            },
            // 图片静态资源代理
            '/media': {
                target: apiTarget,
                changeOrigin: true,
                secure: false,
            },
        },
    },
})
