// Only validated public settings from this module may enter browser or proxy output.
export function resolveSiteConfig(publicOrigin = 'https://www.example.com', adminHost = '') {
  const url = new URL(publicOrigin)
  if (!/^https?:\/\/[^\s\\/?#@]+\/?$/i.test(publicOrigin) || !['http:', 'https:'].includes(url.protocol)) {
    throw new Error('PUBLIC_SITE_URL 必须是完整的 HTTP(S) Origin')
  }
  const host = url.hostname
  const apex = host.startsWith('www.') ? host.slice(4) : ''
  const admin = (adminHost.trim() || `admin.${apex || host}`).toLowerCase()
  const dnsName = (value: string) => value.length <= 253 && value.split('.').every(
    label => /^[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?$/i.test(label),
  )
  if (!dnsName(host) && !/^\[[0-9a-f:]+\]$/i.test(host)) throw new Error('PUBLIC_SITE_URL 的主机名无效')
  if (!dnsName(admin) || admin === host || admin === apex) {
    throw new Error('ADMIN_SITE_HOST 必须是独立的管理主机名，不含协议、端口或路径')
  }
  return { origin: url.origin, host, admin, apex }
}

export function renderSiteNginx(template: string, site: ReturnType<typeof resolveSiteConfig>) {
  const text = site.apex ? template : template.replace(/# BEGIN APEX[\s\S]*?# END APEX\n?/, '')
  return text.replaceAll('@PUBLIC_HOST@', site.host).replaceAll('@ADMIN_HOST@', site.admin)
    .replaceAll('@APEX_HOST@', site.apex).replaceAll('@CERT_DIR@', site.apex || site.host)
}
