<template>
  <div>
    <section class="hero small">
      <h1>错题本</h1>
      <p>收录最近一次作答错误的题目 · 已掌握后不再参与组卷 · 再次答错会自动回到错题本</p>
      <div class="stat-row">
        <div class="stat"><b>{{ statsWrong }}</b><span>当前错题</span></div>
        <div class="stat"><b>{{ masteredCount }}</b><span>已掌握</span></div>
      </div>
    </section>

    <section class="panel">
      <div class="wrong-tabs" role="tablist" aria-label="错题本分类">
        <button type="button" role="tab" class="wrong-tab" :class="{ on: tab === 'wrong' }"
                :aria-selected="tab === 'wrong'" @click="switchTab('wrong')">
          当前错题 <span class="tab-num">{{ statsWrong }}</span>
        </button>
        <button type="button" role="tab" class="wrong-tab" :class="{ on: tab === 'mastered' }"
                :aria-selected="tab === 'mastered'" @click="switchTab('mastered')">
          已掌握 <span class="tab-num">{{ masteredCount }}</span>
        </button>
      </div>

      <div class="filter-line wrong-toolbar">
        <a-select v-model="domain" style="width: 260px" @change="reload(1)">
          <a-option value="">全部考试领域</a-option>
          <a-option v-for="d in domains" :key="d.code" :value="d.code">{{ d.code }} · {{ d.name }}</a-option>
        </a-select>
        <div class="toolbar-actions">
          <template v-if="tab === 'wrong'">
            <a-button type="primary" :disabled="!items.length || starting" :loading="starting" @click="repractice">重练当前页错题</a-button>
            <a-button status="danger" :disabled="!total || clearing" :loading="clearing" @click="askClearWrong">
              清空{{ domain ? '该领域错题' : '错题本' }}
            </a-button>
          </template>
          <span v-else class="hint">已标记「已掌握」的题目不参与错题重练；取消掌握后将重新回到错题本</span>
        </div>
      </div>

      <div v-if="undoSeq" class="undo-bar">
        <span>已将 #{{ undoSeq }} 标记为「已掌握」，并移出错题本</span>
        <a @click="undoMaster">撤销</a>
      </div>
      <div v-if="undoBatch" class="undo-bar">
        <span>已清空 {{ undoBatch.count }} 道错题（标记为已掌握）</span>
        <a @click="undoClear">撤销</a>
      </div>

      <div v-if="loading" class="loading">加载中…</div>
      <div v-else-if="!items.length" class="empty">
        {{ tab === 'mastered'
          ? (domain ? '该考试领域暂无已掌握题目' : '暂无已掌握题目')
          : (domain ? '该考试领域暂无错题' : '暂无错题') }}
      </div>
      <div v-else>
        <template v-if="tab === 'wrong'">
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
              <span>作答答案 <b class="bad">{{ fmtAns(q.user_answer) }}</b></span>
              <span>正确答案 <b class="answer">{{ fmtAns(q.correct_answer) }}</b></span>
            </div>
            <div class="wrong-actions">
              <a-button size="small" @click="$router.push('/q/' + q.seq)">查看题目</a-button>
              <a-button size="small" @click="master(q.seq)">标记已掌握</a-button>
            </div>
          </div>
        </template>
        <template v-else>
          <div v-for="q in items" :key="q.seq" class="wrong-item mastered-item">
            <div class="wrong-head">
              <span class="q-no">#{{ q.seq }}</span>
              <a-tag color="arcoblue" size="small">{{ q.domain }}</a-tag>
              <a-tag :color="q.multi ? 'orangered' : 'gray'" size="small">{{ q.multi ? '多选' : '单选' }}</a-tag>
              <a-tag color="green" size="small">已掌握</a-tag>
              <span class="time">{{ q.mastered_at }}</span>
            </div>
            <p class="stem small">{{ q.stem }}</p>
            <div class="ans-line">
              <span>正确答案 <b class="answer">{{ fmtAns(q.correct_answer) }}</b></span>
            </div>
            <div class="wrong-actions">
              <a-button size="small" @click="$router.push('/q/' + q.seq)">查看题目</a-button>
              <a-button size="small" @click="unmaster(q.seq)">取消掌握</a-button>
            </div>
          </div>
        </template>

        <div class="pager">
          <a-button size="small" :disabled="page <= 1" @click="load(page - 1)">上一页</a-button>
          <span>第 {{ page }} / {{ totalPages }} 页 · 共 {{ total }} 题</span>
          <a-button size="small" :disabled="page >= totalPages" @click="load(page + 1)">下一页</a-button>
        </div>
      </div>
    </section>
  </div>
</template>

<script setup>
import { ref, computed, onMounted, onUnmounted } from 'vue'
import { useRouter } from 'vue-router'
import { Modal, Message } from '@arco-design/web-vue'
import { getDeviceId, apiFetch } from '../device.js'
import { loadActive, clearActive } from '../session.js'
import { currentMeta, refreshBankStore } from '../metaStore.js'

const router = useRouter()
const dev = () => getDeviceId()
const tab = ref('wrong')            // wrong = 当前错题 / mastered = 已掌握
const items = ref([])
const domains = computed(() => currentMeta.value?.domain_list || [])
const total = ref(0)
const page = ref(1)
const size = 20
const domain = ref('')
const loading = ref(true)
const starting = ref(false)
const clearing = ref(false)
const statsWrong = ref(0)
const masteredCount = ref(0)
const undoSeq = ref(0)
const undoBatch = ref(null)   // { count, seqs } 清空错题本后的撤销信息
let undoTimer = null
const totalPages = computed(() => Math.max(1, Math.ceil(total.value / size)))

function fmtAns(s) { return s ? s.split('').join('、') : '未作答' }

async function refreshStats() {
  try {
    const r = await apiFetch(`/api/stats?device_id=${encodeURIComponent(dev())}`)
    if (r.ok) {
      const d = await r.json()
      masteredCount.value = d.wrong_mastered || 0
      statsWrong.value = d.wrong || 0
    }
  } catch (e) { /* ignore */ }
}

onMounted(() => {
  refreshBankStore()   // 考域下拉来自题库元信息快照，无额外请求
  refreshStats()
  load(1)
})
onUnmounted(() => { if (undoTimer) clearTimeout(undoTimer) })

function switchTab(t) {
  if (tab.value === t) return
  tab.value = t
  items.value = []
  load(1)
}

async function load(p) {
  loading.value = true
  try {
    const params = new URLSearchParams({ device_id: dev(), page: p, size, domain: domain.value })
    const ep = tab.value === 'mastered' ? '/api/wrong/mastered?' : '/api/wrong?'
    const r = await apiFetch(ep + params)
    if (!r.ok) throw new Error('bad status')
    const data = await r.json()
    items.value = data.items || []
    total.value = data.total || 0
    page.value = data.page || p
    // 标记掌握/取消掌握后当前页可能变空：回退一页
    if (!items.value.length && total.value > 0 && page.value > 1) {
      await load(page.value - 1)
    }
  } catch (e) {
    Message.error('错题本加载失败，请稍后重试')
  } finally {
    loading.value = false
  }
}
function reload(p) { load(p) }

async function master(seq) {
  try {
    const r = await apiFetch('/api/wrong/master', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ device_id: dev(), seq }),
    })
    if (!r.ok) { Message.error('操作失败，请重试'); return }
    undoBatch.value = null
    undoSeq.value = seq
    if (undoTimer) clearTimeout(undoTimer)
    // 撤销条保留 15 秒，足够用户看清并决定是否撤销
    undoTimer = setTimeout(() => { undoSeq.value = 0 }, 15000)
    await Promise.all([refreshStats(), load(page.value)])
  } catch (e) {
    Message.error('网络异常，操作失败')
  }
}

async function unmaster(seq) {
  try {
    const r = await apiFetch('/api/wrong/unmaster', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ device_id: dev(), seq }),
    })
    if (!r.ok) { Message.error('操作失败，请重试'); return }
    Message.success(`已取消 #${seq} 的掌握标记，已回到错题本`)
    await Promise.all([refreshStats(), load(page.value)])
  } catch (e) {
    Message.error('网络异常，操作失败')
  }
}

function askClearWrong() {
  const n = total.value
  if (!n || clearing.value) return
  const label = domain.value ? `该考试领域下 ${n} 道错题` : `全部 ${n} 道错题`
  Modal.confirm({
    title: domain.value ? '清空该考试领域错题？' : '清空错题本？',
    content: `将把${label}标记为「已掌握」并移出错题本（可在「已掌握」中取消掌握）。答题记录与统计不受影响，15 秒内可撤销。`,
    okText: '清空', cancelText: '取消',
    okButtonProps: { status: 'danger' },
    onOk: doClearWrong,
  })
}

async function doClearWrong() {
  if (clearing.value) return
  clearing.value = true
  try {
    const r = await apiFetch('/api/wrong/clear', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ device_id: dev(), domain: domain.value }),
    })
    if (!r.ok) { Message.error('清空失败，请重试'); return }
    const d = await r.json()
    if (!d.cleared) { Message.info('当前暂无错题'); return }
    undoSeq.value = 0
    undoBatch.value = { count: d.cleared, seqs: d.seqs || [] }
    if (undoTimer) clearTimeout(undoTimer)
    undoTimer = setTimeout(() => { undoSeq.value = 0; undoBatch.value = null }, 15000)
    Message.success(`已清空 ${d.cleared} 道错题`)
    await Promise.all([refreshStats(), load(1)])
  } catch (e) {
    Message.error('网络异常，清空失败')
  } finally {
    clearing.value = false
  }
}

async function undoClear() {
  const b = undoBatch.value
  if (!b) return
  undoBatch.value = null
  if (undoTimer) { clearTimeout(undoTimer); undoTimer = null }
  try {
    const r = await apiFetch('/api/wrong/restore', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ device_id: dev(), seqs: b.seqs }),
    })
    if (!r.ok) { Message.error('撤销失败，请重试'); return }
    Message.success(`已恢复 ${b.count} 道错题`)
    await Promise.all([refreshStats(), load(1)])
  } catch (e) {
    Message.error('网络异常，撤销失败')
  }
}

async function undoMaster() {
  const seq = undoSeq.value
  if (!seq) return
  undoSeq.value = 0
  if (undoTimer) { clearTimeout(undoTimer); undoTimer = null }
  try {
    const r = await apiFetch('/api/wrong/unmaster', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ device_id: dev(), seq }),
    })
    if (!r.ok) { Message.error('撤销失败，请重试'); return }
    Message.success(`已撤销 #${seq} 的掌握标记`)
    await Promise.all([refreshStats(), load(page.value)])
  } catch (e) {
    Message.error('网络异常，撤销失败')
  }
}

async function doRepractice() {
  const seqs = items.value.map(q => q.seq)
  starting.value = true
  try {
    const r = await apiFetch('/api/exam/create', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ device_id: dev(), seqs, mode: 'practice', limit_min: 0, scope: '错题重练' }),
    })
    if (!r.ok) {
      const e = await r.json().catch(() => ({}))
      Message.warning(typeof e.detail === 'string' ? e.detail : '组卷失败，请重试')
      return
    }
    const examData = await r.json()
    clearActive()
    // 交接给首页答题界面：Exam.vue 在 setup 阶段同步读取并直接进入答题
    sessionStorage.setItem('aws_quiz_exam', JSON.stringify(examData))
    router.push('/')
  } catch (e) {
    Message.error('网络异常，组卷失败')
  } finally {
    starting.value = false
  }
}

function repractice() {
  if (!items.value.length || starting.value) return
  if (loadActive()) {
    Modal.confirm({
      title: '是否覆盖未完成的试卷？',
      content: '存在一份未提交的试卷，开始错题重练将放弃该试卷（原试卷作废，不计成绩）。',
      okText: '放弃并重练', cancelText: '取消',
      okButtonProps: { status: 'danger' },
      onOk: async () => {
        const a = loadActive()
        if (a) {
          try {
            await apiFetch(`/api/exams/${a.exam_id}?device_id=${encodeURIComponent(dev())}`, { method: 'DELETE' })
          } catch (e) { /* 忽略网络异常 */ }
          clearActive()
        }
        await doRepractice()
      },
    })
    return
  }
  doRepractice()
}
</script>
