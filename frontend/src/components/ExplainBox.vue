<template>
  <div class="explain-box" :class="tone">
    <div ref="inner" class="explain-inner" :style="expanded ? {} : { maxHeight: maxH + 'px' }">
      <p>{{ text }}</p>
    </div>
    <div v-if="overflow && !expanded" class="explain-fade"></div>
    <button v-if="overflow" type="button" class="explain-toggle" @click="expanded = !expanded">
      {{ expanded ? '收起解析 ▴' : '展开全部解析 ▾' }}
    </button>
  </div>
</template>

<script setup>
import { ref, onMounted, watch, nextTick } from 'vue'

const props = defineProps({
  text: { type: String, default: '' },
  tone: { type: String, default: '' },      // ok / bad / ''
  maxH: { type: Number, default: 210 },     // 折叠时限高（px），超出可滚动/展开
})
const expanded = ref(false)
const overflow = ref(false)
const inner = ref(null)

function measure() {
  nextTick(() => {
    if (!inner.value) return
    overflow.value = inner.value.scrollHeight > props.maxH + 10
  })
}
onMounted(measure)
watch(() => props.text, () => { expanded.value = false; measure() })
</script>
