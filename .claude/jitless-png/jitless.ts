// Runs bench.ts with no JIT, as Claude runs a mod: node --jitless cannot strip
// TypeScript (that needs WebAssembly), so this strips bench.ts, main-canvas.ts
// and hooks/canvas.ts into <out> as .mjs first.
//
// usage: node .claude/jitless-png/jitless.ts <out dir> <scale 1|2> [frames]   (from the repo's root)
import { execFileSync } from 'node:child_process'
import { mkdirSync, readFileSync, writeFileSync } from 'node:fs'
import { stripTypeScriptTypes } from 'node:module'

const [out = 'jitless-out', ...args] = process.argv.slice(2)
mkdirSync(out, { recursive: true })
const here = '.claude/jitless-png'
const files: [string, string][] = [
  ['hooks/canvas.ts', 'canvas.mjs'],
  [`${here}/main-canvas.ts`, 'main-canvas.mjs'],
  [`${here}/bench.ts`, 'bench.mjs'],
]
for (const [from, to] of files) {
  const code = stripTypeScriptTypes(readFileSync(from, 'utf8'))
    .replace("'../../hooks/canvas.ts'", "'./canvas.mjs'")
    .replace("'./main-canvas.ts'", "'./main-canvas.mjs'")
  writeFileSync(`${out}/${to}`, code)
}
execFileSync(process.execPath, ['--jitless', `${out}/bench.mjs`, ...args], { stdio: 'inherit' })
