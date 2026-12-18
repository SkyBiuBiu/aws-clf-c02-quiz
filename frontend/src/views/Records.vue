<template>
  <div>
    <section class="hero small">
      <h1>答题记录</h1>
      <p>基于浏览器匿名设备 ID 记录 · 仅本机可见 · 支持单条 / 批量 / 按类型清空</p>
      <div class="stat-row">
        <div class="stat"><b>{{ stats.total || 0 }}</b><span>累计作答</span></div>
        <div class="stat"><b>{{ stats.unique || 0 }}</b><span>已练题目</span></div>
        <div class="stat"><b>{{ stats.rate ?? '—' }}%</b><span>正确率</span></div>
        <div class="stat"><b>{{ stats.correct || 0 }}</b><span>答对次数</span></div>
      </div>
    </section>

    <section class="panel">
      <div class="rec-toolbar">
        <div class="rec-filters">
          <a-select v-model="filterMode" size="small" style="width: 130px" @change="reload(1)">
            <a-option value="">全部模式</a-option>
            <a-option value="exam">考试模式</a-option>
            <a-option value="practice">练习模式</a-option>
          </a-select>
          <a-select v-model="filterResult" size="small" style="width: 110px" @change="reload(1)">
            <a-option value="">全部结果</a-option>
            <a-option value="1">仅答对</a-option>
            <a-option value="0">仅答错</a-option>
          </a-select>
          <a-button size="small" status="danger" :disabled="!selectedIds.length" @click="delSelected">
            删除选中{{ selectedIds.length ? `（${selectedIds.length}）` : '' }}
          </a-button>
        </div>
        <div class="rec-clear">
          <a-select v-model="clearScope" size="small" style="width: 140px">
            <a-option value="all">全部记录</a-option>
            <a-option value="exam">仅考试记录</a-option>
            <a-option value="practice">仅练习记录</a-option>
          </a-select>
          <a-button size="small" status="danger" @click="clearRecords">清空</a-button>
        </div>
      </div>

      <div v-if="loading" class="loading">加载中…</div>
      <div v-else>
        <table class="rec-table">
          <thead>
            <tr>
              <th class="col-check">
                <a-checkbox :model-value="allChecked" :indeterminate="someChecked" @change="toggleAll" />
              </th>
              <th>题号</th><th>模式</th><th>你的答案</th><th>正确答案</th><th>结果</th><th>时间</th><th></th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="r in items" :key="r.id">
              <td class="col-check">
                <a-checkbox :model-value="selectedIds.includes(r.id)" @change="toggleOne(r.id)" />
              </td>
              <td><router-link :to="'/q/' + r.seq">#{{ r.seq }}</router-link></td>
              <td>
                <a-tag size="small" :color="r.mode === 'exam' ? 'orange' : 'blue'">
                  {{ r.mode === 'exam' ? '考试' : '练习' }}
                </a-tag>
              </td>
              <td>{{ fmtAns(r.user_answer) }}</td>
              <td>{{ fmtAns(r.correct_answer) }}</td>
              <td :class="r.is_correct ? 'ok' : 'bad'">{{ r.is_correct ? '✓ 正确' : '✗ 错误' }}</td>
              <td class="time">{{ r.created_at }}</td>
              <td><a-button size="mini" status="danger" @click="delOne(r)">删除</a-button></td>
            </tr>
          </tbody>
        </table>
        <div v-if="!items.length" class="empty">暂无答题记录</div>
        <div class="pager">
          <a-button size="small" :disabled="page <= 1" @click="reload(page - 1)">上一页</a-button>
          <span>第 {{ page }} / {{ totalPages }} 页 · 共 {{ total }} 条</span>
          <a-button size="small" :disabled="page >= totalPages" @click="reload(page + 1)">下一页</a-button>
        </div>
      </div>
    </section>
  </div>
</template>

<script setup>
import { ref, computed, onMounted } from 'vue'
import { Modal, Message } from '@arco-design/web-vue'
import { getDeviceId } from '../device.js'

const device = getDeviceId()
const stats = ref({})
const items = ref([])
const total = ref(0)
const page = ref(1)
const size = 20
const filterMode = ref('')
const filterResult = ref('')
const selectedIds = ref([])
const clearScope = ref('all')
const loading = ref(true)

const totalPages = computed(() => Math.max(1, Math.ceil(total.value / size)))
const allChecked = computed(() => items.value.length > 0 && items.value.every(r => selectedIds.value.includes(r.id)))
const someChecked = computed(() => selectedIds.value.length > 0 && !allChecked.value)

function fmtAns(s) { return s ? s.split('').join('、') : '—' }

async function load(p) {
  loading.value = true
  selectedIds.value = []
  try {
    const qs = new URLSearchParams({ device_id: device, page: p, size })
    if (filterMode.value) qs.set('mode', filterMode.value)
    if (filterResult.value) qs.set('result', filterResult.value)
    const r = await fetch('/api/records?' + qs)
    const data = await r.json()
    items.value = data.items || []
    total.value = data.total || 0
    page.value = data.page || p
    // 删除后当前页可能变空：回退一页
    if (!items.value.length && data.total > 0 && data.page > 1) { await load(data.page - 1) }
  } finally {
    loading.value = false
  }
}
function reload(p) { load(p) }

async function refreshStats() {
  try { stats.value = await (await fetch(`/api/stats?device_id=${device}`)).json() } catch (e) { /* ignore */ }
}

function toggleAll(checked) {
  selectedIds.value = checked ? items.value.map(r => r.id) : []
}
function toggleOne(id) {
  const i = selectedIds.value.indexOf(id)
  if (i >= 0) selectedIds.value.splice(i, 1)
  else selectedIds.value.push(id)
}

async function doDelete(ids) {
  const r = await fetch('/api/records/delete', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ device_id: device, ids }),
  })
  if (!r.ok) { Message.error('删除失败，请重试'); return }
  const d = await r.json()
  Message.success(`已删除 ${d.deleted} 条答题记录`)
  await Promise.all([refreshStats(), load(page.value)])
}

function delOne(rec) {
  Modal.confirm({
    title: `删除 #${rec.seq} 这条答题记录？`,
    content: '删除后该题将按剩余记录重新判定答题状态（错题本、统计与题库状态会同步变化）。',
    okText: '删除', cancelText: '取消',
    okButtonProps: { status: 'danger' },
    onOk: () => doDelete([rec.id]),
  })
}

function delSelected() {
  const ids = [...selectedIds.value]
  if (!ids.length) return
  Modal.confirm({
    title: `删除选中的 ${ids.length} 条答题记录？`,
    content: '删除后错题本、统计与题库状态会同步变化。',
    okText: '删除', cancelText: '取消',
    okButtonProps: { status: 'danger' },
    onOk: () => doDelete(ids),
  })
}

function clearRecords() {
  const map = {
    all: { t: '清空全部答题记录？', c: '将删除所有答题记录（无论考试/练习），并同时清空历史考试与错题本（含已掌握标记）。此操作不可恢复。' },
    exam: { t: '清空全部考试记录？', c: '将删除所有考试模式产生的答题记录（历史考试成绩单仍保留），错题本会相应减少。' },
    practice: { t: '清空全部练习记录？', c: '将删除所有练习模式产生的答题记录，错题本会相应减少。' },
  }[clearScope.value]
  Modal.confirm({
    title: map.t, content: map.c,
    okText: '清空', cancelText: '取消',
    okButtonProps: { status: 'danger' },
    onOk: async () => {
      const r = await fetch('/api/records/clear', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ device_id: device, scope: clearScope.value }),
      })
      if (!r.ok) { Message.error('清空失败，请重试'); return }
      const d = await r.json()
      Message.success(`已清空 ${d.deleted_records} 条答题记录`)
      await Promise.all([refreshStats(), load(1)])
    },
  })
}

onMounted(async () => {
  refreshStats()
  load(1)
})
</script>
