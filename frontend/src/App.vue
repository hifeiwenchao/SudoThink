<script setup lang="ts">
import { RouterView, RouterLink, useRoute } from 'vue-router'
import { useUserStore } from '@/stores/user'
import { storeToRefs } from 'pinia'
import { computed, onMounted } from 'vue'
import { isAdminSite, PUBLIC_SITE_URL } from '@/site'
import { useTaxonomyStore } from '@/stores/taxonomy'
import ThemeSwitcher from '@/components/ThemeSwitcher.vue'
import DonationPanel from '@/components/DonationPanel.vue'
import MusicPlayer from '@/components/MusicPlayer.vue'
import { donationsApi } from '@/api/donations'
import { provideDonationSettings } from '@/composables/useDonationSettings'
import '@/styles/blog.css'

const userStore = useUserStore()
const { isLoggedIn, user } = storeToRefs(userStore)

const isAdmin = computed(() => user.value?.is_admin === true)
const adminSite = isAdminSite()
if (!adminSite) provideDonationSettings(signal => donationsApi.get(signal))
const route = useRoute()
const year = new Date().getFullYear()
const icpNumber = import.meta.env.VITE_ICP_NUMBER?.trim() || ''
const taxonomyStore = useTaxonomyStore()
const { categories: navigationCategories } = storeToRefs(taxonomyStore)

onMounted(async () => {
  if (adminSite || taxonomyStore.loaded) return
  try {
    await taxonomyStore.loadCategories()
  } catch {
    // The article archive offers a retry for the shared category index.
  }
})

function scrollToTop() {
  window.scrollTo({ top: 0, behavior: window.matchMedia('(prefers-reduced-motion: reduce)').matches ? 'instant' : 'smooth' })
}

const onLogout = () => {
  userStore.logout()
}
</script>

<template>
  <div v-if="!adminSite" class="blog-shell">
    <a class="blog-skip" href="#main-content">跳到正文</a>
    <header class="blog-header">
      <div class="blog-header-inner">
        <RouterLink to="/" class="blog-brand" aria-label="SudoThink 博客首页">
          <span class="blog-brand-mark" aria-hidden="true">
            <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"><path d="m6 7 5 5-5 5m8 0h5" /></svg>
          </span>
          <span>SudoThink<span class="blog-brand-dot">.</span></span>
        </RouterLink>
        <div class="blog-header-right">
          <nav class="blog-nav" aria-label="博客导航">
            <RouterLink to="/#articles" :class="{ 'is-active': (route.path === '/' || route.name === 'article-detail') && !route.query.category }" :aria-current="route.path === '/' && !route.query.category ? 'page' : undefined"><span>01</span> 文章</RouterLink>
            <RouterLink
              v-for="(category, index) in navigationCategories"
              :key="category.id"
              :to="{ path: '/', query: { category: String(category.id) }, hash: '#articles' }"
              :class="{ 'is-active': route.path === '/' && route.query.category === String(category.id) }"
              :aria-current="route.path === '/' && route.query.category === String(category.id) ? 'page' : undefined"
              :title="category.name"
            ><span>{{ String(index + 2).padStart(2, '0') }}</span><span class="blog-nav-label">{{ category.name }}</span></RouterLink>
            <RouterLink to="/tools" :class="{ 'is-active': route.name === 'tools' }" :aria-current="route.name === 'tools' ? 'page' : undefined"><span>{{ String(navigationCategories.length + 2).padStart(2, '0') }}</span> 工具箱</RouterLink>
            <RouterLink to="/about" :class="{ 'is-active': route.path === '/about' }" :aria-current="route.path === '/about' ? 'page' : undefined"><span>{{ String(navigationCategories.length + 3).padStart(2, '0') }}</span> 关于我</RouterLink>
          </nav>
          <span class="blog-header-divider" aria-hidden="true" />
          <ThemeSwitcher />
        </div>
      </div>
    </header>
    <main id="main-content" class="blog-main" tabindex="-1">
      <RouterView />
    </main>
    <footer class="blog-footer">
      <div class="blog-footer-inner">
        <div class="blog-footer-note"><span class="blog-footer-prompt" aria-hidden="true">&gt;_</span><span>以文字整理思考，用代码验证想法。</span></div>
        <div class="blog-footer-bottom">
          <div class="blog-footer-meta">
            <span>© {{ year }} SudoThink <span class="blog-footer-separator">/</span> NOTES, IDEAS &amp; THINGS I BUILD</span>
            <a v-if="icpNumber" class="icp-link" href="https://beian.miit.gov.cn/" target="_blank" rel="noopener noreferrer">{{ icpNumber }}</a>
          </div>
          <button type="button" @click="scrollToTop">回到顶部 <svg aria-hidden="true" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"><path d="m6 10 6-6 6 6M12 4v16" /></svg></button>
        </div>
      </div>
    </footer>
    <DonationPanel placement="floating" />
    <MusicPlayer />
  </div>
  <el-container v-else class="layout">
    <el-header class="header">
      <div class="brand">
        <RouterLink :to="isAdmin ? '/admin' : '/'"><span class="admin-brand-mark" aria-hidden="true">&gt;_</span>SudoThink</RouterLink>
      </div>
      <nav class="nav" aria-label="管理站点工具">
        <a v-if="!route.path.startsWith('/admin')" :href="PUBLIC_SITE_URL">博客首页</a>
        <RouterLink v-if="isAdmin && route.name !== 'article-new' && route.name !== 'admin-articles' && route.name !== 'admin-dashboard'" class="write-link" to="/articles/new">写文章</RouterLink>
        <RouterLink v-if="isAdmin && !route.path.startsWith('/admin')" to="/admin">管理后台</RouterLink>
        <RouterLink v-if="adminSite && !isLoggedIn" to="/login">登录</RouterLink>
        <template v-if="adminSite && isLoggedIn && user">
          <span class="user" :title="user.nickname || user.username">{{ user.nickname || user.username }}</span>
          <el-button size="small" @click="onLogout">退出</el-button>
        </template>
        <ThemeSwitcher />
      </nav>
    </el-header>
    <el-main class="app-workspace">
      <RouterView />
    </el-main>
    <el-footer class="footer">
      <span>© SudoThink Blog</span>
      <a v-if="icpNumber" class="icp-link" href="https://beian.miit.gov.cn/" target="_blank" rel="noopener noreferrer">{{ icpNumber }}</a>
    </el-footer>
  </el-container>
</template>

<style scoped>
.layout {
  min-height: 100vh;
  --el-border-radius-base: 8px;
}
.app-workspace { overflow: visible; padding: 28px; }
.header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  border-bottom: 1px solid var(--el-border-color-lighter);
  background: var(--app-surface);
  min-height: 64px;
  padding: 0 28px;
}
.admin-brand-mark { display: inline-grid; place-items: center; width: 28px; height: 28px; border-radius: 7px; background: var(--el-color-primary-light-9); color: var(--el-text-color-primary); font: 700 16px monospace; }
.brand a {
  display: inline-flex; align-items: center; gap: 8px;
  font-size: 19px;
  font-weight: 700;
  color: var(--el-text-color-primary);
  text-decoration: none;
}
.nav {
  display: flex;
  gap: 16px;
  align-items: center;
}
.nav a {
  color: var(--el-text-color-regular);
  text-decoration: none;
}
.nav a.router-link-active {
  color: var(--el-color-primary);
}
.nav .write-link { padding: 6px 12px; background: var(--el-text-color-primary); color: var(--el-bg-color); border-radius: 7px; font-weight: 600; }
.user {
  max-width: 14ch; overflow: hidden; text-overflow: ellipsis; white-space: nowrap;
  color: var(--el-text-color-regular);
}
.footer {
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  gap: 6px;
  height: auto;
  min-height: 60px;
  padding: 16px 20px;
  text-align: center;
  color: var(--el-text-color-secondary);
}
.blog-footer-meta {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 8px 20px;
  min-width: 0;
}
.icp-link {
  color: inherit;
  font-size: 12px;
  line-height: 1.8;
  overflow-wrap: anywhere;
}
.icp-link:hover {
  color: var(--el-color-primary);
  text-decoration: underline;
  text-underline-offset: 3px;
}
.icp-link:focus-visible {
  outline: 2px solid var(--el-color-primary);
  outline-offset: 4px;
}
@media (max-width: 640px) {
  .app-workspace { padding: 16px 12px; }
  .blog-footer-meta { flex-direction: column; align-items: flex-start; gap: 6px; }
  .header { height: auto; min-height: 60px; padding: 14px 16px; gap: 12px; flex-wrap: wrap; }
  .brand { flex-shrink: 0; }
  .nav { margin-left: auto; gap: 8px; flex-wrap: wrap; font-size: 13px; }
  .nav a { white-space: nowrap; }
  .user { display: none; }
  .nav :deep(.theme-switcher > span), .nav :deep(.theme-switcher-arrow) { display: none; }
  .nav :deep(.theme-switcher) { min-width: 36px; min-height: 36px; justify-content: center; }
}
</style>
