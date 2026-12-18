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
          <router-link to="/questions">题库</router-link>
          <router-link to="/wrong">错题本</router-link>
          <router-link to="/records">答题记录</router-link>
          <a :href="apiBase + '/health'" target="_blank" title="服务健康状态">状态</a>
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
const apiBase = '' // 同源部署
</script>
