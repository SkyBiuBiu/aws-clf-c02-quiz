// 题库元信息共享仓库：唯一数据源是 /api/banks（字段与 /api/meta 对齐，含全部题库）。
// 策略：localStorage 快照同步 hydrate（首帧即正确，不出现旧题库/写死兜底）→ 后台 revalidate 校准。
import { computed, reactive } from 'vue'
import { getBankId, setKnownBanks } from './bank.js'
import { publicFetch } from './device.js'

const KEY = 'aws_quiz_banks_v2'
export const bankStore = reactive({ items: [], defaultId: '', ready: false })
let inflight = null

function valid(d) {
  return !!(d && Array.isArray(d.items) && d.items.length &&
    d.items.every(b => b && b.id && b.name && typeof b.total === 'number' && Array.isArray(b.domain_list)))
}
function apply(d) {
  setKnownBanks(d.items.map(b => b.id), d.default || '')
  bankStore.items = d.items
  bankStore.defaultId = d.default || ''
  bankStore.ready = true
}
function hydrate() {
  if (bankStore.ready) return
  try {
    const d = JSON.parse(localStorage.getItem(KEY) || 'null')
    if (valid(d)) { apply(d); return }
    if (d) localStorage.removeItem(KEY)
  } catch (e) { /* 快照损坏忽略，等待网络 */ }
}
hydrate()

export function refreshBankStore() {
  if (inflight) return inflight
  inflight = (async () => {
    try {
      const r = await publicFetch('/api/banks')
      if (!r.ok) throw new Error('status ' + r.status)
      const d = await r.json()
      if (valid(d)) {
        apply(d)
        try {
          localStorage.setItem(KEY, JSON.stringify({ default: d.default || '', items: d.items, ts: Date.now() }))
        } catch (e) { /* 配额/隐私模式忽略 */ }
      }
    } catch (e) { /* 网络失败保留已有快照 */ }
    finally { bankStore.ready = true; inflight = null }
  })()
  return inflight
}

// 当前题库元信息（未拿到前为 null，由视图渲染骨架而非写死数值）
export const currentMeta = computed(() =>
  bankStore.items.find(b => b.id === getBankId()) || null)
