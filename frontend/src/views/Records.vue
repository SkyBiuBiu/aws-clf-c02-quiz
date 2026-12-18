<template>
  <div>
    <section class="hero small">
      <h1>答题记录</h1>
      <p>基于浏览器匿名设备 ID 记录 · 仅本机可见</p>
      <div class="stat-row">
        <div class="stat"><b>{{ stats.total || 0 }}</b><span>累计作答</span></div>
        <div class="stat"><b>{{ stats.unique || 0 }}</b><span>已练题目</span></div>
        <div class="stat"><b>{{ stats.rate ?? '—' }}%</b><span>正确率</span></div>
        <div class="stat"><b>{{ stats.correct || 0 }}</b><span>答对次数</span></div>
      </div>
    </section>

    <section class="panel">
      <div v-if="loading" class="loading">加载中…</div>
      <div v-else>
        <div class="filter-line">
          <select v-model="filter" @change="reload(1)">
            <option value="">全部结果</option>
            <option value="1">仅答对</option>
            <option value="0">仅答错</option>
          </select>
          <span class="device-tip">设备 ID：{{ device.slice(0, 8) }}…</span>
        </div>
        <table class="rec-table">
          <thead>
            <tr><th>题号</th><th>你的答案</th><th>正确答案</th><th>结果</th><th>时间</th></tr>
          </thead>
          <tbody>
            <tr v-for="r in filteredItems" :key="r.id">
              <td><router-link :to="'/q/' + r.seq">#{{ r.seq }}</router-link></td>
              <td>{{ r.user_answer || '—' }}</td>
              <td>{{ r.correct_answer }}</td>
              <td :class="r.is_correct ? 'ok' : 'bad'">{{ r.is_correct ? '✓ 正确' : '✗ 错误' }}</td>
              <td class="time">{{ r.created_at }}</td>
            </tr>
          </tbody>
        </table>
        <div v-if="!filteredItems.length" class="empty">暂无答题记录，去题库开始刷题吧</div>
        <div class="pager">
          <button :disabled="page <= 1" @click="reload(page - 1)" class="btn ghost">上一页</button>
          <span>第 {{ page }} / {{ totalPages }} 页 · 共 {{ items.length }} 条(本页)</span>
          <button :disabled="page >= totalPages" @click="reload(page + 1)" class="btn ghost">下一页</button>
        </div>
      </div>
    </section>
  </div>
</template>

<script setup>
import { ref, computed, onMounted } from 'vue'
import { getDeviceId } from '../device.js'

const device = getDeviceId()
const stats = ref({})
const items = ref([])
const total = ref(0)
const page = ref(1)
const size = 50
const filter = ref('')
const loading = ref(true)
const totalPages = computed(() => Math.max(1, Math.ceil(total.value / size)))
const filteredItems = computed(() =>
  filter.value === '' ? items.value : items.value.filter(r => String(r.is_correct) === filter.value))

async function load(p) {
  loading.value = true
  try {
    const r = await fetch(`/api/records?device_id=${device}&page=${p}&size=${size}`)
    const data = await r.json()
    items.value = data.items
    total.value = data.total
    page.value = data.page
  } finally {
    loading.value = false
  }
}
function reload(p) { load(p) }

onMounted(async () => {
  const r = await fetch(`/api/stats?device_id=${device}`)
  stats.value = await r.json()
  load(1)
})
</script>
