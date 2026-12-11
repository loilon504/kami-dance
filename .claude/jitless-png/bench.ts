// Time to make a frame and base64 it, main's png() (KDR1 rows from git) against
// the branch's (KDR2 rows on disk), as the mod makes them: a new drawing each
// frame, her stand under her; walking (a pixel a frame) or dancing in place.
// Run it as Claude runs a mod, with no JIT:
//
// usage: node --jitless .claude/jitless-png/bench.ts <scale 1|2> [frames 600]   (from the repo's root)
import { execFileSync } from 'node:child_process'
import { readFileSync } from 'node:fs'
import * as next from '../../hooks/canvas.ts'
import * as main from './main-canvas.ts'

const scale = Number(process.argv[2] ?? 2)
const frames = Number(process.argv[3] ?? 600)
const tall = scale === 2 ? 12 : 7
const git = (path: string) => new Uint8Array(execFileSync('git', ['show', `main:${path}`], { maxBuffer: 1 << 26 }))
const disk = (path: string) => new Uint8Array(readFileSync(path))
const packs = ['p0000', 'p0001', 'p0002', 'p0003', 'p0004', 'p0005'].map(p => `assets/rows/${scale}x/${p}.bin`)
const oldPics = packs.flatMap(p => main.parsePack(git(p)))
const newPics = packs.flatMap(p => next.parsePack(disk(p)))
const oldStand = main.parseRows(git(`assets/rows/${scale}x/stand-${tall}.bin`))
const newStand = next.parseRows(disk(`assets/rows/${scale}x/stand-${tall}.bin`))
const rw = (oldPics[0] as main.Rows).width
const H = 192 * scale
const width = rw + 120 * scale
const y1 = H + oldStand.height

type Png = (i: number, x: number) => Uint8Array
const makers: Record<string, Png> = {
  main: (i, x) =>
    main.png(width, 0, y1, [
      { rows: oldPics[i % oldPics.length] as main.Rows, x, y: 0 },
      { rows: oldStand, x, y: H },
    ]),
  next: (i, x) =>
    next.png(width, 0, y1, [
      { rows: newPics[i % newPics.length] as next.Rows, x, y: 0 },
      { rows: newStand, x, y: H },
    ]),
}

function time(make: Png, walking: boolean) {
  const t: number[] = []
  let bytes = 0
  for (let i = 0; i < frames; i++) {
    const x = walking ? i % (width - rw + 1) : 40 * scale
    const s = performance.now()
    const out = make(i, x)
    const b64 = Buffer.from(out.buffer, out.byteOffset, out.length).toString('base64')
    t.push(performance.now() - s)
    bytes = Math.max(bytes, b64.length)
  }
  t.sort((a, b) => a - b)

  return {
    p50: +(t[frames >> 1] as number).toFixed(2),
    p99: +(t[Math.floor(frames * 0.99)] as number).toFixed(2),
    base64KB: +(bytes / 1024).toFixed(1),
  }
}

const jitless = process.execArgv.includes('--jitless')
const result: Record<string, unknown> = { scale, width, height: y1, frames, jitless }
for (const walking of [true, false]) {
  for (const [name, make] of Object.entries(makers)) {
    time(make, walking) // warm
    result[`${walking ? 'walk' : 'dance'} ${name}`] = time(make, walking)
  }
}
console.log(JSON.stringify(result))
