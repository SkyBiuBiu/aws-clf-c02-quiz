import { createApp } from 'vue'
import { createRouter, createWebHistory } from 'vue-router'
import ArcoVue from '@arco-design/web-vue'
import '@arco-design/web-vue/dist/arco.css'
import App from './App.vue'
import Questions from './views/Questions.vue'
import QuestionDetail from './views/QuestionDetail.vue'
import Exam from './views/Exam.vue'
import WrongBook from './views/WrongBook.vue'
import Records from './views/Records.vue'
import './style.css'

const router = createRouter({
  history: createWebHistory(),
  routes: [
    // 模拟考试 = 首页；旧 /exam 链接重定向
    { path: '/', name: 'exam', component: Exam },
    { path: '/exam', redirect: '/' },
    { path: '/questions', name: 'questions', component: Questions },
    { path: '/q/:seq', name: 'detail', component: QuestionDetail },
    { path: '/wrong', name: 'wrong', component: WrongBook },
    { path: '/records', name: 'records', component: Records },
  ],
  scrollBehavior(to, from, savedPosition) { return savedPosition || { top: 0 } },
})

createApp(App).use(router).use(ArcoVue).mount('#app')

// PWA：注册 Service Worker（仅生产构建；dev 下避免缓存干扰热更新）
if ('serviceWorker' in navigator && import.meta.env.PROD) {
  window.addEventListener('load', () => {
    navigator.serviceWorker.register('/sw.js').catch(() => { /* 忽略注册失败 */ })
  })
}
