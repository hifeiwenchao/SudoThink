const ADMIN_SITE_HOST = import.meta.env?.ADMIN_SITE_HOST ?? 'admin.example.com'
export const PUBLIC_SITE_URL = import.meta.env?.PUBLIC_SITE_URL ?? 'https://www.example.com'

export function isAdminSite(): boolean {
  return window.location.hostname.toLowerCase() === ADMIN_SITE_HOST
}
