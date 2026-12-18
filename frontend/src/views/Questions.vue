<template>
  <div>
    <section class="hero">
      <h1>AWS CLF-C02 认证题库</h1>
      <p>719 道题 · Cloud Practitioner · 支持单选 / 多选 · 官方术语修正版</p>
      <div class="stat-row">
        <div class="stat"><b>{{ meta.total || '—' }}</b><span>总题数</span></div>
        <div class="stat"><b>{{ meta.single || '—' }}</b><span>单选题</span></div>
        <div class="stat"><b>{{ meta.multi || '—' }}</b><span>多选题</span></div>
      </div>
    </section>

    <section class="panel">
      <div class="filters">
        <input v-model="keyword" @keyup.enter="reload(1)" placeholder="搜索题干关键词…" class="search" />
        <select v-model="status" @change="reload(1)">
          <option value="">全部状态</option>
          <option value="unanswered">未作答</option>
          <option value="correct">已答对</option>
          <option value="wrong">已答错</option>
        </select>
        <select v-model="domain" @change="reload(1)">
          <option value="">全部考域</option>
          <option v-for="d in domains" :key="d.code" :value="d.code">{{ d.code }} · {{ d.name }}</option>
        </select>
        <button @click="reload(1)" class="btn">筛选</button>
      </div>

      <div v-if="loading" class="loading">加载中…</div>
      <div v-else>
        <ul class="q-list">
          <li v-for="q in items" :key="q.seq" class="q-item">
            <router-link :to="'/q/' + q.seq" class="q-link">
              <span class="q-no">#{{ q.seq }}</span>
              <span class="q-stem">{{ q.stem }}</span>
              <span class="badge domain-badge">{{ q.domain }}</span>
              <span class="badge" :class="q.multi ? 'multi' : 'single'">{{ q.multi ? '多选' : '单选' }}</span>
              <span v-if="q.status === 'correct'" class="dot ok" title="已答对">●</span>
              <span v-else-if="q.status === 'wrong'" class="dot bad" title="已答错">●</span>
              <span class="arrow">›</span>
            </router-link>
          </li>
        </ul>
        <div v-if="!items.length" class="empty">没有匹配的题目</div>

        <div class="pager">
          <button :disabled="page <= 1" @click="reload(page - 1)" class="btn ghost">上一页</button>
          <span>第 {{ page }} / {{ totalPages }} 页 · 共 {{ total }} 题</span>
          <button :disabled="page >= totalPages" @click="reload(page + 1)" class="btn ghost">下一页</button>
        </div>
      </div>
    </section>
  </div>
</template>

<script setup>
import { ref, computed, onMounted } from 'vue'
import { getDeviceId } from '../device.js'

const meta = ref({})
const items = ref([])
const total = ref(0)
const page = ref(1)
const size = 20
const keyword = ref('')
const status = ref('')
const domain = ref('')
const domains = ref([])
const loading = ref(false)
const totalPages = computed(() => Math.max(1, Math.ceil(total.value / size)))

async function load(p) {
  loading.value = true
  try {
    const params = new URLSearchParams({
      page: p, size, keyword: keyword.value, status: status.value,
      domain: domain.value, device_id: getDeviceId()
    })
    const r = await fetch('/api/questions?' + params)
    const data = await r.json()
    items.value = data.items
    total.value = data.total
    page.value = data.page
    window.scrollTo({ top: 0, behavior: 'smooth' })
  } finally {
    loading.value = false
  }
}
function reload(p) { load(p) }

onMounted(async () => {
  const [mr, dr] = await Promise.all([fetch('/api/meta'), fetch('/api/domains')])
  meta.value = await mr.json()
  domains.value = await dr.json()
  load(1)
})
</script>
