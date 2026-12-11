import { expect, test } from 'claude-code/testing'
import { type Layer, parseRows, png } from '../hooks/canvas'
import { readPng, rowsFile } from './png'

function fromBase64(text: string): Uint8Array {
  return (Uint8Array as unknown as { fromBase64(t: string): Uint8Array }).fromBase64(text)
}

function toBase64(bytes: Uint8Array): string {
  return (bytes as unknown as { toBase64(): string }).toBase64()
}

const PINK = [255, 0, 128, 255]
const GREEN = [0, 255, 0, 255]
const CLEAR = [0, 0, 0, 0]

// Her 3 x 4 in pink from canvas row 1, her stand 3 x 2 in green under her,
// on a canvas 10 wide and 9 tall: rows 0, 7 and 8 have no layer.
const her = parseRows(fromBase64(rowsFile(3, 4, [...PINK, ...PINK, ...PINK])))
const stand = parseRows(fromBase64(rowsFile(3, 2, [...GREEN, ...GREEN, ...GREEN])))
const layers = (x: number): Layer[] => [
  { rows: her, x, y: 1 },
  { rows: stand, x, y: 5 },
]

function expected(x: number, y: number, at: number): number[] {
  if (x < at || x >= at + 3) {
    return CLEAR
  }
  if (y >= 1 && y < 5) {
    return PINK
  }

  return y >= 5 && y < 7 ? GREEN : CLEAR
}

test('a frame is her rows and her stand where they lie, clear pixels elsewhere, in any strip', () => {
  for (const at of [0, 1, 4, 7]) {
    for (const [y0, y1] of [
      [0, 9],
      [0, 3],
      [2, 6],
      [4, 8],
      [7, 9],
    ] as const) {
      // readPng checks each chunk's CRC and the adler32.
      const picture = readPng(toBase64(png(10, y0, y1, layers(at))))
      expect([picture.width, picture.height]).toEqual([10, y1 - y0])
      for (let y = y0; y < y1; y++) {
        for (let x = 0; x < 10; x++) {
          expect(picture.pixel(x, y - y0)).toEqual(expected(x, y, at))
        }
      }
    }
  }
})

test('a frame comes out the same whatever frames were made before it', () => {
  const first = png(10, 0, 9, layers(3)).slice()
  for (const at of [4, 5, 0, 7, 2]) {
    png(10, 0, 9, layers(at))
    png(10, 2, 8, layers(at))
  }
  expect(Array.from(png(10, 0, 9, layers(3)))).toEqual(Array.from(first))
})

test('a layer past the canvas is refused', () => {
  expect(() => png(10, 0, 9, layers(8))).toThrow()
  expect(() => png(10, 0, 9, layers(-1))).toThrow()
})
