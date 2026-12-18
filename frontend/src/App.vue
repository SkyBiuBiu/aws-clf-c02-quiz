<template>
  <div class="app">
    <header class="topbar">
      <router-link to="/" class="brand">
        <span class="logo">☁</span>
        <span>AWS CLF-C02 刷题系统</span>
      </router-link>
      <nav>
        <router-link to="/">题库</router-link>
        <router-link to="/exam">模拟考试</router-link>
        <router-link to="/wrong">错题本</router-link>
        <router-link to="/records">答题记录</router-link>
        <a :href="apiBase + '/health'" target="_blank" title="服务健康状态">状态</a>
      </nav>
    </header>
    <main class="main">
      <router-view />
    </main>
    <footer class="footer">
      AWS CLF-C02 · 719 题 · 官方术语修正版 · 支持全量/选题/限时刷题 · 本地匿名记录（device_id）
    </footer>
  </div>
</template>

<script setup>
const apiBase = '' // 同源部署
</script>
