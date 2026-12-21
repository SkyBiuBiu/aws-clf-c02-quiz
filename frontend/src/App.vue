<template>
  <a-config-provider>
    <div class="app">
      <a class="skip-link" href="#main-content">跳到主要内容</a>
      <header class="topbar">
        <router-link to="/" class="brand" aria-label="AWS CLF-C02 备考系统 首页"
                     title="返回首页" @click="onBrandClick">
          <span class="logo" aria-hidden="true">☁</span>
          <span>AWS CLF-C02 备考系统</span>
        </router-link>
        <nav aria-label="主导航">
          <router-link to="/">模拟考试</router-link>
          <router-link to="/questions" :class="{ 'bank-on': bankActive }">题库</router-link>
          <router-link to="/wrong">错题本</router-link>
          <router-link to="/records">答题记录</router-link>
        </nav>
      </header>
      <main class="main" id="main-content" tabindex="-1">
        <router-view />
      </main>
      <footer class="footer">
        AWS CLF-C02 · 719 题 · 术语修正版 · 模拟考试 / 顺序与随机练习 / 错题本 · 本地匿名记录
      </footer>
    </div>
  </a-config-provider>
</template>

<script setup>
import { computed, onMounted } from 'vue'
import { useRoute } from 'vue-router'
import { ensureDeviceClaimed } from './device.js'
import { requestHome } from './homeSignal.js'
const route = useRoute()
// 题目详情 /q/:seq 也归属「题库」高亮
const bankActive = computed(() => route.path.startsWith('/questions') || route.path.startsWith('/q/'))
// 点左上角 LOGO 回首页：其它路由由 router-link 正常跳转；
// 已在首页（/）时路由不变，需通知首页把答题中/成绩单视图复位到组卷首页
function onBrandClick(e) {
  if (route.path === '/') {
    e.preventDefault()
    requestHome()
  }
}
// 应用启动即领取匿名设备凭证（HttpOnly Cookie），后续请求自动携带
onMounted(() => { ensureDeviceClaimed() })
</script>
