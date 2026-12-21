<template>
  <div class="explain-box" :class="tone">
    <div ref="inner" class="explain-inner" :style="(expanded || alwaysOpen) ? {} : { maxHeight: maxH + 'px' }">
      <p>{{ text }}</p>
    </div>
    <div v-if="overflow && !expanded && !alwaysOpen" class="explain-fade"></div>
    <button v-if="overflow && !alwaysOpen" type="button" class="explain-toggle"
            :aria-expanded="expanded" aria-label="展开或收起解析" @click="expanded = !expanded">
      {{ expanded ? '收起解析 ▴' : '展开完整解析 ▾' }}
    </button>
  </div>
</template>

<script setup>
import { ref, onMounted, watch, nextTick } from 'vue'

const props = defineProps({
  text: { type: String, default: '' },
  tone: { type: String, default: '' },      // ok / bad / ''
  maxH: { type: Number, default: 210 },     // 折叠时限高（px），超出可滚动/展开
  alwaysOpen: { type: Boolean, default: false }, // 背题模式：始终完整展开，不做折叠
})
const expanded = ref(false)
const overflow = ref(false)
const inner = ref(null)

function measure() {
  nextTick(() => {
    if (!inner.value) return
    overflow.value = !props.alwaysOpen && inner.value.scrollHeight > props.maxH + 10
  })
}
onMounted(measure)
watch(() => props.text, () => { expanded.value = false; measure() })
watch(() => props.alwaysOpen, measure)
</script>
