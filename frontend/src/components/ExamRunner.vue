<template>
  <div class="exam-shell">
    <!-- 顶部粘性状态条 -->
    <div class="exam-topbar">
      <div class="exam-topbar-in">
        <a-button class="sheet-toggle" size="small" @click="sheetOpen = true">
          答题卡 {{ answeredCount }}/{{ exam.total }}
        </a-button>
        <a-tag :color="exam.mode === 'exam' ? 'orange' : 'blue'">
          {{ exam.mode === 'exam' ? '考试模式' : '练习模式' }}
        </a-tag>
        <div class="progress-track">
          <div class="progress-fill" :style="{ width: progressPct + '%' }"></div>
        </div>
        <span class="topbar-count">{{ idx + 1 }} / {{ exam.total }}</span>
        <span class="timer-inline" :class="{ urgent: remainSec !== null && remainSec < 300 }">{{ timerText }}</span>
      </div>
    </div>

    <div class="exam-layout">
      <!-- 左侧答题卡：桌面粘性悬浮；<1024 收成抽屉 -->
      <aside class="sheet-col" :class="{ open: sheetOpen }">
        <div class="sheet-backdrop" @click="sheetOpen = false"></div>
        <AnswerSheet class="sheet-panel"
                     :questions="exam.questions"
                     :answers="answers"
                     :feedback="feedback"
                     :current-idx="idx"
                     :mode="exam.mode"
                     :submitting="submitting"
                     @jump="onJump"
                     @submit="askSubmit"
                     @exit="exitExam"
                     @close="sheetOpen = false" />
      </aside>

      <!-- 右侧题面 -->
      <div class="q-col">
        <section class="panel q-panel">
          <div class="q-head">
            <span class="q-no big">#{{ current.seq }}</span>
            <span v-if="current.orig !== current.seq" class="orig">原题号 {{ current.orig }}</span>
            <a-tag :color="current.multi ? 'orangered' : 'gray'" size="small">
              {{ current.multi ? '多选题' : '单选题' }}
            </a-tag>
            <a-tag color="arcoblue" size="small">{{ current.domain }}</a-tag>
            <span class="q-head-spacer"></span>
            <a-button v-if="showExplainBtn" type="text" size="small" @click="viewExplain">查看解析</a-button>
          </div>

          <p class="stem">{{ current.stem }}</p>
          <p v-if="current.multi" class="multi-tip">
            {{ exam.mode === 'practice' ? '多选题 · 选出全部正确项后点「确认答案」才判分' : '多选题 · 选出全部正确项' }}
          </p>

          <div class="options">
            <button v-for="opt in current.options" :key="opt.label" type="button"
                    class="option" :class="optClass(opt.label)"
                    :disabled="locked" @click="onOption(opt.label)">
              <span class="opt-letter">{{ opt.label }}</span>
              <span class="opt-text">{{ opt.text }}</span>
              <span v-if="optMark(opt.label)" class="opt-mark">{{ optMark(opt.label) }}</span>
            </button>
          </div>

          <!-- 练习模式：即时反馈 -->
          <div v-if="fb" class="inline-feedback" :class="fb.correct ? 'right' : 'wrong'">
            <div class="fb-head">
              <b :class="fb.correct ? 'ok' : 'bad'">{{ fbTitle }}</b>
              <span class="ans-chip">正确答案 <b class="answer">{{ fmtAns(fb.correct_answer) }}</b></span>
              <span v-if="fb.user_answer" class="ans-chip">你的答案
                <b :class="fb.correct ? 'ok' : 'bad'">{{ fmtAns(fb.user_answer) }}</b>
              </span>
            </div>
            <ExplainBox v-if="showExplain" :text="fb.explain || '原始资料未提供解析'"
                        :tone="fb.correct ? 'ok' : 'bad'" />
          </div>

          <div class="runner-bar">
            <a-button :disabled="idx === 0" @click="prevQ">← 上一题</a-button>
            <span class="runner-mid">
              <a-button v-if="needConfirm" type="primary" :disabled="!selected.length" @click="confirmMulti">
                确认答案
              </a-button>
              <span v-else-if="autoPending === current.seq" class="auto-hint">✓ 正确，即将进入下一题…</span>
              <span v-else-if="finishing" class="auto-hint">全部题目已作答完成，可以交卷查看成绩</span>
            </span>
            <a-button v-if="idx < exam.total - 1" type="outline" @click="nextQ">下一题 →</a-button>
            <a-button v-else type="primary" :loading="submitting" @click="askSubmit">交卷</a-button>
          </div>
        </section>

        <div v-if="exam.mode === 'practice'" class="auto-next-row">
          <label class="switch-line">
            <a-switch v-model="autoNext" size="small" @change="onAutoNextChange" />
            <span>答对自动进入下一题</span>
          </label>
          <span class="hint">答错不自动跳，就地展开解析；不会的题可直接点「查看解析」</span>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, computed, watch, onMounted, onUnmounted } from 'vue'
import { Modal, Message } from '@arco-design/web-vue'
import AnswerSheet from './AnswerSheet.vue'
import ExplainBox from './ExplainBox.vue'
import { getDeviceId } from '../device.js'
import { saveActive, clearActive } from '../session.js'

const props = defineProps({
  exam: { type: Object, required: true },
  initialAnswers: { type: Object, default: () => ({}) },
  initialIdx: { type: Number, default: 0 },
})
const emit = defineEmits(['done', 'exit'])

const device = getDeviceId()
const AUTO_NEXT_MS = 600

const exam = computed(() => props.exam)
const answers = ref({ ...props.initialAnswers })
const feedback = ref({})        // seq -> {correct, user_answer, correct_answer, explain, empty}
const explainOpen = ref({})     // seq -> true（答对后回看时手动展开解析）
const idx = ref(Math.min(props.initialIdx || 0, (props.exam.questions?.length || 1) - 1))
const remainSec = ref(null)
const submitting = ref(false)
const finishing = ref(false)
const sheetOpen = ref(false)
const autoPending = ref(0)
const autoNext = ref(localStorage.getItem('aws_quiz_auto_next') !== '0')

let timerHandle = null
let pendingNext = null

const current = computed(() => exam.value.questions[idx.value] || {})
const selected = computed(() => answers.value[current.value.seq] || '')
const fb = computed(() => exam.value.mode === 'practice' ? feedback.value[current.value.seq] : null)
const judged = computed(() => !!fb.value)
const locked = computed(() => exam.value.mode === 'practice' && judged.value)
const fbTitle = computed(() => {
  const f = fb.value
  if (!f) return ''
  if (f.correct) return autoPending.value === current.value.seq ? '✓ 回答正确，即将进入下一题…' : '✓ 回答正确'
  return f.user_answer ? '✗ 回答错误' : '未作答 · 已查看解析'
})
// 解析展示：答错/查看解析（未作答）立即可见；答对时默认收起（会自动跳走），回看可手动展开
const showExplain = computed(() => {
  const f = fb.value
  if (!f) return false
  return !f.correct || !!explainOpen.value[current.value.seq]
})
const showExplainBtn = computed(() => {
  if (exam.value.mode !== 'practice') return false
  const f = fb.value
  if (!f) return true
  return f.correct && !explainOpen.value[current.value.seq]
})
const needConfirm = computed(() =>
  exam.value.mode === 'practice' && current.value.multi && !judged.value)
const answeredCount = computed(() =>
  exam.value.questions.filter(q => (answers.value[q.seq] || '').length || feedback.value[q.seq]).length)
const progressPct = computed(() => Math.round(answeredCount.value / exam.value.total * 100))
const timerText = computed(() => {
  if (remainSec.value === null) return '不限时'
  const m = Math.floor(remainSec.value / 60), s = remainSec.value % 60
  return `${String(m).padStart(2, '0')}:${String(s).padStart(2, '0')}`
})

function fmtAns(s) { return s ? s.split('').join('、') : '未作答' }

function isSelected(label) { return selected.value.includes(label) }

function optClass(label) {
  const f = exam.value.mode === 'practice' ? feedback.value[current.value.seq] : null
  if (f) {
    if (f.correct_answer.includes(label)) return 'correct'
    if ((f.user_answer || '').includes(label)) return 'wrong'
    return ''
  }
  return isSelected(label) ? 'picked' : ''
}
function optMark(label) {
  const f = exam.value.mode === 'practice' ? feedback.value[current.value.seq] : null
  if (!f) return ''
  if (f.correct_answer.includes(label)) return '✓'
  if ((f.user_answer || '').includes(label)) return '✗'
  return ''
}

// ===== 选项操作 =====
function toggleSet(seq, label) {
  const set = new Set((answers.value[seq] || '').split('').filter(Boolean))
  if (set.has(label)) set.delete(label); else set.add(label)
  answers.value = { ...answers.value, [seq]: [...set].sort().join('') }
}

function onOption(label) {
  const q = current.value
  if (!q || !q.seq) return
  if (exam.value.mode === 'practice') {
    if (feedback.value[q.seq]) return          // 已判分锁定
    if (q.multi) {
      toggleSet(q.seq, label)                  // 多选：只记录选择，等「确认答案」
    } else {
      answers.value = { ...answers.value, [q.seq]: label }
      cancelPending()
      judge(q.seq, label, true)                // 单选：点选即判
    }
  } else {
    // 考试模式：自由勾选/修改，交卷统一判分
    if (q.multi) toggleSet(q.seq, label)
    else answers.value = { ...answers.value, [q.seq]: label }
  }
}

// 判分（即时反馈，不落库）。allowAuto：答对是否允许自动下一题
async function judge(seq, answer, allowAuto) {
  try {
    const r = await fetch('/api/check', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ device_id: device, seq, answer }),
    })
    if (!r.ok) return
    const d = await r.json()
    // 请求期间答案被改动 → 丢弃这次结果
    if ((answers.value[seq] || '') !== (answer || '')) return
    feedback.value = { ...feedback.value, [seq]: d }
    if (allowAuto && d.correct && autoNext.value && current.value.seq === seq) {
      scheduleNext(seq)
    }
  } catch (e) { /* 网络异常：不判分，可重试 */ }
}

function confirmMulti() {
  const q = current.value
  if (!q.multi || feedback.value[q.seq]) return
  const ans = answers.value[q.seq] || ''
  if (!ans) return
  cancelPending()
  judge(q.seq, ans, true)
}

// 「查看解析」：不改答案直接看（按未作答判分，交卷后进错题本）
function viewExplain() {
  const q = current.value
  if (!q || !q.seq) return
  cancelPending()
  const f = feedback.value[q.seq]
  if (f) {
    if (f.correct) explainOpen.value = { ...explainOpen.value, [q.seq]: true }
    return
  }
  judge(q.seq, answers.value[q.seq] || '', false)
}

// ===== 自动下一题 =====
function isUntouched(seq) { return !(answers.value[seq] || '').length && !feedback.value[seq] }

function scheduleNext(seq) {
  cancelPending()
  autoPending.value = seq
  pendingNext = setTimeout(() => {
    pendingNext = null
    autoPending.value = 0
    if (current.value.seq !== seq) return
    const qs = exam.value.questions, n = qs.length
    for (let k = idx.value + 1; k < n; k++) {
      if (isUntouched(qs[k].seq)) { goto(k); return }
    }
    for (let k = 0; k < idx.value; k++) {
      if (isUntouched(qs[k].seq)) { goto(k); return }
    }
    finishing.value = true
  }, AUTO_NEXT_MS)
}
function cancelPending() {
  if (pendingNext) { clearTimeout(pendingNext); pendingNext = null }
  autoPending.value = 0
}

function onAutoNextChange(v) {
  localStorage.setItem('aws_quiz_auto_next', v ? '1' : '0')
  if (!v) cancelPending()
}

// ===== 导航 =====
function goto(i) {
  cancelPending()
  finishing.value = false
  idx.value = i
  sheetOpen.value = false
  window.scrollTo({ top: 0, behavior: 'auto' })
}
function onJump(i) { goto(i) }
function prevQ() { if (idx.value > 0) goto(idx.value - 1) }
function nextQ() { if (idx.value < exam.value.total - 1) goto(idx.value + 1) }

// ===== 计时（基于服务端 expires_at 绝对时间，刷新不回血）=====
function startTimer() {
  clearInterval(timerHandle)
  timerHandle = null
  if (!exam.value.expires_at) { remainSec.value = null; return }
  const tick = () => {
    const left = exam.value.expires_at - Math.floor(Date.now() / 1000)
    remainSec.value = Math.max(0, left)
    if (left <= 0) {
      clearInterval(timerHandle); timerHandle = null
      Message.warning('考试时间到，已自动交卷')
      doSubmit()
    }
  }
  tick()
  if (remainSec.value > 0) timerHandle = setInterval(tick, 1000)
}

// ===== 交卷 / 退出 =====
function askSubmit() {
  if (submitting.value || !exam.value) return
  cancelPending()
  if (answeredCount.value < exam.value.total) {
    Modal.confirm({
      title: '确认交卷？',
      content: `还有 ${exam.value.total - answeredCount.value} 题未作答，未作答的题按错误计入成绩。`,
      okText: '交卷',
      cancelText: '继续答题',
      onOk: () => doSubmit(),
    })
  } else {
    doSubmit()
  }
}

async function doSubmit() {
  if (submitting.value) return
  submitting.value = true
  try {
    const payload = exam.value.questions.map(q => ({ seq: q.seq, answer: answers.value[q.seq] || '' }))
    const r = await fetch('/api/exam/submit', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ exam_id: exam.value.exam_id, device_id: device, answers: payload }),
    })
    if (!r.ok) {
      const e = await r.json().catch(() => ({}))
      Message.error(e.detail || '交卷失败，请重试')
      return
    }
    const data = await r.json()
    clearInterval(timerHandle); timerHandle = null
    clearActive()
    emit('done', data)
  } catch (e) {
    Message.error('网络异常，交卷失败，请重试')
  } finally {
    submitting.value = false
  }
}

function exitExam() {
  Modal.confirm({
    title: '退出考试？',
    content: '退出将丢弃本次考试，已作答内容不会保存为成绩。',
    okText: '退出',
    cancelText: '继续答题',
    okButtonProps: { status: 'danger' },
    onBeforeOk: () => {
      clearInterval(timerHandle); timerHandle = null
      cancelPending()
      clearActive()
      emit('exit')
      return true
    },
  })
}

// ===== 进行中试卷暂存（刷新可恢复）=====
function persist() {
  saveActive({
    exam_id: exam.value.exam_id, mode: exam.value.mode, total: exam.value.total,
    answers: answers.value, idx: idx.value,
    started_at: exam.value.started_at, expires_at: exam.value.expires_at,
    answered: answeredCount.value,
  })
}
watch([answers, idx, feedback], persist, { deep: true })

onMounted(() => {
  startTimer()
  persist()
})
onUnmounted(() => {
  clearInterval(timerHandle)
  cancelPending()
})
</script>
