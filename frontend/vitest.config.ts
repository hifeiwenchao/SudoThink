import { defineConfig, mergeConfig } from 'vitest/config'
import applicationConfig from './vite.config'

export default defineConfig(async env => mergeConfig(await applicationConfig(env), {
  test: {
    include: ['tests/components/**/*.test.ts'],
    environment: 'jsdom',
    // Element Plus imports CSS from its component style modules.
    server: { deps: { inline: ['element-plus'] } },
  },
}))
