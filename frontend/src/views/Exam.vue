<template>
  <div>
    <!-- ================= 首页 / 组卷配置 ================= -->
    <template v-if="phase === 'setup'">
      <template v-if="metaReady">
      <section class="hero exam-hero">
        <div class="hero-top">
          <div class="hero-main">
            <div class="hero-eyebrow">
              <span class="cert-tag">AWS CERTIFIED</span>
              <span class="eyebrow-text">{{ [meta.subtitle, meta.level].filter(Boolean).join(' · ') }}</span>
            </div>
            <h1>{{ meta.name }} 模拟考试</h1>
            <p class="hero-desc">{{ meta.tagline || (meta.title ? meta.title + '备考' : '') }}</p>
            <div class="hero-facts">
              <span v-for="(f, i) in (meta.facts || [])" :key="i">
                <b>{{ f.n }}</b> {{ f.unit }}<em v-if="f.note">{{ f.note }}</em>
              </span>
            </div>
          </div>
          <div class="hero-stats">
            <div class="stat"><b>{{ stats.exams ?? 0 }}</b><span>已完成考试</span></div>
            <div class="stat"><b>{{ stats.wrong ?? 0 }}</b><span>当前错题</span></div>
            <div class="stat"><b>{{ stats.rate ?? 0 }}<small>%</small></b><span>累计正确率</span></div>
          </div>
        </div>

        <div class="hero-domains">
          <div class="domains-head">
            <span class="ed-title">{{ meta.name.replace('AWS ', '') }} 考纲权重</span>
            <span class="ed-sub">官方计分占比</span>
          </div>
          <div class="domain-grid" :class="{ 'domains-5': weightList.length >= 5 }">
            <div v-for="d in weightList" :key="d.code" class="domain-tile" :class="d.code.toLowerCase()">
              <div class="dt-top">
                <span class="dt-code"><i class="dot"></i>{{ d.code }}</span>
                <b class="dt-pct">{{ d.pct }}%</b>
              </div>
              <div class="dt-name" :title="d.name">{{ d.name }}</div>
              <div class="dt-track"><i :style="{ width: d.pct + '%' }"></i></div>
            </div>
          </div>
        </div>
      </section>

      <!-- 未完成试卷恢复 -->
      <section v-if="resume" class="resume-bar">
        <div class="resume-info">
          <b>存在未完成的{{ resume.mode === 'recite' ? '背题' : '试卷' }}</b>
          <span>{{ modeLabel(resume.mode) }} · {{ resume.mode === 'recite' ? '已看' : '已作答' }} {{ resume.answered || 0 }} / {{ resume.total }}
            <template v-if="resume.mode !== 'recite' && resumeExpired"> · 已超时，继续作答后将自动提交试卷</template></span>
        </div>
        <div class="resume-actions">
          <a-button type="primary" size="small" :disabled="starting" @click="resumeExam">{{ resume.mode === 'recite' ? '继续背题' : '继续答题' }}</a-button>
          <a-button size="small" :disabled="starting" @click="discardResume">放弃{{ resume.mode === 'recite' ? '背题' : '试卷' }}</a-button>
        </div>
      </section>

      <!-- 快捷开始 -->
      <section class="quick-row">
        <button type="button" class="quick-card" :disabled="starting" @click="quickStart('real')">
          <span class="quick-title">全真模拟</span>
          <span class="quick-desc">{{ meta.exam_questions }} 题 · {{ meta.exam_minutes }} 分钟 · 考试模式 · 随机出题</span>
        </button>
        <button type="button" class="quick-card" :disabled="starting" @click="quickStart('seq')">
          <span class="quick-title">顺序练习</span>
          <span class="quick-desc">{{ meta.total }} 题 · 不限时 · 练习模式 · 顺序出题</span>
        </button>
        <button type="button" class="quick-card" :disabled="starting" @click="quickStart('sprint')">
          <span class="quick-title">快速练习</span>
          <span class="quick-desc">20 题 · 不限时 · 练习模式 · 随机出题</span>
        </button>
        <button type="button" class="quick-card" :disabled="starting" @click="quickStart('recite')">
          <span class="quick-title">背题模式</span>
          <span class="quick-desc">{{ meta.total }} 题 · 不限时 · 直接看答案解析</span>
        </button>
      </section>

      <section class="panel setup">
        <h3 class="panel-title">自定义组卷</h3>
        <div class="cfg-grid">
          <div class="cfg-item">
            <label>题目数量</label>
            <a-select v-model="cfg.count">
              <a-option :value="0">全部（{{ meta.total }} 题）</a-option>
              <a-option v-for="n in countChoices" :key="n.value" :value="n.value">{{ n.label }}</a-option>
              <a-option :value="-1">自定义题数</a-option>
            </a-select>
            <a-input-number v-if="cfg.count === -1" v-model="cfg.custom" :min="1" :max="meta.total" :precision="0" placeholder="请输入题数" />
          </div>
          <div class="cfg-item">
            <label>题目范围</label>
            <a-select v-model="cfg.only">
              <a-option value="all">全部题目</a-option>
              <a-option value="unanswered">仅未作答题目</a-option>
              <a-option value="wrong">仅错题（未掌握）</a-option>
            </a-select>
          </div>
          <div class="cfg-item">
            <label>考试领域</label>
            <a-select v-model="cfg.domain">
              <a-option value="">全部考试领域</a-option>
              <a-option v-for="d in domains" :key="d.code" :value="d.code">{{ d.code }} · {{ d.name }}（{{ d.count }}）</a-option>
            </a-select>
          </div>
          <div class="cfg-item">
            <label>时间限制</label>
            <a-select v-model="cfg.limit_min" :disabled="cfg.mode === 'recite'">
              <a-option :value="0">不限时</a-option>
              <a-option v-for="n in minuteChoices" :key="n.value" :value="n.value">{{ n.label }}</a-option>
              <a-option :value="-1">自定义时长</a-option>
            </a-select>
            <a-input-number v-if="cfg.limit_min === -1" v-model="cfg.customMin" :min="1" :precision="0" placeholder="请输入分钟数" />
          </div>
          <div class="cfg-item">
            <label>模式</label>
            <a-select v-model="cfg.mode">
              <a-option value="exam">考试模式（提交试卷后统一评分）</a-option>
              <a-option value="practice">练习模式（逐题即时反馈）</a-option>
              <a-option value="recite">背题模式（直接展示答案与解析）</a-option>
            </a-select>
          </div>
          <div class="cfg-item">
            <label>出题顺序</label>
            <a-select v-model="cfg.order">
              <a-option value="random">随机（随机抽题）</a-option>
              <a-option value="seq">顺序（按题号 1 → {{ meta.total }}）</a-option>
            </a-select>
          </div>
        </div>
        <div class="cfg-note">
          <a-tag :color="cfg.mode === 'exam' ? 'orange' : (cfg.mode === 'recite' ? 'green' : 'blue')">{{ modeLabel(cfg.mode) }}</a-tag>
          <span>{{ modeDesc }}</span>
        </div>
        <div class="actions">
          <a-button type="primary" size="large" :loading="starting" :disabled="starting" @click="startExam()">
            {{ cfg.mode === 'exam' ? '开始考试' : (cfg.mode === 'recite' ? '开始背题' : '开始练习') }}
          </a-button>
          <span class="hint">{{ effectiveCount }} 题 · {{ cfg.mode === 'recite' || cfg.limit_min === 0 ? '不限时' : effectiveMin + ' 分钟' }} · {{ cfg.order === 'seq' ? '顺序出题' : '随机出题' }} · {{ onlyLabel }}</span>
        </div>
        <div v-if="setupErr" class="err">{{ setupErr }}</div>
      </section>

      <section class="panel">
        <div class="filter-line">
          <h3 class="panel-title" style="margin:0">历史考试 <span class="hint">共 {{ historyTotal }} 次</span></h3>
          <a-button v-if="historyTotal" size="small" status="danger" :disabled="starting" @click="clearHistory">清空历史</a-button>
        </div>
        <div v-if="!history.length" class="empty">暂无历史考试记录</div>
        <template v-else>
          <div class="table-wrap">
            <table class="rec-table history-table">
              <thead><tr><th>范围</th><th>模式</th><th>得分</th><th>用时</th><th>时间</th><th></th></tr></thead>
              <tbody>
                <tr v-for="e in history" :key="e.exam_id">
                  <td>{{ fmtScope(e) }}</td>
                  <td>{{ modeShort(e.mode) }}</td>
                  <td :class="e.correct / e.total >= 0.7 ? 'ok' : 'bad'">{{ e.correct }}/{{ e.total }}</td>
                  <td>{{ fmtDur(e.duration_sec) }}</td>
                  <td class="time">{{ e.submitted_at || e.started_at }}</td>
                  <td class="row-actions">
                    <a-button size="mini" @click="viewHistory(e.exam_id)">查看</a-button>
                    <a-button size="mini" status="danger" @click="delHistory(e)">删除</a-button>
                  </td>
                </tr>
              </tbody>
            </table>
          </div>
          <div v-if="historyTotal > historySize" class="pager">
            <a-button size="small" :disabled="historyPage <= 1" @click="loadHistory(historyPage - 1)">上一页</a-button>
            <span>第 {{ historyPage }} / {{ historyPages }} 页 · 共 {{ historyTotal }} 次</span>
            <a-button size="small" :disabled="historyPage >= historyPages" @click="loadHistory(historyPage + 1)">下一页</a-button>
          </div>
        </template>
      </section>
      </template>

      <!-- 首次访问尚无本地快照：中性骨架占位，不展示任何写死的题库信息 -->
      <template v-else>
        <section class="hero exam-hero skeleton-hero" aria-busy="true" aria-label="正在加载题库信息">
          <div class="sk sk-eyebrow"></div>
          <div class="sk sk-title"></div>
          <div class="sk sk-desc"></div>
          <div class="sk-domain-row">
            <div v-for="n in 4" :key="n" class="sk sk-domain"></div>
          </div>
        </section>
        <section class="panel skeleton-panel" aria-hidden="true">
          <div v-for="n in 4" :key="n" class="sk sk-line"></div>
        </section>
      </template>
    </template>

    <!-- ================= 答题 ================= -->
    <ExamRunner v-else-if="phase === 'doing'" :key="runnerKey" :exam="exam"
                :initial-answers="resumeAnswers" :initial-idx="resumeIdx"
                :initial-marked="resumeMarked" :initial-viewed="resumeViewed"
                @done="onDone" @exit="onExit" />

    <!-- ================= 成绩单 ================= -->
    <template v-else-if="phase === 'result'">
      <section class="hero">
        <h1>{{ resultTitle }}</h1>
        <p>成绩单 · {{ result.submitted_at }}</p>
      </section>
      <section class="panel score-panel" :class="result.passed ? 'pass' : 'fail'">
        <div class="score-main">
          <div class="score-num">{{ result.rate }}<small>%</small></div>
          <div class="score-label">
            <b>{{ result.passed ? '✓ 通过' : '✗ 未通过' }}</b>
            <span>回答正确 {{ result.correct }} / {{ result.total }} 题（正确率 ≥ 70% 为合格）</span>
          </div>
        </div>
        <div class="score-meta">
          <span>用时 <b>{{ fmtDur(result.duration_sec) }}</b></span>
          <span>模式 <b>{{ modeShort(exam?.mode) }}</b></span>
          <span>范围 <b>{{ result.total }} 题</b></span>
        </div>
      </section>

      <section class="panel">
        <div class="filter-line">
          <h3 class="panel-title" style="margin:0">答题回顾</h3>
          <div class="review-filter">
            <a-button size="small" :type="reviewFilter === '' ? 'primary' : 'secondary'" @click="reviewFilter = ''">全部</a-button>
            <a-button size="small" :type="reviewFilter === 'wrong' ? 'primary' : 'secondary'" @click="reviewFilter = 'wrong'">仅错题</a-button>
          </div>
        </div>
        <div v-for="r in filteredResults" :key="r.seq" class="review-item" :class="r.correct ? 'right' : 'wrong'">
          <div class="review-head">
            <span class="q-no">#{{ r.seq }}</span>
            <b :class="r.correct ? 'ok' : 'bad'">{{ r.correct ? '✓ 正确' : '✗ 错误' }}</b>
            <span>作答答案 <b :class="r.correct ? 'ok' : 'bad'">{{ fmtAns(r.user_answer) }}</b></span>
            <span>正确答案 <b class="answer">{{ fmtAns(r.correct_answer) }}</b></span>
          </div>
          <QuestionMedia part="review-stem" :q="r" />
          <ul v-if="r.options && r.options.length" class="review-opts">
            <li v-for="o in r.options" :key="o.label"
                :class="{ correct: r.correct_answer.includes(o.label), wrong: (r.user_answer || '').includes(o.label) && !r.correct_answer.includes(o.label) }">
              <b>{{ o.label }}.</b> <QuestionMedia part="review-option" :q="r" :label="o.label" :text="o.text" />
            </li>
          </ul>
          <ExplainBox :text="r.explain || '原始资料未提供解析'" :tone="r.correct ? 'ok' : 'bad'" />
        </div>
        <div v-if="!filteredResults.length" class="empty">暂无符合条件的题目</div>
      </section>

      <div class="actions center">
        <a-button type="primary" size="large" @click="backToSetup">返回首页</a-button>
        <a-button size="large" @click="router.push('/wrong')">查看错题本</a-button>
      </div>
    </template>
  </div>
</template>

<script setup>
import { ref, computed, watch, onMounted } from 'vue'
import { useRouter } from 'vue-router'
import { Modal, Message } from '@arco-design/web-vue'
import ExamRunner from '../components/ExamRunner.vue'
import ExplainBox from '../components/ExplainBox.vue'
import QuestionMedia from '../components/QuestionMedia.vue'
import { getDeviceId, apiFetch } from '../device.js'
import { loadActive, clearActive } from '../session.js'
import { homeRequest } from '../homeSignal.js'
import { hydrateExam, clearChunkCache } from '../examStore.js'
import { currentMeta, refreshBankStore } from '../metaStore.js'

const router = useRouter()
const dev = () => getDeviceId()

// 题库元信息（名称 / 题量 / 权重 / 考试事实 / 考域）统一来自 metaStore（/api/banks 本地快照 + 后台校准），
// 首帧即当前题库的真实数据；未拿到前渲染骨架，不写死任何题库数值
const meta = computed(() => currentMeta.value || {})
const metaReady = computed(() => !!currentMeta.value)
const weightList = computed(() => meta.value.weights || [])
const domains = computed(() => meta.value.domain_list || [])
const stats = ref({})
const phase = ref('setup')          // setup / doing / result
const starting = ref(false)
const setupErr = ref('')

// count / limit_min 先置空，由当前题库的官方题量 / 时长（meta）填充
const cfg = ref({ count: null, custom: 30, domain: '', limit_min: null, customMin: 45, mode: 'exam', order: 'random', only: 'all' })
const exam = ref(null)
const resumeAnswers = ref({})
const resumeIdx = ref(0)
const resumeMarked = ref({})
const resumeViewed = ref({})
const runnerKey = ref(0)
const result = ref(null)
const resultFromHistory = ref(false)
const history = ref([])
const historyTotal = ref(0)
const historyPage = ref(1)
const historySize = 10
const reviewFilter = ref('')
const resume = ref(null)
const resumeExpired = ref(false)

const rawCount = computed(() => cfg.value.count === -1 ? (cfg.value.custom || 0) : (cfg.value.count ?? 0))
const effectiveCount = computed(() => rawCount.value || meta.value.total || 0)
const effectiveMin = computed(() => {
  if (cfg.value.mode === 'recite') return 0
  return cfg.value.limit_min === -1 ? (cfg.value.customMin || 0) : (cfg.value.limit_min ?? 0)
})

// 题量 / 时长选项由当前题库元信息生成（标准考试题量、标准考试时长标注在对应项上），不写死数值
const countChoices = computed(() => {
  const std = meta.value.exam_questions
  const total = meta.value.total || Infinity
  const list = [20, 50, std, 100].filter(n => Number.isFinite(n) && n > 0 && n <= total)
  return [...new Set(list)].sort((a, b) => a - b).map(n => ({ value: n, label: n === std ? `${n} 题（标准考试题量）` : `${n} 题` }))
})
const minuteChoices = computed(() => {
  const std = meta.value.exam_minutes
  const list = [30, 60, 90, std].filter(n => Number.isFinite(n) && n > 0)
  return [...new Set(list)].sort((a, b) => a - b).map(n => ({ value: n, label: n === std ? `${n} 分钟（标准考试时长）` : `${n} 分钟` }))
})

// 元信息到达 / 校准后同步默认组卷配置；用户手动改过的值不覆盖
watch(meta, (m, prev) => {
  if (!m || !m.name) return
  if (cfg.value.count === null || (prev && prev.exam_questions && cfg.value.count === prev.exam_questions)) {
    cfg.value.count = m.exam_questions ?? null
  }
  if (cfg.value.mode !== 'recite' && (cfg.value.limit_min === null || (prev && prev.exam_minutes && cfg.value.limit_min === prev.exam_minutes))) {
    cfg.value.limit_min = m.exam_minutes ?? null
  }
}, { immediate: true })
const onlyLabel = computed(() => ({ all: '全部题目', unanswered: '仅未作答题目', wrong: '仅错题' })[cfg.value.only] || '全部题目')
const modeDesc = computed(() => {
  if (cfg.value.mode === 'exam') return '答题过程中不显示正误，提交试卷后统一生成成绩单与解析，模拟真实考试环境。'
  if (cfg.value.mode === 'recite') return '直接展示每题正确选项与完整解析，不计分、不写入答题记录与错题本；可顺序或随机浏览，刷新后可从原题继续。'
  return '单选题选择后即时评分：回答正确将自动进入下一题，回答错误则展开解析；多选题需选择全部选项后点击「确认答案」进行评分；点击「查看解析」将按未作答计分。'
})
const filteredResults = computed(() =>
  reviewFilter.value === 'wrong' ? (result.value?.results || []).filter(r => !r.correct) : (result.value?.results || []))
const resultTitle = computed(() => {
  if (resultFromHistory.value) return '历史成绩'
  return exam.value?.mode === 'practice' ? '练习结果' : '考试结果'
})
const historyPages = computed(() => Math.max(1, Math.ceil(historyTotal.value / historySize)))

// 背题模式：强制不限时；切回其他模式时恢复上一次的时长选择
let prevLimit = null
watch(() => cfg.value.mode, (m, old) => {
  if (m === 'recite') {
    if (old !== 'recite' && cfg.value.limit_min !== 0) prevLimit = cfg.value.limit_min
    cfg.value.limit_min = 0
  } else if (old === 'recite' && cfg.value.limit_min === 0 && prevLimit !== null) {
    cfg.value.limit_min = prevLimit
    prevLimit = null
  }
})

function modeLabel(m) {
  return m === 'exam' ? '考试模式' : (m === 'recite' ? '背题模式' : '练习模式')
}
function modeShort(m) {
  return m === 'exam' ? '考试' : (m === 'recite' ? '背题' : '练习')
}

function fmtDur(sec) {
  sec = Number(sec || 0)
  const m = Math.floor(sec / 60), s = sec % 60
  return `${m}分${String(s).padStart(2, '0')}秒`
}
function fmtAns(s) { return s ? s.split('').join('、') : '未作答' }
function fmtScope(e) {
  const s = e.scope || ''
  if (s === 'all') return `全部 ${e.total} 题`
  if (s.startsWith('count=')) return `${s.slice(6)} 题`
  if (s === 'wrong') return '错题重练'
  return s
}
function errText(e, fallback) {
  const d = e && e.detail
  return typeof d === 'string' && d ? d : fallback
}

// ===== 数据加载 =====
async function loadHistory(p = historyPage.value) {
  p = Math.max(1, p)
  try {
    const r = await apiFetch(`/api/exams?device_id=${encodeURIComponent(dev())}&size=${historySize}&page=${p}`)
    if (!r.ok) throw new Error('bad status')
    const d = await r.json()
    history.value = d.items || []
    historyTotal.value = d.total || 0
    historyPage.value = d.page || p
    // 删除后当前页可能变空：回退一页
    if (!history.value.length && historyTotal.value > 0 && historyPage.value > 1) {
      await loadHistory(historyPage.value - 1)
    }
  } catch (e) {
    Message.error('历史考试加载失败，请稍后重试')
  }
}
async function refreshStats() {
  try {
    const r = await apiFetch(`/api/stats?device_id=${encodeURIComponent(dev())}`)
    if (r.ok) stats.value = await r.json()
  } catch (e) { /* 统计加载失败不阻塞页面 */ }
}
function checkResume() {
  const a = loadActive()
  resume.value = a
  resumeExpired.value = !!(a && a.mode !== 'recite' && a.expires_at && a.expires_at <= Math.floor(Date.now() / 1000))
}

// ===== 未完成试卷恢复 =====
async function resumeExam() {
  const a = loadActive()
  if (!a) { resume.value = null; return }
  starting.value = true
  try {
    const r = await apiFetch(`/api/exam/${a.exam_id}/paper?device_id=${encodeURIComponent(dev())}`)
    if (!r.ok) {
      clearActive(); resume.value = null
      Message.warning('该试卷已失效或已提交，无法继续')
      await Promise.all([loadHistory(), refreshStats()])
      return
    }
    exam.value = hydrateExam(await r.json())
    resumeAnswers.value = a.answers || {}
    resumeIdx.value = a.idx || 0
    resumeMarked.value = a.marked || {}
    resumeViewed.value = a.viewed || {}
    runnerKey.value++
    resume.value = null
    phase.value = 'doing'
  } catch (e) {
    Message.error('网络异常，恢复失败')
  } finally {
    starting.value = false
  }
}
function discardResume() {
  const a0 = loadActive()
  const recite = a0?.mode === 'recite'
  Modal.confirm({
    title: `放弃未完成的${recite ? '背题' : '试卷'}？`,
    content: recite ? '已看进度将被清除，本次背题会话结束（不计分、不保存答题记录）。' : '已作答内容将被清除，本次试卷作废（不计成绩，不保存答题记录）。',
    okText: '放弃', cancelText: '取消',
    okButtonProps: { status: 'danger' },
    onBeforeOk: async () => {
      const a = loadActive()
      if (a) {
        try {
          await apiFetch(`/api/exams/${a.exam_id}?device_id=${encodeURIComponent(dev())}`, { method: 'DELETE' })
        } catch (e) { /* 忽略网络异常，本地标记照常清除 */ }
      }
      clearActive(); resume.value = null
      return true
    },
  })
}

// ===== 开始考试 =====
const QUICK_PRESETS = computed(() => {
  const total = meta.value.total || 0
  const qn = meta.value.exam_questions || 0
  const mins = meta.value.exam_minutes || 0
  return {
    real: { title: '全真模拟', desc: `${qn} 题 · ${mins} 分钟 · 考试模式 · 随机出题`, preset: { count: qn, limit_min: mins, mode: 'exam', order: 'random', only: 'all', domain: '' } },
    seq: { title: '顺序练习', desc: `${total} 题 · 不限时 · 练习模式 · 按题号顺序`, preset: { count: 0, limit_min: 0, mode: 'practice', order: 'seq', only: 'all', domain: '' } },
    sprint: { title: '快速练习', desc: '20 题 · 不限时 · 练习模式 · 随机出题', preset: { count: 20, limit_min: 0, mode: 'practice', order: 'random', only: 'all', domain: '' } },
    recite: { title: '背题模式', desc: `${total} 题 · 不限时 · 直接展示正确选项与解析 · 按题号顺序`, preset: { count: 0, limit_min: 0, mode: 'recite', order: 'seq', only: 'all', domain: '' } },
  }
})
// 快捷入口统一二次确认，不直接进入刷题界面
function quickStart(kind) {
  if (starting.value) return
  const p = QUICK_PRESETS.value[kind]
  if (!p) return
  const tip = p.preset.mode === 'exam'
    ? '；考试模式下中途退出将不保存成绩'
    : (p.preset.mode === 'recite' ? '；背题不计分、不写入答题记录，退出即结束本次背题' : '')
  Modal.confirm({
    title: `开始${p.title}？`,
    content: `${p.desc}。确认后将立即生成${p.preset.mode === 'recite' ? '背题列表' : '试卷'}并进入${p.preset.mode === 'recite' ? '背题' : '答题'}${tip}。`,
    okText: p.preset.mode === 'recite' ? '开始背题' : '开始',
    cancelText: '取消',
    onOk: () => {
      Object.assign(cfg.value, p.preset)
      startExam()
    },
  })
}

function startExam(fromConfirm = false) {
  if (fromConfirm !== true && loadActive()) {
    Modal.confirm({
      title: '放弃未完成的试卷？',
      content: '存在一份未提交的试卷，开始新的考试将放弃该试卷（原试卷作废，不计成绩）。',
      okText: '放弃并开始', cancelText: '取消',
      onOk: async () => {
        const a = loadActive()
        if (a) {
          try {
            await apiFetch(`/api/exams/${a.exam_id}?device_id=${encodeURIComponent(dev())}`, { method: 'DELETE' })
          } catch (e) { /* 忽略网络异常 */ }
          clearActive()
        }
        doStart()
      },
    })
    return
  }
  doStart()
}

async function doStart() {
  if (starting.value) return
  setupErr.value = ''
  const raw = rawCount.value
  const min = effectiveMin.value
  if (cfg.value.count === -1 && (!raw || raw < 1)) { setupErr.value = '自定义题数必须大于 0'; return }
  if (cfg.value.count !== 0 && cfg.value.count !== -1 && raw < 1) { setupErr.value = '题数必须大于 0'; return }
  const recite = cfg.value.mode === 'recite'
  if (!recite && cfg.value.limit_min === -1 && (!min || min < 1)) { setupErr.value = '自定义时长必须大于 0 分钟'; return }
  starting.value = true
  try {
    const r = await apiFetch('/api/exam/create', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        device_id: dev(), count: Math.round(raw),
        domain: cfg.value.domain,
        mode: cfg.value.mode,
        limit_min: recite ? 0 : Math.round(min),
        order: cfg.value.order,
        only: cfg.value.only,
      }),
    })
    if (!r.ok) {
      const e = await r.json().catch(() => ({}))
      setupErr.value = errText(e, '参数不合法，请检查题数与时长后重试')
      return
    }
    const data = await r.json()
    // 组卷成功后再清掉旧试卷的本地恢复标记（失败时保留，不丢旧进度）
    clearActive()
    exam.value = hydrateExam(data)
    clearChunkCache(data.exam_id)
    resumeAnswers.value = {}
    resumeIdx.value = 0
    resumeMarked.value = {}
    resumeViewed.value = {}
    runnerKey.value++
    result.value = null
    resultFromHistory.value = false
    resume.value = null
    phase.value = 'doing'
  } catch (e) {
    setupErr.value = '网络异常，组卷失败，请重试'
  } finally {
    starting.value = false
  }
}

function onDone(data) {
  result.value = data
  resultFromHistory.value = false
  phase.value = 'result'
  reviewFilter.value = ''
  window.scrollTo({ top: 0 })
  Promise.all([loadHistory(1), refreshStats()])
  checkResume()
}
function onExit() {
  exam.value = null
  phase.value = 'setup'
  Promise.all([loadHistory(), refreshStats()])
  checkResume()
}
function backToSetup() {
  phase.value = 'setup'
  exam.value = null
  result.value = null
  resultFromHistory.value = false
  checkResume()
  loadHistory()
}

// ===== 历史考试 =====
async function viewHistory(examId) {
  try {
    const r = await apiFetch(`/api/exams/${examId}?device_id=${encodeURIComponent(dev())}`)
    if (!r.ok) {
      const e = await r.json().catch(() => ({}))
      Message.error(errText(e, '加载成绩单失败'))
      return
    }
    const data = await r.json()
    exam.value = { exam_id: examId, mode: data.exam.mode, total: data.exam.total }
    result.value = {
      total: data.exam.total, correct: data.exam.correct,
      rate: Math.round((data.exam.correct || 0) / data.exam.total * 1000) / 10,
      passed: (data.exam.correct || 0) / data.exam.total >= 0.7,
      duration_sec: data.exam.duration_sec, submitted_at: data.exam.submitted_at,
      results: data.items.map(i => ({
        seq: i.seq, user_answer: i.user_answer, correct_answer: i.correct_answer,
        correct: !!i.is_correct, explain: i.explain || '', stem: i.stem || '',
        options: i.options || [], images: i.images || null,
      })),
    }
    resultFromHistory.value = true
    phase.value = 'result'
    reviewFilter.value = ''
    window.scrollTo({ top: 0 })
  } catch (e) {
    Message.error('网络异常，加载成绩单失败')
  }
}

function delHistory(e) {
  Modal.confirm({
    title: '删除该次考试记录？',
    content: `「${fmtScope(e)}」得分 ${e.correct ?? '-'}/${e.total}。删除后将同时清除该次考试产生的 ${e.total} 条答题记录，相应错题将移出错题本。`,
    okText: '删除', cancelText: '取消',
    okButtonProps: { status: 'danger' },
    onOk: async () => {
      try {
        const r = await apiFetch(`/api/exams/${e.exam_id}?device_id=${encodeURIComponent(dev())}`, { method: 'DELETE' })
        if (!r.ok) { Message.error('删除失败，请重试'); return }
        Message.success('已删除该次考试记录')
        const nextPage = history.value.length === 1 && historyPage.value > 1 ? historyPage.value - 1 : historyPage.value
        await Promise.all([loadHistory(nextPage), refreshStats()])
        checkResume()
      } catch (err) {
        Message.error('网络异常，删除失败')
      }
    },
  })
}

function clearHistory() {
  Modal.confirm({
    title: '清空全部历史考试？',
    content: `共 ${historyTotal.value} 次考试记录将全部删除，并同时清除这些考试产生的答题记录，错题本内容将相应减少。此操作不可恢复。`,
    okText: '清空', cancelText: '取消',
    okButtonProps: { status: 'danger' },
    onOk: async () => {
      try {
        const r = await apiFetch('/api/exams/clear', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ device_id: dev() }),
        })
        if (!r.ok) { Message.error('清空失败，请重试'); return }
        Message.success('已清空历史考试')
        await Promise.all([loadHistory(1), refreshStats()])
        checkResume()
      } catch (err) {
        Message.error('网络异常，清空失败')
      }
    },
  })
}

// 点左上角 LOGO 回首页（当前已在 / 路由时路由不变）：复位到组卷首页；
// 未交卷试卷/背题进度仍保存在本地会话中，首页顶部会显示「继续答题 / 继续背题」入口。
watch(homeRequest, () => {
  if (phase.value === 'setup') return
  const wasDoing = phase.value === 'doing'
  starting.value = false
  exam.value = null
  result.value = null
  resultFromHistory.value = false
  phase.value = 'setup'
  window.scrollTo({ top: 0 })
  Promise.all([loadHistory(1), refreshStats()])
  checkResume()
  if (wasDoing) {
    const a = loadActive()
    Message.info(a?.mode === 'recite'
      ? '已返回首页，背题进度已保留，可继续背题'
      : '已返回首页，答题进度已保留，可继续答题')
  }
})

function consumeHandoff() {
  // 错题本「重练当前页错题」交接：同步消费预组卷，立即进入答题（不等待元数据加载）
  const cached = sessionStorage.getItem('aws_quiz_exam')
  if (!cached) return
  sessionStorage.removeItem('aws_quiz_exam')
  try {
    const data = JSON.parse(cached)
    exam.value = hydrateExam(data)
    clearChunkCache(data.exam_id)
    resumeAnswers.value = {}
    resumeIdx.value = 0
    resumeMarked.value = {}
    resumeViewed.value = {}
    runnerKey.value++
    result.value = null
    resultFromHistory.value = false
    phase.value = 'doing'
    resume.value = null
  } catch (e) { /* 损坏的交接数据忽略，停留在首页 */ }
}

onMounted(() => {
  consumeHandoff()
  checkResume()
  refreshBankStore()   // 后台校准题库元信息（有本地快照时首帧已同步渲染）
  refreshStats()
  loadHistory(1)
})
</script>
