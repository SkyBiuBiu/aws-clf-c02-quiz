<template>
  <a-config-provider>
    <div class="app">
      <a class="skip-link" href="#main-content">跳到主要内容</a>
      <header class="topbar">
        <router-link to="/" class="brand" :aria-label="`${bankName} 备考系统 首页`"
                     title="返回首页" @click="onBrandClick">
          <span class="logo" aria-hidden="true">☁</span>
          <span>{{ bankName }} 备考系统</span>
        </router-link>
        <nav aria-label="主导航">
          <router-link to="/">模拟考试</router-link>
          <router-link to="/questions" :class="{ 'bank-on': bankActive }">题库</router-link>
          <router-link to="/wrong">错题本</router-link>
          <router-link to="/records">答题记录</router-link>
        </nav>
        <div class="bank-switch" title="切换认证题库（数据相互隔离）">
          <a-select :model-value="bankId" size="small" class="bank-select"
                    :options="bankOptions" @change="onBankSwitch" />
        </div>
      </header>
      <main class="main" id="main-content" tabindex="-1">
        <router-view />
      </main>
      <footer class="footer">
        {{ bankName }} · {{ bankTotal }} 题 · 术语修正版 · 模拟考试 / 顺序与随机练习 / 错题本 · 本地匿名记录
      </footer>
    </div>
  </a-config-provider>
</template>

<script setup>
import { computed, onMounted, ref } from 'vue'
import { useRoute } from 'vue-router'
import { getBankId, initBank, setBankId, setKnownBanks } from './bank.js'
import { ensureDeviceClaimed, apiFetch } from './device.js'
import { clearActive, loadActive } from './session.js'
import { clearChunkCache } from './examStore.js'
import { requestHome } from './homeSignal.js'

const route = useRoute()
const bankId = ref(initBank())
const bankList = ref([])
const bankOptions = computed(() =>
  bankList.value.map(b => ({ label: b.name, value: b.id })))
const curBank = computed(() => bankList.value.find(b => b.id === bankId.value) || {})
const bankName = computed(() => curBank.value.name || (bankId.value === 'soa-c03' ? 'AWS SOA-C03' : 'AWS CLF-C02'))
const bankTotal = computed(() => curBank.value.total || (bankId.value === 'soa-c03' ? 219 : 719))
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

// 切换题库：清理进行中试卷与离线分片缓存（双库数据按 bank_id 严格隔离），刷新页面重新加载
function onBankSwitch(id) {
  if (!id || id === getBankId()) return
  if (loadActive() && !window.confirm('切换题库将放弃当前进行中的试卷，是否继续？')) return
  clearActive()
  clearChunkCache(null, true)
  setBankId(id)
  window.location.reload()
}

onMounted(() => {
  ensureDeviceClaimed()
  apiFetch('/api/banks').then(r => r.ok ? r.json() : null).then(d => {
    if (!d || !Array.isArray(d.items)) return
    setKnownBanks(d.items.map(x => x.id))
    bankList.value = d.items
  }).catch(() => { /* 清单加载失败时沿用内置默认题库 */ })
})
</script>
