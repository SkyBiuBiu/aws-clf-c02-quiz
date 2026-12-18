<template>
  <div>
    <section class="hero small">
      <h1>错题本</h1>
      <p>最近一次答错的题 · 答对后自动移出 · 可标记已掌握</p>
      <div class="stat-row">
        <div class="stat"><b>{{ total || 0 }}</b><span>当前错题</span></div>
        <div class="stat"><b>{{ masteredCount }}</b><span>已掌握</span></div>
      </div>
    </section>

    <section class="panel">
      <div class="filter-line">
        <a-select v-model="domain" style="width: 260px" @change="reload(1)">
          <a-option value="">全部考域</a-option>
          <a-option v-for="d in domains" :key="d.code" :value="d.code">{{ d.code }} · {{ d.name }}</a-option>
        </a-select>
        <a-button type="primary" :disabled="!items.length" @click="repractice">重练本页错题</a-button>
      </div>

      <div v-if="loading" class="loading">加载中…</div>
      <div v-else-if="!items.length" class="empty">没有错题，继续保持！</div>
      <div v-else>
        <div v-for="q in items" :key="q.seq" class="wrong-item">
          <div class="wrong-head">
            <span class="q-no">#{{ q.seq }}</span>
            <a-tag color="arcoblue" size="small">{{ q.domain }}</a-tag>
            <a-tag :color="q.multi ? 'orangered' : 'gray'" size="small">{{ q.multi ? '多选' : '单选' }}</a-tag>
            <a-tag color="red" size="small">错 {{ q.wrong_cnt }} 次</a-tag>
            <span class="time">{{ q.last_wrong_at }}</span>
          </div>
          <p class="stem small">{{ q.stem }}</p>
          <div class="ans-line">
            <span>你的答案 <b class="bad">{{ fmtAns(q.user_answer) }}</b></span>
            <span>正确答案 <b class="answer">{{ fmtAns(q.correct_answer) }}</b></span>
          </div>
          <div class="wrong-actions">
            <a-button size="small" @click="$router.push('/q/' + q.seq)">去看题</a-button>
            <a-button size="small" @click="master(q.seq)">标记已掌握</a-button>
          </div>
        </div>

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
import { useRouter } from 'vue-router'
import { getDeviceId } from '../device.js'

const router = useRouter()
const device = getDeviceId()
const items = ref([])
const domains = ref([])
const total = ref(0)
const page = ref(1)
const size = 20
const domain = ref('')
const loading = ref(true)
const masteredCount = ref(0)
const totalPages = computed(() => Math.max(1, Math.ceil(total.value / size)))

function fmtAns(s) { return s ? s.split('').join('、') : '未作答' }

onMounted(async () => {
  domains.value = await fetch('/api/domains').then(r => r.json())
  const s = await fetch(`/api/stats?device_id=${device}`).then(r => r.json())
  masteredCount.value = s.wrong_mastered || 0
  load(1)
})

async function load(p) {
  loading.value = true
  try {
    const params = new URLSearchParams({ device_id: device, page: p, size, domain: domain.value })
    const r = await fetch('/api/wrong?' + params)
    const data = await r.json()
    items.value = data.items
    total.value = data.total
    page.value = data.page
  } finally {
    loading.value = false
  }
}
function reload(p) { load(p) }

async function master(seq) {
  await fetch('/api/wrong/master', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ device_id: device, seq }),
  })
  masteredCount.value++
  await load(page.value)
}

async function repractice() {
  const seqs = items.value.map(q => q.seq)
  const r = await fetch('/api/exam/create', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ device_id: device, seqs, mode: 'practice', limit_min: 0, scope: '错题重练' }),
  })
  if (!r.ok) return
  const examData = await r.json()
  sessionStorage.setItem('aws_quiz_exam', JSON.stringify(examData))
  router.push('/')
}
</script>
