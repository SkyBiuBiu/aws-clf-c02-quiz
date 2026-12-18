<template>
  <div>
    <!-- 阶段一：配置 -->
    <section v-if="phase === 'setup'" class="hero">
      <h1>模拟考试</h1>
      <p>按题量、考域、时间和模式自由组卷 · 计时到点自动交卷</p>
    </section>

    <section v-if="phase === 'setup'" class="panel setup">
      <div class="cfg-grid">
        <div class="cfg-item">
          <label>题目范围</label>
          <select v-model="cfg.count">
            <option :value="0">全量（{{ meta.total || 719 }} 题）</option>
            <option :value="20">20 题</option>
            <option :value="50">50 题</option>
            <option :value="65">65 题（真实考试题量）</option>
            <option :value="100">100 题</option>
            <option :value="-1">自定义…</option>
          </select>
          <input v-if="cfg.count === -1" v-model.number="cfg.custom" type="number" min="1" :max="meta.total || 719"
                 placeholder="输入题数" class="custom-count" />
        </div>
        <div class="cfg-item">
          <label>考域</label>
          <select v-model="cfg.domain">
            <option value="">全部考域</option>
            <option v-for="d in domains" :key="d.code" :value="d.code">{{ d.code }} · {{ d.name }}（{{ d.count }}）</option>
          </select>
        </div>
        <div class="cfg-item">
          <label>时间限制</label>
          <select v-model="cfg.limit_min">
            <option :value="0">不限时</option>
            <option :value="30">30 分钟</option>
            <option :value="60">60 分钟</option>
            <option :value="90">90 分钟（真实考试时长）</option>
            <option :value="-1">自定义…</option>
          </select>
          <input v-if="cfg.limit_min === -1" v-model.number="cfg.customMin" type="number" min="1"
                 placeholder="分钟" class="custom-count" />
        </div>
        <div class="cfg-item">
          <label>模式</label>
          <select v-model="cfg.mode">
            <option value="exam">考试模式（交卷后统一出分）</option>
            <option value="practice">练习模式（每题即反馈）</option>
          </select>
        </div>
      </div>
      <div class="cfg-note">
        <span class="badge single">{{ cfg.mode === 'exam' ? '考试模式' : '练习模式' }}</span>
        {{ cfg.mode === 'exam'
          ? '答题时不显示对错，交卷后才能看成绩单和解析——贴近真实考试。'
          : '每提交一题立即显示对错和解析，适合边学边练。' }}
      </div>
      <div class="actions">
        <button @click="startExam" :disabled="starting" class="btn primary">
          {{ starting ? '组卷中…' : '开始考试' }}
        </button>
        <span class="hint">{{ effectiveCount }} 题 · {{ cfg.limit_min === 0 ? '不限时' : effectiveMin + ' 分钟' }}</span>
      </div>
      <div v-if="setupErr" class="err">{{ setupErr }}</div>
    </section>

    <section v-if="phase === 'setup'" class="panel">
      <h3 style="margin-top:0">历史考试</h3>
      <div v-if="!history.length" class="empty">还没有考试记录</div>
      <table v-else class="rec-table">
        <thead><tr><th>范围</th><th>模式</th><th>得分</th><th>用时</th><th>时间</th><th></th></tr></thead>
        <tbody>
          <tr v-for="e in history" :key="e.exam_id">
            <td>{{ e.scope }}</td>
            <td>{{ e.mode === 'exam' ? '考试' : '练习' }}</td>
            <td :class="e.correct / e.total >= 0.7 ? 'ok' : 'bad'">{{ e.correct }}/{{ e.total }}</td>
            <td>{{ fmtDur(e.duration_sec) }}</td>
            <td class="time">{{ e.started_at }}</td>
            <td><button @click="viewHistory(e.exam_id)" class="btn ghost small-btn">查看</button></td>
          </tr>
        </tbody>
      </table>
    </section>

    <!-- 阶段二：答题 -->
    <template v-if="phase === 'doing'">
      <section class="panel exam-bar">
        <div class="exam-meta">
          <span>考试进行中</span>
          <span class="badge" :class="exam.mode === 'exam' ? 'multi' : 'single'">
            {{ exam.mode === 'exam' ? '考试模式' : '练习模式' }}
          </span>
        </div>
        <div class="timer" :class="{ urgent: remainSec !== null && remainSec < 300 }">
          {{ timerText }}
        </div>
      </section>

      <section class="panel">
        <div class="progress-line">
          <div class="progress-track"><div class="progress-fill" :style="{ width: progressPct + '%' }"></div></div>
          <span>{{ answeredCount }} / {{ exam.total }} 已作答</span>
        </div>

        <div class="q-head">
          <span class="q-no big">#{{ current.seq }}</span>
          <span v-if="current.orig !== current.seq" class="orig">原题号 {{ current.orig }}</span>
          <span class="badge" :class="current.multi ? 'multi' : 'single'">{{ current.multi ? '多选题' : '单选题' }}</span>
          <span class="badge domain-badge">{{ current.domain }}</span>
        </div>
        <p class="stem">{{ current.stem }}</p>

        <div class="options">
          <label v-for="opt in current.options" :key="opt.label"
                 class="option" :class="optClass(opt.label)">
            <input :type="current.multi ? 'checkbox' : 'radio'"
                   :name="'q' + current.seq"
                   :value="opt.label"
                   :checked="isSelected(opt.label)"
                   @change="toggleOpt(opt.label)" />
            <span class="opt-label">{{ opt.label }}</span>
            <span class="opt-text">{{ opt.text }}</span>
          </label>
        </div>

        <!-- 练习模式：每题即反馈 -->
        <div v-if="exam.mode === 'practice' && feedback[current.seq]" class="inline-feedback">
          <p :class="feedback[current.seq].correct ? 'ok' : 'bad'">
            {{ feedback[current.seq].correct ? '✓ 回答正确' : '✗ 回答错误' }}
            　正确答案：<b>{{ feedback[current.seq].correct_answer }}</b>
          </p>
          <div class="explain"><h3>解析</h3><p>{{ feedback[current.seq].explain || '原始资料未提供解析' }}</p></div>
        </div>

        <div class="nav-row">
          <button @click="prevQ" :disabled="idx === 0" class="btn ghost">← 上一题</button>
          <button v-if="idx < exam.total - 1" @click="nextQ" class="btn">下一题 →</button>
          <button v-else @click="submitExam" :disabled="submitting" class="btn primary">
            {{ submitting ? '交卷中…' : '交卷' }}
          </button>
        </div>
      </section>

      <section class="panel">
        <h3 style="margin-top:0">答题卡</h3>
        <div class="card-grid">
          <button v-for="(q, i) in exam.questions" :key="q.seq"
                  @click="jumpTo(i)"
                  class="card-cell"
                  :class="{ cur: i === idx, done: answers[q.seq] && answers[q.seq].length,
                            right: markedRight(q.seq), wrong: markedWrong(q.seq) }">
            {{ i + 1 }}
          </button>
        </div>
        <div class="card-legend">
          <span><i class="lg done"></i>已作答</span>
          <span><i class="lg"></i>未作答</span>
          <span v-if="exam.mode === 'practice'"><i class="lg right"></i>正确</span>
          <span v-if="exam.mode === 'practice'"><i class="lg wrong"></i>错误</span>
          <span class="legend-current"><i class="lg cur"></i>当前</span>
        </div>
        <div class="submit-row">
          <button @click="submitExam" :disabled="submitting" class="btn primary">
            {{ submitting ? '交卷中…' : '交卷并查看成绩' }}
          </button>
          <button @click="abandon" class="btn ghost">退出考试</button>
        </div>
      </section>
    </template>

    <!-- 阶段三：成绩单 -->
    <section v-if="phase === 'result'" class="result-panel">
      <section class="hero">
        <h1>考试完成</h1>
        <p>成绩单 · {{ result.submitted_at }}</p>
      </section>
      <section class="panel score-panel" :class="result.passed ? 'pass' : 'fail'">
        <div class="score-main">
          <div class="score-num">{{ result.rate }}<small>%</small></div>
          <div class="score-label">
            <b>{{ result.passed ? '✓ 通过' : '✗ 未通过' }}</b>
            <span>答对 {{ result.correct }} / {{ result.total }} 题（≥70% 通过）</span>
          </div>
        </div>
        <div class="score-meta">
          <span>用时 <b>{{ fmtDur(result.duration_sec) }}</b></span>
          <span>模式 <b>{{ exam.mode === 'exam' ? '考试' : '练习' }}</b></span>
          <span>范围 <b>{{ exam.total }} 题</b></span>
        </div>
      </section>

      <section class="panel">
        <div class="filter-line">
          <h3 style="margin:0">答题回顾</h3>
          <div>
            <button @click="reviewFilter = ''" class="btn ghost small-btn" :class="{ active: reviewFilter === '' }">全部</button>
            <button @click="reviewFilter = 'wrong'" class="btn ghost small-btn" :class="{ active: reviewFilter === 'wrong' }">仅看错题</button>
          </div>
        </div>
        <div v-for="(r, i) in filteredResults" :key="r.seq" class="review-item" :class="r.correct ? 'right' : 'wrong'">
          <div class="review-head">
            <span class="q-no">#{{ r.seq }}</span>
            <span :class="r.correct ? 'ok' : 'bad'">{{ r.correct ? '✓ 正确' : '✗ 错误' }}</span>
            <span>你的答案 <b>{{ r.user_answer || '未作答' }}</b></span>
            <span>正确答案 <b class="answer">{{ r.correct_answer }}</b></span>
          </div>
          <p class="stem small">{{ r.stem }}</p>
          <div class="explain"><h3>解析</h3><p>{{ r.explain || '原始资料未提供解析' }}</p></div>
        </div>
      </section>

      <div class="actions center">
        <button @click="backToSetup" class="btn primary">再考一次</button>
        <router-link to="/wrong" class="btn ghost">去错题本</router-link>
      </div>
    </section>
  </div>
</template>

<script setup>
import { ref, computed, onMounted, onUnmounted } from 'vue'
import { getDeviceId } from '../device.js'

const device = getDeviceId()
const meta = ref({})
const domains = ref([])
const phase = ref('setup')          // setup / doing / result
const starting = ref(false)
const submitting = ref(false)
const setupErr = ref('')

const cfg = ref({ count: 50, custom: 30, domain: '', limit_min: 60, customMin: 45, mode: 'exam' })
const exam = ref(null)
const idx = ref(0)
const answers = ref({})            // seq -> 'ABC'
const feedback = ref({})           // 练习模式每题反馈
const result = ref(null)
const history = ref([])
const reviewFilter = ref('')

const remainSec = ref(null)
let timerHandle = null

const effectiveCount = computed(() => {
  const c = cfg.value.count
  if (c === -1) return cfg.value.custom || 0
  return c || meta.value.total || 719
})
const effectiveMin = computed(() => cfg.value.limit_min === -1 ? (cfg.value.customMin || 0) : cfg.value.limit_min)

const current = computed(() => exam.value?.questions?.[idx.value] || {})
const answeredCount = computed(() => exam.value ? exam.value.questions.filter(q => (answers.value[q.seq] || '').length).length : 0)
const progressPct = computed(() => exam.value ? Math.round(answeredCount.value / exam.value.total * 100) : 0)
const timerText = computed(() => {
  if (remainSec.value === null) return '不限时'
  const m = Math.floor(remainSec.value / 60), s = remainSec.value % 60
  return `${String(m).padStart(2, '0')}:${String(s).padStart(2, '0')}`
})
const filteredResults = computed(() =>
  reviewFilter.value === 'wrong' ? (result.value?.results || []).filter(r => !r.correct) : (result.value?.results || []))

function fmtDur(sec) {
  sec = Number(sec || 0)
  const m = Math.floor(sec / 60), s = sec % 60
  return `${m}分${String(s).padStart(2, '0')}秒`
}

onMounted(async () => {
  const [m, d] = await Promise.all([
    fetch('/api/meta').then(r => r.json()),
    fetch('/api/domains').then(r => r.json()),
  ])
  meta.value = m
  domains.value = d
  loadHistory()
  // 错题本"重练"入口：从 sessionStorage 取预组卷
  const cached = sessionStorage.getItem('aws_quiz_exam')
  if (cached) {
    sessionStorage.removeItem('aws_quiz_exam')
    exam.value = JSON.parse(cached)
    answers.value = {}
    feedback.value = {}
    idx.value = 0
    phase.value = 'doing'
    startTimer()
  }
})
onUnmounted(() => clearInterval(timerHandle))

async function loadHistory() {
  const r = await fetch(`/api/exams?device_id=${device}&size=10`)
  const data = await r.json()
  history.value = data.items || []
}

async function startExam() {
  setupErr.value = ''
  const count = effectiveCount.value
  if (!count || count < 1) { setupErr.value = '题数必须大于 0'; return }
  starting.value = true
  try {
    const r = await fetch('/api/exam/create', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        device_id: device, count,
        domain: cfg.value.domain,
        mode: cfg.value.mode,
        limit_min: effectiveMin.value,
      }),
    })
    if (!r.ok) { const e = await r.json().catch(() => ({})); setupErr.value = e.detail || '组卷失败'; return }
    exam.value = await r.json()
    answers.value = {}
    feedback.value = {}
    idx.value = 0
    result.value = null
    phase.value = 'doing'
    startTimer()
  } finally {
    starting.value = false
  }
}

function startTimer() {
  clearInterval(timerHandle)
  remainSec.value = exam.value.limit_min ? exam.value.limit_min * 60 : null
  if (remainSec.value === null) return
  timerHandle = setInterval(() => {
    remainSec.value = Math.max(0, remainSec.value - 1)
    if (remainSec.value === 0) {
      clearInterval(timerHandle)
      submitExam(true)
    }
  }, 1000)
}

function isSelected(label) { return (answers.value[current.value.seq] || '').includes(label) }
function toggleOpt(label) {
  if (!current.value.seq) return
  const seq = current.value.seq, multi = current.value.multi
  let cur = answers.value[seq] || ''
  if (multi) {
    cur = cur.includes(label) ? cur.replace(label, '') : (cur + label)
    const sorted = cur.split('').sort().join('')
    answers.value = { ...answers.value, [seq]: sorted }
  } else {
    answers.value = { ...answers.value, [seq]: label }
  }
  // 练习模式：即时判分（/api/check 不落库，交卷时统一落库）
  if (exam.value.mode === 'practice') {
    fetch('/api/check', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ device_id: device, seq, answer: answers.value[seq] }),
    }).then(r => r.json()).then(d => {
      feedback.value = { ...feedback.value, [seq]: d }
    })
  }
}
function optClass(label) {
  if (exam.value?.mode !== 'practice' || !feedback.value[current.value.seq]) return ''
  const fb = feedback.value[current.value.seq]
  if (fb.correct_answer.includes(label)) return 'correct-opt'
  if ((fb.user_answer || '').includes(label) && !fb.correct_answer.includes(label)) return 'wrong-opt'
  return ''
}
function markedRight(seq) { return !!feedback.value[seq]?.correct }
function markedWrong(seq) { return !!feedback.value[seq] && !feedback.value[seq].correct }

function nextQ() { if (idx.value < exam.value.total - 1) idx.value++ }
function prevQ() { if (idx.value > 0) idx.value-- }
function jumpTo(i) { idx.value = i }

async function submitExam(auto = false) {
  if (submitting.value || !exam.value) return
  if (!auto && answeredCount.value < exam.value.total && !confirm(`还有 ${exam.value.total - answeredCount.value} 题未作答，确定交卷？`)) return
  clearInterval(timerHandle)
  submitting.value = true
  try {
    const payload = exam.value.questions.map(q => ({ seq: q.seq, answer: answers.value[q.seq] || '' }))
    const r = await fetch('/api/exam/submit', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ exam_id: exam.value.exam_id, device_id: device, answers: payload }),
    })
    if (!r.ok) { const e = await r.json().catch(() => ({})); alert(e.detail || '交卷失败'); return }
    result.value = await r.json()
    phase.value = 'result'
    reviewFilter.value = ''
    loadHistory()
  } finally {
    submitting.value = false
  }
}

function abandon() {
  if (!confirm('退出将丢弃本次考试，确定退出？')) return
  clearInterval(timerHandle)
  backToSetup()
}
function backToSetup() { phase.value = 'setup'; exam.value = null; result.value = null; remainSec.value = null }

async function viewHistory(examId) {
  const r = await fetch(`/api/exams/${examId}?device_id=${device}`)
  const data = await r.json()
  exam.value = { exam_id: examId, mode: data.exam.mode, total: data.exam.total, questions: data.items.map(i => ({ seq: i.seq })) }
  result.value = {
    total: data.exam.total, correct: data.exam.correct,
    rate: Math.round((data.exam.correct || 0) / data.exam.total * 1000) / 10,
    passed: (data.exam.correct || 0) / data.exam.total >= 0.7,
    duration_sec: data.exam.duration_sec, submitted_at: data.exam.submitted_at,
    results: data.items.map(i => ({
      seq: i.seq, user_answer: i.user_answer, correct_answer: i.correct_answer,
      correct: !!i.is_correct, explain: i.explain || '', stem: i.stem || '',
    })),
  }
  phase.value = 'result'
  reviewFilter.value = ''
}
</script>
