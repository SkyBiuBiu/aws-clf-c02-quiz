<template>
  <a-config-provider>
    <div class="app" :class="{ 'is-switching': switching }">
      <a class="skip-link" href="#main-content">跳到主要内容</a>
      <header class="topbar">
        <router-link to="/" class="brand" :aria-label="`${brandName} 首页`"
                     title="返回首页" @click="onBrandClick">
          <span class="logo" aria-hidden="true">☁</span>
          <span>{{ brandName }}</span>
        </router-link>
        <nav aria-label="主导航">
          <router-link to="/">模拟考试</router-link>
          <router-link to="/questions" :class="{ 'bank-on': bankActive }">题库</router-link>
          <router-link to="/wrong">错题本</router-link>
          <router-link to="/records">答题记录</router-link>
        </nav>
        <div class="bank-switch" title="切换认证题库（数据相互隔离）">
          <a-select :model-value="bankId" size="small" class="bank-select"
                    :options="bankOptions" :disabled="!bankOptions.length || switching"
                    @change="onBankSwitch" />
        </div>
      </header>
      <main class="main" id="main-content" tabindex="-1">
        <router-view />
      </main>
      <footer class="footer">
        <template v-if="curBank">{{ curBank.name }} · {{ curBank.total }} 题 · 术语修正版 · </template>模拟考试 / 顺序与随机练习 / 错题本 · 本地匿名记录
      </footer>
    </div>
  </a-config-provider>
</template>

<script setup>
import { computed, onMounted, ref, watchEffect } from 'vue'
import { useRoute } from 'vue-router'
import { getBankId, initBank, setBankId } from './bank.js'
import { ensureDeviceClaimed } from './device.js'
import { clearActive, loadActive } from './session.js'
import { clearChunkCache } from './examStore.js'
import { requestHome } from './homeSignal.js'
import { bankStore, refreshBankStore } from './metaStore.js'

const SITE_NAME = 'AWS 认证备考系统'

const route = useRoute()
const bankId = ref(initBank())
const switching = ref(false)
const curBank = computed(() => bankStore.items.find(b => b.id === bankId.value) || null)
const bankOptions = computed(() => bankStore.items.map(b => ({ label: b.name, value: b.id })))
const brandName = computed(() => (curBank.value ? `${curBank.value.name} 备考系统` : SITE_NAME))
// 题目详情 /q/:seq 也归属「题库」高亮
const bankActive = computed(() => route.path.startsWith('/questions') || route.path.startsWith('/q/'))

watchEffect(() => {
  document.title = curBank.value
    ? `${curBank.value.name} 备考系统 · 模拟考试 / 题库 / 错题本`
    : SITE_NAME
})

// 点左上角 LOGO 回首页：其它路由由 router-link 正常跳转；
// 已在首页（/）时路由不变，需通知首页把答题中/成绩单视图复位到组卷首页
function onBrandClick(e) {
  if (route.path === '/') {
    e.preventDefault()
    requestHome()
  }
}

// 切换题库：清理进行中试卷与离线分片缓存（双库数据按 bank_id 严格隔离），
// 等淡出过渡后刷新页面；新题库元信息来自本地快照（metaStore 已在切库前缓存全部题库），首帧即正确
async function onBankSwitch(id) {
  if (!id || id === getBankId() || switching.value) return
  if (loadActive() && !window.confirm('切换题库将放弃当前进行中的试卷，是否继续？')) return
  switching.value = true
  clearActive()
  try { await clearChunkCache(null, true) } catch (e) { /* 缓存清理失败不阻塞切换 */ }
  setBankId(id)
  await new Promise(r => setTimeout(r, 160))
  window.location.reload()
}

onMounted(async () => {
  ensureDeviceClaimed()
  await refreshBankStore()
  bankId.value = getBankId()
})
</script>
