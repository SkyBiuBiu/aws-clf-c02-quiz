<!-- 题干 / 选项渲染：按题目 images 字段在锚点后插图，无图题保持原样 -->
<script setup>
import { computed } from 'vue'

const props = defineProps({
  q: { type: Object, required: true },
  part: { type: String, default: 'stem' }, // stem | review-stem | option | review-option
  label: { type: String, default: '' },
  text: { type: String, default: '' },
})

const stemImg = computed(() => props.q?.images?.stem || null)
const stemParts = computed(() => {
  const s = props.q?.stem || ''
  const anchor = stemImg.value?.after
  const idx = anchor ? s.indexOf(anchor) : -1
  if (idx < 0) return { before: s, after: '' }
  const cut = idx + anchor.length
  return { before: s.slice(0, cut), after: s.slice(cut).trim() }
})
const optImg = computed(() => (props.q?.images?.options || {})[props.label] || null)
const stemClass = computed(() => props.part === 'review-stem' ? 'stem small' : 'stem')
</script>

<template>
  <template v-if="part === 'stem' || part === 'review-stem'">
    <template v-if="stemImg">
      <p :class="stemClass">{{ stemParts.before }}</p>
      <p class="stem-figure">
        <img :src="stemImg.src" :width="stemImg.width" alt="题干题图" loading="lazy">
      </p>
      <p v-if="stemParts.after" :class="stemClass">{{ stemParts.after }}</p>
    </template>
    <p v-else :class="stemClass">{{ q.stem }}</p>
  </template>
  <template v-else-if="part === 'option'">
    <img v-if="optImg" class="option-image" :src="optImg.src" :width="optImg.width"
         :alt="`选项 ${label}`" loading="lazy">
    <span v-else class="opt-text">{{ text }}</span>
  </template>
  <template v-else>
    <img v-if="optImg" class="option-image" :src="optImg.src" :width="optImg.width"
         :alt="`选项 ${label}`" loading="lazy">
    <span v-else>{{ text }}</span>
  </template>
</template>
