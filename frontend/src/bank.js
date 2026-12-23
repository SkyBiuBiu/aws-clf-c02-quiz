// 当前题库状态：localStorage 持久化 + URL ?bank= 同步，切库由 apiFetch 自动注入所有 API 请求。
// 题库清单与服务端默认题库均由 /api/banks 下发（setKnownBanks），前端不写死任何题库 ID / 名称。
const KEY = 'aws_quiz_bank'
let knownIds = []        // 服务端题库清单到达后填充；为空表示「尚未确认」
let serverDefault = ''   // 服务端默认题库（/api/banks 的 default 字段）
let current = null
const listeners = new Set()

function readUrlId() {
  try { return new URLSearchParams(window.location.search).get('bank') || '' } catch (e) { return '' }
}
function readSavedId() {
  try { return localStorage.getItem(KEY) || '' } catch (e) { return '' }
}
function persist(id) {
  try { localStorage.setItem(KEY, id) } catch (e) { /* 隐私模式忽略 */ }
}
function syncUrl(id) {
  try {
    const u = new URL(window.location.href)
    u.searchParams.set('bank', id)
    window.history.replaceState({}, '', u.pathname + u.search + u.hash)
  } catch (e) { /* ignore */ }
}
function fallbackId() {
  return serverDefault || knownIds[0] || ''
}

export function initBank() {
  if (current === null) {
    current = readUrlId() || readSavedId()
    if (current) persist(current)   // URL 带 ?bank= 直达时也固化到本地，下次访问保持一致
  }
  return current
}

export function getBankId() {
  if (current === null) initBank()
  return current || fallbackId()
}

// 服务端清单到达：登记合法 ID 与默认题库；本地候选尚未选定或不在清单内时回退到服务端默认
export function setKnownBanks(ids, def = '') {
  if (current === null) initBank()   // 先读取 URL / 本地候选，再做合法性校验
  if (Array.isArray(ids) && ids.length) knownIds = ids.slice()
  if (def) serverDefault = def
  if (!knownIds.length) return
  if (!current || !knownIds.includes(current)) {
    current = fallbackId()
    if (current) persist(current)
  }
}

export function setBankId(id) {
  if (!id || id === current) return false
  if (knownIds.length && !knownIds.includes(id)) return false
  current = id
  persist(id)
  syncUrl(id)
  for (const fn of listeners) { try { fn(id) } catch (e) { /* ignore */ } }
  return true
}

export function onBankChange(fn) {
  listeners.add(fn)
  return () => listeners.delete(fn)
}
