<template>
  <div>
    <section class="hero">
      <h1>{{ metaReady ? meta.name + ' 认证题库' : '认证题库' }}</h1>
      <p><template v-if="metaReady">{{ meta.total }} 道题 · {{ meta.subtitle }} · </template>含单选题与多选题 · 术语修正版</p>
      <div class="stat-row">
        <div class="stat"><b>{{ meta.total ?? '—' }}</b><span>总题数</span></div>
        <div class="stat"><b>{{ meta.single ?? '—' }}</b><span>单选题</span></div>
        <div class="stat"><b>{{ meta.multi ?? '—' }}</b><span>多选题</span></div>
      </div>
    </section>

    <section class="panel">
      <div class="filters">
        <a-input v-model="keyword" placeholder="搜索题干关键词" allow-clear style="flex: 1; min-width: 200px"
                 @press-enter="reload(1)" />
        <a-select v-model="status" style="width: 130px" @change="reload(1)">
          <a-option value="">全部状态</a-option>
          <a-option value="unanswered">未作答</a-option>
          <a-option value="correct">已作答正确</a-option>
          <a-option value="wrong">已作答错误</a-option>
          <a-option value="mastered">已掌握（错题）</a-option>
        </a-select>
        <a-select v-model="domain" style="width: 250px" @change="reload(1)">
          <a-option value="">全部考试领域</a-option>
          <a-option v-for="d in domains" :key="d.code" :value="d.code">{{ d.code }} · {{ d.name }}</a-option>
        </a-select>
        <a-button type="primary" @click="reload(1)">查询</a-button>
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
              <span v-if="q.status === 'correct'" class="dot ok" title="已作答正确">●</span>
              <span v-else-if="q.status === 'wrong'" class="dot bad" title="已作答错误">●</span>
              <span v-else-if="q.status === 'mastered'" class="dot mastered" title="已标记掌握（不计入当前错题）">●</span>
              <span class="arrow">›</span>
            </router-link>
          </li>
        </ul>
        <div v-if="!items.length" class="empty">暂无符合条件的题目</div>

        <div class="pager">
          <a-button size="small" :disabled="page <= 1" @click="reload(page - 1)">上一页</a-button>
          <span>第 {{ page }} / {{ totalPages }} 页 · 共 {{ total }} 题</span>
          <a-button size="small" :disabled="page >= totalPages" @click="reload(page + 1)">下一页</a-button>
        </div>
      </div>
    </section>
  </div>
</template>

<script setup>
import { ref, computed, onMounted } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { Message } from '@arco-design/web-vue'
import { getDeviceId, apiFetch } from '../device.js'
import { currentMeta, refreshBankStore } from '../metaStore.js'

const route = useRoute()
const router = useRouter()
const meta = computed(() => currentMeta.value || {})
const metaReady = computed(() => !!currentMeta.value)
const items = ref([])
const total = ref(0)
const page = ref(1)
const size = 20
const keyword = ref('')
const status = ref('')
const domain = ref('')
const domains = computed(() => meta.value.domain_list || [])
const loading = ref(false)
const totalPages = computed(() => Math.max(1, Math.ceil(total.value / size)))

const str = v => (Array.isArray(v) ? (v[0] || '') : (v || ''))

// 筛选条件 / 页码同步到 URL，进详情返回后不丢状态
function syncQuery(p) {
  const q = {}
  if (keyword.value.trim()) q.keyword = keyword.value.trim()
  if (status.value) q.status = status.value
  if (domain.value) q.domain = domain.value
  if (p > 1) q.page = String(p)
  router.replace({ path: '/questions', query: q })
}

async function load(p) {
  loading.value = true
  try {
    const params = new URLSearchParams({
      page: p, size, keyword: keyword.value, status: status.value,
      domain: domain.value, device_id: getDeviceId()
    })
    const r = await apiFetch('/api/questions?' + params)
    if (!r.ok) throw new Error('bad status')
    const data = await r.json()
    items.value = data.items
    total.value = data.total
    page.value = data.page
    window.scrollTo({ top: 0, behavior: 'smooth' })
  } catch (e) {
    Message.error('题库加载失败，请稍后重试')
  } finally {
    loading.value = false
  }
}
function reload(p) {
  syncQuery(p)
  load(p)
}

onMounted(() => {
  // 从 URL 恢复筛选条件与页码
  page.value = Math.max(1, parseInt(str(route.query.page), 10) || 1)
  keyword.value = str(route.query.keyword)
  status.value = str(route.query.status)
  domain.value = str(route.query.domain)
  refreshBankStore()   // 考域下拉与题量统计来自题库元信息快照，无额外请求
  load(page.value)
})
</script>
