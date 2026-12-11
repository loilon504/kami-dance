// Her picture, a PNG a frame, built from rows deflated ahead of time.
//
// The hooks runtime has no compressor, and at 60 frames a second a PNG must be
// made for each: tools/rows.py deflates every row of every frame on its own
// (assets/rows), byte aligned and referring to no other row, filtered None or
// Sub, which look at nothing above. A frame is those rows spliced between
// runs of clear pixels written here as tiny fixed-Huffman blocks, so she can
// stand at any pixel of a canvas as wide as her walk, and the picture can
// start at any row (a strip over a diff's coloured rows). The checksums are
// combined, not recomputed: adler32 from each row's sums, crc32 over the
// deflated bytes alone.

// One picture's rows as tools/rows.py writes them.
export type Rows = {
  width: number
  height: number
  filter: Uint8Array
  s1: Uint16Array
  s2: Uint16Array
  start: Uint32Array
  length: Uint32Array
  data: Uint8Array
}

// A picture laid in the canvas: its row 0 at canvas row `y`, its left edge at
// canvas column `x`.
export type Layer = { rows: Rows; x: number; y: number }

const ADLER = 65521

export function parseRows(bytes: Uint8Array): Rows {
  const view = new DataView(bytes.buffer, bytes.byteOffset, bytes.byteLength)
  if (view.getUint32(0, false) !== 0x4b445231) {
    throw new Error('not a rows file (KDR1)')
  }
  const width = view.getUint16(4, true)
  const height = view.getUint16(6, true)
  const rows: Rows = {
    width,
    height,
    filter: new Uint8Array(height),
    s1: new Uint16Array(height),
    s2: new Uint16Array(height),
    start: new Uint32Array(height),
    length: new Uint32Array(height),
    data: bytes.subarray(8 + 9 * height),
  }
  let offset = 0
  for (let y = 0; y < height; y++) {
    const at = 8 + 9 * y
    rows.filter[y] = view.getUint8(at)
    rows.s1[y] = view.getUint16(at + 1, true)
    rows.s2[y] = view.getUint16(at + 3, true)
    rows.length[y] = view.getUint32(at + 5, true)
    rows.start[y] = offset
    offset += rows.length[y] ?? 0
  }
  if (offset > rows.data.length) {
    throw new Error('rows file cut short')
  }

  return rows
}

// A pack of pictures as tools/rows.py writes them: "KDP1", their count, each
// one's length, then each one's rows file.
export function parsePack(bytes: Uint8Array): Rows[] {
  const view = new DataView(bytes.buffer, bytes.byteOffset, bytes.byteLength)
  if (view.getUint32(0, false) !== 0x4b445031) {
    throw new Error('not a pack file (KDP1)')
  }
  const count = view.getUint16(4, true)
  const out: Rows[] = []
  let at = 6 + 4 * count
  for (let i = 0; i < count; i++) {
    const length = view.getUint32(6 + 4 * i, true)
    if (at + length > bytes.length) {
      throw new Error('pack file cut short')
    }
    out.push(parseRows(bytes.subarray(at, at + length)))
    at += length
  }

  return out
}

// ---- deflate's fixed codes ----------------------------------------------------

// Each code bit-reversed, as deflate packs Huffman codes from their top bit.
function reversed(code: number, bits: number): number {
  let out = 0
  for (let i = 0; i < bits; i++) {
    out = (out << 1) | ((code >> i) & 1)
  }

  return out
}

// Length symbols: [code, extra bits, base length] for lengths 3 to 258.
const LENGTHS: [number, number, number][] = []
{
  const extra = [0, 0, 0, 0, 0, 0, 0, 0, 1, 1, 1, 1, 2, 2, 2, 2, 3, 3, 3, 3, 4, 4, 4, 4, 5, 5, 5, 5, 0]
  let base = 3
  extra.forEach((bits, i) => {
    LENGTHS.push([257 + i, bits, i === 28 ? 258 : base])
    base += 1 << bits
  })
}
// For each length 3..258, its symbol's index in LENGTHS.
const LENGTH_INDEX = new Uint8Array(259)
for (let len = 3; len <= 258; len++) {
  let i = LENGTHS.length - 1
  while ((LENGTHS[i]?.[2] ?? 0) > len) {
    i -= 1
  }
  LENGTH_INDEX[len] = len === 258 ? 28 : Math.min(i, 27)
}

// A literal/length symbol's fixed code, reversed, and its bit count.
function symbol(sym: number): [number, number] {
  if (sym < 144) {
    return [reversed(0x30 + sym, 8), 8]
  }
  if (sym < 256) {
    return [reversed(0x190 + sym - 144, 9), 9]
  }
  if (sym < 280) {
    return [reversed(sym - 256, 7), 7]
  }

  return [reversed(0xc0 + sym - 280, 8), 8]
}
const SYMBOLS = Array.from({ length: 288 }, (_, sym) => symbol(sym))

const CRC = (() => {
  const table = new Uint32Array(256)
  for (let i = 0; i < 256; i++) {
    let c = i
    for (let k = 0; k < 8; k++) {
      c = c & 1 ? 0xedb88320 ^ (c >>> 1) : c >>> 1
    }
    table[i] = c >>> 0
  }

  return table
})()

function crc32(bytes: Uint8Array, from: number, to: number): number {
  let c = 0xffffffff
  for (let i = from; i < to; i++) {
    c = (CRC[(c ^ (bytes[i] as number)) & 0xff] as number) ^ (c >>> 8)
  }

  return (c ^ 0xffffffff) >>> 0
}

// Bytes and bits written LSB first, as deflate wants. One buffer, kept and
// grown, serves every frame: at 60 a second a new one each would be garbage
// to collect, and a collection is a frame drawn late.
class Writer {
  out = new Uint8Array(1 << 16)
  at = 0
  bits = 0
  count = 0

  reset(size: number) {
    if (this.out.length < size) {
      this.out = new Uint8Array(Math.max(size, this.out.length * 2))
    }
    this.at = 0
    this.bits = 0
    this.count = 0
  }

  put(value: number, count: number) {
    this.bits |= value << this.count
    this.count += count
    while (this.count >= 8) {
      this.out[this.at++] = this.bits & 0xff
      this.bits >>>= 8
      this.count -= 8
    }
  }

  align() {
    if (this.count > 0) {
      this.out[this.at++] = this.bits & 0xff
    }
    this.bits = 0
    this.count = 0
  }

  bytes(data: Uint8Array) {
    this.out.set(data, this.at)
    this.at += data.length
  }

  u32(value: number) {
    this.out[this.at++] = (value >>> 24) & 0xff
    this.out[this.at++] = (value >>> 16) & 0xff
    this.out[this.at++] = (value >>> 8) & 0xff
    this.out[this.at++] = value & 0xff
  }

  code(sym: number) {
    const [code, bits] = SYMBOLS[sym] as [number, number]
    this.put(code, bits)
  }
}

// ---- a frame ------------------------------------------------------------------

const SIGNATURE = new Uint8Array([137, 80, 78, 71, 13, 10, 26, 10])
const IHDR = new Uint8Array([73, 72, 68, 82])
const RGBA8 = new Uint8Array([8, 6, 0, 0, 0])
const IDAT_ZLIB = new Uint8Array([73, 68, 65, 84, 0x78, 0x01])
const SYNC = new Uint8Array([0, 0, 0xff, 0xff])
const IEND = new Uint8Array([73, 69, 78, 68, 0xae, 0x42, 0x60, 0x82])
const writer = new Writer()

// Canvas rows `y0` to `y1` (not included), `width` pixels wide, as a PNG: each
// layer's rows where it lies, clear pixels elsewhere. A layer must fit the
// canvas across; rows two layers share take the first. The bytes are a view of
// a buffer the next call writes over: use them (encode, copy) before then.
export function png(width: number, y0: number, y1: number, layers: readonly Layer[]): Uint8Array {
  const height = y1 - y0
  const stride = 1 + 4 * width
  const total = height * stride
  let room = 128
  for (const { rows } of layers) {
    room += rows.data.length
  }
  // Each row's block of clear bytes: a header, a literal or two, a copy per
  // 258 bytes, the end code and the stored block that aligns it.
  const w = writer
  w.reset(room + height * (24 + 2 * Math.ceil((8 * width) / 258)))
  w.bytes(SIGNATURE)
  w.u32(13)
  const ihdr = w.at
  w.bytes(IHDR)
  w.u32(width)
  w.u32(height)
  w.bytes(RGBA8)
  w.u32(crc32(w.out, ihdr, w.at))
  const lengthAt = w.at
  w.u32(0)
  const idat = w.at
  w.bytes(IDAT_ZLIB)

  let a = 1
  let b = total % ADLER
  let offset = 0
  let isOpen = false
  // Bytes waiting to go into the open block: clear ones not yet written.
  let zeros = 0
  const open = () => {
    if (!isOpen) {
      w.put(0, 1)
      w.put(1, 2)
      isOpen = true
    }
  }
  // Writes the waiting clear bytes: a literal zero, then copies of it.
  const flushZeros = () => {
    let left = zeros
    zeros = 0
    if (left === 0) {
      return
    }
    open()
    w.code(0)
    left -= 1
    while (left >= 3) {
      const len = Math.min(258, left)
      const [sym, extra, base] = LENGTHS[LENGTH_INDEX[len] as number] as [number, number, number]
      w.code(sym)
      if (extra > 0) {
        w.put(len - base, extra)
      }
      w.put(0, 5) // distance 1
      left -= len
    }
    while (left > 0) {
      w.code(0)
      left -= 1
    }
  }
  const literal = (byte: number) => {
    flushZeros()
    open()
    w.code(byte)
    a = (a + byte) % ADLER
    b = (b + (total - offset) * byte) % ADLER
    offset += 1
  }
  const close = () => {
    flushZeros()
    if (isOpen) {
      w.code(256)
      // An empty stored block: back to a byte boundary for the rows after.
      w.put(0, 3)
      w.align()
      w.bytes(SYNC)
      isOpen = false
    }
  }

  for (let y = y0; y < y1; y++) {
    const layer = layers.find(l => y >= l.y && y < l.y + l.rows.height)
    if (layer === undefined) {
      literal(0)
      zeros += 4 * width
      offset += 4 * width
      continue
    }
    const { rows, x } = layer
    const r = y - layer.y
    if (x < 0 || x + rows.width > width) {
      throw new Error(`layer at ${x}, ${rows.width} wide, past a canvas ${width} wide`)
    }
    literal(rows.filter[r] as number)
    zeros += 4 * x
    offset += 4 * x
    close()
    const n = 4 * rows.width
    const s1 = rows.s1[r] as number
    a = (a + s1) % ADLER
    b = (b + (rows.s2[r] as number) + ((total - offset - n) % ADLER) * s1) % ADLER
    offset += n
    const start = rows.start[r] as number
    w.bytes(rows.data.subarray(start, start + (rows.length[r] as number)))
    zeros += 4 * (width - x - rows.width)
    offset += 4 * (width - x - rows.width)
  }
  close()
  // The last block, empty.
  w.put(1, 1)
  w.put(1, 2)
  w.code(256)
  w.align()
  w.u32(((b << 16) | a) >>> 0)
  const end = w.at
  w.out[lengthAt] = ((end - idat - 4) >>> 24) & 0xff
  w.out[lengthAt + 1] = ((end - idat - 4) >>> 16) & 0xff
  w.out[lengthAt + 2] = ((end - idat - 4) >>> 8) & 0xff
  w.out[lengthAt + 3] = (end - idat - 4) & 0xff
  w.u32(crc32(w.out, idat, end))
  w.u32(0)
  w.bytes(IEND)

  return w.out.subarray(0, w.at)
}
