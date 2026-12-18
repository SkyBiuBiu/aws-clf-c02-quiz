<template>
  <div>
    <button @click="$router.back()" class="btn ghost back">‹ 返回题库</button>

    <div v-if="loading" class="loading">加载中…</div>
    <div v-else-if="q" class="detail">
      <section class="panel">
        <div class="q-head">
          <span class="q-no big">#{{ q.seq }}</span>
          <span v-if="q.orig !== q.seq" class="orig">原题号 {{ q.orig }}</span>
          <span class="badge" :class="q.multi ? 'multi' : 'single'">{{ q.multi ? '多选题' : '单选题' }}</span>
          <span class="badge domain-badge">{{ q.domain }}</span>
          <span v-if="q.last" class="last-hint" :class="q.last.is_correct ? 'ok' : 'bad'">
            上次作答：{{ q.last.user_answer }} {{ q.last.is_correct ? '✓ 正确' : '✗ 错误' }}
          </span>
        </div>
        <p class="stem">{{ q.stem }}</p>

        <div class="options">
          <label v-for="opt in q.options" :key="opt.label"
                 class="option" :class="optionClass(opt.label)">
            <input :type="q.multi ? 'checkbox' : 'radio'"
                   :name="'q' + q.seq"
                   :value="opt.label"
                   v-model="selected"
                   :disabled="submitted" />
            <span class="opt-label">{{ opt.label }}</span>
            <span class="opt-text">{{ opt.text }}</span>
          </label>
        </div>

        <div class="actions">
          <button @click="submitAnswer" :disabled="!selected.length || submitted || submitting" class="btn primary">
            {{ submitting ? '提交中…' : '提交答案' }}
          </button>
          <span v-if="!q.multi" class="hint">单选题：选择一个答案</span>
          <span v-else class="hint">多选题：可选择多个答案</span>
        </div>
      </section>

      <section v-if="result" class="panel result" :class="result.correct ? 'right' : 'wrong'">
        <h2>{{ result.correct ? '✓ 回答正确' : '✗ 回答错误' }}</h2>
        <p>你的答案：<b>{{ result.user_answer || '未作答' }}</b>　正确答案：<b class="answer">{{ result.correct_answer }}</b></p>
        <div class="explain">
          <h3>解析</h3>
          <p>{{ result.explain || '原始资料未提供解析' }}</p>
        </div>
        <div class="result-actions">
          <button @click="goNext" class="btn">下一题 →</button>
          <button @click="resetAnswer" class="btn ghost">再答一次</button>
        </div>
      </section>
    </div>
    <div v-else class="empty">题目不存在</div>
  </div>
</template>

<script setup>
import { ref, onMounted, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { getDeviceId } from '../device.js'

const route = useRoute()
const router = useRouter()
const seq = ref(Number(route.params.seq))
const q = ref(null)
const selected = ref([])
const loading = ref(true)
const submitting = ref(false)
const submitted = ref(false)
const result = ref(null)

async function load() {
  loading.value = true
  submitted.value = false
  result.value = null
  selected.value = []
  try {
    const r = await fetch(`/api/questions/${seq.value}?device_id=${getDeviceId()}`)
    if (!r.ok) { q.value = null; return }
    q.value = await r.json()
  } finally {
    loading.value = false
  }
}

function optionClass(label) {
  if (!submitted.value || !result.value) return ''
  const correctSet = new Set(result.value.correct_answer.split(''))
  const userSet = new Set((result.value.user_answer || '').split(''))
  if (correctSet.has(label)) return 'correct-opt'
  if (userSet.has(label)) return 'wrong-opt'
  return ''
}

async function submitAnswer() {
  if (!selected.value.length || submitted.value) return
  submitting.value = true
  try {
    const r = await fetch('/api/submit', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        device_id: getDeviceId(),
        seq: seq.value,
        answer: selected.value.join(','),
      }),
    })
    result.value = await r.json()
    submitted.value = true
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
  const next = seq.value + 1
  router.push('/q/' + next)
  seq.value = next
  load()
}

watch(() => route.params.seq, (v) => { seq.value = Number(v); load() })
onMounted(load)
</script>
