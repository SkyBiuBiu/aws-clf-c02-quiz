// 进行中试卷的本地暂存：只存 exam_id + 答案 + 当前题序（题目本体回服务端 /api/exam/{id}/paper 取）
const KEY = 'aws_quiz_active_exam'

export function saveActive(data) {
  try { localStorage.setItem(KEY, JSON.stringify(data)) } catch (e) { /* 存储满/隐私模式忽略 */ }
}

export function loadActive() {
  try {
    const d = JSON.parse(localStorage.getItem(KEY) || 'null')
    return d && d.exam_id ? d : null
  } catch (e) { return null }
}

export function clearActive() {
  try { localStorage.removeItem(KEY) } catch (e) { /* ignore */ }
}
