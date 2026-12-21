// 全局「回到首页」信号：顶部 LOGO 在首页路由（/）上点击时，路由不会变化，
// 需要通过该信号让首页内部状态（答题中/成绩单）复位到组卷首页。
import { ref } from 'vue'

export const homeRequest = ref(0)

export function requestHome() {
  homeRequest.value++
}
