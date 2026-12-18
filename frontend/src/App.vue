<template>
  <a-config-provider>
    <div class="app">
      <header class="topbar">
        <router-link to="/" class="brand">
          <span class="logo">☁</span>
          <span>AWS CLF-C02 刷题系统</span>
        </router-link>
        <nav>
          <router-link to="/">模拟考试</router-link>
          <router-link to="/questions" :class="{ 'bank-on': bankActive }">题库</router-link>
          <router-link to="/wrong">错题本</router-link>
          <router-link to="/records">答题记录</router-link>
        </nav>
      </header>
      <main class="main">
        <router-view />
      </main>
      <footer class="footer">
        AWS CLF-C02 · 719 题 · 官方术语修正版 · 支持模拟考试 / 顺序·乱序刷题 / 错题本 · 本地匿名记录
      </footer>
    </div>
  </a-config-provider>
</template>

<script setup>
import { computed } from 'vue'
import { useRoute } from 'vue-router'
const route = useRoute()
// 题目详情 /q/:seq 也归属「题库」高亮
const bankActive = computed(() => route.path.startsWith('/questions') || route.path.startsWith('/q/'))
</script>
