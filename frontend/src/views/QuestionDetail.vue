<template>
  <div>
    <a-button class="back" @click="goBack">‹ 返回题库</a-button>

    <div v-if="loading" class="loading">加载中…</div>
    <div v-else-if="q" class="detail">
      <section class="panel q-panel">
        <div class="q-head">
          <span class="q-no big">#{{ q.seq }}</span>
          <span v-if="q.orig !== q.seq" class="orig">原题号 {{ q.orig }}</span>
          <a-tag :color="q.multi ? 'orangered' : 'gray'" size="small">{{ q.multi ? '多选题' : '单选题' }}</a-tag>
          <a-tag color="arcoblue" size="small">{{ q.domain }}</a-tag>
          <span class="q-head-spacer"></span>
          <span v-if="q.last" class="last-hint" :class="q.last.is_correct ? 'ok' : 'bad'">
            上次作答：{{ q.last.user_answer || '未作答' }} {{ q.last.is_correct ? '✓ 正确' : '✗ 错误' }}
          </span>
        </div>
        <QuestionMedia part="stem" :q="q" />
        <p v-if="q.multi" class="multi-tip">多选题 · 请选择全部正确选项后点击「确认答案」</p>

        <div class="options">
          <button v-for="opt in q.options" :key="q.seq + '-' + opt.label" type="button"
                  class="option" :class="optClass(opt.label)"
                  :disabled="submitted || submitting" @click="onOption(opt.label)">
            <span class="opt-letter">{{ opt.label }}</span>
            <QuestionMedia part="option" :q="q" :label="opt.label" :text="opt.text" />
            <span v-if="optMark(opt.label)" class="opt-mark">{{ optMark(opt.label) }}</span>
          </button>
        </div>

        <div class="runner-bar">
          <span class="hint">{{ q.multi ? '多选题：选择全部正确选项后点击「确认答案」' : '单选题：选择选项后即时评分' }}</span>
          <span class="runner-mid">
            <a-button v-if="!submitted && q.multi" type="primary"
                      :disabled="!selected.length || submitting" :loading="submitting" @click="submitAnswer">
              确认答案
            </a-button>
            <span v-else-if="submitting" class="hint">评分中…</span>
          </span>
          <a-button v-if="result && seq < maxSeq" type="outline" @click="goNext">下一题 →</a-button>
        </div>

        <!-- 判分结果：与模拟考试练习模式保持一致的就地反馈 -->
        <div v-if="result" class="inline-feedback" :class="result.correct ? 'right' : 'wrong'">
          <div class="fb-head">
            <b :class="result.correct ? 'ok' : 'bad'">{{ result.correct ? '回答正确' : '回答错误' }}</b>
            <span class="ans-chip">正确答案 <b class="answer">{{ fmtAns(result.correct_answer) }}</b></span>
            <span v-if="result.user_answer" class="ans-chip">作答答案
              <b :class="result.correct ? 'ok' : 'bad'">{{ fmtAns(result.user_answer) }}</b>
            </span>
          </div>
          <ExplainBox :text="result.explain || '原始资料未提供解析'" :tone="result.correct ? 'ok' : 'bad'" />
          <div class="result-actions">
            <a-button @click="resetAnswer">重新作答</a-button>
          </div>
        </div>
      </section>
    </div>
    <div v-else class="empty">题目不存在</div>
  </div>
</template>

<script setup>
import { computed, ref, onMounted, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { Message } from '@arco-design/web-vue'
import ExplainBox from '../components/ExplainBox.vue'
import QuestionMedia from '../components/QuestionMedia.vue'
import { getDeviceId, apiFetch } from '../device.js'
import { currentMeta, refreshBankStore } from '../metaStore.js'

const route = useRoute()
const router = useRouter()
const dev = () => getDeviceId()
const seq = ref(Number(route.params.seq))
// 当前题库总题数来自题库元信息（未加载时 0，服务端 404 兜底）
const maxSeq = computed(() => currentMeta.value?.total || 0)
const q = ref(null)
const selected = ref([])
const loading = ref(true)
const submitting = ref(false)
const submitted = ref(false)
const result = ref(null)

function fmtAns(s) { return s ? s.split('').join('、') : '未作答' }

async function load() {
  loading.value = true
  submitted.value = false
  result.value = null
  selected.value = []
  try {
    const r = await apiFetch(`/api/questions/${seq.value}?device_id=${encodeURIComponent(dev())}`)
    if (!r.ok) { q.value = null; return }
    q.value = await r.json()
  } catch (e) {
    q.value = null
    Message.error('题目加载失败，请稍后重试')
  } finally {
    loading.value = false
  }
}

function optClass(label) {
  if (!submitted.value || !result.value) return selected.value.includes(label) ? 'picked' : ''
  const correctSet = new Set(result.value.correct_answer.split(''))
  const userSet = new Set((result.value.user_answer || '').split(''))
  if (correctSet.has(label)) return 'correct'
  if (userSet.has(label)) return 'wrong'
  return ''
}
function optMark(label) {
  if (!submitted.value || !result.value) return ''
  if (result.value.correct_answer.includes(label)) return '✓'
  if ((result.value.user_answer || '').includes(label)) return '✗'
  return ''
}

function onOption(label) {
  if (submitted.value || submitting.value || !q.value) return
  if (q.value.multi) {
    const set = new Set(selected.value)
    if (set.has(label)) set.delete(label); else set.add(label)
    selected.value = [...set].sort()
  } else {
    // 单选：点选即判
    selected.value = [label]
    submitAnswer()
  }
}

async function submitAnswer() {
  if (!selected.value.length || submitted.value || submitting.value) return
  submitting.value = true
  try {
    const r = await apiFetch('/api/submit', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        device_id: dev(),
        seq: seq.value,
        answer: selected.value.join(','),
        mode: 'practice',
      }),
    })
    if (!r.ok) {
      const e = await r.json().catch(() => ({}))
      Message.error(typeof e.detail === 'string' ? e.detail : '提交失败，请重试')
      return
    }
    result.value = await r.json()
    submitted.value = true
    if (q.value) q.value.last = { user_answer: result.value.user_answer, is_correct: result.value.correct }
  } catch (e) {
    Message.error('网络异常，提交失败，请重试')
  } finally {
    submitting.value = false
  }
}

function resetAnswer() {
  selected.value = []
  submitted.value = false
  result.value = null
}

function goNext() {
  if (seq.value >= maxSeq.value) return
  router.push('/q/' + (seq.value + 1))
}

function goBack() {
  // 直接打开详情页（无站内历史）时退回题库列表，而不是离开站点
  if (window.history.state && window.history.state.back) router.back()
  else router.push('/questions')
}

watch(() => route.params.seq, (v) => {
  const n = Number(v)
  if (n !== seq.value) { seq.value = n; load() }
})
onMounted(() => {
  refreshBankStore()
  load()
})
</script>
