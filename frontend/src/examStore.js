// 试卷稀疏加载 + 离线分片缓存：
// - create / paper 只下发元数据、全部题号 seqs 与首片题目（CHUNK_SIZE 题）；
// - 其余分片由 /api/exam/{id}/questions 按需拉取，预取相邻分片；
// - 已下载分片写入 IndexedDB，离线时可继续查看已缓存题目；
// - 后台空闲时按顺序低速预取整卷，不阻塞首题与交互。
import { getBankId } from './bank.js'
import { apiFetch, getDeviceId } from './device.js'

export const CHUNK_SIZE = 20
const DB_NAME = 'aws-quiz-exam-cache'
const STORE = 'chunks'

let dbPromise = null
function openDb() {
  if (typeof indexedDB === 'undefined') return Promise.resolve(null)
  if (!dbPromise) {
    dbPromise = new Promise((resolve) => {
      try {
        const req = indexedDB.open(DB_NAME, 1)
        req.onupgradeneeded = () => {
          const db = req.result
          if (!db.objectStoreNames.contains(STORE)) db.createObjectStore(STORE)
        }
        req.onsuccess = () => resolve(req.result)
        req.onerror = () => resolve(null)
      } catch (e) { resolve(null) }
    })
  }
  return dbPromise
}
async function idbGet(key) {
  const db = await openDb()
  if (!db) return null
  return new Promise((resolve) => {
    try {
      const req = db.transaction(STORE, 'readonly').objectStore(STORE).get(key)
      req.onsuccess = () => resolve(req.result || null)
      req.onerror = () => resolve(null)
    } catch (e) { resolve(null) }
  })
}
function idbPut(key, value) {
  openDb().then((db) => {
    if (!db) return
    try {
      db.transaction(STORE, 'readwrite').objectStore(STORE).put(value, key)
    } catch (e) { /* 配额/隐私模式忽略，不影响在线流程 */ }
  }).catch(() => {})
}
// 返回 Promise（事务提交后才 resolve）：切库刷新页面前需 await，否则删除事务会被页面卸载打断
export function clearChunkCache(keepExamId, allBanks = false) {
  const bank = getBankId()
  const prefix = bank + ':'
  const keep = keepExamId ? `${bank}:${keepExamId}:` : ''
  return openDb().then((db) => new Promise((resolve) => {
    if (!db) { resolve(false); return }
    try {
      const tx = db.transaction(STORE, 'readwrite')
      const store = tx.objectStore(STORE)
      const req = store.getAllKeys()
      req.onsuccess = () => {
        for (const k of req.result || []) {
          const s = String(k)
          if (!allBanks && !s.startsWith(prefix)) continue  // 不触碰其它题库的缓存
          if (!keep || !s.startsWith(keep)) {
            try { store.delete(k) } catch (e) { /* ignore */ }
          }
        }
      }
      tx.oncomplete = () => resolve(true)
      tx.onerror = () => resolve(false)
      tx.onabort = () => resolve(false)
    } catch (e) { resolve(false) }
  })).catch(() => false)
}

function applyChunk(exam, offset, list) {
  if (!Array.isArray(list)) return
  for (let k = 0; k < list.length; k++) {
    const i = offset + k
    if (i >= 0 && i < exam.questions.length) {
      exam.questions[i] = { ...list[k], _loaded: true }
    }
  }
  if (typeof exam._onChunk === 'function') exam._onChunk()
}

export function hydrateExam(raw) {
  const size = raw.chunk_size || CHUNK_SIZE
  const rawQuestions = Array.isArray(raw.questions) ? raw.questions : []
  const seqs = Array.isArray(raw.seqs) && raw.seqs.length
    ? raw.seqs.slice()
    : rawQuestions.map(q => q.seq)
  const questions = seqs.map(seq => ({ seq, _loaded: false }))
  const exam = { ...raw, seqs, chunk_size: size, questions }
  applyChunk(exam, raw.offset || 0, rawQuestions)
  return exam
}

export function chunkLoaded(exam, offset, size) {
  const end = Math.min(exam.questions.length, offset + size)
  if (offset >= end) return true
  for (let i = offset; i < end; i++) {
    if (!exam.questions[i] || exam.questions[i]._loaded === false) return false
  }
  return true
}

// 并发去重：同一试卷同一分片多个调用共享一次请求
const inflight = new Map()

export function fetchChunk(exam, offset, { force = false } = {}) {
  const size = exam.chunk_size || CHUNK_SIZE
  offset = Math.max(0, Math.floor(offset / size) * size)
  if (!force && chunkLoaded(exam, offset, size)) return Promise.resolve(true)
  const key = `${getBankId()}:${exam.exam_id}:${offset}:${size}`
  if (inflight.has(key)) return inflight.get(key)
  const task = (async () => {
    if (!force) {
      const cached = await idbGet(key)
      if (Array.isArray(cached) && cached.length) {
        applyChunk(exam, offset, cached)
        return true
      }
    }
    try {
      const params = new URLSearchParams({
        device_id: getDeviceId(), offset: String(offset), limit: String(size),
      })
      const r = await apiFetch(`/api/exam/${exam.exam_id}/questions?` + params)
      if (!r.ok) throw new Error('status ' + r.status)
      const d = await r.json()
      applyChunk(exam, d.offset != null ? d.offset : offset, d.questions || [])
      idbPut(key, d.questions || [])
      return true
    } catch (e) {
      // 在线请求失败（如离线）：回退到本地缓存
      const cached = await idbGet(key)
      if (Array.isArray(cached) && cached.length) {
        applyChunk(exam, offset, cached)
        return true
      }
      return false
    } finally {
      inflight.delete(key)
    }
  })()
  inflight.set(key, task)
  return task
}

// 确保指定下标题所在分片已加载，并低优先级预取相邻分片
export async function ensureQuestion(exam, idx) {
  const size = exam.chunk_size || CHUNK_SIZE
  const offset = Math.max(0, Math.floor(idx / size) * size)
  const ok = await fetchChunk(exam, offset)
  if (!ok) return false
  const total = exam.questions.length
  if (offset + size < total) fetchChunk(exam, offset + size).catch(() => {})
  if (offset > 0) fetchChunk(exam, offset - size).catch(() => {})
  return true
}

// 后台空闲分批预取整卷（写入 IndexedDB 供离线使用），不阻塞交互
export async function prefetchAll(exam, isCancelled) {
  const size = exam.chunk_size || CHUNK_SIZE
  const total = exam.questions.length
  for (let off = 0; off < total; off += size) {
    if (isCancelled && isCancelled()) return
    if (chunkLoaded(exam, off, size)) continue
    const ok = await fetchChunk(exam, off)
    if (!ok) return
    await new Promise(r => setTimeout(r, 250))
  }
}
