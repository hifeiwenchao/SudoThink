<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { EditPen, Refresh } from '@element-plus/icons-vue'
import AdminReadingStatistics from '@/components/AdminReadingStatistics.vue'
import { adminApi, type DashboardResp } from '@/api/admin'

const stats = ref<DashboardResp | null>(null)
const loading = ref(false)
const loadError = ref(false)
const reading = ref<InstanceType<typeof AdminReadingStatistics>>()

function refresh() {
  void load()
  void reading.value?.load()
}

async function load() {
  loading.value = true
  loadError.value = false
  try {
    stats.value = await adminApi.dashboard()
  } catch {
    loadError.value = true
  } finally {
    loading.value = false
  }
}

onMounted(load)
</script>

<template>
  <div class="dashboard">
    <header class="page-heading">
      <h2>后台概览</h2>
      <nav class="actions" aria-label="常用操作">
        <RouterLink to="/admin/todos">查看待办</RouterLink>
        <el-button :icon="Refresh" :loading="loading" @click="refresh">刷新概览</el-button>
        <RouterLink class="compose" to="/articles/new"><el-icon aria-hidden="true"><EditPen /></el-icon>写文章</RouterLink>
      </nav>
    </header>
    <div v-if="loadError" class="admin-feedback" role="alert"><span>概览加载失败，请稍后重试。</span><el-button @click="load">重新加载</el-button></div>
    <div v-else-if="loading && !stats" class="admin-initial-loading" role="status" aria-label="概览加载中"><el-skeleton :rows="2" animated /></div>
    <div v-else-if="stats" class="metrics">
      <RouterLink to="/admin/comments?status=pending" class="metric" :class="{ pending: stats.pending_comments > 0 }">
        <span class="label">待审核评论 <span aria-hidden="true">↗</span></span>
        <strong>{{ stats.pending_comments.toLocaleString() }}</strong>
      </RouterLink>
      <RouterLink to="/admin/articles" class="metric">
        <span class="label">文章总数 <span aria-hidden="true">↗</span></span>
        <strong>{{ stats.total_articles.toLocaleString() }}</strong>
      </RouterLink>
      <RouterLink to="/admin/comments" class="metric">
        <span class="label">评论总数 <span aria-hidden="true">↗</span></span>
        <strong>{{ stats.total_comments.toLocaleString() }}</strong>
      </RouterLink>
      <div class="metric"><span class="label">用户总数</span><strong>{{ stats.total_users.toLocaleString() }}</strong></div>
    </div>
    <AdminReadingStatistics ref="reading" />
  </div>
</template>

<style scoped>
.page-heading, .actions { display: flex; align-items: center; flex-wrap: wrap; gap: 10px; }
.page-heading { justify-content: space-between; }
.actions a { display: inline-flex; align-items: center; justify-content: center; min-height: 36px; padding: 0 10px; gap: 6px; border-radius: var(--app-radius-sm); color: var(--el-text-color-regular); text-decoration: none; font-size: 14px; }
.actions a:hover { color: var(--el-color-primary); }
.actions .compose { background: var(--el-text-color-primary); color: var(--app-surface); padding-inline: 15px; font-weight: 600; }
.actions .compose:hover { background: var(--el-text-color-regular); color: var(--app-surface); }
.metrics { display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: 12px; }
.metric { display: grid; align-content: space-between; gap: 12px; min-width: 0; padding: clamp(14px, 2vw, 22px); background: var(--app-surface); color: var(--app-heading); border: 1px solid var(--el-border-color-light); border-radius: var(--app-radius); text-decoration: none; }
.metric strong { font-size: clamp(24px, 2.5vw, 36px); font-variant-numeric: tabular-nums; letter-spacing: -.04em; line-height: 1.15; overflow-wrap: anywhere; }
.label { display: flex; justify-content: space-between; align-items: center; color: var(--el-text-color-regular); font-size: 13px; }
.label span { color: var(--el-text-color-secondary); }
.metric.pending { background: var(--el-color-warning-light-9); border-color: var(--el-color-warning-light-5); }
a.metric:hover { border-color: var(--el-color-primary); }
@media (max-width: 900px) { .metrics { grid-template-columns: repeat(2, minmax(0, 1fr)); } }
@media (max-width: 520px) { .actions { width: 100%; gap: 6px; } .actions .compose { margin-left: auto; } .metrics { gap: 8px; } }
</style>
