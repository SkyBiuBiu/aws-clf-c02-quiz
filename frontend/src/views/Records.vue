<template>
  <div>
    <section class="hero small">
      <h1>答题记录</h1>
      <p>基于浏览器匿名设备 ID 记录 · 仅本机可见 · 支持单条删除、批量删除及按类型清空</p>
      <div class="stat-row">
        <div class="stat"><b>{{ stats.total || 0 }}</b><span>累计作答</span></div>
        <div class="stat"><b>{{ stats.unique || 0 }}</b><span>已练题数</span></div>
        <div class="stat"><b>{{ stats.rate ?? '—' }}%</b><span>正确率</span></div>
        <div class="stat"><b>{{ stats.correct || 0 }}</b><span>正确次数</span></div>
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
            <a-option value="1">仅正确</a-option>
            <a-option value="0">仅错误</a-option>
          </a-select>
          <a-button size="small" status="danger" :disabled="!selectedIds.length" @click="delSelected">
            删除所选{{ selectedIds.length ? `（${selectedIds.length}）` : '' }}
          </a-button>
        </div>
        <div class="rec-clear">
          <a-select v-model="clearScope" size="small" style="width: 196px">
            <a-option value="practice">仅练习记录</a-option>
            <a-option value="exam">仅考试记录</a-option>
            <a-option value="all">全部记录（含考试历史）</a-option>
          </a-select>
          <a-button size="small" status="danger" :disabled="clearing" :loading="clearing" @click="clearRecords">清空</a-button>
        </div>
      </div>

      <div v-if="loading" class="loading">加载中…</div>
      <div v-else>
        <div v-if="items.length" class="table-wrap">
          <table class="rec-table">
            <thead>
              <tr>
                <th class="col-check">
                  <a-checkbox :model-value="allChecked" :indeterminate="someChecked" @change="toggleAll" />
                </th>
                <th>题号</th><th>模式</th><th>作答答案</th><th>正确答案</th><th>结果</th><th>时间</th><th></th>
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
        </div>
        <div v-if="!items.length" class="empty">{{ filterMode || filterResult ? '当前筛选条件下暂无答题记录' : '暂无答题记录' }}</div>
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
import { getDeviceId, apiFetch } from '../device.js'

const device = getDeviceId()
const stats = ref({})
const items = ref([])
const total = ref(0)
const page = ref(1)
const size = 20
const filterMode = ref('')
const filterResult = ref('')
const selectedIds = ref([])
// 默认「全部记录（含考试历史）」；点击清空前仍会弹确认框并写明影响范围
const clearScope = ref('all')
const loading = ref(true)
const clearing = ref(false)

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
    const r = await apiFetch('/api/records?' + qs)
    if (!r.ok) throw new Error('bad status')
    const data = await r.json()
    items.value = data.items || []
    total.value = data.total || 0
    page.value = data.page || p
    // 删除后当前页可能变空：回退一页
    if (!items.value.length && data.total > 0 && data.page > 1) { await load(data.page - 1) }
  } catch (e) {
    Message.error('答题记录加载失败，请稍后重试')
  } finally {
    loading.value = false
  }
}
function reload(p) { load(p) }

async function refreshStats() {
  try {
    const r = await apiFetch(`/api/stats?device_id=${encodeURIComponent(device)}`)
    if (r.ok) stats.value = await r.json()
  } catch (e) { /* ignore */ }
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
  try {
    const r = await apiFetch('/api/records/delete', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ device_id: device, ids }),
    })
    if (!r.ok) { Message.error('删除失败，请重试'); return }
    const d = await r.json()
    Message.success(`已删除 ${d.deleted} 条答题记录`)
    await Promise.all([refreshStats(), load(page.value)])
  } catch (e) {
    Message.error('网络异常，删除失败')
  }
}

function delOne(rec) {
  Modal.confirm({
    title: `删除 #${rec.seq} 的答题记录？`,
    content: '删除后，该题将依据剩余记录重新判定作答状态，错题本、统计与题库状态将同步更新。',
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
    content: '删除后，错题本、统计与题库状态将同步更新。',
    okText: '删除', cancelText: '取消',
    okButtonProps: { status: 'danger' },
    onOk: () => doDelete(ids),
  })
}

async function clearRecords() {
  clearing.value = true
  let counts = { all: 0, exam: 0, practice: 0 }
  try {
    const one = async (mode) => {
      const qs = new URLSearchParams({ device_id: device, page: 1, size: 1 })
      if (mode) qs.set('mode', mode)
      const r = await apiFetch('/api/records?' + qs)
      return r.ok ? ((await r.json()).total || 0) : 0
    }
    const [a, e, p] = await Promise.all([one(''), one('exam'), one('practice')])
    counts = { all: a, exam: e, practice: p }
  } catch (err) { /* 计数失败仍允许清空，文案退化为不带条数 */ }
  finally { clearing.value = false }

  const scope = clearScope.value
  if (!counts.all) { Message.info('当前暂无答题记录'); return }
  const map = {
    all: {
      t: '清空全部记录？',
      c: `将删除全部 ${counts.all} 条答题记录，并同时清空历史考试与错题本（含已掌握标记）。此操作不可恢复。`,
    },
    exam: {
      t: '清空全部考试记录？',
      c: `将删除 ${counts.exam} 条考试模式产生的答题记录（历史考试成绩单仍保留），错题本内容将相应减少。`,
    },
    practice: {
      t: '清空全部练习记录？',
      c: `将删除 ${counts.practice} 条练习模式产生的答题记录，错题本内容将相应减少。`,
    },
  }[scope]
  if (scope === 'exam' && !counts.exam) { Message.info('当前暂无考试记录'); return }
  if (scope === 'practice' && !counts.practice) { Message.info('当前暂无练习记录'); return }
  Modal.confirm({
    title: map.t, content: map.c,
    okText: '清空', cancelText: '取消',
    okButtonProps: { status: 'danger' },
    onOk: async () => {
      try {
        const r = await apiFetch('/api/records/clear', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ device_id: device, scope }),
        })
        if (!r.ok) { Message.error('清空失败，请重试'); return }
        const d = await r.json()
        Message.success(`已清空 ${d.deleted_records} 条答题记录`)
        filterMode.value = ''
        filterResult.value = ''
        await Promise.all([refreshStats(), load(1)])
      } catch (err) {
        Message.error('网络异常，清空失败')
      }
    },
  })
}

onMounted(async () => {
  refreshStats()
  load(1)
})
</script>
