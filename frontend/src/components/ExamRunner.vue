<template>
  <div class="exam-shell" :class="{ 'recite-mode': isRecite }">
    <!-- 顶部粘性状态条 -->
    <div class="exam-topbar">
      <div class="exam-topbar-in">
        <a-button class="sheet-toggle" size="small" @click="sheetOpen = true"
                  aria-haspopup="dialog" :aria-label="`打开${isRecite ? '背题卡' : '答题卡'}，已${isRecite ? '看' : '作答'} ${progressCount} / ${exam.total}`">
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
             @click.capture="onDeckClickCapture">
          <section class="panel q-panel" :style="deckStyle">
            <div v-if="currentReady" class="q-scroll">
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

              <QuestionMedia part="stem" :q="current" />
              <p v-if="current.multi" class="multi-tip">
                {{ isRecite ? '多选题 · 正确选项已高亮标出' : (exam.mode === 'practice' ? '多选题 · 请选择全部正确选项后点击「确认答案」' : '多选题 · 请选择全部正确选项') }}
              </p>

              <div class="options" role="group" :aria-label="current.multi ? '多选题选项' : '单选题选项'">
                <button v-for="opt in current.options" :key="current.seq + '-' + opt.label" type="button"
                        class="option" :class="optClass(opt.label)"
                        :aria-pressed="selected.includes(opt.label)"
                        :aria-label="`选项 ${opt.label}：${opt.text}`"
                        :disabled="locked || isRecite" @click="onOption(opt.label)">
                  <span class="opt-letter">{{ opt.label }}</span>
                  <QuestionMedia part="option" :q="current" :label="opt.label" :text="opt.text" />
                  <span v-if="optMark(opt.label)" class="opt-mark">{{ optMark(opt.label) }}</span>
                </button>
              </div>

              <!-- 背题模式：直接展示正确选项与完整解析 -->
              <div v-if="isRecite" :key="'recite-' + current.seq" class="inline-feedback right recite-feedback">
                <div class="fb-head">
                  <b class="ok">✓ 正确答案</b>
                  <span class="ans-chip">正确选项 <b class="answer">{{ fmtAns(current.correct_answer) }}</b></span>
                  <span class="ans-chip">本题为{{ current.multi ? '多选题（需全部选对）' : '单选题' }}</span>
                </div>
                <ExplainBox :text="current.explain || '原始资料未提供解析'" tone="ok" always-open />
              </div>

              <!-- 练习模式：即时反馈 -->
              <div v-if="fb" :key="'fb-' + current.seq" class="inline-feedback" :class="fb.correct ? 'right' : 'wrong'">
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
            <div v-else class="q-scroll q-loading-wrap" aria-live="polite">
              <div v-if="loadError" class="loading">
                题目加载失败，请检查网络后重试
                <a-button size="small" style="margin-left:8px" @click="retryLoad">重试</a-button>
              </div>
              <div v-else class="loading">题目加载中…</div>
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
          <span class="hint shortcut-hint">{{ isRecite ? '快捷键：← → 切换题目 · Enter 下一题 · M 标记' : '快捷键：A–F / 1–6 选择 · ← → 切换题目 · Enter 下一题 · M 标记' }}</span>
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
import QuestionMedia from './QuestionMedia.vue'
import { getDeviceId, apiFetch } from '../device.js'
import { saveActive, clearActive } from '../session.js'
import { ensureQuestion, prefetchAll } from '../examStore.js'

const props = defineProps({
  exam: { type: Object, required: true },
  initialAnswers: { type: Object, default: () => ({}) },
  initialIdx: { type: Number, default: 0 },
  initialMarked: { type: Object, default: () => ({}) },
  initialViewed: { type: Object, default: () => ({}) },   // 背题模式：已看过的题
})
const emit = defineEmits(['done', 'exit'])

const dev = () => getDeviceId()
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
let springRaf = null            // 弹簧动画 rAF 句柄，卸载时清理

let timerHandle = null
let pendingNext = null
let hintTimer = null

const current = computed(() => exam.value.questions[idx.value] || {})
// 题目按分片加载：未加载的分片占位对象只有 seq，页面展示加载态
const currentReady = computed(() => {
  const c = current.value
  return !!(c && c._loaded !== false && Array.isArray(c.options))
})
const loadError = ref(false)
let loadToken = 0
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

// 题卡位移：拖动跟手 + 松手后走弹簧物理，全程由 JS 逐帧驱动 deckShift，
// 因此 transition 恒为 none（若叠加 CSS transition 会产生迟滞、不跟手）。
const deckStyle = computed(() => ({
  transform: `translateX(${deckShift.value}px)`,
  transition: 'none',
}))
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
// 与后端 _norm 一致的规范化：仅保留 A–F（兼容 SOA-C03 六选项）、去重、升序
function normAns(s) {
  return [...new Set(String(s || '').toUpperCase().replace(/[^A-F]/g, ''))].sort().join('')
}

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
  if (!q || !q.seq || !currentReady.value || isRecite.value) return
  if (exam.value.mode === 'practice') {
    if (feedback.value[q.seq] || checking.value === q.seq) return   // 已判分/判分中锁定
    if (q.multi) {
      toggleSet(q.seq, label)                  // 多选：只记录选择，等「确认答案」
    } else {
      answers.value = { ...answers.value, [q.seq]: label }
      cancelPending()
      judge(q, label, true)                    // 单选：点选即判
    }
  } else {
    // 考试模式：自由勾选/修改，交卷统一判分
    if (q.multi) toggleSet(q.seq, label)
    else answers.value = { ...answers.value, [q.seq]: label }
  }
}

// 本地生成反馈对象（字段与 /api/check 返回保持一致）
function localFeedback(q, answer) {
  const user = normAns(answer)
  const correct = normAns(q.correct_answer)
  return { correct: !!user && user === correct, user_answer: user,
           correct_answer: correct, explain: q.explain || '', empty: !user }
}

function applyFeedback(seq, d, allowAuto) {
  feedback.value = { ...feedback.value, [seq]: d }
  // 练习模式逐题落库：作答立即保存（失败进本地重试队列）；仅查看解析单独标记，不计错题
  if (exam.value.mode === 'practice') {
    const ans = answers.value[seq] || ''
    if (ans) queuePracticeSync(seq, ans, false)
    else if (d.empty) queuePracticeSync(seq, '', true)
  }
  if (allowAuto && d.correct && autoNext.value && current.value.seq === seq) {
    scheduleNext(seq)
  }
}

// ===== 练习模式逐题落库（失败进本地队列，联网/下次作答时重试）=====
let pendingSync = {}
let syncBusy = false
let syncRetryTimer = null
function syncStorageKey() { return `aws_quiz_sync_${exam.value.exam_id}` }
function loadPendingSync() {
  try { pendingSync = JSON.parse(localStorage.getItem(syncStorageKey()) || '{}') || {} } catch (e) { pendingSync = {} }
  if (!pendingSync || typeof pendingSync !== 'object') pendingSync = {}
}
function savePendingSync() {
  try {
    if (Object.keys(pendingSync).length) localStorage.setItem(syncStorageKey(), JSON.stringify(pendingSync))
    else localStorage.removeItem(syncStorageKey())
  } catch (e) { /* 存储满/隐私模式忽略 */ }
}
function queuePracticeSync(seq, answer, viewedExplain = false) {
  if (exam.value.mode !== 'practice') return
  pendingSync[seq] = { answer: answer || '', viewed_explain: !!viewedExplain }
  savePendingSync()
  flushPracticeSync()
}
async function flushPracticeSync() {
  if (syncBusy) return
  syncBusy = true
  let failed = false
  try {
    for (const key of Object.keys(pendingSync)) {
      const item = pendingSync[key]
      if (!item) continue
      try {
        const r = await apiFetch('/api/exam/answer', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({
            exam_id: exam.value.exam_id, device_id: getDeviceId(),
            seq: Number(key), answer: item.answer || '',
            viewed_explain: !!item.viewed_explain,
          }),
        })
        if (r.ok || [400, 403, 404].includes(r.status)) {
          delete pendingSync[key]
          savePendingSync()
        } else { failed = true; break }
      } catch (e) { failed = true; break }
    }
  } finally {
    syncBusy = false
    if (Object.keys(pendingSync).length) {
      if (failed) {
        if (!syncRetryTimer) {
          syncRetryTimer = setTimeout(() => { syncRetryTimer = null; flushPracticeSync() }, 3000)
        }
      } else {
        setTimeout(() => { flushPracticeSync() }, 0)
      }
    }
  }
}
function clearPendingSync() {
  pendingSync = {}
  savePendingSync()
  if (syncRetryTimer) { clearTimeout(syncRetryTimer); syncRetryTimer = null }
}

// 判分（即时反馈，不落库）。allowAuto：答对是否允许自动下一题
// 练习模式组卷/恢复接口已随题下发 correct_answer 与 explain → 本地同步判分，
// 点击选项后对错反馈与答题卡着色在同一帧内完成，不再等待一次网络往返；
// 仅当题目数据缺少答案字段（如旧缓存试卷）时回退到 /api/check。
function judge(q, answer, allowAuto) {
  const seq = q.seq
  if (typeof q.correct_answer === 'string') {
    if ((answers.value[seq] || '') !== (answer || '')) return
    applyFeedback(seq, localFeedback(q, answer), allowAuto)
    return
  }
  judgeRemote(seq, answer, allowAuto)
}

async function judgeRemote(seq, answer, allowAuto) {
  if (checking.value) return
  checking.value = seq
  try {
    const r = await apiFetch('/api/check', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ device_id: dev(), seq, answer }),
    })
    if (!r.ok) { Message.error('评分失败，请重试'); return }
    const d = await r.json()
    // 请求期间答案被改动 → 丢弃这次结果
    if ((answers.value[seq] || '') !== (answer || '')) return
    applyFeedback(seq, d, allowAuto)
  } catch (e) {
    Message.error('网络异常，评分失败，请重试')
  } finally {
    if (checking.value === seq) checking.value = 0
  }
}

// 刷新恢复：练习模式下已加载且已作答但未判分的题，本地同步回填反馈（不再逐题请求网络）；
// 尚未加载的分片在分片到达时由 onChunkApplied() 触发同样的回填
function rejudgePending() {
  if (exam.value.mode !== 'practice') return
  const patch = {}
  for (const q of exam.value.questions) {
    if (q._loaded === false || typeof q.correct_answer !== 'string') continue
    const ans = answers.value[q.seq] || ''
    if (ans && !feedback.value[q.seq]) patch[q.seq] = localFeedback(q, ans)
  }
  if (Object.keys(patch).length) feedback.value = { ...feedback.value, ...patch }
}
function onChunkApplied() { rejudgePending() }

// ===== 分片加载 =====
async function loadCurrentChunk() {
  const token = ++loadToken
  loadError.value = false
  if (!exam.value || !exam.value.questions.length) return
  if (currentReady.value) {
    ensureQuestion(exam.value, idx.value)
    return
  }
  const ok = await ensureQuestion(exam.value, idx.value)
  if (token !== loadToken) return
  if (!ok) loadError.value = true
  else rejudgePending()
}
function retryLoad() { loadCurrentChunk() }
watch(idx, () => { loadCurrentChunk() }, { immediate: true })

function confirmMulti() {
  const q = current.value
  if (!q.multi || !currentReady.value || feedback.value[q.seq] || checking.value) return
  const ans = answers.value[q.seq] || ''
  if (!ans) return
  cancelPending()
  judge(q, ans, true)
}

// 「查看解析」：不改答案直接看（按未作答判分，交卷后进错题本）
function viewExplain() {
  const q = current.value
  if (!q || !q.seq || !currentReady.value) return
  cancelPending()
  const f = feedback.value[q.seq]
  if (f) {
    if (f.correct) explainOpen.value = { ...explainOpen.value, [q.seq]: true }
    return
  }
  judge(q, answers.value[q.seq] || '', false)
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

// ===== 题卡左右滑动（仅移动端）=====
// 仅移动端用 Touch Events（touchmove 内主动 preventDefault 抢占手势，避免被浏览器滚动取消）；
// PC 端不提供滑动切题，改用上一题/下一题按钮与答题卡跳转（见需求：PC 不做滑动）。
// 共用「起点→判定→位移→抬手」状态机，松手后交给弹簧动画。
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
  if (canGo && (far || flick)) swipeTo(dir, vx)
  else springBack(vx)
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

// 捕获阶段拦截「滑动松手」产生的 click，避免误选选项
function onDeckClickCapture(e) {
  if (suppressDeckClick) {
    e.preventDefault()
    e.stopPropagation()
    suppressDeckClick = false
  }
}
// ===== 弹簧物理动画 =====
// 用带速度继承的弹簧替代固定时长两段式：松手快则甩得快、慢则缓缓归位，收尾自然。
// 半隐式欧拉积分：a = -k*(x-target) - c*v（步长归一化到 60fps，高刷屏一致）。
// 滑出（甩出屏幕）要轻快 → 低刚度；滑入/回弹要收尾有轻微弹性 → 高刚度略欠阻尼。
const SPRING_OUT = { stiffness: 0.04, damping: 0.25, mass: 1 }
const SPRING_IN = { stiffness: 0.2, damping: 0.6, mass: 1 }

function runSpring(target, initialV, onDone, sp = SPRING_IN) {
  if (springRaf) cancelAnimationFrame(springRaf)
  let x = deckShift.value
  let v = initialV || 0
  let last = performance.now()
  const tick = (now) => {
    let dt = (now - last) / 16.667            // 归一化到 60fps 单位，避免高刷屏速度差异
    last = now
    if (dt > 2.5) dt = 2.5                    // 切后台回来时钳制，防止积分爆炸
    const a = (-sp.stiffness * (x - target) - sp.damping * v) / sp.mass
    v += a * dt
    x += v * dt
    deckShift.value = x
    const settled = Math.abs(x - target) < 0.5 && Math.abs(v) < 0.05
    if (settled) {
      deckShift.value = target
      springRaf = null
      if (onDone) onDone()
      return
    }
    springRaf = requestAnimationFrame(tick)
  }
  springRaf = requestAnimationFrame(tick)
}

function springBack(vx = 0) {
  deckDragging.value = false
  deckAnimating.value = true
  // 未达切题阈值：带抬手速度的弹性回弹（快扫回弹更利落，慢拖更柔和）
  // vx 为 px/ms，换算为 px/帧（×16.667）后注入弹簧，并衰减到 35% 避免回弹过猛
  runSpring(0, vx * 16.667 * 0.35, () => { deckAnimating.value = false })
}

function swipeTo(dir, vx = 0) {
  if (deckAnimating.value) return
  deckDragging.value = false
  deckAnimating.value = true
  hintVisible.value = false
  const width = deckView.value?.clientWidth || window.innerWidth
  const outTarget = dir > 0 ? -width * 1.1 : width * 1.1

  // 第一段：旧卡带抬手速度顺滑滑出，直到完全移出屏幕（±width）才切题，
  // 避免旧内容还在屏幕内就被替换造成闪变。
  const runIn = (startX, v0) => {
    deckShift.value = startX
    runSpring(0, v0, () => {
      deckAnimating.value = false
      deckShift.value = 0
    })
  }
  const outOk = () => {
    goto(idx.value + dir)
    // 新卡放到另一侧屏外，再以轻微初速滑入归位
    runIn(dir > 0 ? width : -width, dir > 0 ? -1.2 : 1.2)
  }

  if (springRaf) cancelAnimationFrame(springRaf)
  let x = deckShift.value
  let v = vx * 16.667                          // px/ms → px/帧，继承抬手速度
  let last = performance.now()
  const tickOut = (now) => {
    let dt = (now - last) / 16.667
    last = now
    if (dt > 2.5) dt = 2.5
    const a = (-SPRING_OUT.stiffness * (x - outTarget) - SPRING_OUT.damping * v) / SPRING_OUT.mass
    v += a * dt
    x += v * dt
    deckShift.value = x
    // 完全移出屏幕（越过整屏宽度）才切题
    const crossed = dir > 0 ? x <= -width : x >= width
    if (crossed) { springRaf = null; outOk(); return }
    springRaf = requestAnimationFrame(tickOut)
  }
  springRaf = requestAnimationFrame(tickOut)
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
  // 触屏设备切题后清除焦点，避免复用节点残留 :hover / :focus 高亮
  if (window.matchMedia && window.matchMedia('(hover: none)').matches) {
    const ae = document.activeElement
    if (ae && typeof ae.blur === 'function') ae.blur()
  }
  window.scrollTo({ top: 0, behavior: 'auto' })
}
function onJump(i) { if (deckAnimating.value) return; goto(i) }
function prevQ() { if (idx.value > 0) goto(idx.value - 1) }
function nextQ() { if (idx.value < exam.value.total - 1) goto(idx.value + 1) }

// ===== 键盘快捷键：A–F / 1–6 选择、← → 切题、Enter 下一题/确认、M 标记 =====
function onKeydown(e) {
  if (exitOpen.value || submitting.value || deckAnimating.value) return
  const t = e.target
  if (t && (t.tagName === 'INPUT' || t.tagName === 'TEXTAREA' || t.isContentEditable)) return
  if (e.ctrlKey || e.metaKey || e.altKey) return
  const q = current.value
  if (!q || !q.seq || !currentReady.value) return
  const key = e.key.toLowerCase()
  // 背题模式：无选项作答，仅切题 / 下一题 / 标记
  if (isRecite.value) {
    if (e.key === 'ArrowRight' || e.key === 'Enter' || e.key === ' ') { e.preventDefault(); nextQ() }
    else if (e.key === 'ArrowLeft') { e.preventDefault(); prevQ() }
    else if (key === 'm') { e.preventDefault(); toggleMark() }
    return
  }
  let label = ''
  if (/^[a-f]$/.test(key)) label = key.toUpperCase()
  else if (/^[1-6]$/.test(key)) { const i = Number(key) - 1; if (q.options[i]) label = q.options[i].label }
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
      content: `${parts.join('；')}。未作答的 ${blank + viewedOnly} 题将按错误计分（不计入错题本）。`,
      okText: '提交试卷',
      cancelText: '继续答题',
      onOk: () => doSubmit(),
    })
  } else {
    doSubmit()
  }
}

let retrySubmitOnOnline = false
async function doSubmit() {
  if (submitting.value || isRecite.value) return
  submitting.value = true
  try {
    // 先把离线期间排队的逐题作答补交（失败不阻塞：交卷请求本身会按全量答案对账）
    if (exam.value.mode === 'practice' && Object.keys(pendingSync).length) {
      await flushPracticeSync()
    }
    const payload = exam.value.questions.map(q => ({ seq: q.seq, answer: answers.value[q.seq] || '' }))
    const r = await apiFetch('/api/exam/submit', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ exam_id: exam.value.exam_id, device_id: dev(), answers: payload }),
    })
    if (!r.ok) {
      const e = await r.json().catch(() => ({}))
      Message.error(typeof e.detail === 'string' ? e.detail : '提交试卷失败，请重试')
      // 试卷已交卷/不存在/非本机：无需停留，直接回首页
      if ([400, 403, 404].includes(r.status)) {
        retrySubmitOnOnline = false
        clearPendingSync()
        clearInterval(timerHandle); timerHandle = null
        clearActive()
        emit('exit')
      }
      return
    }
    const data = await r.json()
    retrySubmitOnOnline = false
    clearPendingSync()
    clearInterval(timerHandle); timerHandle = null
    clearActive()
    emit('done', data)
  } catch (e) {
    // 断网/弱网：保留试卷与答案，网络恢复后自动重试提交
    retrySubmitOnOnline = true
    Message.error('网络异常，提交试卷失败；已保存进度，联网后将自动重试')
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
    await apiFetch(`/api/exams/${exam.value.exam_id}?device_id=${encodeURIComponent(dev())}`, { method: 'DELETE' })
  } catch (e) { /* 网络异常也照常本地退出 */ }
  retrySubmitOnOnline = false
  clearPendingSync()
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

let prefetchStopped = false
let prefetchTimer = null
let onlineBound = false
function onOnline() {
  if (exam.value && exam.value.mode === 'practice' && Object.keys(pendingSync).length) flushPracticeSync()
  if (retrySubmitOnOnline && !submitting.value && !isRecite.value) {
    retrySubmitOnOnline = false
    Message.info('网络已恢复，正在重新提交试卷…')
    doSubmit()
  }
}

onMounted(() => {
  markViewed()
  startTimer()
  loadPendingSync()
  // 分片异步到达时回填已作答题目反馈，保证答题卡 ✓/✗ 与统计同步
  props.exam._onChunk = onChunkApplied
  rejudgePending()
  if (Object.keys(pendingSync).length) flushPracticeSync()
  persist()
  hintTimer = window.setTimeout(() => { hintVisible.value = false }, 5000)
  window.addEventListener('keydown', onKeydown)
  window.addEventListener('online', onOnline)
  onlineBound = true
  // 首屏稳定后，后台空闲分批预取整卷（不阻塞首题；省流量模式跳过）
  prefetchTimer = setTimeout(() => {
    const conn = navigator.connection
    if (prefetchStopped || navigator.onLine === false || (conn && conn.saveData)) return
    prefetchAll(exam.value, () => prefetchStopped).catch(() => {})
  }, 1500)
})
onUnmounted(() => {
  prefetchStopped = true
  clearTimeout(prefetchTimer)
  if (props.exam && props.exam._onChunk === onChunkApplied) delete props.exam._onChunk
  clearTimeout(syncRetryTimer)
  if (onlineBound) window.removeEventListener('online', onOnline)
  clearInterval(timerHandle)
  clearTimeout(hintTimer)
  if (springRaf) { cancelAnimationFrame(springRaf); springRaf = null }
  cancelPending()
  window.removeEventListener('keydown', onKeydown)
})
</script>
