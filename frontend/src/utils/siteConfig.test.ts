import assert from 'node:assert/strict'
import { test } from 'node:test'
import { readFileSync } from 'node:fs'
import { resolveSiteConfig, renderSiteNginx } from '../../site-config'

const edge = readFileSync(new URL('../../../nginx/conf.d/sudothink.conf', import.meta.url), 'utf8')
// This test file lives in frontend/src/utils, while the outer proxy lives at repository root.
const inner = readFileSync(new URL('../../nginx.conf', import.meta.url), 'utf8')

test('existing www installations derive their management domain and certificate directory', () => {
  const site = resolveSiteConfig('https://www.project.test/')
  assert.equal(site.admin, 'admin.project.test')
  const conf = renderSiteNginx(edge, site)
  assert.match(conf, /server_name www\.project\.test admin\.project\.test;/)
  assert.match(conf, /server_name project\.test;/)
  assert.match(conf, /\/etc\/ssl\/depends\/project\.test\/fullchain.pem;/)
  assert.match(conf, /return 308 https:\/\/www\.project\.test\$request_uri;/)
})

test('custom names and ports propagate to both proxies without an apex redirect loop', () => {
  const site = resolveSiteConfig('http://blog.test:8100', 'office.test')
  assert.equal(site.origin, 'http://blog.test:8100')
  assert.equal(site.host, 'blog.test')
  const conf = renderSiteNginx(edge, site)
  assert.doesNotMatch(conf, /BEGIN APEX|@[A-Z_]+@/)
  assert.match(renderSiteNginx(inner, site), /if \(\$host = office\.test\)/)
  assert.match(conf, /if \(\$host = office\.test\)/)
  for (const invalid of ['admin.test:8100', 'admin.test;', 'blog.test', '*.test']) {
    assert.throws(() => resolveSiteConfig(site.origin, invalid))
  }
  for (const invalid of ['https://user@site.test', 'https://site.test/?q=x', 'https://site.test/path']) {
    assert.throws(() => resolveSiteConfig(invalid))
  }
})
