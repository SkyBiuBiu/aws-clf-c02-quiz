<template>
  <div class="exam-shell" :class="{ 'recite-mode': isRecite }">
    <!-- 顶部粘性状态条 -->
    <div class="exam-topbar">
      <div class="exam-topbar-in">
        <a-button class="sheet-toggle" size="small" @click="sheetOpen = true">
          {{ isRecite ? '背题卡' : '答题卡' }}（{{ progressCount }}/{{ exam.total }}）
        </a-button>
        <a-tag class="mode-tag" :color="modeTagColor">{{ modeTagText }}</a-tag>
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
                     :marked="marked"
                     :viewed="viewed"
                     :current-idx="idx"
                     :mode="exam.mode"
                     :submitting="submitting"
                     @jump="onJump"
                     @submit="askSubmit"
                     @exit="exitExam"
                     @close="sheetOpen = false" />
      </aside>

      <!-- 右侧题面：移动端整屏卡片，左右滑动切题 -->
      <div class="q-col">
        <div class="deck-view" ref="deckView"
             @touchstart="onDeckTouchStart" @touchmove="onDeckTouchMove"
             @touchend="onDeckTouchEnd" @touchcancel="onDeckTouchCancel"
             @pointerdown="onDeckDown" @pointermove="onDeckMove"
             @pointerup="onDeckUp" @pointercancel="onDeckCancel"
             @click.capture="onDeckClickCapture">
          <section class="panel q-panel" :style="deckStyle">
            <div class="q-scroll">
              <div class="q-head">
                <span class="q-no big">#{{ current.seq }}</span>
                <span v-if="current.orig !== current.seq" class="orig">原题号 {{ current.orig }}</span>
                <a-tag :color="current.multi ? 'orangered' : 'gray'" size="small">
                  {{ current.multi ? '多选题' : '单选题' }}
                </a-tag>
                <a-tag color="arcoblue" size="small">{{ current.domain }}</a-tag>
                <span class="q-head-spacer"></span>
                <a-button size="small" :type="isMarked ? 'primary' : 'secondary'" @click="toggleMark">
                  {{ isMarked ? '★ 已标记本题' : '☆ 标记本题' }}
                </a-button>
                <a-button v-if="showExplainBtn" type="text" size="small" @click="viewExplain">查看解析</a-button>
              </div>

              <p class="stem">{{ current.stem }}</p>
              <p v-if="current.multi" class="multi-tip">
                {{ isRecite ? '多选题 · 正确选项已高亮标出' : (exam.mode === 'practice' ? '多选题 · 请选择全部正确选项后点击「确认答案」' : '多选题 · 请选择全部正确选项') }}
              </p>

              <div class="options">
                <button v-for="opt in current.options" :key="opt.label" type="button"
                        class="option" :class="optClass(opt.label)"
                        :disabled="locked || isRecite" @click="onOption(opt.label)">
                  <span class="opt-letter">{{ opt.label }}</span>
                  <span class="opt-text">{{ opt.text }}</span>
                  <span v-if="optMark(opt.label)" class="opt-mark">{{ optMark(opt.label) }}</span>
                </button>
              </div>

              <!-- 背题模式：直接展示正确选项与完整解析 -->
              <div v-if="isRecite" class="inline-feedback right recite-feedback">
                <div class="fb-head">
                  <b class="ok">✓ 正确答案</b>
                  <span class="ans-chip">正确选项 <b class="answer">{{ fmtAns(current.correct_answer) }}</b></span>
                  <span class="ans-chip">本题为{{ current.multi ? '多选题（需全部选对）' : '单选题' }}</span>
                </div>
                <ExplainBox :text="current.explain || '原始资料未提供解析'" tone="ok" always-open />
              </div>

              <!-- 练习模式：即时反馈 -->
              <div v-if="fb" class="inline-feedback" :class="fb.correct ? 'right' : 'wrong'">
                <div class="fb-head">
                  <b :class="fb.correct ? 'ok' : 'bad'">{{ fbTitle }}</b>
                  <span class="ans-chip">正确答案 <b class="answer">{{ fmtAns(fb.correct_answer) }}</b></span>
                  <span v-if="fb.user_answer" class="ans-chip">作答答案
                    <b :class="fb.correct ? 'ok' : 'bad'">{{ fmtAns(fb.user_answer) }}</b>
                  </span>
                </div>
                <ExplainBox v-if="showExplain" :text="fb.explain || '原始资料未提供解析'"
                            :tone="fb.correct ? 'ok' : 'bad'" />
              </div>
            </div>

            <div class="runner-bar">
              <button type="button" class="runner-btn prev" :disabled="idx === 0 || deckAnimating" @click="prevQ">
                <svg viewBox="0 0 24 24" aria-hidden="true"><path d="M15 5l-7 7 7 7" /></svg><span>上一题</span>
              </button>
              <span class="runner-mid">
                <template v-if="isRecite">
                  <span class="auto-hint">正确选项与解析已直接展示</span>
                </template>
                <template v-else>
                  <button v-if="needConfirm" type="button" class="runner-btn confirm"
                          :disabled="!selected.length || !!checking" @click="confirmMulti">确认答案</button>
                  <span v-else-if="checking" class="auto-hint judging">评分中…</span>
                  <span v-else-if="autoPending === current.seq" class="auto-hint">回答正确，即将进入下一题…</span>
                  <span v-else-if="finishing" class="auto-hint">全部题目已作答，可提交试卷查看成绩</span>
                </template>
              </span>
              <template v-if="isRecite">
                <button v-if="idx < exam.total - 1" type="button" class="runner-btn next" :disabled="deckAnimating" @click="nextQ">
                  <span>下一题</span><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M9 5l7 7-7 7" /></svg>
                </button>
                <button v-else type="button" class="runner-btn next" @click="exitExam">
                  <span>退出背题</span><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M9 5l7 7-7 7" /></svg>
                </button>
              </template>
              <template v-else>
                <button v-if="idx < exam.total - 1" type="button" class="runner-btn next" :disabled="deckAnimating" @click="nextQ">
                  <span>下一题</span><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M9 5l7 7-7 7" /></svg>
                </button>
                <button v-else type="button" class="runner-btn next" :disabled="submitting" @click="askSubmit">
                  <span>{{ submitting ? '提交中…' : '提交试卷' }}</span>
                  <svg v-if="!submitting" viewBox="0 0 24 24" aria-hidden="true"><path d="M9 5l7 7-7 7" /></svg>
                </button>
              </template>
            </div>
          </section>

          <div class="swipe-hint" :class="{ hide: !hintVisible }">
            <svg viewBox="0 0 24 24" aria-hidden="true"><path d="M15 5l-7 7 7 7" /></svg>
            <span>左右滑动切换题目</span>
            <svg viewBox="0 0 24 24" aria-hidden="true"><path d="M9 5l7 7-7 7" /></svg>
          </div>
        </div>

        <div class="deck-dots">
          <span v-if="dotStart > 0" class="dot-gap">…</span>
          <button v-for="i in dotIndexes" :key="i" type="button" class="deck-dot"
                  :class="{ on: i === idx }" :aria-label="`第 ${i + 1} 题`" @click="onJump(i)"></button>
          <span v-if="dotEnd < exam.total - 1" class="dot-gap">…</span>
        </div>

        <div class="auto-next-row">
          <template v-if="isRecite">
            <span class="hint">背题模式不计分、不写答题记录；已看进度刷新后可恢复</span>
          </template>
          <template v-else-if="exam.mode === 'practice'">
            <label class="switch-line">
              <a-switch v-model="autoNext" size="small" @change="onAutoNextChange" />
              <span>回答正确后自动进入下一题</span>
            </label>
            <span class="hint">回答错误后停留本题并展开解析；可点击「查看解析」查看答案与解析</span>
          </template>
          <span class="hint shortcut-hint">{{ isRecite ? '快捷键：← → 切换题目 · Enter 下一题 · M 标记' : '快捷键：A–E / 1–5 选择 · ← → 切换题目 · Enter 下一题 · M 标记' }}</span>
        </div>
      </div>
    </div>

    <!-- 退出确认：三选一（交卷并退出 / 放弃并退出 / 继续答题） -->
    <div v-if="exitOpen" class="exit-mask" @click.self="exitOpen = false">
      <div class="exit-dialog">
        <template v-if="isRecite">
          <h4>退出背题？</h4>
          <p>已看 {{ viewedCount }} / {{ exam.total }} 题。退出后结束本次背题会话（不计分、不保存答题记录）。</p>
          <div class="exit-actions">
            <a-button type="primary" long :disabled="submitting" @click="abandonExit">退出背题</a-button>
            <a-button long @click="exitOpen = false">继续背题</a-button>
          </div>
        </template>
        <template v-else>
          <h4>退出本次{{ exam.mode === 'exam' ? '考试' : '练习' }}？</h4>
          <p>已作答 {{ answeredCount }} / {{ exam.total }} 题。可选择按当前作答提交试卷并保存成绩，或放弃本次作答（试卷作废，不计成绩，不保存答题记录）。</p>
          <div class="exit-actions">
            <a-button type="primary" long :loading="submitting" @click="submitAndExit">按当前作答提交试卷</a-button>
            <a-button status="danger" long :disabled="submitting" @click="abandonExit">放弃并退出</a-button>
            <a-button long :disabled="submitting" @click="exitOpen = false">继续答题</a-button>
          </div>
        </template>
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
  initialMarked: { type: Object, default: () => ({}) },
  initialViewed: { type: Object, default: () => ({}) },   // 背题模式：已看过的题
})
const emit = defineEmits(['done', 'exit'])

const device = getDeviceId()
const AUTO_NEXT_MS = 600

const exam = computed(() => props.exam)
const answers = ref({ ...props.initialAnswers })
const feedback = ref({})        // seq -> {correct, user_answer, correct_answer, explain, empty}
const explainOpen = ref({})     // seq -> true（答对后回看时手动展开解析）
const marked = ref({ ...props.initialMarked })
const viewed = ref({ ...props.initialViewed })   // 背题模式：seq -> true（仅本地/会话内记录）
const idx = ref(Math.min(props.initialIdx || 0, (props.exam.questions?.length || 1) - 1))
const remainSec = ref(null)
const submitting = ref(false)
const finishing = ref(false)
const sheetOpen = ref(false)
const exitOpen = ref(false)
const autoPending = ref(0)
const checking = ref(0)         // 正在判分的题 seq（0=无）
const autoNext = ref(localStorage.getItem('aws_quiz_auto_next') !== '0')

// 移动端整屏卡片滑动：只渲染当前题，拖动时做位移，松手后切题
const deckView = ref(null)
const deckShift = ref(0)
const deckDragging = ref(false)
const deckAnimating = ref(false)
const hintVisible = ref(true)
let deckDrag = null
let suppressDeckClick = false   // 有效滑动后抑制这一次 click，避免误选选项

let timerHandle = null
let pendingNext = null
let hintTimer = null

const current = computed(() => exam.value.questions[idx.value] || {})
const isRecite = computed(() => exam.value.mode === 'recite')
const modeTagColor = computed(() => exam.value.mode === 'exam' ? 'orange' : (isRecite.value ? 'green' : 'blue'))
const modeTagText = computed(() => exam.value.mode === 'exam' ? '考试模式' : (isRecite.value ? '背题模式' : '练习模式'))
const selected = computed(() => answers.value[current.value.seq] || '')
const fb = computed(() => exam.value.mode === 'practice' ? feedback.value[current.value.seq] : null)
const judged = computed(() => !!fb.value)
const locked = computed(() => exam.value.mode === 'practice' && (judged.value || checking.value === current.value.seq))
const isMarked = computed(() => !!marked.value[current.value.seq])
const fbTitle = computed(() => {
  const f = fb.value
  if (!f) return ''
  if (f.correct) return autoPending.value === current.value.seq ? '回答正确，即将进入下一题…' : '回答正确'
  return f.user_answer ? '回答错误' : '未作答 · 已查看解析'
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
const viewedCount = computed(() =>
  exam.value.questions.filter(q => viewed.value[q.seq]).length)
const progressCount = computed(() => isRecite.value ? viewedCount.value : answeredCount.value)
const progressPct = computed(() => Math.round(progressCount.value / exam.value.total * 100))
const timerText = computed(() => {
  if (remainSec.value === null) return '不限时'
  const m = Math.floor(remainSec.value / 60), s = remainSec.value % 60
  return `${String(m).padStart(2, '0')}:${String(s).padStart(2, '0')}`
})

// 题卡滑动位移：拖动跟手，松手/切题时走过渡动画
const deckStyle = computed(() => {
  if (deckDragging.value || deckAnimating.value) {
    return {
      transform: `translateX(${deckShift.value}px)`,
      transition: deckDragging.value ? 'none' : 'transform .18s cubic-bezier(.22,.61,.36,1)',
    }
  }
  return { transform: 'translateX(0)', transition: 'none' }
})
// 页码指示：始终只渲染当前题附近最多 7 个点，719 题也不会产生大量节点
const dotSpan = computed(() => Math.min(7, exam.value.total || 0))
const dotStart = computed(() => Math.max(0, Math.min(idx.value - 3, exam.value.total - dotSpan.value)))
const dotEnd = computed(() => Math.min(exam.value.total - 1, dotStart.value + dotSpan.value - 1))
const dotIndexes = computed(() => {
  const out = []
  for (let i = dotStart.value; i <= dotEnd.value; i++) out.push(i)
  return out
})

function fmtAns(s) { return s ? s.split('').join('、') : '未作答' }
function isSelected(label) { return selected.value.includes(label) }

function optClass(label) {
  if (isRecite.value) return (current.value.correct_answer || '').includes(label) ? 'correct' : ''
  const f = exam.value.mode === 'practice' ? feedback.value[current.value.seq] : null
  if (f) {
    if (f.correct_answer.includes(label)) return 'correct'
    if ((f.user_answer || '').includes(label)) return 'wrong'
    return ''
  }
  return isSelected(label) ? 'picked' : ''
}
function optMark(label) {
  if (isRecite.value) return (current.value.correct_answer || '').includes(label) ? '✓' : ''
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
  if (!q || !q.seq || isRecite.value) return
  if (exam.value.mode === 'practice') {
    if (feedback.value[q.seq] || checking.value === q.seq) return   // 已判分/判分中锁定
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
  if (checking.value) return
  checking.value = seq
  try {
    const r = await fetch('/api/check', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ device_id: device, seq, answer }),
    })
    if (!r.ok) { Message.error('评分失败，请重试'); return }
    const d = await r.json()
    // 请求期间答案被改动 → 丢弃这次结果
    if ((answers.value[seq] || '') !== (answer || '')) return
    feedback.value = { ...feedback.value, [seq]: d }
    if (allowAuto && d.correct && autoNext.value && current.value.seq === seq) {
      scheduleNext(seq)
    }
  } catch (e) {
    Message.error('网络异常，评分失败，请重试')
  } finally {
    if (checking.value === seq) checking.value = 0
  }
}

// 刷新恢复：练习模式下已有作答但未判分的题，自动重新判分回填反馈
async function rejudgePending() {
  if (exam.value.mode !== 'practice') return
  const todo = exam.value.questions.filter(q => (answers.value[q.seq] || '').length && !feedback.value[q.seq])
  if (!todo.length) return
  const out = await Promise.all(todo.map(async (q) => {
    try {
      const r = await fetch('/api/check', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ device_id: device, seq: q.seq, answer: answers.value[q.seq] }),
      })
      if (!r.ok) return null
      return [q.seq, await r.json()]
    } catch (e) { return null }
  }))
  const patch = {}
  for (const it of out) if (it) patch[it[0]] = it[1]
  if (Object.keys(patch).length) feedback.value = { ...feedback.value, ...patch }
}

function confirmMulti() {
  const q = current.value
  if (!q.multi || feedback.value[q.seq] || checking.value) return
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

// ===== 标记本题 =====
function toggleMark() {
  const seq = current.value.seq
  if (!seq) return
  const m = { ...marked.value }
  if (m[seq]) delete m[seq]; else m[seq] = true
  marked.value = m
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

// ===== 题卡左右滑动 =====
// 移动端用 Touch Events（touchmove 内主动 preventDefault 抢占手势，避免被浏览器滚动取消）；
// 桌面端用 Pointer Events 且仅处理鼠标（pointerType==='mouse'），避免 touch 与 pointer 重复触发。
// 两套入口共用同一套「起点→判定→位移→抬手」状态机。
function dragStart(x, y) {
  if (deckAnimating.value || exitOpen.value || submitting.value) return false
  deckDrag = { x, y, lastX: x, dx: 0, active: false, t0: performance.now(), vx: 0 }
  return true
}
// 返回 true 表示本次为有效横向滑动（调用方据此 preventDefault）
function dragMove(x, y) {
  if (!deckDrag) return false
  const dx = x - deckDrag.x
  const dy = y - deckDrag.y
  const now = performance.now()
  const dt = now - deckDrag.t0
  if (dt > 0) {
    deckDrag.vx = (x - deckDrag.lastX) / dt
    deckDrag.lastX = x
    deckDrag.t0 = now
  }
  deckDrag.dx = dx
  if (!deckDrag.active && Math.abs(dx) > 6 && Math.abs(dx) > Math.abs(dy) * 1.1) {
    deckDrag.active = true
    deckDragging.value = true
    hintVisible.value = false
  }
  if (!deckDrag.active) return false
  let d = dx
  // 首题右滑 / 末题左滑：阻尼回弹
  if ((idx.value === 0 && d > 0) || (idx.value === exam.value.total - 1 && d < 0)) d *= 0.35
  deckShift.value = d
  return true
}
function dragEnd() {
  if (!deckDrag) return
  const { dx, active, vx } = deckDrag
  deckDrag = null
  if (!active) return
  // 有效滑动：抑制这一次 click，防止松手时误选到选项
  suppressDeckClick = true
  window.setTimeout(() => { suppressDeckClick = false }, 0)
  const dir = dx < 0 ? 1 : -1
  const canGo = dir > 0 ? idx.value < exam.value.total - 1 : idx.value > 0
  const far = Math.abs(dx) > 45
  const flick = Math.abs(vx) > 0.35 && Math.abs(dx) > 16
  if (canGo && (far || flick)) swipeTo(dir)
  else springBack()
}
function dragCancel() {
  if (!deckDrag) return
  deckDrag = null
  if (deckDragging.value) {
    suppressDeckClick = true
    window.setTimeout(() => { suppressDeckClick = false }, 0)
    springBack()
  }
}

// ---- 移动端：Touch Events ----
function onDeckTouchStart(e) {
  if (e.touches.length !== 1) return
  const t = e.touches[0]
  dragStart(t.clientX, t.clientY)
}
function onDeckTouchMove(e) {
  if (!deckDrag || e.touches.length !== 1) return
  const t = e.touches[0]
  const moved = dragMove(t.clientX, t.clientY)
  // 关键：判定为横向滑动后主动阻止浏览器滚动，保证 touchmove 不被取消
  if (moved && e.cancelable) e.preventDefault()
}
function onDeckTouchEnd() { dragEnd() }
function onDeckTouchCancel() { dragCancel() }

// ---- 桌面端：Pointer Events（仅鼠标）----
function onDeckDown(e) {
  if (e.pointerType && e.pointerType !== 'mouse') return
  if (e.button !== undefined && e.button !== 0) return
  if (dragStart(e.clientX, e.clientY) && deckView.value?.setPointerCapture) {
    try { deckView.value.setPointerCapture(e.pointerId) } catch (_) { /* 忽略捕获失败 */ }
  }
}
function onDeckMove(e) {
  if (e.pointerType && e.pointerType !== 'mouse') return
  if (dragMove(e.clientX, e.clientY) && e.cancelable) e.preventDefault()
}
function onDeckUp(e) {
  if (e.pointerType && e.pointerType !== 'mouse') return
  dragEnd()
}
function onDeckCancel(e) {
  if (e.pointerType && e.pointerType !== 'mouse') return
  dragCancel()
}
// 捕获阶段拦截「滑动松手」产生的 click，避免误选选项
function onDeckClickCapture(e) {
  if (suppressDeckClick) {
    e.preventDefault()
    e.stopPropagation()
    suppressDeckClick = false
  }
}
function springBack() {
  deckDragging.value = false
  deckAnimating.value = true
  deckShift.value = 0
  window.setTimeout(() => { deckAnimating.value = false }, 180)
}
function swipeTo(dir) {
  if (deckAnimating.value) return
  deckDragging.value = false
  deckAnimating.value = true
  hintVisible.value = false
  const width = deckView.value?.clientWidth || window.innerWidth
  // 当前卡滑出，切题后新卡从另一侧滑入（缩短节奏，更跟手）
  deckShift.value = dir > 0 ? -width : width
  window.setTimeout(() => {
    goto(idx.value + dir)
    deckShift.value = dir > 0 ? width : -width
    requestAnimationFrame(() => requestAnimationFrame(() => { deckShift.value = 0 }))
    window.setTimeout(() => { deckAnimating.value = false; deckShift.value = 0 }, 200)
  }, 160)
}

// ===== 导航 =====
function markViewed() {
  if (!isRecite.value) return
  const seq = current.value.seq
  if (seq && !viewed.value[seq]) viewed.value = { ...viewed.value, [seq]: true }
}
function goto(i) {
  cancelPending()
  finishing.value = false
  idx.value = i
  markViewed()
  sheetOpen.value = false
  window.scrollTo({ top: 0, behavior: 'auto' })
}
function onJump(i) { if (deckAnimating.value) return; goto(i) }
function prevQ() { if (idx.value > 0) goto(idx.value - 1) }
function nextQ() { if (idx.value < exam.value.total - 1) goto(idx.value + 1) }

// ===== 键盘快捷键：A–E / 1–5 选择、← → 切题、Enter 下一题/确认、M 标记 =====
function onKeydown(e) {
  if (exitOpen.value || submitting.value || deckAnimating.value) return
  const t = e.target
  if (t && (t.tagName === 'INPUT' || t.tagName === 'TEXTAREA' || t.isContentEditable)) return
  if (e.ctrlKey || e.metaKey || e.altKey) return
  const q = current.value
  if (!q || !q.seq) return
  const key = e.key.toLowerCase()
  // 背题模式：无选项作答，仅切题 / 下一题 / 标记
  if (isRecite.value) {
    if (e.key === 'ArrowRight' || e.key === 'Enter' || e.key === ' ') { e.preventDefault(); nextQ() }
    else if (e.key === 'ArrowLeft') { e.preventDefault(); prevQ() }
    else if (key === 'm') { e.preventDefault(); toggleMark() }
    return
  }
  let label = ''
  if (/^[a-e]$/.test(key)) label = key.toUpperCase()
  else if (/^[1-5]$/.test(key)) { const i = Number(key) - 1; if (q.options[i]) label = q.options[i].label }
  if (label) {
    if (q.options.some(o => o.label === label)) { e.preventDefault(); onOption(label) }
    return
  }
  if (e.key === 'ArrowRight') { e.preventDefault(); if (!checking.value) nextQ() }
  else if (e.key === 'ArrowLeft') { e.preventDefault(); if (!checking.value) prevQ() }
  else if (e.key === 'Enter') {
    e.preventDefault()
    if (needConfirm.value) { if (selected.value.length && !checking.value) confirmMulti() }
    else if (idx.value < exam.value.total - 1 && !checking.value) nextQ()
  } else if (key === 'm') { e.preventDefault(); toggleMark() }
}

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
      Message.warning('考试时间已到，系统已自动提交试卷')
      doSubmit()
    }
  }
  tick()
  if (remainSec.value > 0) timerHandle = setInterval(tick, 1000)
}

// ===== 交卷 / 退出 =====
function askSubmit() {
  if (submitting.value || !exam.value || isRecite.value) return
  cancelPending()
  const blank = exam.value.total - answeredCount.value
  const viewedOnly = exam.value.mode === 'practice'
    ? exam.value.questions.filter(q => feedback.value[q.seq] && !(answers.value[q.seq] || '').length).length
    : 0
  if (blank > 0 || viewedOnly > 0) {
    const parts = []
    if (blank > 0) parts.push(`尚有 ${blank} 题未作答`)
    if (viewedOnly > 0) parts.push(`${viewedOnly} 题仅查看解析未作答`)
    Modal.confirm({
      title: '确认提交试卷？',
      content: `${parts.join('；')}。未作答的 ${blank + viewedOnly} 题将按错误计分。`,
      okText: '提交试卷',
      cancelText: '继续答题',
      onOk: () => doSubmit(),
    })
  } else {
    doSubmit()
  }
}

async function doSubmit() {
  if (submitting.value || isRecite.value) return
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
      Message.error(typeof e.detail === 'string' ? e.detail : '提交试卷失败，请重试')
      // 试卷已交卷/不存在/非本机：无需停留，直接回首页
      if ([400, 403, 404].includes(r.status)) {
        clearInterval(timerHandle); timerHandle = null
        clearActive()
        emit('exit')
      }
      return
    }
    const data = await r.json()
    clearInterval(timerHandle); timerHandle = null
    clearActive()
    emit('done', data)
  } catch (e) {
    Message.error('网络异常，提交试卷失败，请重试')
  } finally {
    submitting.value = false
  }
}

function exitExam() {
  cancelPending()
  exitOpen.value = true
}

function submitAndExit() {
  exitOpen.value = false
  doSubmit()
}

async function abandonExit() {
  if (submitting.value) return
  exitOpen.value = false
  cancelPending()
  try {
    // 作废本次试卷（连带 exam_items），避免未交卷记录出现在历史考试
    await fetch(`/api/exams/${exam.value.exam_id}?device_id=${encodeURIComponent(device)}`, { method: 'DELETE' })
  } catch (e) { /* 网络异常也照常本地退出 */ }
  clearInterval(timerHandle); timerHandle = null
  clearActive()
  emit('exit')
}

// ===== 进行中试卷暂存（刷新可恢复）=====
function persist() {
  saveActive({
    exam_id: exam.value.exam_id, mode: exam.value.mode, total: exam.value.total,
    answers: answers.value, idx: idx.value, marked: marked.value,
    viewed: isRecite.value ? viewed.value : {},
    started_at: exam.value.started_at, expires_at: exam.value.expires_at,
    answered: progressCount.value,
  })
}
watch([answers, idx, feedback, marked, viewed], persist, { deep: true })

onMounted(() => {
  markViewed()
  startTimer()
  rejudgePending()
  persist()
  hintTimer = window.setTimeout(() => { hintVisible.value = false }, 5000)
  window.addEventListener('keydown', onKeydown)
})
onUnmounted(() => {
  clearInterval(timerHandle)
  clearTimeout(hintTimer)
  cancelPending()
  window.removeEventListener('keydown', onKeydown)
})
</script>
