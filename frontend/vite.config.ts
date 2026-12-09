import { defineConfig, loadEnv } from 'vite'
import { mkdirSync, readFileSync, writeFileSync } from 'node:fs'
import { resolveSiteConfig, renderSiteNginx } from './site-config'
import vue from '@vitejs/plugin-vue'
import Components from 'unplugin-vue-components/vite'
import { ElementPlusResolver } from 'unplugin-vue-components/resolvers'
import { fileURLToPath, URL } from 'node:url'

export default defineConfig(({ mode, command }) => {
  const environmentDirectory = fileURLToPath(new URL('..', import.meta.url))
  const env = loadEnv(mode, environmentDirectory, ['VITE_', 'CDN_BASE_URL', 'OSS_STATIC_PREFIX', 'PUBLIC_SITE_URL', 'ADMIN_SITE_HOST'])
  const site = resolveSiteConfig(env.PUBLIC_SITE_URL || undefined, env.ADMIN_SITE_HOST)
  const apiBase = env.VITE_API_BASE_URL || '/api'
  const cdnBase = env.CDN_BASE_URL
  let assetBase = '/'
  if (command === 'build' && cdnBase) {
    const url = new URL(cdnBase)
    if (!/^https:\/\//i.test(cdnBase) || !url.hostname || url.protocol !== 'https:'
      || url.username || url.password || /[\s?#]/.test(cdnBase)) {
      throw new Error('CDN_BASE_URL 必须是无凭据、空白、查询参数或片段的完整 HTTPS 地址')
    }
    const staticPrefix = (env.OSS_STATIC_PREFIX ?? 'static').replace(/^\/+|\/+$/g, '')
    if (!/^[A-Za-z0-9_./-]+$/.test(staticPrefix)
      || staticPrefix.split('/').some((part) => !part || part === '.' || part === '..')) {
      throw new Error('OSS_STATIC_PREFIX 只能包含字母、数字、下划线、点、短横线和目录分隔符，且不能包含空目录或路径穿越')
    }
    assetBase = `${cdnBase.replace(/\/+$/, '')}/${staticPrefix}/`
  }

  return {
    envDir: environmentDirectory,
    base: assetBase,
    define: {
      'import.meta.env.PUBLIC_SITE_URL': JSON.stringify(site.origin),
      'import.meta.env.ADMIN_SITE_HOST': JSON.stringify(site.admin),
    },
    plugins: [{
      name: 'site-proxy-config',
      transformIndexHtml: html => html.replaceAll('@PUBLIC_ORIGIN@', site.origin),
      writeBundle() {
        const directory = new URL('./build/', import.meta.url)
        mkdirSync(directory, { recursive: true })
        for (const [template, name] of [['./nginx.conf', 'nginx.conf'], ['../nginx/conf.d/sudothink.conf', 'sudothink.conf']]) {
          const source = readFileSync(new URL(template, import.meta.url), 'utf8')
          writeFileSync(new URL(name, directory), renderSiteNginx(source, site))
        }
      },
    }, vue(), Components({
      dts: false,
      resolvers: [ElementPlusResolver({ importStyle: 'css' })],
    })],
    resolve: {
      alias: {
        '@': fileURLToPath(new URL('./src', import.meta.url)),
      },
    },
    server: {
      host: '0.0.0.0',
      port: 8100,
      allowedHosts: [site.host, site.admin],
      proxy: {
        [apiBase]: {
          target: 'http://localhost:8000',
          changeOrigin: true,
        },
      },
    },
    build: {
      outDir: 'dist',
      sourcemap: false,
      rollupOptions: {
        output: {
          entryFileNames: 'assets/[name].js',
          chunkFileNames: 'assets/[name].js',
          assetFileNames: 'assets/[name][extname]',
        },
      },
    },
  }
})
