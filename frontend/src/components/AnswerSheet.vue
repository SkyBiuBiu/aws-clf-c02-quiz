<template>
  <div class="sheet">
    <div class="sheet-head">
      <b>{{ isRecite ? '背题卡' : '答题卡' }}</b>
      <span class="sheet-stat">{{ isRecite ? '已看' : '已作答' }} {{ isRecite ? viewedCount : answeredCount }} / {{ questions.length }}</span>
      <button type="button" class="sheet-close" title="关闭答题卡" aria-label="关闭答题卡" @click="$emit('close')">✕</button>
    </div>

    <div class="sheet-body">
      <div v-for="(g, gi) in groupList" :key="g.start" class="sheet-group">
        <button type="button" class="sheet-group-head" :aria-expanded="isOpen(gi)"
                :aria-label="`第 ${g.start + 1} 到 ${g.end + 1} 题`" @click="toggleGroup(gi)">
          <span class="sg-arrow">{{ isOpen(gi) ? '▾' : '▸' }}</span>
          <span class="sg-range">{{ g.start + 1 }}–{{ g.end + 1 }}</span>
          <span class="sg-meta">
            {{ isRecite ? '已看' : '已作答' }} {{ g.done }}
            <template v-if="mode === 'practice'"> · <i class="ok">✓{{ g.right }}</i> <i class="bad">✗{{ g.wrong }}</i></template>
          </span>
        </button>
        <div v-show="isOpen(gi)" class="card-grid">
          <button v-for="(q, i) in g.items" :key="q.seq" type="button"
                  class="card-cell" :class="cellClass(g.start + i)"
                  :aria-label="`跳转到第 ${g.start + i + 1} 题`"
                  :aria-current="cellClass(g.start + i).includes('cur') ? 'true' : undefined"
                  @click="$emit('jump', g.start + i)">{{ g.start + i + 1 }}</button>
        </div>
      </div>
    </div>

    <div class="sheet-legend">
      <template v-if="isRecite">
        <span><i class="lg done"></i>已看</span>
        <span><i class="lg"></i>未看</span>
      </template>
      <template v-else>
        <span><i class="lg done"></i>已作答</span>
        <span><i class="lg"></i>未作答</span>
        <template v-if="mode === 'practice'">
          <span><i class="lg right"></i>正确</span>
          <span><i class="lg wrong"></i>错误</span>
        </template>
      </template>
      <span><i class="lg cur"></i>当前</span>
      <span><i class="lg marked"></i>标记</span>
    </div>

    <div class="sheet-actions">
      <template v-if="isRecite">
        <a-button long @click="$emit('exit')">退出背题</a-button>
      </template>
      <template v-else>
        <a-button type="primary" long :loading="submitting" @click="$emit('submit')">提交试卷</a-button>
        <a-button long @click="$emit('exit')">退出答题</a-button>
      </template>
    </div>
  </div>
</template>

<script setup>
import { ref, computed, watch } from 'vue'

const GROUP_SIZE = 50
const props = defineProps({
  questions: { type: Array, default: () => [] },
  answers: { type: Object, default: () => ({}) },
  feedback: { type: Object, default: () => ({}) },
  marked: { type: Object, default: () => ({}) },
  viewed: { type: Object, default: () => ({}) },   // 背题模式：seq -> 是否已看过
  currentIdx: { type: Number, default: 0 },
  mode: { type: String, default: 'exam' },
  submitting: { type: Boolean, default: false },
})
defineEmits(['jump', 'submit', 'exit', 'close'])
const isRecite = computed(() => props.mode === 'recite')

// 展开的段索引集合：题量 ≤ 50 只有一段默认展开；全量 719 只展开当前题所在段
const openSet = ref(new Set([0]))
const curGroup = computed(() => Math.floor(props.currentIdx / GROUP_SIZE))

watch(curGroup, (g) => {
  const s = new Set(openSet.value)
  s.add(g)
  openSet.value = s
}, { immediate: true })

function isOpen(i) { return openSet.value.has(i) }
function toggleGroup(i) {
  const s = new Set(openSet.value)
  if (s.has(i)) s.delete(i); else s.add(i)
  openSet.value = s
}

function statusOf(seq) {
  if (props.mode === 'recite') return props.viewed[seq] ? 'done' : ''
  const fb = props.feedback[seq]
  const ans = props.answers[seq] || ''
  if (props.mode === 'practice') {
    if (fb) return fb.correct ? 'right' : 'wrong'
    return ans.length ? 'done' : ''
  }
  return ans.length ? 'done' : ''
}

function cellClass(i) {
  const q = props.questions[i]
  const st = q ? statusOf(q.seq) : ''
  return [st, { cur: i === props.currentIdx, marked: !!(q && props.marked[q.seq]) }]
}

const answeredCount = computed(() =>
  props.questions.filter(q => (props.answers[q.seq] || '').length || props.feedback[q.seq]).length)
const viewedCount = computed(() =>
  props.questions.filter(q => props.viewed[q.seq]).length)

const groupList = computed(() => {
  const out = []
  for (let s = 0; s < props.questions.length; s += GROUP_SIZE) {
    const items = props.questions.slice(s, s + GROUP_SIZE)
    let done = 0, right = 0, wrong = 0
    for (const q of items) {
      const st = statusOf(q.seq)
      if (st) done++
      if (st === 'right') right++
      if (st === 'wrong') wrong++
    }
    out.push({ start: s, end: s + items.length - 1, items, done, right, wrong })
  }
  return out
})
</script>
