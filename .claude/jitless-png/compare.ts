// The branch's png() (hooks/canvas.ts, KDR2 rows) against main's (main-canvas.ts,
// KDR1 rows read from git): every chunk CRC and the adler32 right, and the same
// bytes once inflated, for strips, clear rows, her stand and many x. Writes a
// few PNGs to <out> for other decoders (decode.py).
//
// usage: node .claude/jitless-png/compare.ts <out dir>   (from the repo's root)
import { execFileSync } from 'node:child_process'
import { mkdirSync, readFileSync, writeFileSync } from 'node:fs'
import { crc32, inflateSync } from 'node:zlib'
import * as next from '../../hooks/canvas.ts'
import * as main from './main-canvas.ts'

const out = process.argv[2] ?? 'compare-out'
mkdirSync(out, { recursive: true })

// IDAT count, inflated scanlines; throws on a bad CRC or adler32 (inflateSync checks it).
function decode(png: Uint8Array): { idats: number; raw: Buffer; width: number; height: number } {
  const view = new DataView(png.buffer, png.byteOffset, png.byteLength)
  let at = 8
  const idat: Uint8Array[] = []
  let width = 0
  let height = 0
  let ended = false
  while (at < png.length) {
    const len = view.getUint32(at)
    const type = Buffer.from(png.subarray(at + 4, at + 8)).toString('latin1')
    if (crc32(png.subarray(at + 4, at + 8 + len)) !== view.getUint32(at + 8 + len)) {
      throw new Error(`bad CRC in ${type} at ${at}`)
    }
    if (type === 'IHDR') {
      width = view.getUint32(at + 8)
      height = view.getUint32(at + 12)
    } else if (type === 'IDAT') {
      idat.push(png.subarray(at + 8, at + 8 + len))
    } else if (type === 'IEND') {
      ended = true
    }
    at += 12 + len
  }
  if (!ended || at !== png.length) {
    throw new Error('no IEND at the end')
  }
  const raw = inflateSync(Buffer.concat(idat))
  if (raw.length !== height * (1 + 4 * width)) {
    throw new Error(`${raw.length} bytes, not ${height * (1 + 4 * width)}`)
  }

  return { idats: idat.length, raw, width, height }
}

const git = (path: string) => new Uint8Array(execFileSync('git', ['show', `main:${path}`], { maxBuffer: 1 << 26 }))
const disk = (path: string) => new Uint8Array(readFileSync(path))

let cases = 0
let bytesMain = 0
let bytesNext = 0
for (const scale of [1, 2]) {
  const H = 192 * scale
  for (const pack of ['p0000', 'p0104', 'p0208']) {
    const path = `assets/rows/${scale}x/${pack}.bin`
    const oldPics = main.parsePack(git(path))
    const newPics = next.parsePack(disk(path))
    for (const tall of [3, 9, 15]) {
      const standPath = `assets/rows/${scale}x/stand-${tall}.bin`
      const oldStand = main.parseRows(git(standPath))
      const newStand = next.parseRows(disk(standPath))
      const rw = (oldPics[0] as main.Rows).width
      const width = rw + 97 * scale
      const standH = oldStand.height
      // y0, y1 and where she stands: whole, strips, clear rows above, below, all clear.
      const shapes: [number, number, number][] = [
        [0, H + standH, 0],
        [0, Math.floor(H / 3), 0],
        [Math.floor(H / 3), H + standH, 0],
        [H - 2, H + 2, 0],
        [0, H + standH + 7, 0],
        [0, H + standH, 5],
        [H + standH, H + standH + 4, 0],
      ]
      oldPics.forEach((oldRows, i) => {
        const newRows = newPics[i] as next.Rows
        for (const x of [0, 1, 37 * scale, width - rw - 1, width - rw]) {
          for (const [y0, y1, top] of shapes) {
            const a = main.png(width, y0, y1, [
              { rows: oldRows, x, y: top },
              { rows: oldStand, x, y: top + H },
            ]).slice()
            const b = next.png(width, y0, y1, [
              { rows: newRows, x, y: top },
              { rows: newStand, x, y: top + H },
            ])
            const da = decode(a)
            const db = decode(b)
            if (!da.raw.equals(db.raw) || da.width !== db.width || da.height !== db.height) {
              throw new Error(`differs: ${path} #${i} x ${x} rows ${y0}-${y1} top ${top}`)
            }
            cases += 1
            bytesMain += a.length
            bytesNext += b.length
            if (i === 3 && tall === 9 && y0 === 0 && top === 0 && (x === 0 || x === width - rw)) {
              const name = `${out}/s${scale}-${pack}-x${x}-${y1}`
              writeFileSync(`${name}.png`, b.slice())
              writeFileSync(`${name}.raw`, db.raw)
              writeFileSync(`${name}.json`, JSON.stringify({ width: db.width, height: db.height, idats: db.idats }))
            }
          }
        }
      })
    }
  }
}
console.log(
  JSON.stringify({ cases, same: true, bytes: { main: bytesMain, next: bytesNext, ratio: +(bytesNext / bytesMain).toFixed(3) } }),
)
