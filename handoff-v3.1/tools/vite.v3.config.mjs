import { defineConfig } from 'vite'
import vue from '@vitejs/plugin-vue'
import ts from 'typescript'
import { fileURLToPath, URL } from 'node:url'

// 仅用于本次沙箱环境（esbuild 子进程受限）。正常环境请直接用 vite.config.ts + npm run build。
// 依赖 node_modules 本地补丁：@vitejs/plugin-vue TS 转译、Vite realpath/define 绕过（见 04/05）。
function tsTranspilePlugin() {
  return {
    name: 'v3-ts-transpile',
    enforce: 'post',
    transform(code, id) {
      const clean = id.split('?')[0]
      if (clean.includes('/node_modules/') || clean.endsWith('.d.ts')) return null
      if (id.includes('type=style') || clean.endsWith('.css')) return null
      const isVue = clean.endsWith('.vue') || id.includes('.vue?vue')
      const isTs = /\.tsx?$/.test(clean) || id.includes('lang.ts')
      if (!isVue && !isTs) return null
      if (isVue && !/lang\.ts|type=script|type=template/.test(id) && !clean.endsWith('.vue')) return null
      const out = ts.transpileModule(code, {
        fileName: clean.endsWith('.vue') ? clean + '.ts' : (id.endsWith('.ts') ? id : clean + '.ts'),
        compilerOptions: { target: ts.ScriptTarget.ES2020, module: ts.ModuleKind.ESNext, sourceMap: false, isolatedModules: true, useDefineForClassFields: true },
      })
      return { code: out.outputText, map: null }
    },
  }
}

export default defineConfig({
  plugins: [tsTranspilePlugin(), vue()],
  resolve: { alias: { '@': fileURLToPath(new URL('./src', import.meta.url)) } },
  esbuild: false,
  build: { outDir: process.env.V3_OUT_DIR || 'dist', emptyOutDir: true, minify: false, cssMinify: false, target: 'esnext' },
  optimizeDeps: { noDiscovery: true, include: [] },
})