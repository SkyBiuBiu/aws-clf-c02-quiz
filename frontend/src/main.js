import { createApp } from 'vue'
import { createRouter, createWebHistory } from 'vue-router'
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
    { path: '/', name: 'questions', component: Questions },
    { path: '/q/:seq', name: 'detail', component: QuestionDetail },
    { path: '/exam', name: 'exam', component: Exam },
    { path: '/wrong', name: 'wrong', component: WrongBook },
    { path: '/records', name: 'records', component: Records },
  ],
  scrollBehavior() { return { top: 0 } },
})

createApp(App).use(router).mount('#app')
