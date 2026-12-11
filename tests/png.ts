// Pictures for the tests: rows files as tools/rows.py writes them (each row a
// stored deflate block, so no compressor is needed), and a PNG reader strict
// enough to check what the mod makes: chunk CRCs, adler32, and only the
// blocks (stored, fixed Huffman) and filters (None, Sub) it writes.

const ADLER = 65521

function sums(bytes: Uint8Array): [number, number] {
  let s1 = 0
  let s2 = 0
  const n = bytes.length
  bytes.forEach((d, i) => {
    s1 = (s1 + d) % ADLER
    s2 = (s2 + (n - i) * d) % ADLER
  })

  return [s1, s2]
}

function toBase64(bytes: Uint8Array): string {
  return (bytes as unknown as { toBase64(): string }).toBase64()
}

function fromBase64(text: string): Uint8Array {
  return (Uint8Array as unknown as { fromBase64(t: string): Uint8Array }).fromBase64(text)
}

// A rows file `width` pixels wide, `height` rows of `row` (RGBA), filter
// None, base64 (what `$.fs.read(path, { as: 'bytes' })` resolves to).
export function rowsFile(width: number, height: number, row: number[]): string {
  const raw = Uint8Array.from(row)
  if (raw.length !== width * 4) {
    throw new Error(`a row of ${raw.length} bytes, not ${width * 4}`)
  }
  // A stored block, not the last: header byte, then LEN and NLEN.
  const block = new Uint8Array(5 + raw.length)
  block.set([0, raw.length & 0xff, raw.length >> 8, ~raw.length & 0xff, (~raw.length >> 8) & 0xff])
  block.set(raw, 5)
  const [s1, s2] = sums(raw)
  // The CRC of the row's own IDAT chunk.
  const chunk = new Uint8Array(4 + block.length)
  chunk.set([73, 68, 65, 84])
  chunk.set(block, 4)
  const crc = crc32(chunk)
  const out = new Uint8Array(8 + 13 * height + block.length * height)
  const view = new DataView(out.buffer)
  out.set([75, 68, 82, 50])
  view.setUint16(4, width, true)
  view.setUint16(6, height, true)
  for (let y = 0; y < height; y++) {
    view.setUint8(8 + 13 * y, 0)
    view.setUint16(8 + 13 * y + 1, s1, true)
    view.setUint16(8 + 13 * y + 3, s2, true)
    view.setUint32(8 + 13 * y + 5, block.length, true)
    view.setUint32(8 + 13 * y + 9, crc, true)
    out.set(block, 8 + 13 * height + block.length * y)
  }

  return toBase64(out)
}

// A pack of rows files (each base64, as rowsFile makes them), base64:
// "KDP1", their count, each one's length, then each.
export function packFile(pictures: string[]): string {
  const files = pictures.map(fromBase64)
  const head = 6 + 4 * files.length
  const out = new Uint8Array(head + files.reduce((sum, file) => sum + file.length, 0))
  const view = new DataView(out.buffer)
  out.set([75, 68, 80, 49])
  view.setUint16(4, files.length, true)
  let at = head
  files.forEach((file, i) => {
    view.setUint32(6 + 4 * i, file.length, true)
    out.set(file, at)
    at += file.length
  })

  return toBase64(out)
}

// Bytes out of inflate, grown as they come.
class Grow {
  buf = new Uint8Array(1 << 16)
  length = 0

  push(byte: number) {
    if (this.length === this.buf.length) {
      const next = new Uint8Array(this.buf.length * 2)
      next.set(this.buf)
      this.buf = next
    }
    this.buf[this.length++] = byte
  }

  at(i: number): number {
    return this.buf[i] ?? 0
  }

  bytes(): Uint8Array {
    return this.buf.subarray(0, this.length)
  }
}

const LENGTH_BASE = [3, 4, 5, 6, 7, 8, 9, 10, 11, 13, 15, 17, 19, 23, 27, 31, 35, 43, 51, 59, 67, 83, 99, 115, 131, 163, 195, 227, 258]
const LENGTH_EXTRA = [0, 0, 0, 0, 0, 0, 0, 0, 1, 1, 1, 1, 2, 2, 2, 2, 3, 3, 3, 3, 4, 4, 4, 4, 5, 5, 5, 5, 0]
const DIST_BASE = [1, 2, 3, 4, 5, 7, 9, 13, 17, 25, 33, 49, 65, 97, 129, 193, 257, 385, 513, 769, 1025, 1537, 2049, 3073, 4097, 6145, 8193, 12289, 16385, 24577]

// Raw deflate, stored and fixed-Huffman blocks only; stops once `limit` bytes are out.
function inflate(data: Uint8Array, limit = Infinity): { out: Uint8Array; end: number } {
  const out = new Grow()
  let pos = 0
  let bit = 0
  const bits = (n: number) => {
    let v = 0
    for (let i = 0; i < n; i++) {
      v |= (((data[pos] ?? 0) >> bit) & 1) << i
      if (++bit === 8) {
        bit = 0
        pos += 1
      }
    }
    return v
  }
  const code = (n: number) => {
    let v = 0
    for (let i = 0; i < n; i++) {
      v = (v << 1) | bits(1)
    }
    return v
  }
  for (;;) {
    const isLast = bits(1)
    const type = bits(2)
    if (type === 0) {
      if (bit > 0) {
        bit = 0
        pos += 1
      }
      const len = (data[pos] ?? 0) | ((data[pos + 1] ?? 0) << 8)
      const nlen = (data[pos + 2] ?? 0) | ((data[pos + 3] ?? 0) << 8)
      if ((len ^ 0xffff) !== nlen) {
        throw new Error(`stored block LEN ${len} NLEN ${nlen}`)
      }
      pos += 4
      for (let i = 0; i < len; i++) {
        out.push(data[pos++] ?? 0)
      }
    } else if (type === 1) {
      for (;;) {
        let c = code(7)
        let sym: number
        if (c <= 0b0010111) {
          sym = c + 256
        } else {
          c = (c << 1) | bits(1)
          if (c >= 0b00110000 && c <= 0b10111111) {
            sym = c - 0b00110000
          } else if (c >= 0b11000000 && c <= 0b11000111) {
            sym = c - 0b11000000 + 280
          } else {
            sym = ((c << 1) | bits(1)) - 0b110010000 + 144
          }
        }
        if (sym < 256) {
          out.push(sym)
        } else if (sym === 256) {
          break
        } else {
          const i = sym - 257
          const len = (LENGTH_BASE[i] ?? 0) + bits(LENGTH_EXTRA[i] ?? 0)
          const d = code(5)
          const dist = (DIST_BASE[d] ?? 1) + bits(d < 4 ? 0 : (d >> 1) - 1)
          for (let k = 0; k < len; k++) {
            out.push(out.at(out.length - dist))
          }
        }
        if (out.length >= limit) {
          return { out: out.bytes(), end: pos }
        }
      }
    } else {
      throw new Error(`block type ${type}: the mod writes none`)
    }
    if (out.length >= limit || isLast) {
      return { out: out.bytes(), end: bit > 0 ? pos + 1 : pos }
    }
  }
}

const CRC = (() => {
  const t = new Uint32Array(256)
  for (let i = 0; i < 256; i++) {
    let c = i
    for (let k = 0; k < 8; k++) {
      c = c & 1 ? 0xedb88320 ^ (c >>> 1) : c >>> 1
    }
    t[i] = c >>> 0
  }
  return t
})()

function crc32(bytes: Uint8Array): number {
  let c = 0xffffffff
  for (const b of bytes) {
    c = (CRC[(c ^ b) & 0xff] ?? 0) ^ (c >>> 8)
  }
  return (c ^ 0xffffffff) >>> 0
}

export type Picture = { width: number; height: number; pixel: (x: number, y: number) => number[] }

// A PNG the mod made, base64: every row, or with `rows` only the first ones
// (checksums then unchecked past the chunk CRCs).
export function readPng(base64: string, rows = Infinity): Picture {
  const bytes = fromBase64(base64)
  const view = new DataView(bytes.buffer, bytes.byteOffset, bytes.byteLength)
  let at = 8
  let width = 0
  let height = 0
  const idat: Uint8Array[] = []
  while (at < bytes.length) {
    const len = view.getUint32(at)
    const type = String.fromCharCode(...bytes.subarray(at + 4, at + 8))
    const body = bytes.subarray(at + 8, at + 8 + len)
    if (view.getUint32(at + 8 + len) !== crc32(bytes.subarray(at + 4, at + 8 + len))) {
      throw new Error(`bad CRC in ${type}`)
    }
    if (type === 'IHDR') {
      width = view.getUint32(at + 8)
      height = view.getUint32(at + 12)
      if (body[8] !== 8 || body[9] !== 6) {
        throw new Error('not 8-bit RGBA')
      }
    } else if (type === 'IDAT') {
      idat.push(body)
    }
    at += 12 + len
  }
  const z = new Uint8Array(idat.reduce((n, b) => n + b.length, 0))
  idat.reduce((offset, b) => {
    z.set(b, offset)
    return offset + b.length
  }, 0)
  const stride = 1 + width * 4
  const shown = Math.min(rows, height)
  const { out, end } = inflate(z.subarray(2), rows === Infinity ? Infinity : shown * stride)
  if (rows === Infinity) {
    if (out.length !== height * stride) {
      throw new Error(`${out.length} bytes, not ${height * stride}`)
    }
    let a = 1
    let b = 0
    for (let i = 0; i < out.length; i++) {
      a = (a + (out[i] ?? 0)) % ADLER
      b = (b + a) % ADLER
    }
    const tail = z.subarray(2 + end, 2 + end + 4)
    const want = ((tail[0] ?? 0) * 2 ** 24 + ((tail[1] ?? 0) << 16) + ((tail[2] ?? 0) << 8) + (tail[3] ?? 0)) >>> 0
    if (((b * 65536 + a) >>> 0) !== want) {
      throw new Error('bad adler32')
    }
  }
  const px = new Uint8Array(shown * width * 4)
  for (let y = 0; y < shown; y++) {
    const filter = out[y * stride]
    if (filter !== 0 && filter !== 1) {
      throw new Error(`filter ${filter}: the mod writes None and Sub only`)
    }
    for (let i = 0; i < width * 4; i++) {
      const raw = out[y * stride + 1 + i] ?? 0
      px[y * width * 4 + i] = filter === 1 && i >= 4 ? (raw + (px[y * width * 4 + i - 4] ?? 0)) & 0xff : raw
    }
  }

  return {
    width,
    height,
    pixel: (x, y) => Array.from(px.subarray((y * width + x) * 4, (y * width + x) * 4 + 4)),
  }
}
